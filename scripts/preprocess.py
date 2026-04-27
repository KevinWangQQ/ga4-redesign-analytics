"""Config-driven CSV → JSON preprocessor for the GA4 redesign analytics dashboard.

Reads CSVs (sample_data/ or your real GA4 export) and writes compact JSON files
into public/data/ that the static site fetches at runtime.

Usage:
    python3 scripts/preprocess.py \
        --data sample_data \
        --config config/site.yaml.example \
        --mapping config/csv_mapping.yaml.example \
        --out public/data

All knobs (path filter, page bucket regexes, app= detection, AI sources, search
re-bucketing, personas) live in the config file. Edit there to customize for
your site — do NOT edit this script.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

try:
    import yaml  # type: ignore
except ImportError:
    print("ERROR: pyyaml is required. Install with: pip install pyyaml", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _num(v: str | None) -> float:
    try:
        return float(v) if v not in (None, "") else 0.0
    except (TypeError, ValueError):
        return 0.0


def _int(v: str | None) -> int:
    return int(_num(v))


def topn(rows: Iterable[dict], key, n: int = 50) -> list[dict]:
    return sorted(rows, key=key, reverse=True)[:n]


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

class Pipeline:
    def __init__(self, data_dir: Path, out_dir: Path,
                 config: dict, mapping: dict[str, str]) -> None:
        self.data_dir = data_dir
        self.out_dir = out_dir
        self.config = config
        self.mapping = mapping
        self.out_dir.mkdir(parents=True, exist_ok=True)

        # Compile regexes once
        self.path_prefix = config.get("path_filter", {}).get("prefix", "/").rstrip("/") or ""
        buckets = config.get("page_buckets", {})
        self.bucket_regex: dict[str, re.Pattern] = {
            name: re.compile(pat) for name, pat in buckets.items()
        }
        self.bucket_order = list(self.bucket_regex.keys()) + ["other"]

        ai = config.get("ai_sources", {})
        self.ai_rules: dict[str, list[str]] = {k: [s.lower() for s in v] for k, v in ai.items()}

        app = config.get("app_traffic", {})
        self.app_param_keys: list[str] = app.get("query_param_keys", [])
        self.app_param_values: list[str] = [v.lower() for v in app.get("query_param_values", []) or []]
        self.app_query_substr: list[str] = [s.lower() for s in app.get("query_string_contains", []) or []]

        search = config.get("search_buckets", []) or []
        self.search_buckets = [(b["name"], re.compile(b["pattern"], re.I)) for b in search]

        self.limits = config.get("limits", {})

    # -- IO ------------------------------------------------------------------

    def csv_path(self, key: str) -> Path:
        fname = self.mapping.get(key)
        if not fname:
            raise KeyError(f"CSV key {key!r} missing from mapping")
        return self.data_dir / fname

    def read_csv(self, key: str, optional: bool = False) -> list[dict[str, str]]:
        p = self.csv_path(key)
        if not p.exists():
            if optional:
                return []
            raise FileNotFoundError(f"Required CSV not found: {p}")
        with p.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def write_json(self, name: str, obj: Any) -> None:
        p = self.out_dir / f"{name}.json"
        with p.open("w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        size_kb = p.stat().st_size / 1024
        print(f"  → {p.relative_to(self.out_dir.parent.parent)}  ({size_kb:.1f} KB)")

    # -- Path classification -------------------------------------------------

    def in_scope(self, path: str) -> bool:
        if not self.path_prefix:
            return True
        return path.startswith(self.path_prefix)

    def classify(self, path: str) -> str:
        if not self.in_scope(path):
            return "other"
        # Strip prefix for matching so the user's regexes can be relative
        rel = path[len(self.path_prefix):] or "/"
        for name, rx in self.bucket_regex.items():
            if rx.search(rel) or rx.search(path):
                return name
        return "other"

    # -- App-in-webview detection -------------------------------------------

    def is_app_traffic(self, query: str) -> bool:
        if not query:
            return False
        q_low = query.lower()
        for sub in self.app_query_substr:
            if sub in q_low:
                return True
        for key in self.app_param_keys:
            m = re.search(rf"(?:^|[?&]){re.escape(key)}=([^&]+)", q_low)
            if m:
                if not self.app_param_values:
                    return True
                if m.group(1) in self.app_param_values:
                    return True
        return False

    # -- AI source detection ------------------------------------------------

    def ai_label(self, *needles: str) -> str | None:
        joined = " ".join((n or "").lower() for n in needles)
        for label, pats in self.ai_rules.items():
            for p in pats:
                if p in joined:
                    return label
        return None

    # -- Search re-bucketing -------------------------------------------------

    def search_bucket(self, term: str) -> str:
        for name, rx in self.search_buckets:
            if rx.search(term):
                return name
        return "Other"

    # -----------------------------------------------------------------------
    # Builders
    # -----------------------------------------------------------------------

    def build_overview(self) -> None:
        daily = self.read_csv("daily")
        daily.sort(key=lambda r: r.get("date", ""))
        nvr = self.read_csv("daily_new_vs_returning", optional=True)
        device = self.read_csv("device", optional=True)
        dow = self.read_csv("day_of_week", optional=True)

        terms = self.read_csv("search_terms_full", optional=True)
        real_search = sum(_int(r.get("eventCount")) for r in terms if (r.get("searchTerm") or "").strip())
        unique_terms = sum(1 for r in terms if (r.get("searchTerm") or "").strip() and _int(r.get("eventCount")) > 0)

        totals = {
            "activeUsers": sum(_int(r.get("activeUsers")) for r in daily),
            "newUsers": sum(_int(r.get("newUsers")) for r in daily),
            "sessions": sum(_int(r.get("sessions")) for r in daily),
            "engagedSessions": sum(_int(r.get("engagedSessions")) for r in daily),
            "screenPageViews": sum(_int(r.get("screenPageViews")) for r in daily),
            "eventCount": sum(_int(r.get("eventCount")) for r in daily),
            "realSearchEvents": real_search,
            "uniqueSearchTerms": unique_terms,
        }
        s = max(totals["sessions"], 1)
        totals["engagementRate"] = totals["engagedSessions"] / s
        totals["pagesPerSession"] = totals["screenPageViews"] / s
        totals["avgSessionDuration"] = sum(
            _num(r.get("averageSessionDuration")) * _int(r.get("sessions")) for r in daily
        ) / s

        nvr_agg: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for r in nvr:
            t = r.get("newVsReturning", "")
            nvr_agg[t]["sessions"] += _int(r.get("sessions"))
            nvr_agg[t]["activeUsers"] += _int(r.get("activeUsers"))
            nvr_agg[t]["engagedSessions"] += _int(r.get("engagedSessions"))
            nvr_agg[t]["screenPageViews"] += _int(r.get("screenPageViews"))
        nvr_rows = []
        for t, v in nvr_agg.items():
            ss = max(v["sessions"], 1)
            nvr_rows.append({
                "type": t,
                "sessions": int(v["sessions"]),
                "users": int(v["activeUsers"]),
                "engagementRate": v["engagedSessions"] / ss,
                "pagesPerSession": v["screenPageViews"] / ss,
            })

        self.write_json("overview", {
            "totals": totals,
            "daily": [
                {
                    "date": r.get("date", ""),
                    "users": _int(r.get("activeUsers")),
                    "sessions": _int(r.get("sessions")),
                    "pv": _int(r.get("screenPageViews")),
                    "engagementRate": _num(r.get("engagementRate")),
                }
                for r in daily
            ],
            "newVsReturning": nvr_rows,
            "device": [
                {
                    "device": r.get("deviceCategory", ""),
                    "sessions": _int(r.get("sessions")),
                    "users": _int(r.get("activeUsers")),
                    "engagementRate": _num(r.get("engagementRate")),
                    "pv": _int(r.get("screenPageViews")),
                    "avgSessionDuration": _num(r.get("averageSessionDuration")),
                }
                for r in device
            ],
            "dayOfWeek": [
                {
                    "day": r.get("dayOfWeekName") or r.get("dayOfWeek", ""),
                    "sessions": _int(r.get("sessions")),
                    "users": _int(r.get("activeUsers")),
                    "engagementRate": _num(r.get("engagementRate")),
                }
                for r in dow if r.get("dayOfWeekName") or r.get("dayOfWeek")
            ],
        })

    def build_sources(self) -> None:
        channel = self.read_csv("channel")
        src_med = self.read_csv("source_medium", optional=True)
        referrers = self.read_csv("referrers", optional=True)
        first = self.read_csv("first_source", optional=True)
        ai = self.read_csv("ai_sources", optional=True)

        # Tag AI sessions across source/medium and referrers
        ai_sessions = 0
        for r in ai:
            ai_sessions += _int(r.get("sessions"))

        min_ref = self.limits.get("min_sessions_referrer", 10)
        top_ref = self.limits.get("top_n_referrers", 50)

        self.write_json("sources", {
            "channel": [
                {
                    "channel": r.get("sessionDefaultChannelGroup") or "(none)",
                    "sessions": _int(r.get("sessions")),
                    "users": _int(r.get("activeUsers")),
                    "engagementRate": _num(r.get("engagementRate")),
                    "pv": _int(r.get("screenPageViews")),
                    "avgSessionDuration": _num(r.get("averageSessionDuration")),
                }
                for r in channel
            ],
            "sourceMedium": topn([
                {
                    "source": r.get("sessionSource") or "(direct)",
                    "medium": r.get("sessionMedium") or "(none)",
                    "sessions": _int(r.get("sessions")),
                    "users": _int(r.get("activeUsers")),
                    "engagementRate": _num(r.get("engagementRate")),
                    "pv": _int(r.get("screenPageViews")),
                    "aiLabel": self.ai_label(r.get("sessionSource"), r.get("sessionMedium")),
                } for r in src_med
            ], key=lambda r: r["sessions"], n=30),
            "referrers": topn([
                {
                    "referrer": r.get("pageReferrer") or "(direct)",
                    "sessions": _int(r.get("sessions")),
                    "users": _int(r.get("activeUsers")),
                    "engagementRate": _num(r.get("engagementRate")),
                    "aiLabel": self.ai_label(r.get("pageReferrer")),
                } for r in referrers if _int(r.get("sessions")) >= min_ref
            ], key=lambda r: r["sessions"], n=top_ref),
            "firstSource": topn([
                {
                    "source": r.get("firstUserSource") or "(direct)",
                    "medium": r.get("firstUserMedium") or "(none)",
                    "users": _int(r.get("totalUsers")),
                    "newUsers": _int(r.get("newUsers")),
                    "sessions": _int(r.get("sessions")),
                    "engagementRate": _num(r.get("engagementRate")),
                } for r in first
            ], key=lambda r: r["users"], n=20),
            "aiTotalSessions": ai_sessions,
        })

    def build_users(self) -> None:
        # Personas come straight from config — preprocess only echoes them so the
        # frontend has one source of truth.
        personas = self.config.get("personas", [])

        # Bucket landing+query sessions by simple rules to seed each persona's
        # session count from real data. The frontend will fall back to "—" when
        # the count is zero.
        lqf = self.read_csv("landing_query_full", optional=True)
        bucket_counts: dict[str, int] = defaultdict(int)
        bucket_examples: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in lqf:
            full = r.get("landingPagePlusQueryString", "")
            sessions = _int(r.get("sessions"))
            if "?" in full:
                path, q = full.split("?", 1)
            else:
                path, q = full, ""
            if self.is_app_traffic(q):
                bucket_counts["app"] += sessions
                bucket_examples["app"][path] += sessions
                continue
            cls = self.classify(path)
            bucket_counts[cls] += sessions
            bucket_examples[cls][path] += sessions

        def topk(d: dict[str, int], k: int = 5) -> list[dict]:
            return [
                {"path": p, "sessions": int(s)}
                for p, s in sorted(d.items(), key=lambda kv: -kv[1])[:k]
            ]

        self.write_json("users", {
            "personas": personas,
            "buckets": [
                {"bucket": k, "sessions": v, "examples": topk(bucket_examples[k])}
                for k, v in sorted(bucket_counts.items(), key=lambda kv: -kv[1])
            ],
        })

    def build_journey(self) -> None:
        rows = self.read_csv("landing_second_page", optional=True)
        agg: dict[tuple[str, str], int] = defaultdict(int)
        for r in rows:
            src_b = self.classify(r.get("landingPage", ""))
            dst_b = self.classify(r.get("pagePath", ""))
            agg[(src_b, dst_b)] += _int(r.get("screenPageViews"))

        links = []
        for (s, t), v in agg.items():
            if v <= 0:
                continue
            links.append({"source": f"🟢 {s}", "target": f"→ {t}", "value": v})
        nodes = sorted({l["source"] for l in links} | {l["target"] for l in links})

        landing_bucket: dict[str, int] = defaultdict(int)
        next_bucket: dict[str, int] = defaultdict(int)
        for (s, t), v in agg.items():
            landing_bucket[s] += v
            next_bucket[t] += v

        path_rows = topn(rows, key=lambda r: _int(r.get("screenPageViews")), n=60)
        top_path_flows = [
            {
                "from": r.get("landingPage", ""),
                "to": r.get("pagePath", ""),
                "pv": _int(r.get("screenPageViews")),
                "sessions": _int(r.get("sessions")),
            }
            for r in path_rows
        ]
        self.write_json("journey", {
            "nodes": [{"name": n} for n in nodes],
            "links": links,
            "landingBuckets": [{"bucket": k, "pv": v} for k, v in landing_bucket.items()],
            "nextBuckets": [{"bucket": k, "pv": v} for k, v in next_bucket.items()],
            "topPaths": top_path_flows,
        })

    def build_support(self) -> None:
        # FAQ readability: join numeric ID pages with their pageTitle.
        pdp = self.read_csv("pdp_pages", optional=True)
        faq_rx = self.bucket_regex.get("faq")

        rows = []
        for r in pdp:
            path = r.get("pagePath", "")
            if faq_rx and (faq_rx.search(path) or faq_rx.search(path[len(self.path_prefix):])):
                rows.append({
                    "path": path,
                    "title": r.get("pageTitle", ""),
                    "users": _int(r.get("activeUsers")),
                    "sessions": _int(r.get("sessions")),
                    "pv": _int(r.get("screenPageViews")),
                    "engagementRate": _num(r.get("engagementRate")),
                })
        rows.sort(key=lambda r: -r["pv"])
        self.write_json("support", {"faq": rows[:self.limits.get("top_n_pages", 200)]})

    def build_app_traffic(self) -> None:
        lqf = self.read_csv("landing_query_full", optional=True)
        app_sessions = 0
        web_sessions = 0
        examples: dict[str, int] = defaultdict(int)
        for r in lqf:
            full = r.get("landingPagePlusQueryString", "")
            sessions = _int(r.get("sessions"))
            q = full.split("?", 1)[1] if "?" in full else ""
            path = full.split("?", 1)[0]
            if self.is_app_traffic(q):
                app_sessions += sessions
                examples[path] += sessions
            else:
                web_sessions += sessions

        total = app_sessions + web_sessions or 1
        self.write_json("app_traffic", {
            "appSessions": app_sessions,
            "webSessions": web_sessions,
            "appShare": app_sessions / total,
            "topAppLandings": [
                {"path": p, "sessions": int(s)}
                for p, s in sorted(examples.items(), key=lambda kv: -kv[1])[:25]
            ],
        })

    def build_pdp(self) -> None:
        eng = self.read_csv("page_engagement_full", optional=True)
        pdp_rx = self.bucket_regex.get("pdp")
        pdp_cat_rx = self.bucket_regex.get("pdp_cat")

        pdp_rows = []
        for r in eng:
            path = r.get("pagePath", "")
            rel = path[len(self.path_prefix):] if self.path_prefix else path
            if pdp_rx and (pdp_rx.search(rel) or pdp_rx.search(path)):
                pdp_rows.append({
                    "path": path,
                    "users": _int(r.get("activeUsers")),
                    "sessions": _int(r.get("sessions")),
                    "pv": _int(r.get("screenPageViews")),
                    "engagementRate": _num(r.get("engagementRate")),
                    "avgSessionDuration": _num(r.get("averageSessionDuration")),
                })
        pdp_rows.sort(key=lambda r: -r["pv"])
        self.write_json("pdp", {"pages": pdp_rows[:self.limits.get("top_n_pages", 200)]})

    def build_search(self) -> None:
        terms = self.read_csv("search_terms_full", optional=True)
        bucket_counts: dict[str, int] = defaultdict(int)
        bucket_top: dict[str, list[tuple[str, int]]] = defaultdict(list)
        all_rows = []
        for r in terms:
            term = (r.get("searchTerm") or "").strip()
            ev = _int(r.get("eventCount"))
            if not term or ev <= 0:
                continue
            b = self.search_bucket(term)
            bucket_counts[b] += ev
            bucket_top[b].append((term, ev))
            all_rows.append({"term": term, "events": ev, "bucket": b})

        bucket_summary = []
        for b, total in sorted(bucket_counts.items(), key=lambda kv: -kv[1]):
            top = sorted(bucket_top[b], key=lambda kv: -kv[1])[:15]
            bucket_summary.append({
                "bucket": b,
                "events": total,
                "topTerms": [{"term": t, "events": e} for t, e in top],
            })

        all_rows.sort(key=lambda r: -r["events"])
        self.write_json("search", {
            "buckets": bucket_summary,
            "top": all_rows[:self.limits.get("top_n_search_terms", 200)],
            "totalEvents": sum(bucket_counts.values()),
        })

    def build_ai(self) -> None:
        ai = self.read_csv("ai_sources", optional=True)
        agg: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        landings: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in ai:
            host = (r.get("pageReferrer") or "").lower()
            label = self.ai_label(host) or "Other"
            sessions = _int(r.get("sessions"))
            agg[label]["sessions"] += sessions
            agg[label]["users"] += _int(r.get("activeUsers"))
            agg[label]["engaged"] += _int(r.get("engagedSessions"))
            agg[label]["pv"] += _int(r.get("screenPageViews"))
            landings[label][r.get("landingPage", "")] += sessions

        rows = []
        total_sessions = 0
        for label, v in agg.items():
            ss = max(v["sessions"], 1)
            top = sorted(landings[label].items(), key=lambda kv: -kv[1])[:10]
            rows.append({
                "label": label,
                "sessions": int(v["sessions"]),
                "users": int(v["users"]),
                "engagementRate": v["engaged"] / ss,
                "pv": int(v["pv"]),
                "topLandings": [{"path": p, "sessions": int(s)} for p, s in top],
            })
            total_sessions += int(v["sessions"])
        rows.sort(key=lambda r: -r["sessions"])
        self.write_json("ai", {"providers": rows, "totalAiSessions": total_sessions})

    def build_trends(self) -> None:
        wpt = self.read_csv("weekly_page_trend", optional=True)
        # Aggregate weekly totals across pages
        per_week: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        per_page: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for r in wpt:
            week = r.get("isoWeekStart", "")
            page = r.get("pagePath", "")
            pv = _int(r.get("screenPageViews"))
            sessions = _int(r.get("sessions"))
            per_week[week]["pv"] += pv
            per_week[week]["sessions"] += sessions
            per_page[page].append((week, pv))

        weekly = sorted(
            ({"week": w, "pv": int(v["pv"]), "sessions": int(v["sessions"])} for w, v in per_week.items()),
            key=lambda r: r["week"],
        )

        risers, fallers = [], []
        for page, points in per_page.items():
            if len(points) < 2:
                continue
            points.sort(key=lambda kv: kv[0])
            first, last = points[0][1], points[-1][1]
            if first <= 0:
                continue
            change = (last - first) / first
            entry = {"page": page, "first": first, "last": last, "change": change}
            if change > 0:
                risers.append(entry)
            else:
                fallers.append(entry)
        risers.sort(key=lambda r: -r["change"])
        fallers.sort(key=lambda r: r["change"])
        self.write_json("trends", {
            "weekly": weekly,
            "topRisers": risers[:30],
            "topFallers": fallers[:30],
        })

    def build_distribution(self) -> None:
        eng = self.read_csv("page_engagement_full", optional=True)
        bucket_pv: dict[str, int] = defaultdict(int)
        bucket_sessions: dict[str, int] = defaultdict(int)
        for r in eng:
            cls = self.classify(r.get("pagePath", ""))
            bucket_pv[cls] += _int(r.get("screenPageViews"))
            bucket_sessions[cls] += _int(r.get("sessions"))
        rows = []
        for k in self.bucket_order:
            rows.append({
                "bucket": k,
                "pv": bucket_pv.get(k, 0),
                "sessions": bucket_sessions.get(k, 0),
            })
        self.write_json("distribution", {"buckets": rows})

    def build_meta(self) -> None:
        site = self.config.get("site", {})
        self.write_json("meta", {
            "siteName": site.get("name", "Your Site"),
            "tagline": site.get("tagline", "Redesign Analytics"),
            "versionTag": site.get("version_tag", "v1"),
            "dataWindow": site.get("data_window", ""),
            "ga4Property": site.get("ga4_property", ""),
            "propertyLabel": site.get("property_label", ""),
            "pathFilterNote": site.get("path_filter_note", "pagePath / landingPage"),
            "pathPrefix": self.path_prefix,
            "buckets": self.bucket_order,
        })

    # -- Run -----------------------------------------------------------------

    def run(self) -> None:
        print(f"Reading CSVs from: {self.data_dir}")
        print(f"Writing JSON to:   {self.out_dir}")
        print()
        self.build_meta()
        self.build_overview()
        self.build_sources()
        self.build_users()
        self.build_journey()
        self.build_support()
        self.build_app_traffic()
        self.build_pdp()
        self.build_search()
        self.build_ai()
        self.build_trends()
        self.build_distribution()
        print("\n✓ All JSON written.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="Directory containing GA4 CSVs")
    ap.add_argument("--config", required=True, help="Site config YAML")
    ap.add_argument("--mapping", help="CSV mapping YAML (defaults to config/csv_mapping.yaml.example)")
    ap.add_argument("--out", default="public/data", help="Output directory for JSON")
    args = ap.parse_args()

    config_path = Path(args.config)
    mapping_path = Path(args.mapping) if args.mapping else Path("config/csv_mapping.yaml.example")
    if not config_path.exists():
        sys.exit(f"Config file not found: {config_path}")
    if not mapping_path.exists():
        sys.exit(f"Mapping file not found: {mapping_path}")

    with config_path.open(encoding="utf-8") as f:
        config = yaml.safe_load(f)
    with mapping_path.open(encoding="utf-8") as f:
        mapping = yaml.safe_load(f).get("mapping", {})

    Pipeline(Path(args.data), Path(args.out), config, mapping).run()


if __name__ == "__main__":
    main()
