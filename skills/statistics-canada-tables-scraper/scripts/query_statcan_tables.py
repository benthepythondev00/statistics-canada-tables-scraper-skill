#!/usr/bin/env python3
"""Run the Statistics Canada Tables Scraper Apify Actor from the command line.

Standard library only. Prints the returned JSON rows and can download and
extract the table ZIP safely. Use --dry-run to see the exact request and cost
cap without making a paid call.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ACTOR = "benthepythondev~statistics-canada-tables-scraper"
API_BASE = "https://api.apify.com/v2"
PRICE_PER_RESULT_USD = 0.0025
START_PRICE_USD = 0.00005
MAX_RESULTS_LIMIT = 1000
TABLE_ID_RE = re.compile(r"^[0-9]{8}$")
DOWNLOAD_URL_RE = re.compile(r"^/n1/tbl/csv/[0-9]{8}-(eng|fra)\.zip$")


def build_payload(args: argparse.Namespace) -> dict:
    table_id = (args.table_id or "").strip()
    if not TABLE_ID_RE.match(table_id):
        raise ValueError("--table-id must be exactly 8 digits (the Statistics Canada productId)")
    language = (args.language or "").strip().lower()
    if language not in {"en", "fr"}:
        raise ValueError("--language must be 'en' or 'fr'")
    if not 1 <= args.max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(f"--max-results must be between 1 and {MAX_RESULTS_LIMIT}")
    return {
        "tableId": table_id,
        "language": language,
        "maxResults": args.max_results,
    }


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        if max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    estimate = payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD
    return round(max(START_PRICE_USD, estimate), 5)


def validate_download_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url or "")
    if parsed.scheme != "https" or parsed.netloc != "www150.statcan.gc.ca":
        raise ValueError(f"refusing unexpected download URL: {url!r}")
    if not DOWNLOAD_URL_RE.match(parsed.path or ""):
        raise ValueError(f"refusing unexpected download path: {parsed.path!r}")
    return url


def extract_csvs(zip_path: pathlib.Path, dest_dir: pathlib.Path) -> list[str]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[str] = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            parts = [p for p in name.split("/") if p]
            if not parts or name.startswith("/") or any(p in ("..", ".") for p in parts):
                raise ValueError(f"unsafe path in ZIP: {info.filename!r}")
            if not parts[-1].lower().endswith(".csv"):
                continue
            target = dest_dir / parts[-1]
            with zf.open(info) as src, target.open("wb") as dst:
                while True:
                    chunk = src.read(65536)
                    if not chunk:
                        break
                    dst.write(chunk)
            extracted.append(str(target))
    return extracted


def download_and_extract(url: str, dest_dir: str, max_mb: float = 250,
                         timeout: int = 120) -> list[str]:
    url = validate_download_url(url)
    if max_mb <= 0:
        raise ValueError("--max-download-mb must be greater than 0")
    destination = pathlib.Path(dest_dir)
    destination.mkdir(parents=True, exist_ok=True)
    limit = int(max_mb * 1024 * 1024)
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "statistics-canada-tables-scraper-skill/1.0"},
    )
    fd, temp_name = tempfile.mkstemp(prefix="statcan_", suffix=".zip", dir=str(destination))
    temp_path = pathlib.Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as out:
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    length = resp.headers.get("Content-Length")
                    if length and int(length) > limit:
                        raise ValueError(
                            f"ZIP is {int(length)} bytes, above the {max_mb} MB cap"
                        )
                    total = 0
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > limit:
                            raise ValueError(f"ZIP exceeded the {max_mb} MB cap")
                        out.write(chunk)
            except urllib.error.HTTPError as exc:
                raise RuntimeError(f"table ZIP download failed: HTTP {exc.code} for {url}") from exc
            except urllib.error.URLError as exc:
                raise RuntimeError(f"table ZIP download failed: {exc.reason}") from exc
        return extract_csvs(temp_path, destination)
    finally:
        temp_path.unlink(missing_ok=True)


def run_request(payload: dict, cap: float, timeout: int, token: str,
                base: str = API_BASE) -> list:
    query = urllib.parse.urlencode({"timeout": timeout, "maxTotalChargeUsd": cap})
    url = f"{base}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "statistics-canada-tables-scraper-skill/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"Apify API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify API request failed: {exc.reason}") from exc
    data = json.loads(body) if body.strip() else []
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected Apify response: {body[:400]}")
    return data


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run the Statistics Canada Tables Scraper Apify Actor and print JSON rows.",
        epilog=(
            "Cost: $0.0025 per returned result plus a $0.00005 Actor Start event on the "
            "Apify Free plan at 512 MB. The Actor returns one download row per run, so a "
            "normal run costs $0.00255."
        ),
    )
    p.add_argument("--table-id", required=True,
                   help="Eight-digit Statistics Canada table ID (productId), e.g. 14100022.")
    p.add_argument("--language", default="en", choices=("en", "fr"),
                   help="Table download language: en or fr (default en).")
    p.add_argument("--max-results", type=int, default=1,
                   help="Maximum records (1-1000, default 1). The Actor returns one row.")
    p.add_argument("--max-charge-usd", type=float,
                   help="Explicit maxTotalChargeUsd cap. Default is maxResults * $0.0025 + $0.00005.")
    p.add_argument("--timeout", type=int, default=300,
                   help="Apify run timeout in seconds (default 300).")
    p.add_argument("--token", default=None,
                   help="Apify API token. Defaults to the APIFY_TOKEN environment variable.")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the request body and cost cap without calling Apify.")
    p.add_argument("--output", default=None,
                   help="Write the returned JSON rows to this file.")
    p.add_argument("--download-dir", default=None,
                   help="Download and extract the table ZIP into this directory after the run.")
    p.add_argument("--max-download-mb", type=float, default=250,
                   help="Maximum ZIP download size in MB (default 250).")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        payload = build_payload(args)
        estimate = round(payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD, 5)
        cap = cost_cap(payload, args.max_charge_usd)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(json.dumps({
            "dry_run": True,
            "actor": ACTOR,
            "body": payload,
            "max_total_charge_usd": cap,
            "estimated_cost_usd": estimate,
            "download_dir": args.download_dir,
            "max_download_mb": args.max_download_mb,
            "note": (
                "The Actor returns one download row per run regardless of maxResults; "
                "download_dir is applied after the paid run and extracts safe CSV files."
            ),
        }, indent=2))
        return 0

    token = args.token or os.environ.get("APIFY_TOKEN")
    if not token:
        print("error: set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2
    try:
        rows = run_request(payload, cap, args.timeout, token)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    extracted: list[str] = []
    download_error = None
    if args.download_dir:
        for row in rows:
            url = row.get("download_url") if isinstance(row, dict) else None
            if not url:
                continue
            try:
                extracted.extend(download_and_extract(url, args.download_dir, args.max_download_mb))
            except (ValueError, RuntimeError) as exc:
                download_error = str(exc)
                break

    text = json.dumps(rows, indent=2, ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"wrote {len(rows)} rows to {args.output}", file=sys.stderr)
    else:
        print(text)
    if extracted:
        print("extracted " + ", ".join(extracted), file=sys.stderr)
    if download_error:
        print(f"error: {download_error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
