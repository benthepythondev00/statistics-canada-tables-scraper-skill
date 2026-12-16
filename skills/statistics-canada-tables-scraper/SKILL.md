---
name: statistics-canada-tables-scraper
description: Fetch the official Statistics Canada full-table CSV download link for an eight-digit table ID (productId) in English or French through the Statistics Canada Tables Scraper Apify Actor, then optionally download and extract the table ZIP. Use for Statistics Canada data tables, StatCan Web Data Service, CANSIM product IDs, labour force, CPI, population and other Canadian government statistics exports.
---

# Statistics Canada Tables Scraper

## What this skill does

Statistics Canada Tables Scraper runs the public Statistics Canada [Web Data Service](https://www.statcan.gc.ca/en/developers/wds) endpoint `getFullTableDownloadCSV/{tableId}/{language}` through the [Statistics Canada Tables Scraper Apify Actor](https://apify.com/benthepythondev/statistics-canada-tables-scraper) and returns one normalized JSON row with the official full-table ZIP download link for an eight-digit table ID (productId) in English or French.

The Actor returns the table's **download URL**, not the data rows. A live run with `{"tableId":"14100022","language":"en","maxResults":3}` on 2026-12-16 returned exactly one row:

```json
{
  "status": "SUCCESS",
  "download_url": "https://www150.statcan.gc.ca/n1/tbl/csv/14100022-eng.zip",
  "table_id": "14100022",
  "language": "en",
  "source": "Statistics Canada Web Data Service",
  "scraped_at": "2026-12-16T19:23:34.166940+00:00"
}
```

Use it when a task needs the official Statistics Canada table archive for a known 8-digit productId, in English or French. The bundled CLI can also download the ZIP, extract its CSV files and cap the run charge.

## Output fields

| Field | Type | Meaning |
| --- | --- | --- |
| `status` | string | WDS response status, normally `SUCCESS` |
| `download_url` | string | Direct HTTPS URL of the full-table ZIP on `www150.statcan.gc.ca` |
| `table_id` | string | The eight-digit `tableId` from the input |
| `language` | string | `en` or `fr` from the input (`-eng.zip` or `-fra.zip` in the URL) |
| `source` | string | Always `Statistics Canada Web Data Service` |
| `scraped_at` | string | ISO 8601 UTC timestamp of the run |

Full field mapping and two real sample rows are in [references/output-fields.md](references/output-fields.md) and [examples/real-sample-output.json](examples/real-sample-output.json).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`, or sign in with the Apify CLI (`apify login`).
2. Install this skill:

```bash
npx skills add benthepythondev00/statistics-canada-tables-scraper-skill --skill statistics-canada-tables-scraper -y
```

3. Or connect to the Actor directly through the Apify MCP server:

`https://mcp.apify.com/?tools=benthepythondev/statistics-canada-tables-scraper`

## Cost rule

On the Apify Free plan at the default 512 MB memory the Actor charges `$0.0025` per returned result plus a `$0.00005` one-time Actor Start event, so one normal run costs `$0.00255` (`$2.50` per 1,000 results). Paid plans are lower: `$0.00225` per result on Bronze, `$0.002125` on Silver and `$0.002` on Gold, with the start event from `$0.000045` down to `$0.00004`. The Store markdown twin shows "from $2.00 / 1,000 results". State the estimated cost before the first paid run and cap the run with `maxTotalChargeUsd`. The bundled script sets the cap from `--max-results` and accepts an explicit `--max-charge-usd`.

## Verified limits and failure modes (2026-12-16)

- **One row per run:** the WDS endpoint returns a single JSON object (`status` and `object`), so the Actor returns exactly one row even when `maxResults` is 3 or 5. `maxResults` is clamped to 1 through 1000 and cannot return more than one download row per table. Run once per table ID.
- **Valid table IDs are eight digits:** `tableId` must be 8 digits. A shorter, longer or non-numeric value receives HTTP 406 from WDS (`ProductId value must be 8 numbers long...`), after which the Actor retries, tries the open.canada.ca catalogue fallback and proxy exits, then fails. The bundled script rejects non-8-digit IDs before calling Apify.
- **A nonexistent eight-digit ID still returns SUCCESS:** WDS returned `SUCCESS` with `https://www150.statcan.gc.ca/n1/tbl/csv/99999999-eng.zip` for `99999999`, and that ZIP answers HTTP 404. Verify the ZIP URL or let the bundled downloader report the 404.
- **ZIP sizes vary widely:** `14100022-eng.zip` was 163,393,171 bytes (about 163 MB) and `10100001-eng.zip` was 3,950 bytes on 2026-12-16. The small table's ZIP contained `10100001.csv` and `10100001_MetaData.csv` with a UTF-8 BOM. The bundled CLI downloader enforces a 250 MB default cap (`--max-download-mb`).
- **Empty or failed responses:** the Actor retries transient WDS errors, then falls back to the open.canada.ca catalogue. If no usable response or row remains, the run fails without pushing a row.

## Quick start with the bundled script

The scripts use only the Python standard library.

```bash
export APIFY_TOKEN=...
python3 skills/statistics-canada-tables-scraper/scripts/query_statcan_tables.py \
  --table-id 14100022 --language en --max-results 1
```

Preview the request and cost cap without spending:

```bash
python3 skills/statistics-canada-tables-scraper/scripts/query_statcan_tables.py \
  --table-id 14100022 --language en --max-results 1 --dry-run
```

Download and extract the table ZIP in the same command:

```bash
python3 skills/statistics-canada-tables-scraper/scripts/query_statcan_tables.py \
  --table-id 10100001 --language en --max-results 1 --download-dir ./statcan
```

Useful flags: `--language fr`, `--max-charge-usd 0.01`, `--timeout 300`, `--output row.json`, `--download-dir ./statcan`, `--max-download-mb 250`, `--token ...`. Run `--help` for the full list. The downloader checks the URL host and path before fetching (`www150.statcan.gc.ca/n1/tbl/csv/<8 digits>-(eng|fra).zip`) and extracts only safe `.csv` files.

## Actor inputs

The Actor reads these keys (see [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `tableId` | string | `14100022` | Eight-digit Statistics Canada productId, e.g. the first 8 digits of a 10-digit table number |
| `language` | string | `en` | `en` or `fr`; selects `-eng.zip` or `-fra.zip` |
| `maxResults` | integer | `3` | 1 to 1000; the run still returns one download row |

Direct synchronous API example:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~statistics-canada-tables-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.00255" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"tableId":"14100022","language":"en","maxResults":1}'
```

`maxTotalChargeUsd` goes in the URL query string, never in the JSON body. See [references/wds-api.md](references/wds-api.md) for the WDS endpoints, table page URLs, ZIP contents and licence terms.

## Workflow

1. Find the 8-digit table ID: the table page URL `https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410002201` uses the first 8 digits (`14100022`) as the productId. You can confirm the title and date range with WDS `getCubeMetadata`.
2. Estimate the cost (`$0.00255` for one normal run on Free) and run with `maxTotalChargeUsd` set.
3. Check `status` is `SUCCESS` and that `download_url` matches your table ID and language.
4. Download the ZIP and extract the CSV. Read the data with `utf-8-sig` encoding because the CSV starts with a byte-order mark; keep `_MetaData.csv` for field definitions.
5. Cite the table page `https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=<tableId>01` and follow the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).
6. For monitoring, run once per table ID and compare the returned `download_url` and the ZIP's `Last-Modified` header or CSV contents between runs.

## References

- [references/actor-inputs.md](references/actor-inputs.md): input keys, WDS request mapping, limits, fallback and cost tiers.
- [references/output-fields.md](references/output-fields.md): every output field, types and the one-row behavior.
- [references/wds-api.md](references/wds-api.md): WDS download and metadata endpoints, table page URLs, ZIP contents and licence.
- [examples/input-default.json](examples/input-default.json): runnable default Actor input.
- [examples/input-small-table.json](examples/input-small-table.json): runnable input for the small table `10100001`.
- [examples/real-sample-output.json](examples/real-sample-output.json): two real rows from live Actor runs on 2026-12-16.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [Statistics Canada Tables Scraper on Apify](https://apify.com/benthepythondev/statistics-canada-tables-scraper). Related Apify Actors: [Canada Open Data Scraper](https://apify.com/benthepythondev/canada-open-data-scraper), [Canada Open Data Packages Scraper](https://apify.com/benthepythondev/canada-open-data-packages-scraper), [Bank of Canada Series Scraper](https://apify.com/benthepythondev/bank-of-canada-series-scraper), [World Bank Indicators Scraper](https://apify.com/benthepythondev/world-bank-indicators-scraper).
