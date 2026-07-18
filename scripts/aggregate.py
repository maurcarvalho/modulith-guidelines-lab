#!/usr/bin/env python3
"""Aggregate per-repo raw measurements into the derived flat tables.

Pure function of data/repos.csv + data/screening/*.json + data/raw/**:
  data/derived/study_a.csv        one row per included repo, adoption fields flattened
  data/derived/study_b_long.csv   one row per included repo x metric x window
  data/derived/AGGREGATION-NOTES.md   every normalization applied, regenerated each run

Stdlib-only. No judgment is introduced here: nonconforming raw fields are
normalized by the fixed, logged rules below; anything outside those rules is a
hard error (fail loudly rather than guess). Run `python3 scripts/validate.py`
after this script; the Makefile aggregate target does both.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DERIVED = DATA / "derived"

ADOPTION_FIELDS = [
    "boundary_decl", "boundary_enforcement", "boundary_ci_blocking",
    "codeowners_per_module", "lint_budgets_per_module", "schema_separation",
    "versioned_contracts", "compensation_logic", "ci_scope",
    "observability", "observability_module_attributed",
]

ADOPTION_ENUMS = {
    "boundary_decl": {"packwerk", "nx-boundaries", "dep-cruiser", "import-linter",
                      "archunit", "spring-modulith", "eslint-boundaries", "deptrac",
                      "gemspec", "manifest", "csproj", "other", "none"},
    "boundary_enforcement": {"dedicated-tool", "structural", "none"},
    "ci_scope": {"affected-only", "path-filtered", "whole-repo"},
    "observability": {"otel", "prometheus", "statsd", "other", "none"},
}

# Fixed normalization table for out-of-enum raw values. Additions require a
# corresponding entry in the notes rationale below; unknown values are errors.
ENUM_NORMALIZE = {
    ("boundary_decl", "manifest+csproj"): (
        "manifest",
        "composite value; the Manifest.cs feature-dependency declarations are the "
        "mechanism-defining boundary declaration, csproj references are the secondary "
        "compile-time channel (matches the screening row, which records 'manifest')"),
    ("boundary_enforcement", "runtime-shell+compiler"): (
        "structural",
        "composite value; both channels are build/runtime structural enforcement, "
        "no dedicated boundary checker runs (DICTIONARY.md 'structural' definition)"),
}

# study_b_long metric inventory: metric name -> aliases searched in metrics.json
# (top level first, then inside the 'graph' sub-object where the pilot nested them).
WINDOWLESS_METRICS = [
    ("dependency_attraction", ["dependency_attraction"]),
    ("complexity_concentration", ["complexity_concentration"]),
    ("api_boundary_ratio", ["api_boundary_ratio"]),
    ("contract_stability", ["contract_stability"]),
    ("isi", ["isi"]),
    ("violations", ["violations"]),
    ("violation_rate", ["violation_rate"]),
    ("cycles", ["cycles"]),
    ("largest_cycle_size", ["largest_cycle_size"]),
    ("fan_in_max", ["fan_in_max", "max_fan_in"]),
    ("fan_in_median", ["fan_in_median", "median_fan_in"]),
    ("fan_out_max", ["fan_out_max", "max_fan_out"]),
    ("fan_out_median", ["fan_out_median", "median_fan_out"]),
    ("instability_mean", ["instability_mean"]),
    ("newman_q", ["newman_q"]),
]
CCI_WINDOWS = ["n50", "n200", "months12", "per_pr"]

notes: list[str] = []


def note(repo: str, table: str, msg: str) -> None:
    notes.append(f"- **{repo}** ({table}): {msg}")


def die(msg: str) -> None:
    print(f"aggregate: ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def load_corpus():
    """Included repos.csv rows joined to their screening record and raw dir."""
    screening_by_name = {}
    for p in sorted((DATA / "screening").glob("*.json")):
        rec = json.loads(p.read_text())
        screening_by_name[rec["name"]] = (p.stem, rec)
    corpus = []
    with (DATA / "repos.csv").open(newline="") as fh:
        for row in csv.DictReader(fh):
            if row["included"] != "true":
                continue
            if row["name"] not in screening_by_name:
                die(f"included repo {row['name']} has no data/screening/*.json record")
            stem, screening = screening_by_name[row["name"]]
            raw = DATA / "raw" / stem
            for fname in ("metrics.json", "adoption.json"):
                if not (raw / fname).exists():
                    die(f"{row['name']}: missing data/raw/{stem}/{fname}")
            corpus.append({"row": row, "stem": stem, "screening": screening, "raw": raw})
    return corpus


def enforced_flag(stem: str, screening: dict) -> bool:
    """DICTIONARY.md: enforced = boundary_decl != none AND boundary_ci_blocking = true,
    taken from the frozen screening record."""
    decl = screening.get("boundary_decl")
    blocking = screening.get("boundary_ci_blocking")
    return bool(decl and decl != "none" and blocking is True)


# ---------------------------------------------------------------- study A ----

def unwrap_value(repo: str, field: str, v):
    """The pilot wrapped scalars as {'value':..., 'note':..., 'evidence':...}."""
    if isinstance(v, dict) and "value" in v:
        note(repo, "study_a", f"`{field}`: unwrapped object form `{{'value': ...}}` to its scalar "
                              f"`{json.dumps(v['value'])}` (pilot-era field shape)")
        return v["value"]
    return v


def build_study_a(corpus):
    rows = []
    for c in corpus:
        repo, stem = c["row"]["name"], c["stem"]
        a = json.loads((c["raw"] / "adoption.json").read_text())
        out = {"name": repo, "group": c["row"]["group"], "ecosystem": c["row"]["ecosystem"]}

        vals = {}
        for field in ADOPTION_FIELDS:
            v = a.get(field, "__ABSENT__")
            v = unwrap_value(repo, field, v) if v != "__ABSENT__" else v
            vals[field] = v

        # Missing-field defaults (conservative, logged).
        if vals["boundary_enforcement"] == "__ABSENT__":
            if vals["boundary_decl"] == "none":
                vals["boundary_enforcement"] = "none"
                note(repo, "study_a", "`boundary_enforcement` absent; set to `none` because "
                                      "`boundary_decl` is `none` (nothing declared, nothing enforced)")
            else:
                die(f"{repo}: boundary_enforcement absent but boundary_decl != none")
        if vals["lint_budgets_per_module"] == "__ABSENT__":
            vals["lint_budgets_per_module"] = False
            note(repo, "study_a", "`lint_budgets_per_module` absent; set to `false` "
                                  "(conservative: adoption is only recorded on positive evidence)")

        # observability object form {'value': ..., 'module_attributed': ...} (pilot).
        if vals["observability_module_attributed"] == "__ABSENT__":
            raw_obs = a.get("observability")
            if isinstance(raw_obs, dict) and "module_attributed" in raw_obs:
                vals["observability_module_attributed"] = raw_obs["module_attributed"]
                note(repo, "study_a", "`observability_module_attributed` taken from the nested "
                                      "`observability.module_attributed` field (pilot-era shape)")
            else:
                die(f"{repo}: observability_module_attributed absent")
        for field in ADOPTION_FIELDS:
            if vals[field] == "__ABSENT__":
                die(f"{repo}: adoption field {field} absent and no normalization rule applies")

        # Enum coercion via the fixed table.
        for field, allowed in ADOPTION_ENUMS.items():
            v = vals[field]
            if v not in allowed:
                key = (field, v)
                if key in ENUM_NORMALIZE:
                    coerced, why = ENUM_NORMALIZE[key]
                    note(repo, "study_a", f"`{field}`: `{v}` is outside the schema enum; "
                                          f"normalized to `{coerced}` ({why})")
                    vals[field] = coerced
                else:
                    die(f"{repo}: {field}={v!r} outside enum, no normalization rule")

        # Cross-field rules from DICTIONARY.md.
        if vals["boundary_enforcement"] == "none" and vals["boundary_ci_blocking"] is not None:
            note(repo, "study_a", f"`boundary_ci_blocking` was `{json.dumps(vals['boundary_ci_blocking'])}` "
                                  "with `boundary_enforcement=none`; blanked per the schema rule "
                                  "(null when nothing enforces)")
            vals["boundary_ci_blocking"] = None
        if vals["observability"] == "none" and vals["observability_module_attributed"] is not None:
            note(repo, "study_a", f"`observability_module_attributed` was "
                                  f"`{json.dumps(vals['observability_module_attributed'])}` with "
                                  "`observability=none`; blanked per the schema rule")
            vals["observability_module_attributed"] = None

        for field in ADOPTION_FIELDS:
            out[field] = vals[field]
        rows.append(out)
    return rows


# ---------------------------------------------------------------- study B ----

def classify(v):
    """Return (value, computable, nc_reason) for a raw metric cell."""
    if isinstance(v, dict) and "value" in v:
        return classify(v["value"])
    if isinstance(v, dict) and set(v) == {"nc"}:
        return None, False, v["nc"]
    if isinstance(v, bool):
        raise ValueError(f"boolean where number expected: {v!r}")
    if isinstance(v, (int, float)):
        return v, True, None
    raise ValueError(f"unrecognized metric cell shape: {v!r}")


def lookup(m: dict, aliases: list[str]):
    for name in aliases:
        if name in m:
            return m[name]
    g = m.get("graph")
    if isinstance(g, dict):
        for name in aliases:
            if name in g:
                return g[name]
    return None


def fan_max_fallback(repo: str, stem: str, raw_dir: Path, metric: str):
    """Recover a missing fan_*_max mechanically from the repo's own graph detail
    file (data/raw/<stem>/graph.json): max over the per-module degree table, or
    degrees computed from the actual edge list. Deterministic, no judgment."""
    gpath = raw_dir / "graph.json"
    if not gpath.exists():
        return None
    g = json.loads(gpath.read_text())
    key = "fan_in" if metric == "fan_in_max" else "fan_out"
    if isinstance(g.get(key), dict) and g[key]:
        val = max(g[key].values())
        note(repo, "study_b_long", f"`{metric}` absent from metrics.json; computed as max of the "
                                   f"per-module `{key}` table in data/raw/{stem}/graph.json -> {val}")
        return val
    edges = g.get("actual_edges")
    if isinstance(edges, list) and edges and isinstance(edges[0], list):
        idx = 1 if metric == "fan_in_max" else 0
        degree: dict = {}
        for e in edges:
            degree[e[idx]] = degree.get(e[idx], 0) + 1
        val = max(degree.values())
        note(repo, "study_b_long", f"`{metric}` absent from metrics.json; computed from the "
                                   f"`actual_edges` list in data/raw/{stem}/graph.json "
                                   f"({len(edges)} edges) -> {val}")
        return val
    return None


def extract_metric(repo: str, stem: str, raw_dir: Path, m: dict, metric: str, aliases: list[str]):
    v = lookup(m, aliases)
    if v is None:
        if metric in ("fan_in_max", "fan_out_max"):
            v = fan_max_fallback(repo, stem, raw_dir, metric)
        if v is None:
            die(f"{repo}: metric {metric} absent from metrics.json and not recoverable")
    # Pilot shape: max fan recorded as {module_name: degree}.
    if metric in ("fan_in_max", "fan_out_max") and isinstance(v, dict) \
            and v and "nc" not in v and "value" not in v:
        if all(isinstance(x, (int, float)) for x in v.values()):
            val = max(v.values())
            note(repo, "study_b_long", f"`{metric}`: recorded as a `{{module: degree}}` object "
                                       f"`{json.dumps(v)}`; took the degree value -> {val} "
                                       "(pilot-era field shape)")
            v = val
    try:
        return classify(v)
    except ValueError as exc:
        die(f"{repo}: {metric}: {exc}")


def build_study_b(corpus):
    rows = []
    for c in corpus:
        repo, stem = c["row"]["name"], c["stem"]
        m = json.loads((c["raw"] / "metrics.json").read_text())
        base = {
            "name": repo,
            "group": c["row"]["group"],
            "ecosystem": c["row"]["ecosystem"],
            "enforced": enforced_flag(stem, c["screening"]),
        }
        cci = m.get("cci")
        if not isinstance(cci, dict):
            die(f"{repo}: cci object absent from metrics.json")
        for w in CCI_WINDOWS:
            if w not in cci:
                die(f"{repo}: cci.{w} absent from metrics.json")
            value, computable, nc = classify(cci[w])
            rows.append({**base, "metric": "cci", "window": w,
                         "value": value, "computable": computable, "nc_reason": nc})
        for metric, aliases in WINDOWLESS_METRICS:
            value, computable, nc = extract_metric(repo, stem, c["raw"], m, metric, aliases)
            rows.append({**base, "metric": metric, "window": None,
                         "value": value, "computable": computable, "nc_reason": nc})
    return rows


# ------------------------------------------------------------------ output ---

def fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(v)
    return str(v)


def write_csv(path: Path, header: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for r in rows:
            w.writerow([fmt(r.get(h)) for h in header])


def write_notes(corpus) -> None:
    lines = [
        "# Aggregation Notes",
        "",
        "Regenerated by `scripts/aggregate.py` on every run; do not edit by hand.",
        "Every normalization applied while flattening `data/raw/**` into",
        "`data/derived/study_a.csv` and `data/derived/study_b_long.csv` is listed here.",
        "Rules live in `scripts/aggregate.py`; anything outside them aborts the run.",
        "",
        f"Corpus: {len(corpus)} included repos from `data/repos.csv`; `enforced` is",
        "derived from the frozen screening records (`data/screening/<repo>.json`:",
        "`boundary_decl != none` AND `boundary_ci_blocking = true`).",
        "",
        "## Normalizations applied",
        "",
    ]
    lines += notes if notes else ["- none"]
    lines.append("")
    (DERIVED / "AGGREGATION-NOTES.md").write_text("\n".join(lines))


def main() -> int:
    corpus = load_corpus()
    study_a = build_study_a(corpus)
    study_b = build_study_b(corpus)
    DERIVED.mkdir(parents=True, exist_ok=True)
    write_csv(DERIVED / "study_a.csv",
              ["name", "group", "ecosystem"] + ADOPTION_FIELDS, study_a)
    write_csv(DERIVED / "study_b_long.csv",
              ["name", "group", "ecosystem", "enforced", "metric", "window",
               "value", "computable", "nc_reason"], study_b)
    write_notes(corpus)
    n_nc = sum(1 for r in study_b if not r["computable"])
    print(f"aggregate: {len(study_a)} study_a rows, {len(study_b)} study_b_long rows "
          f"({n_nc} n/c), {len(notes)} normalizations logged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
