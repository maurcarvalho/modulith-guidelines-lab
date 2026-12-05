#!/usr/bin/env python3
"""Assemble data/raw/saleor/metrics.json for saleor/saleor (SHA
5656e26e190fd42a022145591e01edec264ae398, cloned 2026-07-17 from
https://github.com/saleor/saleor.git) from the raw outputs in this directory.

Numbers are read from graph.json, cci.json, cci-per-pr.json,
contract_stability.json, channels.json, and data/screening/saleor.json; the ISI
tally is the one logged in isi-sample.md. Run from the lab root:
    python3 data/raw/saleor/assemble_metrics.py
"""
import json

D = "data/raw/saleor/"
g = json.load(open(D + "graph.json"))
c = json.load(open(D + "cci.json"))
pp = json.load(open(D + "cci-per-pr.json"))
cs = json.load(open(D + "contract_stability.json"))
ch = json.load(open(D + "channels.json"))
sc = json.load(open("data/screening/saleor.json"))
NDG = {"nc": "no-declared-graph"}

ISI = {"contract": 6, "model": 12, "functional": 2, "intrusive": 0}  # isi-sample.md tally
assert sum(ISI.values()) == 20
# per-PR aggregation is the identity when every unit is one commit
assert all(pp[w]["pr_units"] == pp[w]["commits"] for w in pp)
assert pp["n50"]["pr_linkage_share"] >= 0.5

m = {
    "repo": "saleor/saleor",
    "url": sc["url"], "sha": sc["sha"], "clone_date": sc["clone_date"],
    "group": "B",
    "evaluation_set": "held-out replication (analysis/EXTENSION-PLAN.md E1); evaluated 2026-11-18",
    "loc_total": sc["loc_total"], "loc_application": sc["loc_application"],
    "loc_by_language": {"Python": 214892, "HTML": 3123},
    "mechanism_claimed": "Django apps per domain (INSTALLED_APPS), no enforcement claimed",
    "ground_truth_found": True,
    "ground_truth_artifact": "Django INSTALLED_APPS (saleor/settings.py:296-340): declares app identity only, no dependency edges",
    "modules_declared": 27, "modules_detected": 27,
    "module_map_coverage": g["module_map_coverage"],
    "edges_declared": NDG,
    "edges_actual": g["edges_unweighted"],
    "violations": NDG, "violation_rate": NDG, "declared_unused_edges": NDG,
    "cycles": g["cycles"], "largest_cycle_size": g["largest_cycle_size"],
    "median_fan_in": g["median_fan_in"], "median_fan_out": g["median_fan_out"],
    "fan_in_max": g["max_fan_in"], "fan_out_max": g["max_fan_out"],
    "instability_mean": g["instability_mean"],
    "newman_q": g["newman_q"],
    "dependency_attraction": g["dependency_attraction"],
    "complexity_concentration": cs["complexity_concentration_all_nodes"],
    "complexity_concentration_named_only": cs["complexity_concentration_named_only"],
    "complexity_concentration_no_migrations": cs["complexity_concentration_no_migrations"],
    "api_boundary_ratio": {"nc": "no-public-surface-convention"},
    "contract_stability": cs["contract_stability"],
    "isi": {"value": ISI["contract"] / 20, "sample_size": 20, "verified_share": 0.0,
            "levels": ISI, "seed": 20261118, "utility_sites": 3,
            "convention": "shared domain-free utility call passing plain values = contract (analysis/ISI_Classification_Rulebook.md section 4)",
            "pre_convention": {"value": 3 / 20, "sample_size": 20}},
    "god_modules": g["god_modules"],
    "god_modules_note": "rule valid (28 nodes, median fan 8.5); threshold 25.5, max fan 24 on both sides: none flagged",
    "cci": {
        "n50": c["n50"]["cci"], "n200": c["n200"]["cci"], "months12": c["months12"]["cci"],
        "per_pr": pp["n50"]["cci_per_pr"],
        "commits_counted": {"n50": c["n50"]["commits_counted"],
                            "n200": c["n200"]["commits_counted"],
                            "months12": c["months12"]["commits_counted"],
                            "per_pr_units": pp["n50"]["pr_units"]},
        "per_pr_note": "squash convention, PR linkage 1.0 in n50, zero duplicate (#NNNN) suffixes in any window: one commit = one PR, per-PR aggregation is the identity, reported at the n50 window",
        "bot_commits_excluded": c["bot_commits_excluded"],
        "qualifying_commits_total": c["qualifying_commits"],
        "total_nonmerge_commits": c["total_nonmerge_commits"],
        "pr_linkage_share": {w: c[w]["pr_linkage_share"] for w in ("n50", "n200", "months12")},
    },
    "merge_convention": sc["merge_convention"],
    "adoption_json_path": D + "adoption.json",
    "module_map_path": "data/module-maps/saleor.md",
    "commands_path": D + "commands.sh",
    "guarded_violations": 0,
    "guarded_violations_note": "violations are n/c (no declared graph); the three except-ImportError sites in non-test code (core/apps.py, core/tasks.py, plugins/apps.py) guard import_string on settings paths, not static cross-module imports",
    "string_reference_channels": ch["string_reference_channels"],
    "graph_precision": "tool-resolved",
    "graph_profile": {
        "python_files_kept": g["python_files_kept"],
        "mapped_files_on_disk": g["mapped_files_on_disk"],
        "cross_module_import_sites": g["cross_module_import_sites"],
        "modules_outside_the_scc": sorted(set(g["node_list"]) - set(g["cycle_members"][0])),
        "grimp_invisible_files": g["grimp_invisible_files"],
        "grimp_invisible_module_edges_absent_from_graph":
            g["grimp_invisible_module_edges_absent_from_graph"],
        "variant_no_migrations": g["variant_no_migrations"],
    },
    "contract_stability_detail": {k: cs[k] for k in (
        "prev_tag", "curr_tag", "prev_symbols", "curr_symbols", "retained", "proxy")},
    "measurement_minutes": {"map": 0, "graph": 5, "cci": 2, "adoption": 3, "isi": 6, "total": 20},
    "sampled": False, "sampling_criteria": None,
    "tools_used": ["git 2.50.1 (Apple Git-155)", "cloc 2.10 (screening LOC, reused)",
                   "python3.13 3.13.0 (Homebrew)", "grimp 3.15", "networkx 3.6.1",
                   "python3 3.9.4 (git_cci.py and derive_cci_map.py; stdlib, version-insensitive)"],
    "detail_files": {"graph": D + "graph.json", "sites": D + "sites.jsonl",
                     "cci": D + "cci.json", "cci_per_pr": D + "cci-per-pr.json",
                     "cci_map": D + "cci-map.json", "channels": D + "channels.json",
                     "contract_stability": D + "contract_stability.json",
                     "isi": D + "isi-sample.md", "isi_drawn": D + "isi-drawn.json"},
    "verdict": "coupled-monolith",
    "rationale": "The declared Django app partition covers 0.9942 of mapped files, but the grimp graph over it is dense: 293 directed edges over 28 nodes, one strongly connected component of 26 nodes (only auth and schedulers stay out), dependency_attraction 0.8571 (core imported by 24 of 28), newman_q 0.1477 on 2,570 files. Coupling quality matches: ISI 0.30 (6 of 20 contract, 12 model, 2 functional; unverified first pass), and change coupling is above the proposed default in every window (CCI n50 0.34, n200 0.50, 12 months 0.4871). No inter-app edges are declared or checked.",
    "caveats": "No declared dependency graph (INSTALLED_APPS declares identity only): edges_declared, violations, violation_rate, declared_unused_edges are n/c no-declared-graph, as screening recorded. api_boundary_ratio is n/c no-public-surface-convention; complexity_concentration and contract_stability use the path-derived defined-symbol proxy (top-level def/class), tags 3.22.0 to 3.23.0. The frozen map keeps migrations: 1,431 of 2,570 graph files are migrations; the variant without them is in graph_profile (same 26-node component, newman_q 0.1374, attraction unchanged) and complexity_concentration without migrations is 14.2155. The graphql app (697 files, 2,702 of 7,012 surface symbols) is one declared module that mirrors the domain apps internally; it is the importer in 2589 of the 4148 cross-module import sites, drew 12 of the 20 ISI sites, and a feature that touches saleor/<app> and saleor/graphql/<app> counts as a two-module commit, which raises CCI; the sensitivity variant deferred at screening was not computed here. Census: 2,575 files under the frozen globs versus 2,576 in the screening census (saleor/plugins/webhook/conftest.py, which the frozen exclude list drops). grimp does not see 5 mapped files in two directories without __init__.py (saleor/order/migrations/tasks, saleor/webhook/circuit_breaker); their six outbound module edges, resolved by ast, are all already in the graph, so module-level metrics are unaffected and newman_q misses a few file edges. CCI uses a derived map (cci-map.json: test excludes dropped per the map's own note; residual glob saleor/*.py expanded to direct-child files because fnmatch * crosses /). Runtime channels are counted in string_reference_channels and never merged into edges: 46 cross-app string foreign keys, 939 webhook event-name reference sites outside the webhook app, 193 plugin-manager string-method dispatch sites, 151 GraphQL lazy type-path strings, 219 dataloader context keys, 20 beat-schedule task strings; plugin entry points appended to INSTALLED_APPS at runtime are not countable statically. Residual node project (fan 18 in, 6 out; celeryconf and settings) is plumbing, not a designed module. ISI is an unverified LLM first pass (verified_share 0.0); borderline calls are logged in isi-sample.md (published event and error-code vocabularies read as contract: a model reading gives 0.15).",
}
json.dump(m, open(D + "metrics.json", "w"), indent=1)
print("wrote", D + "metrics.json")
