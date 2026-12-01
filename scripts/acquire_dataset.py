#!/usr/bin/env python
"""Acquire the QORVEX coding / non-coding dataset from Ensembl REST.

Usage
-----
    python scripts/acquire_dataset.py --per-class 80 --output datasets/processed

The script writes:
    datasets/processed/coding_noncoding_dataset.csv
    datasets/processed/coding_noncoding_dataset.fasta
    datasets/processed/dataset_metadata.json

It never fabricates sequences: every record is retrieved from Ensembl REST and its
biotype is verified through the API before acceptance.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.machine_learning.data.acquire import (  # noqa: E402
    harvest_records,
    validate_dataset,
    write_dataset,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-class", type=int, default=80, help="target records per class")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "datasets" / "processed",
        help="output directory",
    )
    parser.add_argument("--seed", type=int, default=20251201)
    args = parser.parse_args()

    print(f"Harvesting up to {args.per_class} records per class from Ensembl REST ...")
    records, report = harvest_records(output_dir=args.output, per_class=args.per_class, seed=args.seed)

    outputs = write_dataset(records, report, args.output)
    quality = validate_dataset(records)

    print(json.dumps({"acquisition": report.to_dict(), "quality": quality}, indent=2))
    print("\nFiles written:")
    for name, path in outputs.items():
        print(f"  {name}: {path}")

    if not records:
        print("\nERROR: no records were acquired.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
