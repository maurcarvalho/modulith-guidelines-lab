#!/usr/bin/env python3
"""Per-stage module maps for railswhey/app (group D, staged reference).

Structure only: this script reads file PATHS of each extracted stage tree and
writes data/module-maps/railswhey-app-<stage>.json. It opens no source file and
computes no dependency, so the maps can be frozen before any metric exists
(blind-screening rule). The rule set is identical for all 28 stages; rationale
in data/module-maps/railswhey-app.md.

Rules (applied in this order, first match wins):
  R3  documented application layer (stages 7A-7D only, per the reference's own
      7A branch notes): app/models/current.rb, app/models/current/**,
      app/jobs/**/*_process.rb -> module `application`.
  R2  explicit engines (a directory engines/<e>/ holding a gemspec):
      engines/<e>/** -> module <e>.
  R1  top-level Ruby namespace: a directory app/<layer>/<ns>/ that holds .rb
      files, layer in {models, controllers, mailers, jobs, helpers}, ns not a
      framework-reserved directory (concerns, application_cable) -> module <ns>,
      merged by name across layers; the namespace file app/<layer>/<ns>.rb
      joins the module only when that sibling directory exists.
  residual  every other mapped .rb file (flat models/controllers, concerns,
      helpers, lib/*.rb) -> `unnamespaced`.
Scope: *.rb under app/, engines/*/app, engines/*/lib, lib/. Templates, tests,
db/, config/, bin/, e2e/, docs/ are out of the map.

Usage (from the lab root, after the stage trees are extracted):
  python3.13 scripts/railswhey_map.py
"""
import json
import os
import re
import sys

STAGES_DIR = "workdir/railswhey-stages"
OUT_DIR = "data/module-maps"
LAYERS = ("models", "controllers", "mailers", "jobs", "helpers")
RESERVED = {"concerns", "application_cable"}
APPLICATION_LAYER_STAGES = {"7A", "7B", "7C", "7D"}
EXCLUDE = ["test/**", "db/**", "config/**", "bin/**", "e2e/**", "docs/**",
           "engines/*/config/**", "app/views/**", "engines/*/app/views/**",
           "app/assets/**", "engines/*/app/assets/**", "app/javascript/**",
           "engines/*/app/javascript/**", "vendor/**", "public/**", "script/**"]
RESIDUAL = "unnamespaced"


def rb_files(root):
    out = []
    for base, dirs, files in os.walk(root):
        dirs.sort()
        for f in sorted(files):
            if f.endswith(".rb"):
                out.append(os.path.relpath(os.path.join(base, f), root))
    return out


def in_scope(rel):
    return (re.match(r"app/(?!views/|assets/|javascript/)", rel)
            or re.match(r"engines/[^/]+/(app/(?!views/|assets/|javascript/)|lib/)", rel)
            or rel.startswith("lib/"))


def build(stage_dir, stage_code):
    files = [f for f in rb_files(stage_dir) if in_scope(f)]
    modules = {}

    def add(name, glob):
        modules.setdefault(name, [])
        if glob not in modules[name]:
            modules[name].append(glob)

    if stage_code in APPLICATION_LAYER_STAGES:
        for g in ("app/models/current.rb", "app/models/current/**", "app/jobs/**/*_process.rb"):
            add("application", g)
    engines = sorted(e for e in (os.listdir(os.path.join(stage_dir, "engines"))
                                 if os.path.isdir(os.path.join(stage_dir, "engines")) else [])
                     if any(x.endswith(".gemspec")
                            for x in os.listdir(os.path.join(stage_dir, "engines", e))))
    for e in engines:
        add(e, f"engines/{e}/**")
    for layer in LAYERS:
        seen = sorted({f.split("/")[2] for f in files
                       if f.startswith(f"app/{layer}/") and f.count("/") >= 3})
        for ns in seen:
            if ns in RESERVED:
                continue
            if stage_code in APPLICATION_LAYER_STAGES and layer == "models" and ns == "current":
                continue
            if stage_code in APPLICATION_LAYER_STAGES and layer == "jobs" and all(
                    f.endswith("_process.rb") for f in files if f.startswith(f"app/jobs/{ns}/")):
                continue  # namespace directory fully claimed by R3
            add(ns, f"app/{layer}/{ns}/**")
            if f"app/{layer}/{ns}.rb" in files:
                add(ns, f"app/{layer}/{ns}.rb")
    return {"modules": modules, "exclude": EXCLUDE, "residual": RESIDUAL,
            "scope": ["app/**/*.rb", "engines/*/app/**/*.rb", "engines/*/lib/**/*.rb", "lib/**/*.rb"],
            "named_modules": len(modules), "qualifies": len(modules) >= 3}


def main():
    stages = sorted(d for d in os.listdir(STAGES_DIR)
                    if os.path.isdir(os.path.join(STAGES_DIR, d)))
    for st in stages:
        code = st.split("-")[0]
        m = build(os.path.join(STAGES_DIR, st), code)
        m = {"stage": st, **m}
        with open(os.path.join(OUT_DIR, f"railswhey-app-{code}.json"), "w") as fh:
            json.dump(m, fh, indent=2)
            fh.write("\n")
        print(code, m["named_modules"], "qualifies" if m["qualifies"] else "no-map",
              " ".join(sorted(m["modules"])), file=sys.stderr)


if __name__ == "__main__":
    main()
