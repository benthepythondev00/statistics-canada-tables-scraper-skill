# Actor inputs

The [Statistics Canada Tables Scraper Actor](https://apify.com/benthepythondev/statistics-canada-tables-scraper) reads three input keys. `maxResults` is clamped to its valid range; the other two are passed through to the WDS request.

| Key | Type | Default | Limit or behavior |
| --- | --- | --- | --- |
| `tableId` | string | `14100022` | Eight-digit Statistics Canada productId. The Actor does not validate the format before calling WDS; a bad value gets HTTP 406 from WDS and the run eventually fails. |
| `language` | string | `en` | `en` or `fr` as the editor enum; selects `-eng.zip` or `-fra.zip`. The bundle's `context_map` also maps `en` to `eng` and `fr` to `fra` for the open.canada.ca fallback match. |
| `maxResults` | integer | `3` | Clamped to 1 through 1000. The parsed row list is sliced to this length, but WDS returns one JSON object, so a run yields at most one row. |

## Request mapping

- Primary endpoint: `GET https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/{tableId}/{language}`.
- The Actor sends `user-agent: benthepythondev Apify Actor/1.0 (+https://apify.com/benthepythondev)` and retries HTTP 408, 425, 429, 500, 502, 503, 504 and transport errors (2 attempts for the main request, 30 second timeout).
- A successful response is `{"status":"SUCCESS","object":"https://www150.statcan.gc.ca/n1/tbl/csv/<tableId>-<eng|fra>.zip"}`. The parser maps `status` and `object` as one row because the configured row mode is `single`.
- Fallback when the primary request fails: `GET https://open.canada.ca/data/api/action/package_search?q={tableId}&rows=5`, selecting the first resource URL containing `{tableId}-{eng|fra}.zip`. It synthesizes a `SUCCESS` row with that URL.
- If both endpoints fail, the Actor tries Apify proxy exits (up to 5, Canadian residential for the first 4) and raises `Statistics Canada Web Data Service did not return a usable response after retries.` if nothing works.
- Only these three keys are read. Extra input keys are ignored.

## Direct API call

The synchronous endpoint returns rows directly:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~statistics-canada-tables-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.00255" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"tableId":"14100022","language":"en","maxResults":1}'
```

`maxTotalChargeUsd` is a query parameter, not a body field. The bundled script's default cap is `maxResults * $0.0025 + $0.00005` rounded to five decimals, which covers the Free plan price at the Actor's default 512 MB memory. Paid plans are cheaper, so the same cap stays safe.

## Pricing tiers (Apify Store, 2026-12-16)

| Plan | `apify-actor-start` | `apify-default-dataset-item` |
| --- | --- | --- |
| FREE | `$0.00005` | `$0.0025` |
| BRONZE | `$0.000045` | `$0.00225` |
| SILVER | `$0.0000425` | `$0.002125` |
| GOLD | `$0.00004` | `$0.002` |

## Errors and row behavior

- A run returns exactly one row for a normal WDS response, even with `maxResults` above 1.
- An 8-digit ID that does not exist on StatCan still receives `SUCCESS` from WDS with a ZIP URL that answers HTTP 404. The Actor does not fetch the ZIP, so the run succeeds and the row carries the dead URL.
- A non-8-digit `tableId` gets HTTP 406 from WDS, then the Actor's fallback and proxy attempts run before the run fails. Validate the ID before running.
- If no row is parsed, the Actor raises `Statistics Canada Web Data Service returned no matching records. Check the input filters and try again.` and pushes nothing.
- The start event is charged when the run starts, so a failed attempt still costs `$0.00005` on the Free plan.
