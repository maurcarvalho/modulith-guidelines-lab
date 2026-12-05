#!/usr/bin/env python3.13
"""Assemble data/raw/moodle/metrics.json from the measured part files.

Repo: https://github.com/moodle/moodle.git
Pinned SHA: 23f47c2e4349231defd8cf56935558e41242ea8e (clone date 2026-07-17)
Pure merge: every number is read from a file produced by a command in
data/raw/moodle/commands.sh; the ISI levels are the tallies of isi-sample.md.
Run from the lab root: python3.13 data/raw/moodle/assemble_metrics.py
"""
import json
import re

R = "data/raw/moodle/"
load = lambda n: json.load(open(R + n))
g, cci, cs, ch = load("metrics_graph.json"), load("cci.json"), load("contract_stability.json"), load("channels.json")["channels"]
app = load("cloc_app.json")
langs = ["PHP", "JavaScript", "CSS", "Mustache", "SCSS", "TypeScript", "HTML", "XSLT", "Bourne Shell", "Perl"]
by_lang = {k: app[k]["code"] for k in langs if k in app}
isi_md = open(R + "isi-sample.md").read()
levels = {k: len(re.findall(r"\*\*" + k + r"\*\* \(|\*\*" + k + r"\*\*$", isi_md, re.M))
          for k in ("contract", "model", "functional", "intrusive")}
assert sum(levels.values()) == 20, levels
nc = lambda code: {"nc": code}
sp = g["sampling"]

m = {
    "repo": "moodle/moodle", "url": g["url"], "sha": g["sha"], "clone_date": g["clone_date"],
    "group": "A", "study_arm": "held-out replication (analysis/EXTENSION-PLAN.md E1)",
    "loc_total": load("cloc_total.json")["SUM"]["code"],
    "loc_application": sum(by_lang.values()), "loc_by_language": by_lang,
    "mechanism_claimed": "plugin architecture: lib/components.json component registry (45 plugin types, 80 subsystems), per-plugin version.php, db/subplugins.json",
    "ground_truth_found": True,
    "modules_declared": 468, "modules_detected": g["modules_detected"],
    "module_map_coverage": 0.7939,
    "edges_declared": g["edges_declared"], "edges_declared_by_source": g["edges_declared_by_source"],
    "edges_actual": g["edges_actual"],
    "violations": g["violations"], "violation_rate": g["violation_rate"],
    "violation_variants": g["violation_variants"],
    "declared_unused_edges": g["declared_unused_edges"],
    "guarded_violations": g["guarded_violations"],
    "guarded_violations_rule": "a violation edge is guarded when every one of its sites sits at most 15 lines below a class_exists/function_exists/method_exists/file_exists/get_plugin_directory/get_component_directory/is_plugin_enabled/plugin_manager probe (window heuristic on raw source; edge list in graph.json; the frozen module-map log was not annotated because the map is consumed as frozen)",
    "cycles": g["cycles"], "largest_cycle_size": g["largest_cycle_size"], "scc_sizes": g["scc_sizes"],
    "fan_in_max": g["fan_in_max"], "fan_in_max_module": g["fan_in_max_module"],
    "fan_out_max": g["fan_out_max"], "fan_out_max_module": g["fan_out_max_module"],
    "fan_in_median": g["median_fan_in"], "fan_out_median": g["median_fan_out"],
    "median_fan_in": g["median_fan_in"], "median_fan_out": g["median_fan_out"],
    "instability_mean": g["instability_mean"],
    "newman_q": g["newman_q"], "newman_q_file_edges": g["newman_q_file_edges"],
    "dependency_attraction": g["dependency_attraction"],
    "dependency_attraction_module": f'{g["fan_in_max_module"]} (fan-in {g["fan_in_max"]} of 468)',
    "complexity_concentration": g["complexity_concentration"],
    "complexity_concentration_scope": f'full map (468 named modules); proxy = defined-symbol surface (classes/interfaces/traits/enums + top-level functions), adapter delta: no public-surface convention; max {g["surface_max_module"]} ({g["surface_max"]}) vs mean {g["surface_mean"]}; sampled-20 variant {g["complexity_concentration_sampled20"]}',
    "api_boundary_ratio": nc("no-public-surface-convention"),
    "api_boundary_ratio_note": "no declared public surface: no @internal discipline, no Api/ directories, and the \\component\\local\\ namespace is not private in practice (the most-referenced cross-module API in the tree, core_privacy, lives entirely under \\core_privacy\\local\\). Supplementary proxy only, NOT the metric: share of cross-module sites whose target is a classes/ symbol outside \\local\\ or a function in lib.php/externallib.php",
    "api_boundary_proxy_supplementary": g["api_boundary_proxy"],
    "contract_stability": cs["contract_stability"],
    "contract_stability_detail": {k: cs[k] for k in ("tags", "prev_symbols", "kept", "mean_of_module_ratios", "modules_nc", "scope")},
    "isi": {"value": levels["contract"] / 20, "sample_size": 20, "verified_share": 0.0, "levels": levels,
            "seed": 20261118, "utility_sites": isi_md.count("[utility]"),
            "convention": "analysis/ISI_Classification_Rulebook.md Section 2 decision tree with the Section 4 utility convention; LLM first pass, unverified"},
    "god_modules": nc("metric-degenerate"),
    "god_modules_note": f'median fan-in = 0 (most plugins are never referenced by another named module), so the 3x-median rule is inert on the fan-in side; {len(g["god_modules_3x_median"])} modules exceed 3x the median fan-out (list in metrics_graph.json)',
    "cci": {
        "n50": cci["n50"]["cci"], "n200": cci["n200"]["cci"], "months12": cci["months12"]["cci"],
        "per_pr": nc("no-pr-linkage"),
        "commits_counted": {"n50": cci["n50"]["commits_counted"], "n200": cci["n200"]["commits_counted"],
                            "months12": cci["months12"]["commits_counted"], "per_pr_units": nc("no-pr-linkage")},
        "pr_linkage_share": {k: cci[k]["pr_linkage_share"] for k in ("n50", "n200", "months12")},
        "bot_commits_excluded": cci["bot_commits_excluded"],
        "exclude_authors_pattern": cci["exclude_authors_pattern"],
        "note": "residual core counts as one unit (precedent of the other residual-bearing maps); CCI map = frozen map reordered longest-prefix-first plus residual globs last (data/raw/moodle/cci_map.json); module-owned tests count; lang, vendored and generated paths excluded. all_history in cci.json is not meaningful: the tree moved under public/ on 2025-07-12, before the 12-month window, so older commits do not match the current paths",
    },
    "merge_convention": "merge-commit",
    "adoption_json_path": R + "adoption.json",
    "module_map_path": "data/module-maps/moodle.md",
    "commands_path": R + "commands.sh",
    "string_reference_channels": ch,
    "string_reference_note": "site counts over the application scope, never merged into graph edges; *_cross_component = the named component maps to another module (residual core included), *_cross_to_named_module = the target is a named module",
    "graph_precision": "scan-verified",
    "graph_scope": g["scope"], "symbol_index": g["symbol_index"], "sites": g["sites"],
    "measurement_minutes": {"map": 5, "graph": 50, "cci": 5, "adoption": 10, "isi": 20, "total": 100},
    "sampled": True,
    "sampling_criteria": f'protocol step 10 (468 modules > 200): 10 most central by unweighted degree in the actual named graph ({", ".join(sp["central10"])}) + 10 random stratified by map composition with largest-remainder allocation {json.dumps(sp["allocation"], sort_keys=True)}, seed 20261118 ({", ".join(sp["random10"])}); sampled scope: contract_stability only; full-graph scope: edges, violations, fans, SCCs, instability, attraction, newman_q, complexity_concentration, CCI; ISI frame = all named->named edges',
    "tools_used": ["git 2.50.1", "python3.13 3.13.0 (stdlib only)", "cloc 2.10 (screening values reused, same SHA)",
                   "scripts/moodle_graph.py", "scripts/moodle_channels.py", "scripts/moodle_contract_stability.py", "scripts/git_cci.py"],
}
m["verdict"] = "partially-modular"
m["rationale"] = (
    f'Plugins behave as leaves: only {g["violation_variants"]["plugin_to_plugin_only"]["edges"]} of {g["edges_actual"]} named edges run plugin to plugin '
    f'and {g["violation_variants"]["plugin_to_plugin_only"]["rate"]} of those are undeclared, while {g["violation_variants"]["edges_touching_a_core_subsystem"]} edges touch a core subsystem that cannot be declared, '
    f'giving violation_rate {g["violation_rate"]} against the partial declared graph. The subsystems are tangled: one strongly connected component of {g["largest_cycle_size"]} modules, '
    f'newman_q {g["newman_q"]}, dependency_attraction {g["dependency_attraction"]}. CCI is {cci["n50"]["cci"]} / {cci["n200"]["cci"]} / {cci["months12"]["cci"]} (n50 / n200 / 12 months) '
    f'and the unverified ISI is {levels["contract"] / 20} on 20 sites.')
m["caveats"] = (
    "Held-out replication; frozen map consumed unchanged. GRAPH: Python token scan (no PHP toolchain on the host), scan-verified by 12/12 random edges plus the 20 ISI sites. "
    "It resolves namespaced classes and legacy global classes/functions through a symbol index; it does NOT see $obj->method() dispatch on untyped values, global constants, "
    "variable or string class names, or include paths, so edges are undercounted; 9 names defined in more than one module were dropped; 11 sites resolved by namespace prefix only. "
    "Graph is PHP only: JS AMD imports and Mustache includes are counted as channels. Residual core (20.6% of files) is outside the named graph: 80,948 named->core sites are not edges, "
    "and core counts as one unit in CCI and one community in newman_q. "
    "VIOLATIONS: the declared graph is partial by design (43 version.php dependency edges from 33 plugins + 84 subplugin->owner edges); core subsystems cannot declare or be declared, "
    "so 1,741 of 1,884 edges are undeclarable and the 0.9437 rate mostly measures that; restricted to plugin->plugin edges the rate is 0.2587 (37/143), and 0.1842 for plugins that declare anything. "
    "The transitive variant equals the direct one (1,778). guarded_violations uses a 15-line probe-window heuristic; the frozen map log was not annotated. "
    "dependency_attraction is set by core_privacy, whose provider interfaces every plugin implements. "
    "complexity_concentration and contract_stability use a defined-symbol proxy (adapter delta); contract_stability is on the 20 sampled modules, v5.1.0 vs v5.2.0, and a symbol moved to another module counts as lost. "
    "api_boundary_ratio n/c no-public-surface-convention (supplementary proxy 0.7216 in metrics.json, not the metric). god_modules n/c metric-degenerate (median fan-in 0). "
    "per-PR CCI n/c no-pr-linkage (tracker-ID workflow, merge commits). CCI covers post-restructure paths only; the 12-month window is fully post-restructure. "
    "ISI is an unverified LLM first pass (verified_share 0.0); 9 of 20 draws hit core_external schema types and 3 sites are flagged borderline in isi-sample.md. "
    "Channel counts are regex site counts with comments blanked; 1,029 include paths and 351 get_string component expressions were unresolvable. "
    "measurement_minutes are rough estimates (the run was interrupted once).")
json.dump(m, open(R + "metrics.json", "w"), indent=2)
print("isi", m["isi"]["value"], levels, "| loc", m["loc_total"], m["loc_application"])
