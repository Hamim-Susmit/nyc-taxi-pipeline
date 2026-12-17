# 2024 NYC taxi intelligence

[Executive report project](../docs/PowerBI.zip) · [Zone explorer screenshot](../docs/zones.png) · [Forecast screenshot](../docs/forecast.png) · [Verified build](https://github.com/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/49993639689)

## Results

The accepted 2024 yellow taxi records cover 366 days and 39,712,988 trips. Passenger charges totaled $1,137,627,847.80. The observed peak was December 14 with 154,304 pickups. Upper East Side South recorded 1,872,273 pickups, just 137 more than JFK Airport. Zone totals for IDs 264 and 265 are included in overall metrics but their 122,909 pickups have no polygon on this map.

Central Park recorded measurable precipitation on 125 days. Wet days averaged 108,314 trips and dry days averaged 108,605. The small raw difference does not establish a weather effect. Federal holidays averaged 77,484 pickups, compared with 109,467 on other dates. Eleven holiday observations are a limited sample. Weather, events, weekday composition and seasons can overlap.

## Architecture

```mermaid
flowchart TD
  A[TLC monthly Parquet] --> B[DuckDB monthly partitions]
  B --> C[dbt daily and zone models]
  C --> D[Daily analytics]
  E[NOAA and federal holidays] --> D
  D --> F[Forecast and anomaly scores]
  F --> G[Power BI daily model]
  F --> H[Static explorer]
  C --> H
  I[TLC zone geometry] --> H
  H --> J[Chromium and health checks]
```

This annual analytical path complements the January Airflow and PostgreSQL replay. It does not replace that warehouse or pretend one month is twelve. The [public dashboard](https://nyc-taxi-intelligence-2024.ishan-ahmed.chatgpt.site) reads verified aggregates from a Cloudflare D1 database through a read-only Worker. Airflow runs separately in the January replay. Public visitors have no warehouse credentials or direct access to trip rows.

## Rebuild

Use Python 3.11, curl and several GB of free disk. From the repository root run these commands in a clean environment.

```bash
cd annual
python -m venv ../.venv
source ../.venv/bin/activate
pip install -r requirements.txt
pip check
python ingest.py
dbt build --profiles-dir .
python analyze.py
cp index.html public/
python -m playwright install --with-deps chromium
python browser.py
python powerbi.py
python monitor.py
python -m http.server 8091 --bind 127.0.0.1 --directory public
```

Open http://127.0.0.1:8091. Compare pickup and drop-off rankings, select JFK Airport, zoom, then choose Forecast review. The annual-results CI artifact includes the site, CSV extracts, screenshots, Power BI archive, dbt run results and health checks. The HTML requires its companion data.json and CSV files over HTTP.

## Incremental loading and recovery

Each input becomes one date-by-origin-by-destination Parquet partition. Only validated, complete months replace prior files. A second run reuses existing files. Use `python ingest.py --month 2024-02 --refresh` to replace February, then rebuild dbt and downstream outputs. Use `--refresh` without a month for a source revision audit. The annual models intentionally query 2024. To extend coverage, update the model date bounds, calendar, weather coverage, test expectations and validation windows together.

The workflow runs on PRs, manual dispatch and Monday at 10:27 UTC once present on the default branch. A change to annual code on main also runs validation and publication. Check the Actions summary for failed gates, then inspect the failing step and artifact. On a digest mismatch, inspect the TLC revision before changing reference-sources.csv. For stale caches, rebuild from a clean workspace and version the cache key. When NOAA or Microsoft schema endpoints are unavailable, retry the failed run. Do not publish incomplete results. Only a successful default-branch run publishes data. The publish job writes a single aggregate snapshot on the taxi-published branch. PR jobs have no publishing permissions. A new version of the user interface still requires a separate deployment.

## Public service and monitoring

The [health endpoint](https://nyc-taxi-intelligence-2024.ishan-ahmed.chatgpt.site/health.json) returns the Actions run ID and last source check and sync times in Unix milliseconds. The Worker checks the fixed public snapshot source on a read after an hour has elapsed. The daily anonymous browser check also triggers a read. The Worker retains the previous database record if the source cannot be validated and uses a bundled January–December 2024 snapshot if the database is unavailable. The browser check rejects fallback responses, checks both desktop and mobile widths, and verifies CSV coverage. Scheduled checks also require a successful source run less than nine days old. Regular checks run at 13:13 UTC. Review Actions failures for incidents. This is periodic monitoring, not a continuous uptime guarantee.

The cloud reporting layer refreshes a historical 2024 analysis. Adding a new year requires the calendar and input changes above. It does not track live taxi positions. Source for the request handler and database schema is under cloud/. The deployment packages the HTML and four validated initial files as fallback constants. No credentials are stored in them.

## Data contract and validation

- TLC pickup date determines the month. Trips must have positive duration and finite positive distance, with nonnegative finite fare and total. Charges use cents precision. No passenger identifiers are retained.
- daily.csv includes accepted trip counts, USD charges, ISO weekday, prior-week demand, precipitation in mm, daily high in °C, holiday, day type, December model estimate, actual minus forecast, prior median, robust deviation and flag.
- zones.csv reports calendar month, TLC location ID, pickups, drop-offs and charges attributed to the pickup zone. Geometry is simplified in the source projected coordinate system for display. Colors indicate relative ranks within the selection.
- The first 56 dates lack eight prior same-weekday observations. Of 310 eligible dates, 40 had absolute deviations of at least 3.5 times the scaled median absolute deviation, with a scale floor of one trip. These are review flags. Christmas day was 59.3% below the preceding eight Wednesdays' median.
- Extra Trees uses 180 trees, seed 42, lagged counts at 1, 7, 14, 21 and 28 days, trailing seven-day mean, weekday, holiday and month. Observed weather is excluded. The first 28 days supply history. Training through October and validation in November gave MAE 8,095.97 versus 14,909.90 for the prior week. After refitting through November, December MAE was 12,740.23 versus 24,806.13. This is rolling next-day evaluation using known prior actual counts. It is not a forecast made 31 days in advance. One holdout month cannot establish performance in a new year.

## Power BI Desktop

Extract the full ZIP on Windows. Open Taxi.pbip in a current Power BI Desktop with project and enhanced report support enabled. Keep the report and semantic-model folders together. Refresh to populate the embedded CSV import. Check 39,712,988 pickups, $1,137,627,848 in rounded charges and $28.65 per trip. Report cards, daily line chart and day-type comparisons use four DAX measures. The build checks Microsoft JSON schemas for the project, definition files, report, pages and six visuals. The release check also decodes the Power Query payload, matches it to the daily CSV and checks every visual binding against the semantic model. Verify refresh, measure evaluation and rendering in Power BI Desktop before claiming Desktop support. Regenerate the archive after data changes with `python powerbi.py`. The embedded extract does not update from the live site.

## Sources

[NYC TLC records and taxi zone shapes](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) · [NOAA GHCN-Daily Central Park USW00094728](https://www.ncei.noaa.gov/pub/data/ghcn/daily/by_station/USW00094728.csv.gz) · [US holiday calendar](https://holidays.readthedocs.io/) · [Power BI project format](https://learn.microsoft.com/en-us/power-bi/developer/embedded/projects-enhanced-report-format).
