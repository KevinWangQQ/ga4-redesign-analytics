---
title: "GA4 Redesign Analytics — Method Guide"
subtitle: "A self-serve methodology for analyzing GA4 data through a redesign lens"
author: "Kevin Wang · 2026"
toc: true
toc-depth: 2
geometry: margin=1in
fontsize: 11pt
---

# 1. Overview

This guide describes the methodology behind the **GA4 Redesign Analytics** dashboard template ([github.com/KevinWangQQ/ga4-redesign-analytics](https://github.com/KevinWangQQ/ga4-redesign-analytics)).

It is built for one job: **make a GA4 dataset speak to redesign decisions, not just to traffic reporting.** That means surfacing user intent, page-bucket flow, support-vs-marketing balance, AI-search momentum, and the in-app webview traffic that GA4 silently mixes into "web" sessions. A reference implementation built on \~30 days of US traffic for a consumer brand site is live and public; the template here strips out the brand-specific bits so any team can run it on their own GA4 property in an afternoon.

The dashboard is **static** — Python preprocesses CSVs into small JSON files, and ECharts renders them in the browser. No backend, no auth, no database. You can host it on Cloudflare Pages, Netlify, GitHub Pages, or behind any internal HTTP server.

---

# 2. Architecture

```
GA4
  → 18 dimension slices (CSV)
    → scripts/preprocess.py  (config-driven)
      → public/data/*.json
        → public/*.html + ECharts
          → static host
```

Three opinions baked in:

1. **CSVs as the contract.** GA4 BigQuery exports, the GA4 Data API, and the GA4 UI all produce CSV-shaped output. Keep CSVs as the boundary and the dashboard never has to talk to Google directly.
2. **Build-time, not request-time.** The browser fetches small JSON files (each \~5-50 KB after the heaviest reductions). No SQL at runtime, no loading icons, no backend. Refresh = re-run preprocess.
3. **One config file owns the site-specific logic.** Path filters, page-bucket regexes, AI provider rules, search re-bucketing rules, and personas all live in `config/site.yaml`. Customizing for a new site means editing YAML, not Python.

---

# 3. The 18 GA4 slices

Names below are the **logical keys** in `config/csv_mapping.yaml`. The actual filenames are arbitrary — the mapping translates them to keys.

| Key | Why it matters |
|---|---|
| `daily` | Daily users / sessions / PV / engagement (the headline KPIs). |
| `daily_new_vs_returning` | New vs returning ratio over time, plus the `(not set)` noise band. |
| `channel` | Default Channel Group bar — but check it against `referrers` because GA4 tags AI search inconsistently. |
| `source_medium` | Source × medium. Used for the AI tagging pass. |
| `referrers` | Raw `pageReferrer`. The cleanest place to detect AI traffic. |
| `first_source` | First-touch attribution — how a user *first* arrived. |
| `ai_sources` | A pre-filtered slice of AI-host referrers × landing page. |
| `device` | Mobile/desktop/tablet split with engagement-rate side-by-side. |
| `day_of_week` | Behavioral cyclicality. Useful for B2B sites with strong weekday peaks. |
| `landing_x_channel` | Where each channel's traffic actually lands. |
| `page_x_device` | Per-page device split. |
| `flow_prev_next` | Page-to-page transition counts (from GA4's prev/next dimensions). |
| `landing_second_page` | Landing → second page. The Sankey input. |
| `landing_query_full` | **Critical.** `landingPagePlusQueryString` reveals in-app webview traffic via `?app=…`. |
| `page_engagement_full` | Per-page engagement rate, PV, sessions, avg duration. |
| `source_x_device` | Source × device — used for AI-vs-Google device-mix comparisons. |
| `search_terms_full` | Site-search terms with event count. |
| `weekly_page_trend` | Page × ISO week — the input to risers/fallers. |
| `landing_device_source` | Landing × device × source. |
| `pdp_pages` | **`pagePath` × `pageTitle`** — solves the FAQ readability problem. |

You don't strictly need all 18 to run the dashboard — `preprocess.py` will skip any slice that's missing and the dependent panel will show a "no data" hint instead.

---

# 4. The 9 themes

## 4.1 Personas (`/users.html`)

Default GA4 user-typing is `new` vs `returning`. Useful for cohort retention, useless for redesign — a returning visitor who downloads firmware once a quarter shares almost nothing with a returning visitor who reads compare pages every week.

The template defines personas in `config/site.yaml` → `personas`. Each persona has metrics, traits, and a one-line **redesign implication**. The page also shows a treemap of where landing traffic actually goes, by page bucket — so you can see whether your "Driver Downloader" persona is real (5%+ of landings hit `/support/download/`?) or wishful thinking.

> Recommended: define 4-7 personas; more becomes unreadable. Fight the urge to write a persona for every edge case.

## 4.2 Journey Sankey (`/journey.html`)

Tabular page-to-page flow data is unreadable past 20 rows. A Sankey converts it into a single picture of *where landing traffic ends up after one click*.

The trick is to first classify both sides into **page buckets** (home, FAQ, PDP, search, etc.) before drawing the Sankey. Page-level Sankeys are too noisy. Bucket-level Sankeys reveal things like "70% of organic landing on PDP exits straight to support" — which is a redesign brief.

## 4.3 Support readability (`/support.html`)

Most GA4 support pages look like `/support/faq/12345`. To know whether visitors are reading "How do I reset my router" or "What does the LED color mean", you need the **`pageTitle` for each numeric path**. That's why `pdp_pages` (despite the name) joins `pagePath` × `pageTitle` — feed it the FAQ regex bucket and you get a readable top-100 FAQ list.

This single join is often the first "wait, that's why so many people search for X?" moment for a redesign team.

## 4.4 In-app webview traffic (`/app-traffic.html`)

If your brand has a native app that embeds web pages (firmware download flows, account pages, status help), GA4 silently records those embedded views as "web" sessions. They have a different UX (no nav, no footer, dark mode, mobile-only) and pollute every web metric.

The detection rule is dirt simple: native apps usually append a query parameter to the URL — `?app=ios`, `?app=android`, `?app=mobile`, or app-specific markers like `interfaceStyle=dark`. The template lets you list those keys and values in `config/site.yaml` → `app_traffic`. Anything matching is split into its own bucket.

Expect 3-15% of "web" sessions to actually be webview, depending on how aggressively your app links out.

## 4.5 Trends (`/trends.html`)

Weekly aggregates plus top risers / fallers. The risers are usually one of:
- New product launch SEO finally indexing
- An external mention (news article, AI search, social)
- A new internal link
- A bug that drove traffic to a 404 (yes, really)

The fallers are usually deprecated content getting outranked, or an experiment that broke a navigation path. Either way, "page X dropped 60% week-over-week" is a concrete redesign question.

## 4.6 PDP (`/pdp.html`)

Top product pages by PV, sessions, engagement rate, and average duration. The pattern to watch for: pages with **high PV + low engagement + short duration**. Those are SEO landings that don't connect to a buying flow. Redesign target: better related-product rails, clearer CTAs, faster spec scanning.

## 4.7 Search re-bucketing (`/search.html`)

GA4's site-search categorization dumps everything it doesn't recognize into a generic "Other" bucket — frequently 30%+ of total search volume. That bucket is hiding actionable signal: model numbers, setup help, warranty/RMA, login problems, compatibility questions, generic product names ("router", "camera").

The template re-classifies the entire term list with a **regex chain** in `config/site.yaml` → `search_buckets` (first match wins). Goal: drag "Other" below 10%, then look at what dominates the remaining buckets. Every dominant bucket is either a piece of content the redesign should surface, or a UX problem the redesign should fix.

## 4.8 AI traffic (`/ai.html`)

LLM-driven search (ChatGPT, Perplexity, Claude, Gemini, Copilot, You.com) is now a measurable channel for any brand site. GA4's Default Channel Group does *not* recognize most AI hosts, so they hide inside "Referral" or "Direct" — invisible unless you go look.

The template's solution: substring-match source/medium/`pageReferrer` against a list of known AI hosts (configurable in `config/site.yaml` → `ai_sources`) and tag every matching session. Then split by provider, and look at:

- **Share** — small (1-5%) but rapidly growing for most brands.
- **Top landing pages** — AI users often land on PDPs and "what is X" articles, not the homepage.
- **Engagement rate** — typically *higher* than Google organic, because AI sends pre-qualified intent.

For a redesign, this is the channel where the SEO-vs-content-marketing tradeoff is being rewritten in real time. Underweight it at your own risk.

## 4.9 Distribution (`/distribution.html`)

The simplest theme but often the most jarring: **PV share by page bucket**. Many brand teams find their homepage gets <10% of pageviews while support pages get 50%+. That's not a problem — but it absolutely changes what "the website" means for the redesign.

---

# 5. Method highlights

Five techniques worth lifting on their own:

## 5.1 In-app webview detection via query string

`?app=…` and `interfaceStyle=dark` are dirt-simple but reliable. Define them in config, run preprocess, get a real "App vs Web" split. Far more reliable than User-Agent sniffing.

## 5.2 FAQ readability join

`pagePath` × `pageTitle` is a single GA4 dimension pair, but it solves the entire "why does my support data look like serial numbers" problem. Always include this slice.

## 5.3 Search-term regex chain

A 10-line list of `(name, regex)` pairs, first-match-wins, eliminates the "Other" black hole. Tune the list once per quarter as new search trends emerge.

## 5.4 AI referrer rules as substring matches

Don't try to be clever with regex on AI sources. A flat list of host substrings (`chatgpt.com`, `perplexity.ai`, `claude.ai`, etc.) is faster to maintain and easier to audit than parsed referrer URLs. Add new hosts as the LLM landscape shifts.

## 5.5 Sankey at the bucket level, not the page level

Page-to-page Sankeys with hundreds of nodes are unreadable. Always classify both ends into ~8-10 buckets first. The bucket-level Sankey is the picture you want; keep a page-level table next to it for when somebody asks "but specifically which pages?".

---

# 6. Tech stack

- **Python 3.11+** with the standard library and PyYAML (one dependency, by design).
- **Static HTML + ECharts** for the frontend. ECharts because Sankey + Treemap support is far better than Chart.js, and the dark-mode default looks good without theming work.
- **No build tooling.** No Next.js, no Tailwind, no compile step. Browsers fetch the JSON, render with JS. Deploy = upload the `public/` folder.
- **Cloudflare Pages** for hosting (free tier is plenty). Netlify, GitHub Pages, S3+CloudFront, or any internal HTTP server work identically.

---

# 7. Adapting to a B2B site

The reference implementation is a consumer brand site. B2B has a different shape:

| Dimension | Consumer (default) | B2B (typical) |
|---|---|---|
| **Personas** | Mobile Visitor, Desktop Researcher, App User, Returning Customer, Search Lead | Reseller, IT Pro, SMB Owner, Procurement, Existing Customer |
| **PDP** | Single product per page | Datasheets, config guides, comparison matrices, solution pages |
| **Support content** | FAQ, firmware downloads, contact | Documentation, deployment guides, knowledge base, release notes |
| **AI share** | 1-5%, rising fast | Lower (often <1%) — buyers still trust direct vendor research |
| **Channel mix** | Heavy organic + paid + social | Heavy direct + organic + email; light paid; long sales cycle |
| **In-app webview** | Significant (consumer apps embed firmware/account flows) | Usually negligible |
| **Gated content** | Rare | Very common — whitepapers, case studies, demos behind forms |

For B2B, the recommended template adjustments are:

1. **Rewrite `personas`** to the buying-committee shape above.
2. **Add a `gated` page bucket** for whitepapers and demos. These are the highest-intent landings on most B2B sites and deserve their own treatment.
3. **Drop in-app webview** unless you have a reseller portal app — usually not relevant.
4. **Expect AI volume to be small** but don't skip the page; share is rising and the landing-page mix tells you what AI thinks your products *are*.
5. **Add a `solution` bucket** alongside `pdp` if your site has both product pages and solution / use-case pages. They behave very differently.

The pipeline doesn't change. Only the regexes and the persona definitions do.

---

# 8. Reference implementation

Reference dashboard built on \~30 days of US consumer-brand traffic:
**[https://tplink-us-redesign-analytics.pages.dev](https://tplink-us-redesign-analytics.pages.dev)**

GitHub repo (this template):
**[https://github.com/KevinWangQQ/ga4-redesign-analytics](https://github.com/KevinWangQQ/ga4-redesign-analytics)**

The reference dashboard uses real but public site traffic; the GitHub template ships only the code, the configuration scaffolding, and a synthetic-data generator — no real traffic data.

---

# 9. Self-serve checklist

1. ☐ Decide your data source: BigQuery export (best), GA4 Data API (good), GA4 UI export (one-shot only).
2. ☐ Pull the 18 slices listed in section 3 into a folder.
3. ☐ Clone the repo and `pip install pyyaml`.
4. ☐ `python3 scripts/generate_sample_data.py --out sample_data` then run preprocess against it — confirms the pipeline works before you touch real data.
5. ☐ Copy `config/site.yaml.example` → `config/site.yaml`. Edit:
    - Site name, GA4 property ID, data window.
    - `path_filter.prefix` if you only want a subset of your site.
    - `page_buckets` regexes for *your* URL structure.
    - `app_traffic` rules if your native app embeds web pages.
    - `ai_sources` (defaults are good — add new providers as needed).
    - `search_buckets` regex chain — start with the defaults and add domain-specific buckets as you go.
    - `personas` — define 4-7 for the redesign team.
6. ☐ Drop your real CSVs into `data/`. Edit `config/csv_mapping.yaml` if your filenames differ.
7. ☐ Run `python3 scripts/preprocess.py --data data --config config/site.yaml --mapping config/csv_mapping.yaml`.
8. ☐ Preview locally with `python3 -m http.server 8000 --directory public`. Open `http://localhost:8000`.
9. ☐ Deploy to Cloudflare Pages (or any static host).
10. ☐ Iterate the YAML — most of the value comes from tuning regexes and personas to your actual site, not from running the pipeline once.

The whole cycle is a half-day of work the first time and 30 minutes for every refresh after.
