# GA4 Redesign Analytics

A static, config-driven dashboard template for analyzing **GA4 data through the lens of a website redesign**. Built around nine themes that surface the questions a redesign actually has to answer:

> *Where does my traffic really come from? Where does it land? What do users do next? Which pages disappoint? What is AI search doing to my funnel? What's mobile-vs-desktop? Where does the search bar redirect people? Are we double-counting in-app webview hits as web visits?*

This repo is the **methodology and skeleton** — drop in your own GA4 export and a small YAML config, and you get a deployable interactive dashboard.

```
┌─────────────────────────────────────────────────────────────┐
│  GA4 (BigQuery export OR GA4 UI export OR Data API)         │
│         │                                                   │
│         ▼                                                   │
│  data/*.csv     ←─ ~18 dimension slices                     │
│         │                                                   │
│         ▼                                                   │
│  scripts/preprocess.py  (config-driven)                     │
│         │                                                   │
│         ▼                                                   │
│  public/data/*.json   ←─ small JSON, browser-fetchable      │
│         │                                                   │
│         ▼                                                   │
│  public/*.html  +  ECharts                                  │
│         │                                                   │
│         ▼                                                   │
│  Cloudflare Pages / Netlify / GitHub Pages / any static host│
└─────────────────────────────────────────────────────────────┘
```

No backend. No build step. No auth. Refresh = re-run preprocess.

---

## The 9 themes

| # | Theme | What it answers |
|---|-------|-----------------|
| 1 | **Personas** | Who actually shows up? (source × device × landing × intent) |
| 2 | **Journey (Sankey)** | What page bucket do they go to next? |
| 3 | **Support readability** | Replace numeric FAQ IDs with the real `pageTitle` |
| 4 | **In-app webview** | How much "web" traffic is actually a native app's webview? |
| 5 | **Trends** | Which pages are rising / falling week over week? |
| 6 | **PDP** | Which product pages get traffic but no engagement? |
| 7 | **Search re-bucketing** | Split GA4's "Other" search bucket into actionable groups |
| 8 | **AI traffic** | ChatGPT / Perplexity / Claude / Gemini share, by referrer rules |
| 9 | **Distribution** | Where does traffic actually *land*, by page bucket? |

Each theme is one HTML page in `public/`, fed by one JSON file in `public/data/` produced by `scripts/preprocess.py`.

---

## Quick start

### 0. Requirements
- Python 3.11+
- `pip install pyyaml`
- (optional, for deploy) Node 20+ with `npx wrangler`

### 1. Try the demo with synthetic data

```bash
git clone https://github.com/KevinWangQQ/ga4-redesign-analytics
cd ga4-redesign-analytics
pip install pyyaml
python3 scripts/generate_sample_data.py --out sample_data
python3 scripts/preprocess.py \
    --data sample_data \
    --config config/site.yaml.example \
    --mapping config/csv_mapping.yaml.example \
    --out public/data
python3 -m http.server 8000 --directory public
# Open http://localhost:8000/
```

You'll see the full dashboard populated with completely fake but schema-faithful data. That confirms the pipeline works end-to-end before you ever touch real GA4 data.

### 2. Plug in your real GA4 data

You need ~18 CSV slices. The cleanest path is **GA4 BigQuery export** + a parameterized SQL set; second-best is the **GA4 Data API** (you can script it with `google-analytics-data` Python client); fastest-but-not-repeatable is the GA4 UI's "Explorations → Free form → Export CSV" for each report.

The required slices are listed in [`config/csv_mapping.yaml.example`](config/csv_mapping.yaml.example). Each maps a logical key (e.g. `daily`, `landing_query_full`) to a filename. Drop your CSVs into a folder (e.g. `data/`) and either rename them to match the defaults or edit the mapping.

Required column names per slice are documented in [`docs/csv-schema.md`](docs/csv-schema.md).

```bash
mkdir -p data
# put your real CSVs in ./data/
cp config/site.yaml.example config/site.yaml
cp config/csv_mapping.yaml.example config/csv_mapping.yaml
# edit config/site.yaml (see "Customization" below)
python3 scripts/preprocess.py \
    --data data \
    --config config/site.yaml \
    --mapping config/csv_mapping.yaml \
    --out public/data
```

### 3. Deploy

#### Cloudflare Pages (recommended — free, fast, global CDN)

```bash
# First-time only — create the project
npx wrangler pages project create ga4-redesign-analytics --production-branch main

# Deploy
npx wrangler pages deploy public \
    --project-name ga4-redesign-analytics \
    --branch main
```

> ⚠️ The `pages project create` step is required the first time, otherwise `pages deploy` fails with "Project not found".

#### Netlify / GitHub Pages / any static host

`public/` is fully static — point your host at it.

---

## Customization

Everything that's site-specific lives in `config/site.yaml`. The example file is heavily commented; the most important knobs:

### Site metadata
```yaml
site:
  name: "Acme Corp"
  tagline: "Redesign Analytics"
  ga4_property: "123456789"
  data_window: "2026-01-01 → 2026-01-30"
```
Used in nav, page titles, and the footer.

### Path filter (single-locale or section sites)
```yaml
path_filter:
  prefix: "/us"      # only consider rows where pagePath starts with /us
```
Set to `"/"` or `""` to include everything.

### Page buckets — the regex map that drives most pages
```yaml
page_buckets:
  home: '^/?$'
  faq: '^/support/faq/'
  pdp: '^/products/[^/]+/[^/]+/?$'
  pdp_cat: '^/products/[^/]+/?$'
  search: '^/search/'
  # add more as needed
```
First match wins. Buckets feed `users.html`, `journey.html`, `pdp.html`, `support.html`, and `distribution.html`.

### In-app webview detection
```yaml
app_traffic:
  query_param_keys: ["app"]
  query_param_values: ["ios", "android", "mobile", "webview"]
  query_string_contains: ["interfaceStyle=dark"]
```
If a landing-page URL has any of these, it's classified as in-app webview traffic — usually 5-15% of "web" traffic on consumer brands.

### AI source rules
```yaml
ai_sources:
  ChatGPT: ["chatgpt.com", "chat.openai.com"]
  Perplexity: ["perplexity.ai"]
  Claude: ["claude.ai", "anthropic"]
  Gemini: ["gemini.google.com"]
  Copilot: ["copilot.microsoft.com", "bing.com/chat"]
```
Substring match against source / medium / referrer fields. Add new providers as the LLM landscape evolves.

### Search re-bucketing
```yaml
search_buckets:
  - { name: "Too short",      pattern: '^.{0,2}$' }
  - { name: "Setup help",     pattern: '\b(setup|install|how to)\b' }
  - { name: "Warranty / RMA", pattern: '\b(warranty|rma|return)\b' }
  - { name: "Login / Account",pattern: '\b(login|password|forgot)\b' }
  # ...
```
First match wins. Order matters. Anything not matched falls into `Other`. The goal is to drag GA4's default "Other" bucket below ~10% of search traffic.

### Personas
```yaml
personas:
  - emoji: "📱"
    name: "Mobile Visitor"
    sub: "Quick-lookup mobile visitor."
    metrics: ["Mobile-first", "Short sessions", "FAQ-heavy"]
    traits: ["Device: 70%+ Mobile", "Path: home → search → FAQ"]
    redesign: "Mobile-first FAQ with sticky search."
  # ...
```
Rendered as cards on `/users.html`. Define 4-7 that match how you want the redesign team to think about your visitors.

---

## File map

```
.
├── README.md
├── LICENSE
├── config/
│   ├── site.yaml.example           # Main config (edit this)
│   └── csv_mapping.yaml.example    # CSV file names → logical keys
├── docs/
│   ├── csv-schema.md               # Required GA4 columns per slice
│   └── method-guide.pdf            # Long-form methodology PDF
├── sample_data/                    # Generated by generate_sample_data.py
├── scripts/
│   ├── generate_sample_data.py     # Synthetic GA4-shape CSVs for testing
│   └── preprocess.py               # CSV → JSON pipeline
└── public/
    ├── index.html                  # Overview
    ├── sources.html
    ├── users.html
    ├── journey.html
    ├── support.html
    ├── app-traffic.html
    ├── pdp.html
    ├── search.html
    ├── ai.html
    ├── trends.html
    ├── distribution.html
    ├── assets/
    │   ├── style.css
    │   └── app.js
    └── data/                       # Generated by preprocess.py
```

---

## License

MIT — see [LICENSE](LICENSE).

---

## Adapting to B2B sites

The defaults lean toward consumer e-commerce / support-heavy sites. For B2B (e.g. networking gear for resellers and IT pros), you'll want to:

- Re-do `personas` to match the actual buying committee (Reseller, IT Pro, SMB Owner, Procurement).
- Replace `pdp` with whatever your "product detail" really is — datasheet pages, config-guide pages, comparison matrices.
- Expect lower AI-search share and higher direct/referral share than consumer sites — but the pipeline still surfaces it accurately, you just won't see ChatGPT dominance.
- Add a bucket for *gated content* (whitepapers / case studies) since those are usually high-intent landing pages on B2B sites.

The pipeline doesn't change — only the regexes and persona definitions do.
