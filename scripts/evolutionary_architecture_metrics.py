#!/usr/bin/env python3.13
"""Assemble per-chapter metrics.json for evolutionary-architecture-by-example.

Repo: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example
Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd  (cloned 2026-07-17)

Consumes data/raw/evolutionary-architecture/chapter-<N>/graph.json (produced by
scripts/evolutionary_architecture_graph.py) plus the measured constants recorded
below (cloc runs, contract-stability tag diff, ISI classifications: commands in
data/raw/evolutionary-architecture/commands.sh). Run from lab root.
"""
import json
import statistics
from pathlib import Path

OUT = Path("data/raw/evolutionary-architecture")
URL = "https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git"
SHA = "04c3f717d96f505d8355fac517c780904982d5bd"
CLONE_DATE = "2026-07-17"

NC = lambda r: {"nc": r}

# measured constants (see commands.sh for the producing commands)
LOC = {  # cloc 2.10, --fullpath --not-match-d; app scope = C# only, tests/docs/
         # assets/migrations/apphost excluded (module-map exclusion list)
    1: {"total": 3573, "app": 1044, "by_lang": {"C#": 2834, "AsciiDoc": 299, "INI": 131, "MSBuild script": 127, "JSON": 93, "Text": 64, "XML": 25}},
    2: {"total": 4254, "app": 1388, "by_lang": {"C#": 3024, "MSBuild script": 400, "AsciiDoc": 364, "JSON": 206, "INI": 132, "Text": 64, "XML": 64}},
    3: {"total": 5328, "app": 1452, "by_lang": {"C#": 3719, "AsciiDoc": 526, "MSBuild script": 439, "JSON": 219, "XML": 187, "INI": 132, "Text": 64, "Dockerfile": 38, "YAML": 4}},
    4: {"total": 7251, "app": 2053, "by_lang": {"C#": 5316, "AsciiDoc": 751, "MSBuild script": 446, "JSON": 310, "XML": 189, "INI": 132, "Text": 64, "Dockerfile": 38, "YAML": 4, "SVG": 1}},
}
CONTRACT_STABILITY = {1: 1.0, 2: 1.0, 3: 1.0, 4: NC("no-release-tags")}
ISI = {  # classifications logged in chapter-<N>/isi-sample.md, seed 42
    1: {"value": 1.0, "sample_size": 17, "verified_share": 0.0},
    2: {"value": 1.0, "sample_size": 18, "verified_share": 0.0},
    3: {"value": 1.0, "sample_size": 11, "verified_share": 0.0},
    4: {"value": 0.9, "sample_size": 20, "verified_share": 0.0},
}
MODULES_DECLARED = {1: 4, 2: 5, 3: 5, 4: 5}
MECHANISM = {
    1: "single project, namespace-folder modules, NetArchTest architecture tests",
    2: "module folders of csproj projects, compiler-enforced ProjectReference graph",
    3: "monolith + extracted Contracts microservice, versioned IntegrationEvents NuGet contract",
    4: "chapter 3 topology + tactical DDD inside the Contracts service",
}
VERDICT = {
    1: ("modular",
        "0 violations against the NetArchTest-declared graph over 10 actual edges, 0 cycles, "
        "ISI 1.0 (17/17 contract-level), ABR 1.0, per-module DB schemas. Group D reference behaves "
        "as designed at its first stage: modules are namespace folders integrated exclusively via "
        "in-memory integration events."),
    2: ("modular",
        "0 violations over 11 actual edges against the compiler-enforced ProjectReference graph, 0 cycles, "
        "ISI 1.0 (18/18 contract-level), ABR 1.0. The one boundary-weakening datum is Passes.Api's declared "
        "project reference into Fitnet.Contracts.Application (a non-contract layer) to consume "
        "ContractSignedEvent, later corrected in chapter 3 by the IntegrationEvents package."),
    3: ("modular",
        "1 violation over 10 actual edges (Host uses Common.Api/Common.Infrastructure namespaces with no "
        "direct package reference; compiles only via NuGet transitive flow), 0 cycles, ISI 1.0 (11/11), "
        "ABR 1.0, contract stability 1.0. OUT-OF-MONOLITH-SCOPE: this stage is a distributed system "
        "(monolith + extracted Contracts service over RabbitMQ/MassTransit with outbox); measured for the "
        "monotonicity series, flagged accordingly."),
    4: ("modular",
        "Same topology and same single Host->Common transitive-flow violation as chapter 3, 0 cycles, "
        "ISI 0.9 (18 contract / 2 model of 20), ABR 1.0. Newman Q drops to 0.41: an instrument artifact, "
        "not boundary erosion; the tactical-DDD refactor concentrates 96 of 178 file-graph edges inside "
        "the Contracts module and adds shared-kernel base-type sites (Entity, IDomainEvent), while "
        "inter-domain-module coupling stays at 2 reference sites. OUT-OF-MONOLITH-SCOPE like chapter 3."),
}
CAVEATS_EXTRA = {
    1: "Enforcement is test-based (NetArchTest), not compiler-based: dotnet SDK unavailable on the "
       "measurement host, so the architecture tests were read, not executed (self-test check pending a "
       "dotnet-equipped run). Reports reads the Passes DB schema via raw Dapper SQL: invisible to the "
       "static graph, counted in string_reference_channels.cross_schema_sql, and exactly the coupling "
       "the chapter's own docs call out for later extraction.",
    2: "Passes.Api -> Fitnet.Contracts.Application is a declared (compiler-legal) reference into another "
       "module's Application layer rather than a contract project: counted as a declared edge, logged as "
       "a boundary-weakening datum in the module map. Cross-schema Dapper SQL persists in Reports.",
    3: "Distributed stage (out of monolith scope). The single violation is transitive-NuGet-flow usage: "
       ".NET does not enforce the DIRECT declared graph for package references. Cross-schema SQL persists.",
    4: "Distributed stage (out of monolith scope). Newman Q's 0.22 drop vs chapter 3 is driven by "
       "edge-mass concentration (Contracts holds 66/133 files, 96/178 file edges after DDD) plus 26 "
       "Contracts->Common shared-kernel base-type sites; cross-domain-module coupling is unchanged. "
       "Q conflates community balance with separation at this scale: calibration finding, see "
       "data/raw/evolutionary-architecture/monotonicity.md.",
}

SHARED_CAVEATS = (
    "Group D calibration subject: one system at four designed stages sharing one git history, so CCI is "
    "metric-degenerate per chapter (a commit that ports the same change across chapter directories would "
    "measure the authors' pedagogical workflow, not intra-system co-change); merge convention not "
    "classified (depth-1 clone, CCI n/c anyway). Actual graph is a type-reference + using-directive scan "
    "(scan-verified), not a compiler resolution: dotnet SDK unavailable on the measurement host. Known "
    ".NET invisible channels counted (not merged into edges): DI registrations, in-memory event bus / "
    "MassTransit wiring, cross-schema raw SQL, InternalsVisibleTo. god_modules metric-degenerate below "
    "8 modules. Public-surface counts are small (single-digit types), so complexity_concentration is "
    "reported but fragile."
)

for ch in (1, 2, 3, 4):
    g = json.loads((OUT / f"chapter-{ch}" / "graph.json").read_text())
    fan_in = list(g["fan_in"].values())
    fan_out = list(g["fan_out"].values())
    n_edges = len(g["actual_edges"])
    viol = len(g["violations"])
    m = {
        "repo": f"evolutionary-architecture/evolutionary-architecture-by-example#chapter-{ch}",
        "url": URL,
        "sha": SHA,
        "clone_date": CLONE_DATE,
        "group": "D",
        "loc_total": LOC[ch]["total"],
        "loc_application": LOC[ch]["app"],
        "loc_by_language": LOC[ch]["by_lang"],
        "mechanism_claimed": "same system at increasing modularity levels: " + MECHANISM[ch],
        "ground_truth_found": True,
        "modules_declared": MODULES_DECLARED[ch],
        "modules_detected": 5,
        "module_map_coverage": g["module_map_coverage"],
        "edges_declared": len(g["declared_edges"]),
        "edges_actual": n_edges,
        "violations": viol,
        "violation_rate": round(viol / n_edges, 4) if n_edges else NC("metric-degenerate"),
        "violation_edges": g["violations"],
        "declared_unused_edges": len(g["declared_unused_edges"]),
        "cycles": len(g["cycles"]),
        "largest_cycle_size": max((len(c) for c in g["cycles"]), default=0),
        "median_fan_in": statistics.median(fan_in),
        "median_fan_out": statistics.median(fan_out),
        "fan_in_max": max(fan_in),
        "fan_out_max": max(fan_out),
        "instability_mean": g["instability_mean"],
        "newman_q": g["newman_q"],
        "newman_q_domain_only": g["newman_q_domain_only"],
        "dependency_attraction": g["dependency_attraction"],
        "complexity_concentration": g["complexity_concentration"],
        "api_boundary_ratio": g["api_boundary_ratio"],
        "contract_stability": CONTRACT_STABILITY[ch],
        "isi": ISI[ch],
        "god_modules": NC("metric-degenerate"),
        "cci": {"n50": NC("metric-degenerate"), "n200": NC("metric-degenerate"),
                "months12": NC("metric-degenerate"), "per_pr": NC("metric-degenerate"),
                "commits_counted": {"n50": 0, "n200": 0, "months12": 0, "per_pr_units": 0}},
        "merge_convention": None,
        "adoption_json_path": f"data/raw/evolutionary-architecture/chapter-{ch}/adoption.json",
        "module_map_path": f"data/module-maps/evolutionary-architecture-ch{ch}.md",
        "commands_path": "data/raw/evolutionary-architecture/commands.sh",
        "guarded_violations": 0,
        "string_reference_channels": g["string_reference_channels"],
        "graph_precision": "scan-verified",
        "measurement_minutes": {"map": 4, "graph": 14, "cci": 0, "adoption": 4, "isi": 6, "total": 28},
        "sampled": False,
        "sampling_criteria": None,
        "tools_used": ["python3.13 (3.13.0)", "networkx 3.6.1", "cloc 2.10", "ripgrep 14.1.1",
                        "git 2.50.1", "scripts/evolutionary_architecture_graph.py",
                        "scripts/evolutionary_architecture_isi.py"],
        "verdict": VERDICT[ch][0],
        "rationale": VERDICT[ch][1],
        "caveats": CAVEATS_EXTRA[ch] + " " + SHARED_CAVEATS,
    }
    (OUT / f"chapter-{ch}" / "metrics.json").write_text(json.dumps(m, indent=2) + "\n")
    print(f"chapter-{ch}: metrics.json written "
          f"(viol_rate={m['violation_rate']}, cycles={m['cycles']}, Q={m['newman_q']})")
