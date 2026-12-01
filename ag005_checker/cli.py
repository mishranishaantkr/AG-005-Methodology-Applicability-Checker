"""Command line interface: """


from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from .engine import assess
from .export import export_all, summary_text
from .models import FarmInput, InputValidationError
from .parameters import EmissionFactorTable

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _load_farms(path: str):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict) and "farms" in data:
        data = data["farms"]
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise SystemExit("Input must be a farm object, a list of farms, or {'farms': [...]}")
    return data


def cmd_check(args) -> int:
    table = EmissionFactorTable.load(args.ef_table)
    results, bad = [], 0
    for i, raw in enumerate(_load_farms(args.input)):
        try:
            farm = FarmInput.from_dict(raw)
        except InputValidationError as exc:
            bad += 1
            label = raw.get("farm_id", f"#{i + 1}") if isinstance(raw, dict) else f"#{i + 1}"
            print(f"INVALID INPUT for farm {label}:", file=sys.stderr)
            for e in exc.errors:
                print(f"  - {e}", file=sys.stderr)
            continue
        res = assess(farm, table, price_jpy_per_t=args.price)
        results.append(res)
        print(summary_text(res))
        print("-" * 78)
    if results:
        for p in export_all(results, args.out):
            print(f"wrote {p}")
    if not table.is_verified:
        print("NOTE: using PLACEHOLDER emission factors (see README) - estimates are illustrative.",
              file=sys.stderr)
    return 2 if bad else 0


def cmd_demo(args) -> int:
    args.input = str(EXAMPLES / "farms_demo.json")
    return cmd_check(args)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ag005_checker", description="AG-005 Methodology Applicability Checker")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn, hlp in (("check", cmd_check, "check farms from a JSON file"),
                          ("demo", cmd_demo, "run the bundled demo farms")):
        sp = sub.add_parser(name, help=hlp)
        if name == "check":
            sp.add_argument("input", help="JSON file: one farm, a list, or {'farms': [...]}")
        sp.add_argument("--out", default="ag005_output", help="output directory (default: ag005_output)")
        sp.add_argument("--price", type=float, default=None, help="credit price in JPY per tCO2e (optional)")
        sp.add_argument("--ef-table", default=None, help="emission-factor JSON (default: bundled placeholder)")
        sp.set_defaults(func=fn)
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
