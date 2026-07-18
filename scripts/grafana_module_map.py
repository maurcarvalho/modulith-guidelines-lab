#!/usr/bin/env python3
# Build the frozen module map for grafana/grafana (screening phase).
# Run from the lab root; repo checkout expected at workdir/grafana.
import json, os, re, subprocess, sys
REPO = "workdir/grafana"

EXCLUDE_GLOBS = [
    ".git/**","node_modules/**","public/vendor/**","pkg/generated/**","pkg/mocks/**",
    "pkg/tests/**","e2e-playwright/**","devenv/**","docs/**","emails/**","hack/**",
    "scripts/**","packaging/**","grafana-mixin/**","kinds/**","cue.mod/**",
    "public/locales/**","public/test/**","contribute/**","**/testdata/**",
    "**/test-data/**","**/fixtures/**","**/__fixtures__/**","**/__mocks__/**",
    "**/mocks/**","**/__snapshots__/**","public/dashboards/**","public/gazetteer/**",
    "public/maps/**","public/img/**","public/fonts/**",
    "apps/example/**","pkg/build/wire/**","pkg/codegen/**","pkg/plugins/codegen/**",
    "packages/grafana-eslint-rules/**","packages/grafana-plugin-configs/**",
    "packages/grafana-test-utils/**","packages/grafana-e2e-selectors/**",
    "packages/get-document/**","packages/mapbox-jsonlint-lines-primitives/**",
    "**/*_test.go","**/*.test.ts","**/*.test.tsx","**/*.test.js","**/*.test.jsx",
    "**/*.spec.ts","**/*.spec.tsx","**/*_gen.go","**/*.gen.go","**/*.pb.go",
    "**/zz_generated*.go","**/*_generated.go",
]

modules = {}
# Tier 1a: apps/* per-go.mod domain app modules (exclude example, testdata)
out = subprocess.run(["find","apps","-name","go.mod"],cwd=REPO,capture_output=True,text=True).stdout.split()
for gm in sorted(out):
    d = os.path.dirname(gm)
    if "/example" in d or "testdata" in d: continue
    name = "app-" + d[len("apps/"):].replace("/","-")
    modules[name] = [d + "/**"]
# Tier 1b: pkg/* per-go.mod library modules (production only)
PKG_LIBS = ["pkg/apimachinery","pkg/apiserver","pkg/infra/features","pkg/plugins",
            "pkg/storage/unified/resource/kv","pkg/storage/unified/resourcepb","pkg/util/sqlite"]
for d in PKG_LIBS:
    modules["lib-" + d[len("pkg/"):].replace("/","-")] = [d + "/**"]
# Tier 1c: core plugins via plugin.json; merge matching pkg/tsdb backend halves
out = subprocess.run(["find","public/app/plugins","-name","plugin.json"],cwd=REPO,capture_output=True,text=True).stdout.split()
tsdb = set(os.listdir(os.path.join(REPO,"pkg/tsdb")))
for pj in sorted(out):
    d = os.path.dirname(pj)                      # public/app/plugins/<kind>/<name>
    parts = d.split("/"); kind, name = parts[3], parts[4]
    mod = f"plugin-{kind}-{name}"
    globs = [d + "/**"]
    if kind == "datasource":
        if name in tsdb: globs.append(f"pkg/tsdb/{name}/**")
        if name == "grafana" and "grafanads" in tsdb: globs.append("pkg/tsdb/grafanads/**")
    modules[mod] = globs
# Tier 1d: production frontend packages (npm workspace manifests)
FE = ["grafana-alerting","grafana-api-clients","grafana-data","grafana-flamegraph",
      "grafana-i18n","grafana-o11y-ds-frontend","grafana-openapi","grafana-runtime",
      "grafana-schema","grafana-sql","grafana-ui"]
for p in FE:
    modules["fe-" + p] = [f"packages/{p}/**"]
# Tier 2b: public/app/features/<domain> structural frontend feature modules
for d in sorted(os.listdir(os.path.join(REPO,"public/app/features"))):
    if os.path.isdir(os.path.join(REPO,"public/app/features",d)):
        modules["fe-feature-" + d] = [f"public/app/features/{d}/**"]
# Tier 2: pkg/services/<domain> documented service convention
for d in sorted(os.listdir(os.path.join(REPO,"pkg/services"))):
    if os.path.isdir(os.path.join(REPO,"pkg/services",d)):
        modules["svc-" + d] = [f"pkg/services/{d}/**"]

mapjson = {"modules": modules, "exclude": EXCLUDE_GLOBS, "residual": "grafana-core-residual"}
# residual scope note: pkg/**, apps/**, public/app/**, public/sass/**, packages/** files not owned above

# Coverage: named files / all mapped files over the application scope
import fnmatch
SCOPE_DIRS = ["pkg","apps","public/app","public/sass","packages"]
exts = (".go",".ts",".tsx",".js",".jsx",".scss",".css",".html")
def excluded(p):
    for g in EXCLUDE_GLOBS:
        if fnmatch.fnmatch(p, g): return True
        if g.endswith("/**") and (p.startswith(g[:-3] + "/") or p == g[:-3]): return True
        if g.startswith("**/") and g.endswith("/**"):
            seg = g[3:-3]
            if f"/{seg}/" in p or p.startswith(seg + "/"): return True
        if g.startswith("**/"):
            if fnmatch.fnmatch(os.path.basename(p), g[3:]): return True
    return False
allfiles = subprocess.run(["git","ls-files"]+SCOPE_DIRS,cwd=REPO,capture_output=True,text=True).stdout.splitlines()
mapped = [f for f in allfiles if f.endswith(exts) and not excluded(f)]
prefixes = {}
for m, gs in modules.items():
    for g in gs: prefixes[g[:-3] + "/"] = m
named = sum(1 for f in mapped if any(f.startswith(p) for p in prefixes))
print(json.dumps({"modules_named": len(modules), "mapped_files": len(mapped),
                  "named_files": named, "coverage": round(named/len(mapped),3)}))
with open("data/module-maps/grafana.json","w") as fh:
    json.dump(mapjson, fh, indent=1)
