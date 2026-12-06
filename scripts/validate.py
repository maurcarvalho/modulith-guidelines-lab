#!/usr/bin/env python3
"""Validate the study's CSV tables against data/datapackage.json.

Stdlib-only so replicators need nothing beyond Python >= 3.11. The descriptor is
standard Frictionless (tabular-data-package); any compliant tool gives the same
verdict. Checks: header identity and order, required fields, types (string,
integer, number, boolean), enum and pattern and minimum constraints, primary-key
uniqueness, foreign keys, and the cross-field rules stated in DICTIONARY.md.
Exit 1 on any error.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
errors: list[str] = []


def err(resource: str, line: int | None, msg: str) -> None:
    where = f"{resource}:{line}" if line is not None else resource
    errors.append(f"{where}: {msg}")


def coerce(value: str, ftype: str):
    """Return the coerced value, or raise ValueError."""
    if ftype == "string":
        return value
    if ftype == "integer":
        return int(value)
    if ftype == "number":
        return float(value)
    if ftype == "boolean":
        if value in ("true", "false"):
            return value == "true"
        raise ValueError("expected 'true' or 'false'")
    raise ValueError(f"unsupported type {ftype!r}")


def validate_resource(res: dict, missing_values: list[str], tables: dict) -> None:
    name = res["name"]
    path = DATA_DIR / res["path"]
    if not path.exists():
        err(name, None, f"file not found: {path}")
        return

    fields = res["schema"]["fields"]
    declared = [f["name"] for f in fields]
    rows: list[dict] = []

    with path.open(newline="") as fh:
        reader = csv.reader(fh)
        try:
            header = next(reader)
        except StopIteration:
            err(name, 1, "empty file (expected at least a header row)")
            return
        if header != declared:
            err(name, 1, f"header mismatch: expected {declared}, found {header}")
            return
        for lineno, raw in enumerate(reader, start=2):
            if len(raw) != len(declared):
                err(name, lineno, f"expected {len(declared)} cells, found {len(raw)}")
                continue
            row: dict = {}
            for field, cell in zip(fields, raw):
                fname, ftype = field["name"], field.get("type", "string")
                cons = field.get("constraints", {})
                if cell in missing_values:
                    if cons.get("required"):
                        err(name, lineno, f"{fname}: required but missing")
                    row[fname] = None
                    continue
                try:
                    value = coerce(cell, ftype)
                except ValueError as exc:
                    err(name, lineno, f"{fname}: {cell!r} is not a valid {ftype} ({exc})")
                    row[fname] = None
                    continue
                if "enum" in cons and value not in cons["enum"]:
                    err(name, lineno, f"{fname}: {cell!r} not in enum {cons['enum']}")
                if "pattern" in cons and not re.fullmatch(cons["pattern"], cell):
                    err(name, lineno, f"{fname}: {cell!r} does not match {cons['pattern']!r}")
                if "minimum" in cons and value < cons["minimum"]:
                    err(name, lineno, f"{fname}: {value} below minimum {cons['minimum']}")
                row[fname] = value
            row["__line__"] = lineno
            rows.append(row)

    pk = res["schema"].get("primaryKey")
    if pk:
        seen: dict = {}
        for row in rows:
            key = tuple(row.get(k) for k in pk)
            if key in seen:
                err(name, row["__line__"], f"duplicate primary key {key} (first at line {seen[key]})")
            seen[key] = row["__line__"]

    tables[name] = rows


def validate_foreign_keys(pkg: dict, tables: dict) -> None:
    for res in pkg["resources"]:
        for fk in res["schema"].get("foreignKeys", []):
            parent = fk["reference"]["resource"]
            if parent not in tables or res["name"] not in tables:
                continue
            parent_keys = {
                tuple(r.get(f) for f in fk["reference"]["fields"]) for r in tables[parent]
            }
            for row in tables[res["name"]]:
                key = tuple(row.get(f) for f in fk["fields"])
                if any(k is None for k in key):
                    continue
                if key not in parent_keys:
                    err(res["name"], row["__line__"],
                        f"foreign key {key} not found in {parent}.{fk['reference']['fields']}")


def validate_cross_field_rules(tables: dict) -> None:
    """Rules from DICTIONARY.md that a table schema cannot express."""
    for row in tables.get("repos", []):
        if row.get("included") is True and row.get("exclusion_reason") is not None:
            err("repos", row["__line__"], "included=true must have empty exclusion_reason")
        if row.get("included") is False and row.get("exclusion_reason") is None:
            err("repos", row["__line__"], "included=false requires an exclusion_reason")
        if row.get("included") is True and row.get("sha") is None:
            err("repos", row["__line__"], "included=true requires a pinned sha")
    for row in tables.get("study_b_long", []):
        if row.get("computable") is True and row.get("value") is None:
            err("study_b_long", row["__line__"], "computable=true requires a value")
        if row.get("computable") is False and row.get("nc_reason") is None:
            err("study_b_long", row["__line__"], "computable=false requires an nc_reason")
        if row.get("computable") is False and row.get("value") is not None:
            err("study_b_long", row["__line__"], "computable=false must have empty value")
    for row in tables.get("smells_eligibility", []):
        if (row.get("status") == "not-eligible") != (row.get("nc_reason") is not None):
            err("smells_eligibility", row["__line__"],
                "nc_reason is required when status=not-eligible and empty otherwise")


def main() -> int:
    descriptor = DATA_DIR / "datapackage.json"
    pkg = json.loads(descriptor.read_text())
    missing_values = pkg.get("missingValues", [""])
    tables: dict = {}
    for res in pkg["resources"]:
        validate_resource(res, missing_values, tables)
    validate_foreign_keys(pkg, tables)
    validate_cross_field_rules(tables)
    if errors:
        print(f"validate: {len(errors)} error(s)", file=sys.stderr)
        for e in errors:
            print(f"  {e}", file=sys.stderr)
        return 1
    counts = ", ".join(f"{k}={len(v)} rows" for k, v in tables.items())
    print(f"validate: clean ({counts})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
