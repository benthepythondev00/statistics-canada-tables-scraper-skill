# Statistics Canada Tables Scraper: Agent Skill (SKILL.md) for coding agents

Statistics Canada Tables Scraper is an Apify Actor that resolves the official Statistics Canada Web Data Service full-table CSV download link for an eight-digit table ID (productId) in English or French. It returns one structured row with the WDS `status` and `download_url` for the table ZIP. This repository packages it as a portable agent skill (`skills/statistics-canada-tables-scraper/SKILL.md`) so Claude Code, Cursor, Codex, Gemini CLI and other agents that load Agent Skills can fetch and download Statistics Canada tables without writing WDS client code.

The skill teaches an agent when to use the Actor, which input keys it reads, what each paid run costs and how to cap it, and the verified one-row and ZIP behaviors. The bundled Python script uses only the standard library, prints JSON rows, can write them to a file, and can download and safely extract the table ZIP's CSV files.

## Install

```bash
npx skills add benthepythondev00/statistics-canada-tables-scraper-skill --skill statistics-canada-tables-scraper -y
```

Requires an Apify API token in `APIFY_TOKEN` (or the Apify CLI sign-in) for live runs. A dry run needs no token.

## Quick start

```bash
export APIFY_TOKEN=...
python3 skills/statistics-canada-tables-scraper/scripts/query_statcan_tables.py \
  --table-id 14100022 --language en --max-results 1
```

Preview the exact request and cost cap without spending:

```bash
python3 skills/statistics-canada-tables-scraper/scripts/query_statcan_tables.py \
  --table-id 14100022 --language en --max-results 1 --dry-run
```

Download and extract the table ZIP in the same command:

```bash
python3 skills/statistics-canada-tables-scraper/scripts/query_statcan_tables.py \
  --table-id 10100001 --language en --max-results 1 --download-dir ./statcan
```

The Actor is billed at `$0.0025` per returned result plus a `$0.00005` Actor Start event on the Apify Free plan at the default 512 MB memory ($2.50 per 1,000 results; paid plans go lower, to `$0.002` per result on Gold). A normal run returns one download row and costs `$0.00255`. State the estimated cost before the first paid run and keep the `maxTotalChargeUsd` cap.

## What is inside

| File | Contents |
| --- | --- |
| [skills/statistics-canada-tables-scraper/SKILL.md](skills/statistics-canada-tables-scraper/SKILL.md) | Skill instructions with YAML frontmatter (`name`, `description`) and progressive disclosure to references. |
| [skills/statistics-canada-tables-scraper/scripts/query_statcan_tables.py](skills/statistics-canada-tables-scraper/scripts/query_statcan_tables.py) | Standard-library CLI: validates inputs, estimates cost, enforces a charge cap, calls the Apify REST API, optionally downloads and safely extracts the table ZIP, and prints or saves JSON rows. |
| [skills/statistics-canada-tables-scraper/references/actor-inputs.md](skills/statistics-canada-tables-scraper/references/actor-inputs.md) | Actor input keys, WDS request mapping, fallback, pricing tiers and errors. |
| [skills/statistics-canada-tables-scraper/references/output-fields.md](skills/statistics-canada-tables-scraper/references/output-fields.md) | Every output field with its WDS source and the one-row behavior. |
| [skills/statistics-canada-tables-scraper/references/wds-api.md](skills/statistics-canada-tables-scraper/references/wds-api.md) | WDS download and metadata endpoints, table page URLs, ZIP contents and licence notes. |
| [skills/statistics-canada-tables-scraper/examples/input-default.json](skills/statistics-canada-tables-scraper/examples/input-default.json) | Default runnable Actor input. |
| [skills/statistics-canada-tables-scraper/examples/input-small-table.json](skills/statistics-canada-tables-scraper/examples/input-small-table.json) | Runnable input for the small table `10100001`. |
| [skills/statistics-canada-tables-scraper/examples/real-sample-output.json](skills/statistics-canada-tables-scraper/examples/real-sample-output.json) | Two real rows returned by live Actor runs on 2026-12-16. |
| [scripts/generate_snapshot.py](scripts/generate_snapshot.py) | Refreshes `data/actor.json` from the public Apify Store API and fails on drift with `--check`. |
| [tests/test_skill.py](tests/test_skill.py) | Offline checks for frontmatter, prose hygiene, CLI validation, cost caps, ZIP safety, snapshot consistency and sample rows. |

## Data source and limits

The Actor calls the Statistics Canada Web Data Service endpoint `getFullTableDownloadCSV/{productId}/{language}` with no API key. It returns one row with the official ZIP download link; it does not download or parse the table itself.

Four behaviors worth knowing before you rely on a result:

- The run returns exactly one row even when `maxResults` is higher, because WDS returns a single JSON object. Run once per table ID.
- `tableId` must be exactly 8 digits. A bad format gets WDS HTTP 406 and a slow failed run; a well-formed but nonexistent ID still gets `SUCCESS` with a ZIP URL that answers HTTP 404.
- Table ZIP sizes vary widely: `10100001-eng.zip` was 3,950 bytes while `14100022-eng.zip` was 163,393,171 bytes on 2026-12-16. The bundled downloader defaults to a 250 MB cap and extracts only safe `.csv` files from `www150.statcan.gc.ca`.
- The CSV files start with a UTF-8 byte-order mark; read with `utf-8-sig`. Statistics Canada data is subject to the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).

## Verify locally

```bash
python3 -m unittest discover -s tests -v
python3 scripts/generate_snapshot.py --check
```

The test suite is offline. `generate_snapshot.py --check` calls the public Apify Store API and confirms the committed metadata still matches the live Actor.

## Attribution and live product

Built and maintained by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Run the Actor, read pricing, or connect it through MCP:

- Actor page: https://apify.com/benthepythondev/statistics-canada-tables-scraper
- MCP endpoint: https://mcp.apify.com/?tools=benthepythondev/statistics-canada-tables-scraper
- Markdown twin: https://apify.com/benthepythondev/statistics-canada-tables-scraper.md

Related Apify Actors: [Canada Open Data Scraper](https://apify.com/benthepythondev/canada-open-data-scraper), [Canada Open Data Packages Scraper](https://apify.com/benthepythondev/canada-open-data-packages-scraper), [Bank of Canada Series Scraper](https://apify.com/benthepythondev/bank-of-canada-series-scraper), [World Bank Indicators Scraper](https://apify.com/benthepythondev/world-bank-indicators-scraper).

## License

MIT for the skill package and scripts. Statistics Canada data is published under the Statistics Canada Open Licence; review the official terms before redistributing records.
