#!/usr/bin/env python3
"""Assemble data/raw/liferay/metrics.json from the raw outputs (no new measurement).

Clone URL: https://github.com/liferay/liferay-portal.git
Pinned SHA: 95cae24eab26962f806ee68250fc9379e76b2a3e
Clone date: 2026-07-17
Usage: python3.13 scripts/liferay_metrics.py
"""
import json

R = "data/raw/liferay/"
ld = lambda f: json.load(open(R + f))
g, s, cci, cs, ch = ld("graph.json"), ld("sampling.json"), ld("cci.json"), ld("contract_stability.json"), ld("channels.json")
cex, crl, cloc = ld("cci_apply_excludes.json"), ld("cci_releng_sensitivity.json"), ld("cloc-application.json")
langs = ["Java", "TypeScript", "JavaScript", "JSP", "SCSS", "CSS", "Freemarker Template", "Groovy"]
by_lang = {k: cloc[k]["code"] for k in langs}
ch.pop("java_files_scanned")
ISI = {"contract": 13, "model": 7, "functional": 0, "intrusive": 0}   # data/raw/liferay/isi-sample.md
UTIL = 6

m = {
 "repo": "liferay/liferay-portal",
 "url": "https://github.com/liferay/liferay-portal.git",
 "sha": "95cae24eab26962f806ee68250fc9379e76b2a3e",
 "clone_date": "2026-07-17",
 "evaluation_stage": "held-out replication (extension E1), 2026-11-18",
 "group": "A",
 "loc_total": 17755221,
 "loc_application": sum(by_lang.values()),
 "loc_by_language": by_lang,
 "mechanism_claimed": "OSGi modules (bnd.bnd per bundle: Bundle-SymbolicName + Export-Package; per-bundle build.gradle dependency list)",
 "ground_truth_found": True,
 "modules_declared": 1696,
 "modules_detected": g["modules_named"],
 "module_map_coverage": 0.907,
 "edges_declared": g["edges_declared"],
 "edges_declared_by_kind": g["declared_kinds"],
 "edges_actual": g["edges_actual"],
 "cross_module_sites": g["cross_module_sites"],
 "violations": len(s["sampled_violations"]),
 "violation_rate": s["sampled_violation_rate"],
 "violations_scope": "sampled: outgoing edges of the 20 sampled bundles (%d edges); full-graph variant below" % s["sampled_out_edges"],
 "violations_full_graph": g["violations"],
 "violation_rate_full_graph": g["violation_rate"],
 "violations_not_in_declared_transitive_closure": g["violations_not_in_declared_transitive_closure"],
 "violations_jsp_variant": g["jsp_variant"],
 "declared_unused_edges": s["sampled_declared_unused"],
 "declared_unused_scope": "sampled: %d declared out-edges of the 20 sampled bundles" % s["sampled_declared_out"],
 "declared_unused_full_graph": g["declared_unused_edges"],
 "declared_unused_full_graph_but_jsp_referenced": g["declared_unused_but_jsp_referenced"],
 "guarded_violations": len(s["sampled_guarded_violations"]),
 "cycles": g["cycles"],
 "largest_cycle_size": g["largest_cycle_size"],
 "declared_graph_sccs": g["declared_graph_sccs"],
 "fan_in_max": g["fan_in_max"], "fan_out_max": g["fan_out_max"],
 "median_fan_in": g["fan_in_median"],
 "median_fan_out": g["fan_out_median"],
 "instability_mean": g["instability_mean"],
 "instability_modules_with_edges": g["instability_modules_with_edges"],
 "newman_q": g["newman_q"],
 "newman_q_note": "file-level undirected deduped reference graph (%d edges, %d files with edges): imports plus same-package sibling references" % (g["newman_q_file_edges"], g["newman_q_files_with_edges"]),
 "dependency_attraction": g["dependency_attraction"],
 "dependency_attraction_module": g["dependency_attraction_module"],
 "complexity_concentration": s["sampled_complexity_concentration"],
 "complexity_concentration_scope": "sampled 20 bundles, mean over the sampled bundles that export (surface = top-level types in Export-Package packages); max = portal-kernel 3,684 types; the sample holds the 10 most central bundles by construction",
 "complexity_concentration_full_graph_exporting_modules": g["complexity_concentration_exporting_modules"],
 "complexity_concentration_full_graph_all_modules": g["complexity_concentration_all_modules"],
 "api_boundary_ratio": g["api_boundary_ratio"],
 "api_boundary_ratio_detail": {"sites_total": g["api_boundary_sites_total"],
                               "sites_into_exported_packages": g["api_boundary_sites_exported"],
                               "leaks_by_target_top20": g["api_boundary_leaks_by_target_top20"]},
 "contract_stability": cs["contract_stability"],
 "contract_stability_detail": {k: v for k, v in cs.items() if k in ("tags", "prev_exported_types", "kept_exported_types")},
 "contract_stability_bnd_baseline_signal": {k: v for k, v in cs["bnd_baseline_signal"].items() if not isinstance(v, list)},
 "isi": {"value": ISI["contract"] / 20, "sample_size": 20, "verified_share": 0.0, "levels": ISI,
         "seed": 20261118,
         "convention": "shared domain-free utility call passing primitives = contract (Khononov pp. 134, 143); analysis/ISI_Classification_Rulebook.md section 4",
         "utility_sites": UTIL,
         "pre_convention": {"value": (ISI["contract"] - UTIL) / 20, "sample_size": 20,
                            "levels": {"contract": ISI["contract"] - UTIL, "model": ISI["model"], "functional": UTIL, "intrusive": 0}},
         "note": "LLM first pass, unverified, provisional; 16 of 20 draws target portal-kernel in line with its share of reference sites; all 20 sites hit exported packages over declared edges"},
 "god_modules": g["god_modules"],
 "god_modules_count": g["god_modules_count"],
 "god_modules_note": "fan-in median is 0 so the fan-in clause is degenerate and was not applied; list comes from the fan-out clause (median 5, threshold > 15)",
 "cci": {"n50": cci["n50"]["cci"], "n200": cci["n200"]["cci"], "months12": cci["months12"]["cci"],
         "per_pr": {"nc": "no-pr-linkage"},
         "commits_counted": {"n50": cci["n50"]["commits_counted"], "n200": cci["n200"]["commits_counted"],
                             "months12": cci["months12"]["commits_counted"], "per_pr_units": 0},
         "bot_commits_excluded": cci["bot_commits_excluded"],
         "exclude_authors_pattern": cci["exclude_authors_pattern"],
         "pr_linkage_share_months12": cci["months12"]["pr_linkage_share"],
         "sensitivity_apply_excludes": {k: cex[k]["cci"] for k in ("n50", "n200", "months12")},
         "sensitivity_release_tooling_commits_dropped": {
             "dropped": crl["releng_commits_dropped"], "by_kind": crl["releng_dropped_by_kind"],
             "n50": crl["n50"]["cci"], "n200": crl["n200"]["cci"], "months12": crl["months12"]["cci"],
             "months12_commits_counted": crl["months12"]["commits_counted"]}},
 "merge_convention": "rebase",
 "adoption_json_path": "data/raw/liferay/adoption.json",
 "module_map_path": "data/module-maps/liferay.md",
 "commands_path": "data/raw/liferay/commands.sh",
 "string_reference_channels": ch,
 "graph_precision": "scan-verified",
 "graph_resolution_stats": {"java_files_scanned": g["java_files_scanned"], "java_files_residual": g["java_files_residual"],
                            "modules_with_java": g["modules_with_java"], **g["resolution_stats"], **g["declared_stats"]},
 "measurement_minutes": {"map": 2, "graph": 22, "cci": 8, "adoption": 8, "isi": 10, "total": 55},
 "sampled": True,
 "sampling_criteria": "protocol step 10 (1,696 bundles > 200 and 8.21M LOC > 3M): 10 most central by total unweighted degree in the actual graph + 10 random stratified by map area (apps 7, core 1, dxp 1, util 1: proportional by largest remainder with a floor of one per stratum), seed 20261118, drawn outside the central set (lists in data/raw/liferay/sampling.json); violations, declared_unused, complexity_concentration and ISI are sampled-scope; full-graph structure metrics (edges, fans, SCC, newman_q, attraction, api_boundary_ratio), contract_stability and CCI cover all 1,696 bundles (scripted pass is cheap); full-graph violation and concentration variants recorded",
 "sampling": {"central_10": s["central_10"], "random_10_stratified": s["random_10_stratified"]},
 "tools_used": ["git 2.50.1 (Apple Git-155)", "python3.13 3.13.0 (stdlib only)", "cloc 2.10 (screening LOC reused, same SHA)",
                "scripts/git_cci.py", "scripts/liferay_graph.py", "scripts/liferay_channels.py",
                "scripts/liferay_contract_stability.py", "scripts/liferay_metrics.py"],
 "verdict": "modular",
 "rationale": "1,696 OSGi bundles whose 11,292 actual inter-bundle edges all sit inside the direct declared graph (0 violations, sampled and full), with 0 cycles and 99.71% of 340,955 cross-bundle reference sites landing in Export-Package packages; CCI stays at 0.08-0.115 across windows and exported-type retention between the two latest quarterly tags is 0.994. The structure is hub-and-spoke rather than evenly modular: portal-kernel attracts 1,377 of 1,696 bundles (dependency_attraction 0.8119, above the 0.8 default), file-level Newman Q is 0.0696, and the ISI first pass is 0.65 (13 contract, 7 model) because kernel-owned entities and the ServiceContext object are shared platform-wide.",
 "caveats": "Giant sampling: violations, declared_unused, complexity_concentration and ISI are sampled-scope; complexity_concentration is biased upward because the sample holds the 10 most central bundles (portal-kernel) by construction. Actual graph is a source-level Java import scan resolved through a class-name index plus a same-package sibling scan (scan-verified by seeded spot checks and a negative control in commands.sh), not a compiler resolution; fully qualified inline references are invisible. Zero violations is expected rather than vacuous: the build sets the compile classpath non-transitive for bundle projects, so an undeclared import does not compile. Declared graph for the 6 Ant-built top-level bundles comes from checked-in .iml module entries (43 actual edges rest on them alone; 18 .iml entries unresolved); bnd.bnd Import-Package is computed at build time and is not a source-level declared graph. JSP page imports are a logged variant (188 JSP-only edges, 0 violations), never merged; the 4,886 full-graph declared-unused edges are largely taglib, JSP-only and runtime-only dependencies (188 are JSP-referenced). Packages named test are dropped by the canonical exclude globs (includes com.liferay.portal.kernel.test). ServiceBuilder-generated Java is checked in and counted. Runtime wiring is counted, not graphed: 13,789 @Component and 40,359 @Reference Declarative Services sites, 676 ServiceTracker sites, 534 BundleContext lookups/registrations, 68 MessageBus send sites and 54 destination registrations, 6,169 static *ServiceUtil locator calls, 63 Class.forName. api_boundary leaks concentrate on portal-impl (751 of 1,004 non-exported sites), which sits on the global classpath. contract_stability uses the YYYY.qN.P quarterly tags (2026.q1.0 to 2026.q2.0; not strict semver) and packageinfo-bearing packages as the exported surface; the bnd baseline signal is stricter (164 of 2,552 exported packages took a declared major version bump, 6 removed: package-level 0.9334). CCI: history deepened with a blob-less --shallow-since fetch (82,520 commits, boundary before the window); headline follows the author-based Amendment 2 rule plus the audited liferay-release account (28 commits); 31,121 single-bundle release-tooling commits (artifact:ignore, SF) land under the integrator's identity and deflate the ratio: dropping them by subject gives months12 0.123 (n50 0.08, n200 0.105). Test-pattern bundle dirs fall in the residual, which counts as a module in CCI per the frozen map; the --apply-excludes variant gives months12 0.0864. per-PR CCI n/c no-pr-linkage (rebase workflow, 0% PR suffixes). The service-account and guarded-edge annotations are recorded here because the module map is frozen. ISI is an unverified LLM first pass.",
}
json.dump(m, open(R + "metrics.json", "w"), indent=1)
keys = ["repo", "url", "sha", "clone_date", "group", "loc_total", "loc_application", "loc_by_language",
        "mechanism_claimed", "ground_truth_found", "modules_declared", "modules_detected", "module_map_coverage",
        "edges_declared", "edges_actual", "violations", "violation_rate", "declared_unused_edges", "cycles",
        "largest_cycle_size", "median_fan_in", "median_fan_out", "instability_mean", "newman_q",
        "dependency_attraction", "complexity_concentration", "api_boundary_ratio", "contract_stability"]
summ = {k: m[k] for k in keys}
summ["isi"] = {k: m["isi"][k] for k in ("value", "sample_size", "verified_share")}
summ["god_modules"] = m["god_modules"]
summ["cci"] = {k: m["cci"][k] for k in ("n50", "n200", "months12", "per_pr", "commits_counted")}
for k in ["merge_convention", "adoption_json_path", "module_map_path", "commands_path", "guarded_violations",
          "string_reference_channels", "graph_precision", "measurement_minutes", "sampled", "sampling_criteria",
          "tools_used", "verdict", "rationale", "caveats"]:
    summ[k] = m[k]
json.dump(summ, open(R + "summary.json", "w"), indent=1)
