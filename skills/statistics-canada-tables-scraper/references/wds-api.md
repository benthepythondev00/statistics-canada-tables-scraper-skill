# Statistics Canada Web Data Service notes

The Actor wraps one endpoint of the public Statistics Canada [Web Data Service](https://www.statcan.gc.ca/en/developers/wds). The full method list and response schemas are in the official [WDS User Guide](https://www.statcan.gc.ca/en/developers/wds/user-guide). No API key is required for WDS itself.

## Full-table download endpoints

CSV (English or French):

```text
GET https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/{productId}/{language}
```

Example from the official guide and a live probe on 2026-12-16:

```json
{"status":"SUCCESS","object":"https://www150.statcan.gc.ca/n1/tbl/csv/14100022-eng.zip"}
```

Use `en` or `fr` for `language`; the resulting ZIP name ends in `-eng.zip` or `-fra.zip`. The guide also documents `getFullTableDownloadSDMX/{productId}` for a bilingual SDMX ZIP. The Actor calls only the CSV endpoint.

## Table metadata endpoint

POST a list of product IDs to confirm a table title, frequency, series count and date coverage:

```bash
curl -sS -X POST 'https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata' \
  -H 'Content-Type: application/json' \
  -d '[{"productId":14100022}]'
```

On 2026-12-16 this returned `Labour force characteristics by industry, monthly, unadjusted for seasonality`, product `14100022`, CANSIM ID `282-0007`, coverage from `1976-01-01` to `2026-11-01`, 22,440 series and 12,769,944 datapoints. Smaller tables exist, for example `10100001` with 182 datapoints and a 3,950 byte ZIP.

## Table page URLs and product IDs

The eight-digit `tableId` is the Statistics Canada productId (formerly called a CANSIM table number). A public table page uses ten digits: the productId followed by a two-digit table suffix.

```text
https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410002201
```

The first eight digits of `pid` are the productId `14100022` and the table page's French twin swaps `/en/` for `/fr/`.

## ZIP contents

The ZIP is served from `https://www150.statcan.gc.ca/n1/tbl/csv/`. The small table `10100001-eng.zip` downloaded on 2026-12-16 contained:

- `10100001.csv`, a UTF-8 CSV with a byte-order mark. For the small table the header row began with `REF_DATE,GEO,DGUID,` followed by the table-specific dimension and metric columns, then `UOM,UOM_ID,SCALAR_FACTOR,SCALAR_ID,VECTOR,COORDINATE,VALUE,STATUS,SYMBOL,TERMINATED,DECIMALS`.
- `10100001_MetaData.csv`, the field definitions for the table.

Read the CSV with `utf-8-sig` so the first header name does not keep the BOM character. ZIP size depends on the table: `10100001-eng.zip` was 3,950 bytes while `14100022-eng.zip` was 163,393,171 bytes on 2026-12-16.

## Invalid IDs and status codes

- A non-8-digit productId receives HTTP 406 with a JSON message such as `ProductId value must be 8 numbers long without any characters or special characters in it.`
- An 8-digit productId that does not exist (`99999999`) still receives `status: SUCCESS` with a ZIP URL, and that ZIP URL answers HTTP 404. Check the ZIP before processing data.
- Table pages and ZIPs can be large. Use the `Content-Length` or `Last-Modified` response headers to plan downloads and detection of refreshed tables.

## Licence

The official terms are published at [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence). Cite the table page and keep the `_MetaData.csv` definitions with any redistributed extract.
