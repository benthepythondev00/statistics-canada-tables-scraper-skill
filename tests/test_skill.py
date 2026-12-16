"""Offline tests for the Statistics Canada Tables Scraper agent skill package."""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "statistics-canada-tables-scraper"
SKILL_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "query_statcan_tables.py"
ACTOR_URL = "https://apify.com/benthepythondev/statistics-canada-tables-scraper"

sys.path.insert(0, str(SKILL_DIR / "scripts"))
import query_statcan_tables as q  # noqa: E402


def make_zip(entries: list[tuple[str, bytes]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in entries:
            zf.writestr(name, data)
    return buf.getvalue()


class FakeResponse:
    def __init__(self, data: bytes):
        self._data = data
        self.headers = {"Content-Length": str(len(data))}

    def read(self, size: int = -1) -> bytes:
        if not self._data:
            return b""
        chunk, self._data = self._data[:size], self._data[size:]
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", self.text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        self.meta = {}
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            self.meta[key.strip()] = value.strip()
        self.body = m.group(2)

    def test_name_format(self):
        self.assertEqual(self.meta.get("name"), "statistics-canada-tables-scraper")
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(self.meta["name"]), 64)

    def test_description(self):
        desc = self.meta.get("description", "")
        self.assertTrue(20 <= len(desc) <= 1024, len(desc))
        for word in ("Statistics Canada", "Apify", "table"):
            self.assertIn(word, desc)

    def test_progressive_disclosure(self):
        self.assertLess(len(self.text.splitlines()), 220)
        self.assertIn("references/actor-inputs.md", self.body)
        self.assertIn("references/output-fields.md", self.body)
        self.assertIn("references/wds-api.md", self.body)
        self.assertIn("examples/real-sample-output.json", self.body)

    def test_public_prose_hygiene(self):
        for path in [
            SKILL_MD, ROOT / "README.md", ROOT / "llms.txt",
            SKILL_DIR / "references" / "actor-inputs.md",
            SKILL_DIR / "references" / "output-fields.md",
            SKILL_DIR / "references" / "wds-api.md",
        ]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {path.name}")
            self.assertNotIn("\u2013", text, f"en dash in {path.name}")
            self.assertNotIn("github.io", text)
            self.assertNotIn("stripe.com", text)
            self.assertNotIn("gumroad", text)
            self.assertNotIn("rapidapi", text.lower())
            self.assertNotIn("paypal.com", text.lower())

    def test_attribution_and_cost(self):
        self.assertIn(ACTOR_URL, self.text)
        self.assertIn("0.0025", self.text)
        self.assertIn("maxTotalChargeUsd", self.text)
        self.assertIn("tableId", self.text)
        self.assertIn("maxResults", self.text)
        self.assertIn("eight digits", self.text)
        self.assertIn("one row", self.text.lower())


class ScriptTests(unittest.TestCase):
    def args(self, **over):
        base = dict(
            table_id="14100022", language="en", max_results=1,
            max_charge_usd=None, timeout=300, token=None, dry_run=True,
            output=None, download_dir=None, max_download_mb=250,
        )
        base.update(over)
        return argparse.Namespace(**base)

    def test_payload_and_validation(self):
        payload = q.build_payload(self.args(table_id="  14100022  "))
        self.assertEqual(payload, {"tableId": "14100022", "language": "en", "maxResults": 1})
        self.assertEqual(q.build_payload(self.args(language="FR"))["language"], "fr")
        self.assertEqual(q.build_payload(self.args(max_results=1000))["maxResults"], 1000)
        for bad in ("1410002", "141000220", "abcdefgh", ""):
            with self.assertRaises(ValueError):
                q.build_payload(self.args(table_id=bad))
        with self.assertRaises(ValueError):
            q.build_payload(self.args(language="de"))
        with self.assertRaises(ValueError):
            q.build_payload(self.args(max_results=0))
        with self.assertRaises(ValueError):
            q.build_payload(self.args(max_results=1001))

    def test_cost_cap(self):
        self.assertEqual(q.cost_cap({"maxResults": 1}, None), 0.00255)
        self.assertEqual(q.cost_cap({"maxResults": 3}, None), 0.00755)
        self.assertEqual(q.cost_cap({"maxResults": 1000}, None), 2.50005)
        self.assertEqual(q.cost_cap({"maxResults": 10}, 0.25), 0.25)
        with self.assertRaises(ValueError):
            q.cost_cap({"maxResults": 1}, 0)
        with self.assertRaises(ValueError):
            q.cost_cap({"maxResults": 1}, -1)

    def test_dry_run_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--table-id", "14100022",
             "--language", "en", "--max-results", "1", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertTrue(out["dry_run"])
        self.assertEqual(out["body"], {"tableId": "14100022", "language": "en", "maxResults": 1})
        self.assertEqual(out["max_total_charge_usd"], 0.00255)
        self.assertEqual(out["estimated_cost_usd"], 0.00255)
        self.assertNotIn("APIFY_TOKEN=", proc.stdout)
        self.assertNotIn("Bearer ey", proc.stdout)

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--table-id", "10100001",
             "--language", "fr", "--max-results", "5", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {"tableId": "10100001", "language": "fr", "maxResults": 5})
        self.assertEqual(out["max_total_charge_usd"], 0.01255)

    def test_invalid_and_missing_inputs_exit_2(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--max-results", "1", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("required", proc.stderr)

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--table-id", "1234", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("8 digits", proc.stderr)

    def test_missing_token_exits_2(self):
        env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--table-id", "14100022", "--max-results", "1"],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("APIFY_TOKEN", proc.stderr)

    def test_download_url_validation(self):
        good = "https://www150.statcan.gc.ca/n1/tbl/csv/14100022-eng.zip"
        self.assertEqual(q.validate_download_url(good), good)
        self.assertEqual(
            q.validate_download_url("https://www150.statcan.gc.ca/n1/tbl/csv/10100001-fra.zip"),
            "https://www150.statcan.gc.ca/n1/tbl/csv/10100001-fra.zip",
        )
        bad_urls = [
            "http://www150.statcan.gc.ca/n1/tbl/csv/14100022-eng.zip",
            "https://evil.example/n1/tbl/csv/14100022-eng.zip",
            "https://www150.statcan.gc.ca/n1/tbl/csv/1410002-eng.zip",
            "https://www150.statcan.gc.ca/n1/tbl/csv/14100022-deu.zip",
            "https://www150.statcan.gc.ca/n1/tbl/sdmx/14100022-SDMX.zip",
            "https://www150.statcan.gc.ca/n1/tbl/csv/../../etc/passwd",
            "",
        ]
        for url in bad_urls:
            with self.assertRaises(ValueError, msg=url):
                q.validate_download_url(url)

    def test_download_and_extract(self):
        data = make_zip([
            ("10100001.csv", b"REF_DATE,GEO\n1999,Canada\n"),
            ("10100001_MetaData.csv", b"Field,Definition\n"),
        ])
        with tempfile.TemporaryDirectory() as td:
            with mock.patch("urllib.request.urlopen", return_value=FakeResponse(data)):
                files = q.download_and_extract(
                    "https://www150.statcan.gc.ca/n1/tbl/csv/10100001-eng.zip", td, max_mb=1
                )
            self.assertEqual(sorted(Path(f).name for f in files),
                             ["10100001.csv", "10100001_MetaData.csv"])
            self.assertIn(b"REF_DATE", Path(td, "10100001.csv").read_bytes())
            self.assertFalse(list(Path(td).glob("*.zip")))

    def test_download_size_cap(self):
        data = make_zip([("10100001.csv", b"x" * 2000)])
        with tempfile.TemporaryDirectory() as td:
            with mock.patch("urllib.request.urlopen", return_value=FakeResponse(data)):
                with self.assertRaises(ValueError):
                    q.download_and_extract(
                        "https://www150.statcan.gc.ca/n1/tbl/csv/10100001-eng.zip",
                        td, max_mb=0.001,
                    )
            self.assertEqual(list(Path(td).iterdir()), [])

    def test_extract_rejects_traversal_and_skips_non_csv(self):
        with tempfile.TemporaryDirectory() as td:
            zip_path = Path(td) / "bad.zip"
            zip_path.write_bytes(make_zip([("../evil.csv", b"x")]))
            with self.assertRaises(ValueError):
                q.extract_csvs(zip_path, Path(td) / "out")
            self.assertFalse((Path(td) / "evil.csv").exists())

            good = Path(td) / "good.zip"
            good.write_bytes(make_zip([("notes.txt", b"skip"), ("table.csv", b"a,b\n1,2\n")]))
            files = q.extract_csvs(good, Path(td) / "out2")
            self.assertEqual([Path(f).name for f in files], ["table.csv"])
            self.assertEqual(Path(files[0]).read_bytes(), b"a,b\n1,2\n")


class BundleTests(unittest.TestCase):
    def test_snapshot_contract(self):
        snap = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["actor"], "benthepythondev/statistics-canada-tables-scraper")
        self.assertEqual(snap["store_url"], ACTOR_URL)
        self.assertEqual(snap["actor_id"], "zHNBtioi2xxRsBgyO")
        prices = {e["event"]: e["price_usd"] for e in snap["pricing_events"]}
        self.assertEqual(prices.get("apify-default-dataset-item"), 0.0025)
        self.assertEqual(prices.get("apify-actor-start"), 0.00005)

    def test_sample_output(self):
        rows = json.loads(
            (SKILL_DIR / "examples" / "real-sample-output.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(rows), 2)
        required = {"status", "download_url", "table_id", "language", "source", "scraped_at"}
        for row in rows:
            self.assertEqual(set(row), required)
            self.assertEqual(row["status"], "SUCCESS")
            self.assertEqual(row["table_id"], "14100022")
            self.assertEqual(row["source"], "Statistics Canada Web Data Service")
            self.assertTrue(row["download_url"].startswith(
                "https://www150.statcan.gc.ca/n1/tbl/csv/14100022-"
            ))
        self.assertEqual(rows[0]["language"], "en")
        self.assertTrue(rows[0]["download_url"].endswith("-eng.zip"))
        self.assertEqual(rows[1]["language"], "fr")
        self.assertTrue(rows[1]["download_url"].endswith("-fra.zip"))

    def test_input_examples(self):
        default = json.loads(
            (SKILL_DIR / "examples" / "input-default.json").read_text(encoding="utf-8")
        )
        self.assertEqual(default, {"tableId": "14100022", "language": "en", "maxResults": 3})
        small = json.loads(
            (SKILL_DIR / "examples" / "input-small-table.json").read_text(encoding="utf-8")
        )
        self.assertEqual(small, {"tableId": "10100001", "language": "en", "maxResults": 1})

    def test_docs_install_and_links(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for text in (readme, llms):
            self.assertIn(
                "npx skills add benthepythondev00/statistics-canada-tables-scraper-skill", text
            )
            self.assertIn(ACTOR_URL, text)

    def test_no_prohibited_links_in_bundle(self):
        bad = ("github.io", "stripe.com", "gumroad.com", "rapidapi.com", "paypal.com",
               "api.market", "whop.com")
        for path in ROOT.rglob("*"):
            if not path.is_file() or "tests" in path.parts or path.suffix == ".pyc":
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for needle in bad:
                self.assertNotIn(needle, text, f"{needle} in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
