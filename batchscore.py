from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

VERSION = "0.1.0"
FIELDS = ("batch", "condition", "scorer", "unit", "histories", "sum")
OUTPUT = ("condition", "scorer", "unit", "batches", "histories", "sum", "per_history")


def parse(payload: bytes):
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig"), newline=""), strict=True)
    if tuple(reader.fieldnames or ()) != FIELDS:
        raise ValueError("expected header: " + ",".join(FIELDS))
    seen = set()
    groups = defaultdict(list)
    for rec in reader:
        line = reader.line_num
        if None in rec or any(v is None or not v.strip() for v in rec.values()):
            raise ValueError(f"line {line}: missing or extra fields")
        batch, condition, scorer, unit, n, value = (rec[k].strip() for k in FIELDS)
        key = (condition, scorer, unit)
        identity = (condition, scorer, batch)
        if identity in seen:
            raise ValueError(f"line {line}: duplicate batch for {condition}/{scorer}: {batch}")
        seen.add(identity)
        if not re.fullmatch(r"[0-9]{1,18}", n) or int(n) < 1:
            raise ValueError(f"line {line}: histories must be a positive integer (max 18 digits)")
        if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?", value):
            raise ValueError(f"line {line}: sum must be a finite decimal")
        total = Decimal(value)
        if len(total.as_tuple().digits) > 40 or abs(total.as_tuple().exponent) > 100:
            raise ValueError(f"line {line}: sum exceeds supported range")
        groups[key].append((batch, int(n), total))
    if not groups:
        raise ValueError("no data rows")
    return groups


def aggregate(groups):
    rows = []
    for (condition, scorer, unit), runs in sorted(groups.items()):
        n = sum(run[1] for run in runs)
        with localcontext() as ctx:
            ctx.prec = 256
            total = sum((run[2] for run in runs), Decimal(0))
            with localcontext() as display:
                display.prec = 18
                rate = total / n
        rows.append(dict(zip(OUTPUT, (condition, scorer, unit, len(runs), n, str(total), str(rate)))))
    return rows


def csv_report(rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, OUTPUT, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        row = row.copy()
        # Treat spreadsheet formulas as text; numeric result fields are untouched.
        for key in ("condition", "scorer", "unit"):
            if row[key].startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
                row[key] = "'" + row[key]
        writer.writerow(row)
    return out.getvalue()


def main(argv=None):
    p = argparse.ArgumentParser(description="Combine independent, normalized Monte Carlo batch totals.")
    p.add_argument("--version", action="version", version=VERSION)
    p.add_argument("input", type=Path, help="UTF-8 normalized CSV; see README")
    p.add_argument("--format", choices=("csv", "json"), default="csv")
    a = p.parse_args(argv)
    try:
        data = a.input.read_bytes()
        groups = parse(data)
        rows = aggregate(groups)
        if a.format == "json":
            report = {
                "tool_version": VERSION,
                "input_sha256": hashlib.sha256(data).hexdigest(),
                "groups": [
                    {**row, "batch_ids": sorted(run[0] for run in groups[
                        row["condition"], row["scorer"], row["unit"]
                    ])} for row in rows
                ],
            }
            sys.stdout.write(json.dumps(report, ensure_ascii=True, indent=2) + "\n")
        else:
            sys.stdout.write(csv_report(rows))
    except (OSError, ValueError, csv.Error, InvalidOperation) as exc:
        print(f"batchscore: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
