import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from batchscore import parse, aggregate, csv_report

HEADER = b"batch,condition,scorer,unit,histories,sum\n"


class BatchTests(unittest.TestCase):
    def test_weighted_and_zero(self):
        row, = aggregate(parse(HEADER + b"a,c,s,u,100,0\nb,c,s,u,900,180\n"))
        self.assertEqual((row["histories"], row["sum"], row["per_history"]), (1000, "180", "0.18"))

    def test_separate_groups(self):
        self.assertEqual(len(aggregate(parse(HEADER + b"a,c,s,u,1,2\nb,c,s,v,2,6\na,d,s,u,1,8\na,c,t,u,1,1\n"))), 4)

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            parse(HEADER + b"a,c,s,u,1,2\na,c,s,v,2,4\n")

    def test_bad_records(self):
        for row in (b"a,c,s,u,0,1", b"a,c,s,u,-1,1", b"a,c,s,u,1,", b"a,c,s,u,1,NaN", b"a,c,s,u,1,Infinity", b"a,c,s,u,1,2,extra", b"a,c,s,u,1", b"a,c,s,u,1,1e101"):
            with self.subTest(row=row), self.assertRaises(ValueError):
                parse(HEADER + row + b"\n")

    def test_header_and_empty(self):
        for payload in (b"", b"run,count\nr,1\n", HEADER):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                parse(payload)

    def test_bom_quotes_signed_decimal(self):
        row, = aggregate(parse(b"\xef\xbb\xbf" + HEADER + b'a,"x,y",s,u,4,-2e-1\r\n'))
        self.assertEqual((row["condition"], row["per_history"]), ("x,y", "-0.05"))

    def test_csv_label_remains_text(self):
        row, = csv.DictReader(io.StringIO(csv_report(aggregate(parse(HEADER + b"a,=1+1,s,u,1,-2\n")))))
        self.assertEqual((row["condition"], row["sum"]), ("'=1+1", "-2"))

    def test_cli_json_hash_and_provenance(self):
        file = ROOT / "examples" / "batches.csv"
        reply = subprocess.run([sys.executable, str(ROOT / "batchscore.py"), str(file), "--format", "json"], check=True, capture_output=True, text=True)
        result = json.loads(reply.stdout)
        self.assertEqual(result["input_sha256"], hashlib.sha256(file.read_bytes()).hexdigest())
        baseline = next(x for x in result["groups"] if x["condition"] == "baseline")
        self.assertEqual(baseline["batch_ids"], ["run-01", "run-02"])

    def test_cli_bad_input_produces_no_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.csv"
            bad.write_bytes(HEADER + b"a,c,s,u,0,1\n")
            reply = subprocess.run([sys.executable, str(ROOT / "batchscore.py"), str(bad)], capture_output=True, text=True)
            self.assertEqual((reply.returncode, reply.stdout), (2, ""))
            self.assertIn("positive integer", reply.stderr)
