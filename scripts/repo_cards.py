#!/usr/bin/env python3
"""Generate analysis/repo-cards/<name>.md, one page per corpus repo.

Pure function of data/raw/<name>/{metrics.json,adoption.json} + data/repos.csv.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis" / "repo-cards"
OUT.mkdir(parents=True, exist_ok=True)


def fmt(v):
    if isinstance(v, dict):
        if "nc" in v:
            return f"n/c ({v['nc']})"
        return json.dumps(v)
    if isinstance(v, float):
        return f"{v:.4g}"
    return str(v)


def main() -> None:
    rows = {r["name"]: r for r in csv.DictReader(open(ROOT / "data" / "repos.csv"))
            if r["included"] == "true"}
    made = 0
    for name, row in sorted(rows.items()):
        short = name.split("/")[-1]
        raw = ROOT / "data" / "raw" / short
        if not (raw / "metrics.json").exists():
            # a few repos use owner-qualified or alternate dir names
            cands = [d for d in (ROOT / "data" / "raw").iterdir()
                     if d.is_dir() and (d / "metrics.json").exists()
                     and (short in d.name or d.name in name.replace("/", "-").lower())]
            if len(cands) == 1:
                raw = cands[0]
            else:
                print(f"SKIP {name}: no metrics.json dir found")
                continue
        m = json.loads((raw / "metrics.json").read_text())
        a = {}
        if (raw / "adoption.json").exists():
            a = json.loads((raw / "adoption.json").read_text())

        lines = [f"# {name}", ""]
        lines.append(f"- Group {row['group']} | {row['ecosystem']} | "
                     f"{row['loc']} application LOC | {row['modules']} modules "
                     f"({row['map_method']}) | {row['merge_convention']}")
        lines.append(f"- Pinned SHA: `{row['sha']}`")
        lines += ["", "## Metrics", "", "| Metric | Value |", "|---|---|"]
        for k in ["violations", "violation_rate", "declared_unused_edges", "cycles",
                  "largest_cycle_size", "newman_q", "dependency_attraction",
                  "complexity_concentration", "api_boundary_ratio",
                  "contract_stability", "instability_mean", "module_map_coverage",
                  "graph_precision", "guarded_violations"]:
            if k in m:
                lines.append(f"| {k} | {fmt(m[k])} |")
        cci = m.get("cci", {})
        if isinstance(cci, dict):
            for w in ["n50", "n200", "months12", "per_pr"]:
                if w in cci:
                    lines.append(f"| cci {w} | {fmt(cci[w])} |")
        isi = m.get("isi", {})
        if isinstance(isi, dict) and "value" in isi:
            lines.append(f"| isi | {fmt(isi['value'])} (n={isi.get('sample_size','?')},"
                         f" verified {fmt(isi.get('verified_share', 0))}) |")
        if a:
            lines += ["", "## Adoption (Study A)", ""]
            for k in ["boundary_decl", "boundary_enforcement", "boundary_ci_blocking",
                      "ci_scope", "observability", "observability_module_attributed",
                      "schema_separation", "versioned_contracts", "compensation_logic"]:
                if k in a:
                    lines.append(f"- {k}: {fmt(a[k])}")
        chans = m.get("string_reference_channels", {})
        if chans:
            lines += ["", "## Invisible channels (counted sites)", ""]
            for k, v in chans.items():
                lines.append(f"- {k}: {v}")
        if m.get("verdict"):
            lines += ["", f"## Verdict: {m['verdict']}", "", m.get("rationale", "")]
        lines += ["", f"*Evidence: data/raw/{raw.name}/ ; map: data/module-maps/*",
                  ""]
        (OUT / f"{raw.name}.md").write_text("\n".join(lines))
        made += 1
    print(f"cards written: {made}")


if __name__ == "__main__":
    main()
