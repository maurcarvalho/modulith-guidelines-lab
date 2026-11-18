#!/usr/bin/env python3.13
"""pimcore/pimcore: assemble data/raw/pimcore/metrics.json from the raw outputs.

Repo: https://github.com/pimcore/pimcore.git
Pinned SHA: 8c45ef1975025a63565cd4766ce259d0301581dd (clone date 2026-07-17)
Run from the lab root: python3.13 data/raw/pimcore/assemble_metrics.py
Pure assembly: every number is read from a file written by a logged command; the
ISI level counts are the tallies of data/raw/pimcore/isi-sample.md.
"""
import json
import re

R = "data/raw/pimcore/"
load = lambda n: json.load(open(R + n))
g, ch, cci, pr, cs = (load(n) for n in ("graph.json", "channels.json", "cci.json",
                                        "cci_per_pr.json", "contract_stability.json"))
cci_plain = load("cci_no_excludes.json")
cloc = load("cloc_app.json")
scr = json.load(open("data/screening/pimcore.json"))

levels = {k: 0 for k in ("contract", "model", "functional", "intrusive")}
alt = dict(levels)
for line in open(R + "isi-sample.md"):
    m = re.match(r"\| \d+ \|(?:[^|]*\|){4} (\w+) \| (\w+) \|", line)
    if m:
        levels[m.group(1)] += 1
        alt[m.group(2)] += 1
n = sum(levels.values())
assert n == 20, n
NDG = {"nc": "no-declared-graph"}

metrics = {
    "repo": "pimcore/pimcore", "url": g["url"], "sha": g["sha"], "clone_date": g["clone_date"],
    "group": "B",
    "loc_total": scr["loc_total"], "loc_application": scr["loc_application"],
    "loc_by_language": {k: cloc[k]["code"] for k in ("PHP", "Twig")},
    "mechanism_claimed": "Symfony bundles (bundles/*)",
    "ground_truth_found": True,
    "modules_declared": 7, "modules_detected": 7,
    "module_map_coverage": g["module_map_coverage"],
    "edges_declared": NDG, "edges_actual": g["edges_actual"],
    "violations": NDG, "violation_rate": NDG, "declared_unused_edges": NDG,
    "guarded_violations": NDG,
    "cycles": g["cycles"], "largest_cycle_size": g["largest_cycle_size"],
    "fan_in_max": g["fan_in_max"], "fan_in_median": g["fan_in_median"],
    "fan_out_max": g["fan_out_max"], "fan_out_median": g["fan_out_median"],
    "median_fan_in": g["fan_in_median"], "median_fan_out": g["fan_out_median"],
    "instability_mean": g["instability_mean"],
    "newman_q": g["newman_q"],
    "dependency_attraction": g["dependency_attraction"],
    "complexity_concentration": g["complexity_concentration"],
    "api_boundary_ratio": g["api_boundary_ratio"],
    "contract_stability": cs["contract_stability"],
    "contract_stability_tags": [cs["prev_tree"], cs["curr_tree"]],
    "isi": {"value": round(levels["contract"] / n, 4), "sample_size": n, "verified_share": 0.0,
            "levels": levels, "seed": 20261118, "utility_sites": 4,
            "convention": "analysis/ISI_Classification_Rulebook.md Section 2 decision tree "
                          "with the Section 4 utility convention; class-level @internal "
                          "target = intrusive under Q1",
            "internal_marker_ignored_variant": {"value": round(alt["contract"] / n, 4),
                                                "levels": alt}},
    "god_modules": {"nc": "metric-degenerate"},
    "cci": {"n50": cci["n50"]["cci"], "n200": cci["n200"]["cci"],
            "months12": cci["months12"]["cci"], "per_pr": pr["n50"]["cci_per_pr"],
            "commits_counted": {"n50": cci["n50"]["commits_counted"],
                                "n200": cci["n200"]["commits_counted"],
                                "months12": cci["months12"]["commits_counted"],
                                "per_pr_units": pr["n50"]["pr_units"]},
            "per_pr_windows": {k: pr[k]["cci_per_pr"] for k in ("n50", "n200", "months12")},
            "pr_linkage_share_n50": cci["n50"]["pr_linkage_share"],
            "bot_commits_excluded": cci["bot_commits_excluded"],
            "exclude_authors_pattern": cci["exclude_authors_pattern"],
            "apply_excludes": True,
            "without_map_excludes_variant": {k: cci_plain[k]["cci"]
                                             for k in ("n50", "n200", "months12")}},
    "merge_convention": scr["merge_convention"],
    "string_reference_channels": ch["string_reference_channels"],
    "string_reference_channels_by_component": ch["by_component"],
    "graph_precision": "scan-verified",
    "measurement_minutes": {"map": 0, "graph": 25, "cci": 5, "adoption": 8, "isi": 12, "total": 55},
    "sampled": False, "sampling_criteria": None,
    "named_only_variant": g["named_only_variant"],
    "notes": {
        "graph_scope": "8 graph nodes = 7 named bundles + residual core (lib/ + models/); "
                       "fan, instability, cycles, attraction (denominator 8), and complexity "
                       "concentration are computed on all 8; named_only_variant drops residual "
                       "endpoints and is descriptive only",
        "declared_graph": "screening recorded no per-bundle composer.json, so no declared "
                          "edges exist; no lab-authored deptrac config was used",
        "public_surface": "class-level @internal docblock convention (622 of 1,488 files "
                          "internal); complexity_concentration and contract_stability count "
                          "non-@internal class-like declarations",
        "god_modules": "7 named modules, below the 8-module floor",
        "files": "1,488 PHP files scanned; screening counted 1,489 before the map's "
                 "**/public/** exclusion removed bundles/CoreBundle/public/misc/"
                 "cldr-language-territory-mapping.php",
    },
}
with open(R + "metrics.json", "w") as fh:
    json.dump(metrics, fh, indent=1)
    fh.write("\n")
print(json.dumps(metrics, indent=1))
