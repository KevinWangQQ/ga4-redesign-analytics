# CSV schema reference

Each logical key in `config/csv_mapping.yaml` points to a CSV with the columns listed below. Column **names** must match (case-sensitive); extra columns are fine. Most are direct GA4 dimensions/metrics.

If you can't easily produce a slice, you can leave the file out and `preprocess.py` will skip the dependent panel(s).

| Key | Required columns |
|---|---|
| `daily` | `date`, `activeUsers`, `newUsers`, `sessions`, `engagedSessions`, `screenPageViews`, `eventCount`, `engagementRate`, `averageSessionDuration` |
| `daily_new_vs_returning` | `date`, `newVsReturning`, `activeUsers`, `sessions`, `engagedSessions`, `screenPageViews`, `eventCount`, `engagementRate`, `averageSessionDuration` |
| `channel` | `sessionDefaultChannelGroup`, `activeUsers`, `sessions`, `engagedSessions`, `screenPageViews`, `engagementRate`, `averageSessionDuration` |
| `source_medium` | `sessionSource`, `sessionMedium`, `activeUsers`, `sessions`, `engagedSessions`, `screenPageViews`, `engagementRate` |
| `referrers` | `pageReferrer`, `activeUsers`, `sessions`, `engagedSessions`, `engagementRate` |
| `first_source` | `firstUserSource`, `firstUserMedium`, `totalUsers`, `newUsers`, `sessions`, `engagedSessions`, `engagementRate` |
| `ai_sources` | `pageReferrer`, `landingPage`, `activeUsers`, `sessions`, `engagedSessions`, `screenPageViews`, `engagementRate` |
| `device` | `deviceCategory`, `activeUsers`, `sessions`, `engagedSessions`, `screenPageViews`, `engagementRate`, `averageSessionDuration` |
| `day_of_week` | `dayOfWeek`, `dayOfWeekName`, `activeUsers`, `sessions`, `engagedSessions`, `engagementRate` |
| `landing_x_channel` | `landingPage`, `sessionDefaultChannelGroup`, `sessions`, `engagedSessions`, `screenPageViews`, `engagementRate` |
| `page_x_device` | `pagePath`, `deviceCategory`, `activeUsers`, `sessions`, `engagedSessions`, `screenPageViews`, `engagementRate` |
| `flow_prev_next` | `previousPagePath`, `pagePath`, `sessions`, `screenPageViews` |
| `landing_second_page` | `landingPage`, `pagePath`, `sessions`, `screenPageViews` |
| `landing_query_full` | `landingPagePlusQueryString`, `sessionSource`, `sessionMedium`, `sessions`, `engagedSessions`, `engagementRate` |
| `page_engagement_full` | `pagePath`, `activeUsers`, `sessions`, `engagedSessions`, `screenPageViews`, `engagementRate`, `averageSessionDuration` |
| `source_x_device` | `sessionSource`, `sessionMedium`, `deviceCategory`, `activeUsers`, `sessions`, `engagedSessions`, `engagementRate` |
| `search_terms_full` | `searchTerm`, `eventCount`, `sessions`, `activeUsers` |
| `weekly_page_trend` | `pagePath`, `isoWeekStart`, `sessions`, `screenPageViews` |
| `landing_device_source` | `landingPage`, `deviceCategory`, `sessionSource`, `sessionMedium`, `sessions`, `engagedSessions`, `engagementRate` |
| `pdp_pages` | `pagePath`, `pageTitle`, `activeUsers`, `sessions`, `engagedSessions`, `screenPageViews`, `engagementRate` |

## Where to get these

### Option A — GA4 BigQuery export (recommended for repeatability)

If your property has BigQuery export turned on, every slice above is a SQL query against the `events_*` partitioned table. Save them as scheduled queries that write to GCS, then `gsutil cp` to your local `data/`.

### Option B — GA4 Data API (good middle ground)

Use the [`google-analytics-data`](https://github.com/googleapis/python-analytics-data) Python client. Each slice is one `runReport` call with the right `dimensions` + `metrics`. We don't ship a script for this in the template (auth setup is environment-specific), but the dimension/metric names above match the API exactly.

### Option C — GA4 UI export (one-shot only)

In GA4 → **Explorations** → Free form → set the dimension+metric per slice → **Export CSV**. Tedious for ~18 slices but works without any setup. Not repeatable; if you'll refresh the dashboard regularly, do A or B.
