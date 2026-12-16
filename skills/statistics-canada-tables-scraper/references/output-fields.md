# Output fields

Every run returns one JSON object in the default dataset. Values come from the WDS download response or echo the input, then the Actor adds source and timestamp fields.

| Field | Type | WDS source | Notes |
| --- | --- | --- | --- |
| `status` | string | `status` | WDS response status, normally `SUCCESS` |
| `download_url` | string | `object` | HTTPS URL of the full-table ZIP, e.g. `https://www150.statcan.gc.ca/n1/tbl/csv/14100022-eng.zip` |
| `table_id` | string | `$input.tableId` | Echo of the requested eight-digit productId |
| `language` | string | `$input.language` | Echo of the requested language (`en` or `fr`) |
| `source` | string | constant | Always `Statistics Canada Web Data Service` |
| `scraped_at` | string | generated | ISO 8601 UTC timestamp of the run |

## One-row behavior

The primary WDS response is a single JSON object, not a list. The Actor's parser wraps it as one row and slices to `maxResults`. Live runs on 2026-12-16 confirmed:

- `{"tableId":"14100022","language":"en","maxResults":3}` returned 1 row with `https://www150.statcan.gc.ca/n1/tbl/csv/14100022-eng.zip`.
- `{"tableId":"14100022","language":"fr","maxResults":5}` returned 1 row with `https://www150.statcan.gc.ca/n1/tbl/csv/14100022-fra.zip`.
- `{"tableId":"10100001","language":"en","maxResults":1}` returned 1 row with `https://www150.statcan.gc.ca/n1/tbl/csv/10100001-eng.zip`.

To cover multiple tables, issue one Actor run per `tableId`. Each run incurs one result charge.

## Empty results and failures

A WDS failure after retries raises an error and pushes no row. There is no `no_results` sentinel object. A non-8-digit `tableId` triggers WDS HTTP 406 and then the Actor's fallback and proxy attempts before failing. A well-formed but nonexistent table ID still returns a row whose `download_url` points to a ZIP that answers HTTP 404.

## Sample rows

[../examples/real-sample-output.json](../examples/real-sample-output.json) contains the two exact rows returned by the English and French live runs on 2026-12-16 for table `14100022`.
