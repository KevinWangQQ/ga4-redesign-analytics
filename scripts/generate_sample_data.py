"""Generate fully-synthetic sample CSVs that exercise preprocess.py.

Usage:
    python3 scripts/generate_sample_data.py --out sample_data

The data is fake but the schemas mirror what GA4 BigQuery export / Looker
Studio export commonly produce. Running preprocess on this set proves the
pipeline works end-to-end without needing real GA4 access.
"""
from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)

# ---- vocab ----
DAYS = 30
END = date(2026, 1, 30)
START = END - timedelta(days=DAYS - 1)

CHANNELS = ["Organic Search", "Direct", "Referral", "Organic Social", "Paid Search", "Email", "(Other)"]
SOURCES = [
    ("google", "organic"), ("(direct)", "(none)"), ("bing", "organic"),
    ("chatgpt.com", "referral"), ("perplexity.ai", "referral"),
    ("claude.ai", "referral"), ("gemini.google.com", "referral"),
    ("facebook.com", "referral"), ("reddit.com", "referral"),
    ("youtube.com", "referral"), ("newsletter", "email"),
]
DEVICES = ["desktop", "mobile", "tablet"]
DOW = [("Sunday", 1), ("Monday", 2), ("Tuesday", 3), ("Wednesday", 4),
       ("Thursday", 5), ("Friday", 6), ("Saturday", 7)]

PRODUCTS = [
    "/products/widgets/widget-2000",
    "/products/widgets/widget-3000",
    "/products/widgets/widget-pro",
    "/products/gadgets/gadget-mini",
    "/products/gadgets/gadget-max",
    "/products/services/service-cloud",
    "/products/services/service-enterprise",
]
SUPPORT = [
    "/support/faq/101", "/support/faq/102", "/support/faq/103", "/support/faq/200",
    "/support/download/firmware-2000", "/support/download/firmware-3000",
    "/support/contact", "/support/warranty",
]
OTHER_PAGES = [
    "/", "/about", "/contact", "/blog", "/blog/intro-to-widgets",
    "/compare/widget-2000-vs-widget-3000", "/search/?q=setup",
    "/products/widgets", "/products/gadgets",
]
ALL_PAGES = PRODUCTS + SUPPORT + OTHER_PAGES

PAGE_TITLES = {
    "/support/faq/101": "How to set up your widget for the first time",
    "/support/faq/102": "Resetting your widget when it stops responding",
    "/support/faq/103": "Connecting two widgets together",
    "/support/faq/200": "Understanding LED status indicators",
    "/support/download/firmware-2000": "Firmware download — Widget 2000",
    "/support/download/firmware-3000": "Firmware download — Widget 3000",
    "/support/contact": "Contact support",
    "/support/warranty": "Warranty information",
    "/": "Acme Corp — Smart products for everyone",
    "/about": "About Acme",
    "/contact": "Contact us",
    "/products/widgets": "Widgets",
    "/products/gadgets": "Gadgets",
}
for p in PRODUCTS:
    PAGE_TITLES[p] = p.split("/")[-1].replace("-", " ").title()

SEARCH_TERMS = [
    ("setup widget", 320), ("how to reset", 280), ("warranty claim", 210),
    ("widget 2000 manual", 180), ("compatibility list", 150),
    ("vpn setup", 140), ("login problem", 130), ("forgot password", 120),
    ("ios app download", 110), ("widget vs gadget", 95),
    ("widget pro firmware", 85), ("returns", 75), ("rma", 65),
    ("a", 50), ("b", 45), ("?", 38),  # noise -> Too short
    ("WG-2000", 70), ("GA-100", 55),  # model numbers
    ("router", 90), ("camera", 60),  # generic product
] + [(f"random query {i}", random.randint(5, 30)) for i in range(40)]


def out_dir(base: Path, name: str) -> Path:
    base.mkdir(parents=True, exist_ok=True)
    return base / name


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  → {path.name} ({len(rows)} rows)")


def gen_daily(base: Path) -> None:
    rows = []
    for i in range(DAYS):
        d = START + timedelta(days=i)
        users = random.randint(8000, 15000)
        new = int(users * random.uniform(0.55, 0.7))
        sessions = int(users * random.uniform(1.1, 1.4))
        engaged = int(sessions * random.uniform(0.5, 0.65))
        pv = int(sessions * random.uniform(1.8, 2.5))
        events = int(sessions * random.uniform(4, 6))
        eng_rate = engaged / sessions
        avg_dur = random.uniform(180, 280)
        rows.append([d.isoformat(), users, new, sessions, engaged, pv, events,
                     f"{eng_rate:.4f}", f"{avg_dur:.2f}"])
    write_csv(out_dir(base, "01_daily.csv"),
              ["date", "activeUsers", "newUsers", "sessions", "engagedSessions",
               "screenPageViews", "eventCount", "engagementRate", "averageSessionDuration"],
              rows)


def gen_daily_nvr(base: Path) -> None:
    rows = []
    for i in range(DAYS):
        d = START + timedelta(days=i)
        for t, share in [("new", 0.6), ("returning", 0.35), ("(not set)", 0.05)]:
            sessions = int(random.randint(8000, 14000) * share)
            users = int(sessions * random.uniform(0.6, 0.95))
            engaged = int(sessions * random.uniform(0.4, 0.65))
            pv = int(sessions * random.uniform(1.5, 2.4))
            events = int(sessions * random.uniform(3, 6))
            eng_rate = engaged / max(sessions, 1)
            avg_dur = random.uniform(60, 280) if t != "(not set)" else random.uniform(5, 20)
            rows.append([d.isoformat(), t, users, sessions, engaged, pv, events,
                         f"{eng_rate:.4f}", f"{avg_dur:.2f}"])
    write_csv(out_dir(base, "02_daily_new_vs_returning.csv"),
              ["date", "newVsReturning", "activeUsers", "sessions", "engagedSessions",
               "screenPageViews", "eventCount", "engagementRate", "averageSessionDuration"],
              rows)


def gen_channel(base: Path) -> None:
    rows = []
    for c in CHANNELS:
        sessions = random.randint(5000, 80000)
        users = int(sessions * random.uniform(0.7, 0.95))
        engaged = int(sessions * random.uniform(0.45, 0.7))
        pv = int(sessions * random.uniform(1.7, 2.5))
        avg_dur = random.uniform(120, 300)
        eng_rate = engaged / sessions
        rows.append([c, users, sessions, engaged, pv, f"{eng_rate:.4f}", f"{avg_dur:.2f}"])
    write_csv(out_dir(base, "03_channel.csv"),
              ["sessionDefaultChannelGroup", "activeUsers", "sessions", "engagedSessions",
               "screenPageViews", "engagementRate", "averageSessionDuration"], rows)


def gen_source_medium(base: Path) -> None:
    rows = []
    for src, med in SOURCES:
        for _ in range(random.randint(1, 3)):
            sessions = random.randint(500, 50000)
            users = int(sessions * random.uniform(0.7, 0.95))
            engaged = int(sessions * random.uniform(0.4, 0.7))
            pv = int(sessions * random.uniform(1.6, 2.4))
            eng_rate = engaged / sessions
            rows.append([src, med, users, sessions, engaged, pv, f"{eng_rate:.4f}"])
    write_csv(out_dir(base, "04_source_medium.csv"),
              ["sessionSource", "sessionMedium", "activeUsers", "sessions",
               "engagedSessions", "screenPageViews", "engagementRate"], rows)


def gen_referrers(base: Path) -> None:
    rows = []
    referrers = [
        "https://chatgpt.com/", "https://www.perplexity.ai/",
        "https://claude.ai/", "https://gemini.google.com/",
        "https://www.reddit.com/r/something",
        "https://news.ycombinator.com/", "https://www.facebook.com/",
        "https://twitter.com/", "https://www.youtube.com/", "(direct)",
    ]
    for r in referrers:
        sessions = random.randint(50, 8000)
        users = int(sessions * 0.85)
        engaged = int(sessions * random.uniform(0.4, 0.7))
        eng_rate = engaged / sessions
        rows.append([r, users, sessions, engaged, f"{eng_rate:.4f}"])
    write_csv(out_dir(base, "06_referrers.csv"),
              ["pageReferrer", "activeUsers", "sessions", "engagedSessions", "engagementRate"],
              rows)


def gen_first_source(base: Path) -> None:
    rows = []
    for src, med in SOURCES:
        users = random.randint(500, 30000)
        new = int(users * random.uniform(0.7, 0.95))
        sessions = int(users * random.uniform(1.1, 1.5))
        engaged = int(sessions * random.uniform(0.4, 0.65))
        eng_rate = engaged / sessions
        rows.append([src, med, users, new, sessions, engaged, f"{eng_rate:.4f}"])
    write_csv(out_dir(base, "32_first_source.csv"),
              ["firstUserSource", "firstUserMedium", "totalUsers", "newUsers",
               "sessions", "engagedSessions", "engagementRate"], rows)


def gen_ai_sources(base: Path) -> None:
    rows = []
    ai_hosts = ["chatgpt.com", "perplexity.ai", "claude.ai", "gemini.google.com",
                "copilot.microsoft.com", "you.com"]
    for host in ai_hosts:
        for page in random.sample(ALL_PAGES, 5):
            sessions = random.randint(20, 800)
            users = int(sessions * 0.85)
            engaged = int(sessions * random.uniform(0.45, 0.75))
            pv = int(sessions * random.uniform(1.5, 2.5))
            eng_rate = engaged / sessions
            rows.append([host, page, users, sessions, engaged, pv, f"{eng_rate:.4f}"])
    write_csv(out_dir(base, "42_ai_sources.csv"),
              ["pageReferrer", "landingPage", "activeUsers", "sessions",
               "engagedSessions", "screenPageViews", "engagementRate"], rows)


def gen_device(base: Path) -> None:
    rows = []
    for d, share in [("mobile", 0.55), ("desktop", 0.4), ("tablet", 0.05)]:
        sessions = int(300000 * share)
        users = int(sessions * 0.85)
        engaged = int(sessions * random.uniform(0.5, 0.7))
        pv = int(sessions * random.uniform(1.7, 2.4))
        avg = random.uniform(180, 290)
        eng_rate = engaged / sessions
        rows.append([d, users, sessions, engaged, pv, f"{eng_rate:.4f}", f"{avg:.2f}"])
    write_csv(out_dir(base, "09_device.csv"),
              ["deviceCategory", "activeUsers", "sessions", "engagedSessions",
               "screenPageViews", "engagementRate", "averageSessionDuration"], rows)


def gen_day_of_week(base: Path) -> None:
    rows = []
    for name, idx in DOW:
        sessions = random.randint(120000, 180000)
        users = int(sessions * 0.85)
        engaged = int(sessions * random.uniform(0.5, 0.65))
        eng_rate = engaged / sessions
        rows.append([str(idx), name, users, sessions, engaged, f"{eng_rate:.4f}"])
    write_csv(out_dir(base, "37_day_of_week.csv"),
              ["dayOfWeek", "dayOfWeekName", "activeUsers", "sessions",
               "engagedSessions", "engagementRate"], rows)


def gen_landing_x_channel(base: Path) -> None:
    rows = []
    for page in ALL_PAGES:
        for ch in random.sample(CHANNELS, 3):
            sessions = random.randint(50, 5000)
            engaged = int(sessions * random.uniform(0.4, 0.7))
            pv = int(sessions * random.uniform(1.5, 2.5))
            eng_rate = engaged / sessions
            rows.append([page, ch, sessions, engaged, pv, f"{eng_rate:.4f}"])
    write_csv(out_dir(base, "22_landing_x_channel.csv"),
              ["landingPage", "sessionDefaultChannelGroup", "sessions",
               "engagedSessions", "screenPageViews", "engagementRate"], rows)


def gen_page_x_device(base: Path) -> None:
    rows = []
    for page in ALL_PAGES:
        for d in DEVICES:
            sessions = random.randint(50, 8000)
            users = int(sessions * 0.85)
            engaged = int(sessions * random.uniform(0.4, 0.7))
            pv = int(sessions * random.uniform(1.4, 2.4))
            eng_rate = engaged / sessions
            rows.append([page, d, users, sessions, engaged, pv, f"{eng_rate:.4f}"])
    write_csv(out_dir(base, "23_page_x_device.csv"),
              ["pagePath", "deviceCategory", "activeUsers", "sessions",
               "engagedSessions", "screenPageViews", "engagementRate"], rows)


def gen_flow_prev_next(base: Path) -> None:
    rows = []
    for prev in random.sample(ALL_PAGES, 8):
        for nxt in random.sample(ALL_PAGES, 6):
            if prev == nxt:
                continue
            pv = random.randint(50, 4000)
            sessions = int(pv * 0.7)
            rows.append([prev, nxt, sessions, pv])
    write_csv(out_dir(base, "30_flow_prev_next.csv"),
              ["previousPagePath", "pagePath", "sessions", "screenPageViews"], rows)


def gen_landing_second_page(base: Path) -> None:
    rows = []
    for landing in ALL_PAGES:
        for second in random.sample(ALL_PAGES, 5):
            if landing == second:
                continue
            sessions = random.randint(20, 2500)
            pv = int(sessions * 1.1)
            rows.append([landing, second, sessions, pv])
    write_csv(out_dir(base, "31_landing_second_page.csv"),
              ["landingPage", "pagePath", "sessions", "screenPageViews"], rows)


def gen_landing_query_full(base: Path) -> None:
    rows = []
    queries_app = ["?app=ios", "?app=android", "?app=mobile&interfaceStyle=dark"]
    queries_normal = ["", "?utm_source=email", "?ref=footer", "?keyword=setup"]
    for landing in ALL_PAGES:
        for q in random.sample(queries_app + queries_normal, 4):
            full = landing + q
            for src, med in random.sample(SOURCES, 3):
                sessions = random.randint(20, 1500)
                engaged = int(sessions * random.uniform(0.4, 0.7))
                eng_rate = engaged / sessions
                rows.append([full, src, med, sessions, engaged, f"{eng_rate:.4f}"])
    write_csv(out_dir(base, "50_landing_query_full.csv"),
              ["landingPagePlusQueryString", "sessionSource", "sessionMedium",
               "sessions", "engagedSessions", "engagementRate"], rows)


def gen_page_engagement_full(base: Path) -> None:
    rows = []
    for page in ALL_PAGES:
        users = random.randint(500, 30000)
        sessions = int(users * random.uniform(1.0, 1.4))
        engaged = int(sessions * random.uniform(0.4, 0.7))
        pv = int(sessions * random.uniform(1.2, 2.0))
        eng_rate = engaged / sessions
        avg = random.uniform(30, 280)
        rows.append([page, users, sessions, engaged, pv, f"{eng_rate:.4f}", f"{avg:.2f}"])
    write_csv(out_dir(base, "51_page_engagement_full.csv"),
              ["pagePath", "activeUsers", "sessions", "engagedSessions",
               "screenPageViews", "engagementRate", "averageSessionDuration"], rows)


def gen_source_x_device(base: Path) -> None:
    rows = []
    for src, med in SOURCES:
        for d in DEVICES:
            sessions = random.randint(80, 8000)
            users = int(sessions * 0.85)
            engaged = int(sessions * random.uniform(0.4, 0.7))
            eng_rate = engaged / sessions
            rows.append([src, med, d, users, sessions, engaged, f"{eng_rate:.4f}"])
    write_csv(out_dir(base, "52_source_x_device.csv"),
              ["sessionSource", "sessionMedium", "deviceCategory",
               "activeUsers", "sessions", "engagedSessions", "engagementRate"], rows)


def gen_search_terms_full(base: Path) -> None:
    rows = []
    for term, base_count in SEARCH_TERMS:
        events = base_count + random.randint(-10, 30)
        sessions = int(events * 0.8)
        users = int(sessions * 0.85)
        rows.append([term, events, sessions, users])
    # add a "(not set)" row to test filtering
    rows.append(["", 0, 0, 0])
    write_csv(out_dir(base, "53_search_terms_full.csv"),
              ["searchTerm", "eventCount", "sessions", "activeUsers"], rows)


def gen_weekly_page_trend(base: Path) -> None:
    rows = []
    weeks = 4
    for page in ALL_PAGES:
        for w in range(weeks):
            week_iso = (START + timedelta(days=w * 7)).isoformat()
            pv = random.randint(200, 8000)
            sessions = int(pv * 0.6)
            rows.append([page, week_iso, sessions, pv])
    write_csv(out_dir(base, "54_weekly_page_trend.csv"),
              ["pagePath", "isoWeekStart", "sessions", "screenPageViews"], rows)


def gen_landing_device_source(base: Path) -> None:
    rows = []
    for landing in ALL_PAGES:
        for d in DEVICES:
            for src, med in random.sample(SOURCES, 2):
                sessions = random.randint(30, 2000)
                engaged = int(sessions * random.uniform(0.4, 0.7))
                eng_rate = engaged / sessions
                rows.append([landing, d, src, med, sessions, engaged, f"{eng_rate:.4f}"])
    write_csv(out_dir(base, "55_landing_device_source.csv"),
              ["landingPage", "deviceCategory", "sessionSource", "sessionMedium",
               "sessions", "engagedSessions", "engagementRate"], rows)


def gen_pdp_pages(base: Path) -> None:
    rows = []
    for page, title in PAGE_TITLES.items():
        pv = random.randint(200, 12000)
        sessions = int(pv * 0.7)
        users = int(sessions * 0.85)
        engaged = int(sessions * random.uniform(0.4, 0.7))
        eng_rate = engaged / sessions
        rows.append([page, title, users, sessions, engaged, pv, f"{eng_rate:.4f}"])
    write_csv(out_dir(base, "56_pdp_pages.csv"),
              ["pagePath", "pageTitle", "activeUsers", "sessions",
               "engagedSessions", "screenPageViews", "engagementRate"], rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="sample_data", help="Output directory")
    args = ap.parse_args()
    base = Path(args.out)
    print(f"Generating sample CSVs in {base.resolve()}/")
    gen_daily(base)
    gen_daily_nvr(base)
    gen_channel(base)
    gen_source_medium(base)
    gen_referrers(base)
    gen_first_source(base)
    gen_ai_sources(base)
    gen_device(base)
    gen_day_of_week(base)
    gen_landing_x_channel(base)
    gen_page_x_device(base)
    gen_flow_prev_next(base)
    gen_landing_second_page(base)
    gen_landing_query_full(base)
    gen_page_engagement_full(base)
    gen_source_x_device(base)
    gen_search_terms_full(base)
    gen_weekly_page_trend(base)
    gen_landing_device_source(base)
    gen_pdp_pages(base)
    print("Done.")


if __name__ == "__main__":
    main()
