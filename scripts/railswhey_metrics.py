#!/usr/bin/env python3
"""Assemble per-stage metrics.json, the ISI sample logs, and the series table
for railswhey/app (group D, supplementary staged reference).

Inputs (all under data/raw/railswhey-app/): stages.txt, <stage>/graph.json,
<stage>/cloc-full.json, <stage>/cloc-app.json, <stage>/isi-drawn.json (where
drawn), isi-classified.json, annotations.json. No judgment is introduced here:
classifications and hand-recorded constants come from the two JSON side files.

Usage (from the lab root): python3.13 scripts/railswhey_metrics.py
Writes <stage>/metrics.json (28), <stage>/isi-sample.md (classified stages),
series.json, series-table.md.
"""
import json
import statistics

RAW = "data/raw/railswhey-app"
ann = json.load(open(f"{RAW}/annotations.json"))
isi_cls = json.load(open(f"{RAW}/isi-classified.json"))
stages = [l.split() for l in open(f"{RAW}/stages.txt")]


def nc(code):
    return {"nc": code}


def val(x, code):
    return nc(code) if x is None else x


series = []
for branch, sha, commit_date in stages:
    code = branch.split("-")[0]
    g = json.load(open(f"{RAW}/{code}/graph.json"))
    full = json.load(open(f"{RAW}/{code}/cloc-full.json"))
    app = json.load(open(f"{RAW}/{code}/cloc-app.json"))
    header = f"railswhey/app#{code}"
    q = g["qualifies"]
    deg = "metric-degenerate"

    isi = nc("timeboxed-out") if q else nc(deg)
    if code in isi_cls:
        drawn = json.load(open(f"{RAW}/{code}/isi-drawn.json"))
        cls = isi_cls[code]
        levels = [cls[str(i)][0] for i in range(1, len(drawn["drawn"]) + 1)]
        isi = {"value": round(levels.count("contract") / len(levels), 4),
               "sample_size": len(levels), "verified_share": 0.0,
               "levels": {l: levels.count(l) for l in ("contract", "model", "functional", "intrusive")}}
        md = [f"# ISI sample: railswhey/app, stage {code}", "",
              f"- Clone URL: {ann['url']}", f"- Pinned SHA: {sha} (branch `{branch}`)",
              f"- Clone date: {ann['clone_date']}", "- Group: D (supplementary staged reference)",
              "- Design: fixed two-stage (protocol step 9). Module pair drawn with probability",
              "  proportional to its remaining cross-module reference-site count, then one",
              "  uniform-random site within the pair, without replacement; seed 42; pool =",
              f"  {drawn['pool_sites']} sites between named modules (residual excluded);",
              f"  {len(levels)} drawn. Command: `python3.13 scripts/railswhey_isi.py {code}`.",
              "- Pair weights: " + ", ".join(f"{k} {v}" for k, v in sorted(drawn["pool_pairs"].items())),
              "- Classification: four integration-strength levels per",
              "  analysis/ISI_Classification_Rulebook.md, assisted first pass, every snippet",
              "  read in full; researcher verification pending (verified_share 0.0).",
              "- Judgment rules logged:"]
        md += [f"  - {r}" for r in isi_cls["judgment_rules"]]
        md += ["", f"Result: contract {isi['levels']['contract']}, model {isi['levels']['model']}, "
               f"functional {isi['levels']['functional']}, intrusive {isi['levels']['intrusive']}; "
               f"ISI = {isi['value']}.", "", "## Sites", ""]
        for i, s in enumerate(drawn["drawn"], 1):
            lvl, why = cls[str(i)]
            md += [f"### {i}. {s['pair'].replace('->', ' -> ')}: {lvl}",
                   f"`{s['file']}:{s['line']}` (reference `{s['ref']}`, defined in `{s['target_file']}`)",
                   "```ruby", s["context"], "```", f"{why[0].upper()}{why[1:]}: **{lvl}**.", ""]
        open(f"{RAW}/{code}/isi-sample.md", "w").write("\n".join(md))

    ch = dict(g.get("string_reference_channels") or {"schema_foreign_keys": g["schema_foreign_keys"]})
    if q:
        ch["config_guarded_engine_refs"] = ann["config_guarded_engine_refs"].get(code, 0)
    if not q:
        verdict = "coupled-monolith"
        rationale = ("No namespace directory exists at this stage: zero named modules, no module map, "
                     "so no module-level metric is defined. Factual description of a pre-modular stage "
                     "of a designed gradient, not an instrument reading.")
    elif not g["declared"]:
        verdict = "partially-modular"
        rationale = (f"{len(g['named'])} named modules by namespace, coverage {g['module_map_coverage']}, "
                     f"{g['edges_actual_count']} module edges, {g['cycles']} cycle(s), "
                     f"{g['domain_cross_edge_count']} edges among domain namespaces "
                     f"({g['domain_cross_sites']} sites); no boundary is declared at this stage.")
    else:
        verdict = "modular"
        rationale = (f"0 violations of the documented prohibitions over {g['edges_actual_count']} module edges, "
                     f"0 edges among the three bounded contexts, {g['cycles']} cycle(s)"
                     + (" (through the unnamespaced residual, not between named modules)" if g["cycles"] else "")
                     + ". The low ISI where sampled reflects the reference's framework-native design "
                     "(persisted domain classes are the interface), an instrument-convention finding "
                     "recorded in analysis/CALIBRATION.md, not evidence against the reference.")
    minutes = ann["measurement_minutes_series"] if code == "7D" else \
        {"map": 0, "graph": 0, "cci": 0, "adoption": 0, "isi": 0, "total": 0}

    m = {
        "repo": header, "url": ann["url"], "sha": sha, "clone_date": ann["clone_date"], "group": "D",
        "stage_branch": branch,
        "loc_total": full["SUM"]["code"], "loc_application": app["SUM"]["code"],
        "loc_by_language": {k: v["code"] for k, v in app.items() if k not in ("header", "SUM")},
        "mechanism_claimed": ann["mechanism_claimed"],
        "ground_truth_found": bool(q and g["declared"]),
        "modules_declared": len(g["named"]) if q and g["declared"] else (nc("no-declared-graph") if q else nc(deg)),
        "modules_detected": g["named_modules"],
        "module_map_coverage": g["module_map_coverage"],
        "edges_declared": (g["edges_declared"] if g["declared"] else nc("no-declared-graph")) if q else nc(deg),
        "edges_actual": g["edges_actual_count"] if q else nc(deg),
        "violations": (g["violations"] if g["declared"] else nc("no-declared-graph")) if q else nc(deg),
        "violation_rate": (g["violation_rate"] if g["declared"] else nc("no-declared-graph")) if q else nc(deg),
        "violation_edges": (g["violation_edges"] if g["declared"] else []) if q else [],
        "declared_unused_edges": (g["declared_unused_edges"] if g["declared"] else nc("no-declared-graph")) if q else nc(deg),
        "cycles": g["cycles"] if q else nc(deg),
        "largest_cycle_size": g["largest_cycle_size"] if q else nc(deg),
        "median_fan_in": g["median_fan_in"] if q else nc(deg),
        "median_fan_out": g["median_fan_out"] if q else nc(deg),
        "fan_in_max": g["fan_in_max"] if q else nc(deg),
        "fan_out_max": g["fan_out_max"] if q else nc(deg),
        "instability_mean": val(g["instability_mean"], deg) if q else nc(deg),
        "newman_q": val(g["newman_q"], deg) if q else nc(deg),
        "newman_q_named_only": val(g["newman_q_named_only"], deg) if q else nc(deg),
        "dependency_attraction": g["dependency_attraction"] if q else nc(deg),
        "complexity_concentration": val(g["complexity_concentration"], deg) if q else nc(deg),
        "api_boundary_ratio": nc("no-public-surface-convention"),
        "contract_stability": nc("no-release-tags"),
        "isi": isi,
        "god_modules": nc(deg),
        "cci": {k: nc("insufficient-history") for k in ("n50", "n200", "months12", "per_pr")}
        | {"commits_counted": {"n50": 0, "n200": 0, "months12": 0, "per_pr_units": 0}},
        "merge_convention": None,
        "adoption_json_path": f"{RAW}/7D/adoption.json" if code == "7D" else None,
        "module_map_path": "data/module-maps/railswhey-app.md",
        "module_map_json_path": f"data/module-maps/railswhey-app-{code}.json",
        "commands_path": f"{RAW}/commands.sh",
        "guarded_violations": 0,
        "string_reference_channels": ch,
        "domain_cross_edges": g["domain_cross_edge_count"] if q else nc(deg),
        "domain_cross_sites": g["domain_cross_sites"] if q else nc(deg),
        "cross_module_site_share": val(g["cross_module_site_share"], deg) if q else nc(deg),
        "graph_precision": "scan-verified" if q else None,
        "measurement_minutes": minutes,
        "sampled": False, "sampling_criteria": None,
        "tools_used": ann["tools_used"],
        "verdict": verdict, "rationale": rationale,
        "caveats": ("Group D supplementary staged reference: one application at 28 designed stages, one commit per "
                    "branch, so CCI is n/c insufficient-history; no tags, so contract stability is n/c; no "
                    "public-surface convention, so API boundary ratio is n/c. Graph is a constant-reference scan "
                    "with Zeitwerk path resolution and line-level lexical nesting (scan-verified by spot checks and "
                    "an independent grep at 7D), not an autoloader run; metaprogramming, superclass-chain constant "
                    "lookup, and template references are invisible. Templates are outside the map. The declaration "
                    "is documentary and prohibition-style: edges_declared is the permitted-pair envelope. "
                    "violation_rate uses all actual edges as denominator; edges involving the unnamespaced residual "
                    "cannot violate (nothing is declared about it). god_modules is metric-degenerate below 8 "
                    "modules. ISI was classified at stages 6G and 7D only (timeboxed-out elsewhere). Series effort "
                    "minutes are recorded once, on stage 7D."),
    }
    json.dump(m, open(f"{RAW}/{code}/metrics.json", "w"), indent=2)
    open(f"{RAW}/{code}/metrics.json", "a").write("\n")
    series.append({"stage": code, "branch": branch, "sha": sha, "loc_application": m["loc_application"],
                   **{k: m[k] for k in ("modules_detected", "module_map_coverage", "edges_actual", "violations",
                                        "violation_rate", "cycles", "newman_q", "newman_q_named_only",
                                        "instability_mean", "dependency_attraction", "complexity_concentration",
                                        "domain_cross_edges", "domain_cross_sites", "cross_module_site_share")},
                   "class_name_cross_module": ch.get("class_name_assoc_cross_module"),
                   "schema_foreign_keys": ch["schema_foreign_keys"],
                   "isi": isi.get("value", isi)})

json.dump(series, open(f"{RAW}/series.json", "w"), indent=1)
open(f"{RAW}/series.json", "a").write("\n")


def cell(x):
    if isinstance(x, dict):
        return "n/c"
    return "n/c" if x is None else str(x)


cols = [("stage", "Stage"), ("loc_application", "LOC app"), ("modules_detected", "Named modules"),
        ("module_map_coverage", "Coverage"), ("edges_actual", "Edges"), ("violations", "Violations"),
        ("violation_rate", "Violation rate"), ("cycles", "Cycles"), ("newman_q", "Newman Q"),
        ("instability_mean", "Instability"), ("dependency_attraction", "Attraction"),
        ("domain_cross_edges", "Domain edges"), ("domain_cross_sites", "Domain sites"),
        ("class_name_cross_module", "class_name cross"), ("schema_foreign_keys", "Schema FKs"), ("isi", "ISI")]
lines = ["| " + " | ".join(h for _, h in cols) + " |", "|" + "---|" * len(cols)]
for s in series:
    lines.append("| " + " | ".join(cell(s[k]) for k, _ in cols) + " |")
open(f"{RAW}/series-table.md", "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
qs = [s for s in series if not isinstance(s["newman_q"], dict)]
print("median Q", statistics.median(s["newman_q"] for s in qs))
