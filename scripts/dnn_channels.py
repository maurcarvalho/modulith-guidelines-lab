#!/usr/bin/env python3
"""Count runtime-coupling channels invisible to the static graph for
dnnsoftware/Dnn.Platform (pinned cd16387d02cbb224fd187f68efa034b352b09c8d).

Counts only; nothing here is merged into graph edges. Scope = files mapped by
data/module-maps/dnn.json (named modules + residual dnn-core, exclusions applied).
Needs data/raw/dnn/type_owners.json from scripts/dnn_graph.py.

Run from the lab root: python3 scripts/dnn_channels.py
"""
import fnmatch
import json
import re
from collections import Counter
from pathlib import Path

REPO = Path("workdir/dnn")
MAP = json.load(open("data/module-maps/dnn.json"))
RES = MAP["residual"]
OWN = json.load(open("data/raw/dnn/type_owners.json"))


def module_of(rel):
    if any(fnmatch.fnmatch(rel, g) for g in MAP["exclude"]):
        return None
    for name, globs in MAP["modules"].items():
        if any(fnmatch.fnmatch(rel, g) for g in globs):
            return name
    if any(fnmatch.fnmatch(rel, g) for g in MAP["residual_globs"]):
        return RES
    return None


# assembly name -> module (csproj AssemblyName, fallback project file stem)
asm = {}
for p in list(REPO.rglob("*.csproj")) + list(REPO.rglob("*.vbproj")):
    rel = str(p.relative_to(REPO))
    m = module_of(rel)
    if m:
        t = p.read_text(encoding="utf-8-sig", errors="replace")
        a = re.search(r"<AssemblyName>([^<$]+)</AssemblyName>", t)
        asm[(a.group(1) if a else p.stem).strip().lower()] = m

PAT = {
    "di_registrations": re.compile(
        r"\.(?:TryAdd|Add)(?:Scoped|Transient|Singleton|Keyed\w+|Enumerable)?\s*(?:<[^;(]*>)?\s*\(|"
        r"\.AddWebApi\w*\(|\.AddHttpClient\("),
    "reflection_type_loading": re.compile(
        r"Reflection\.Create(?:Object|Type|Instance)\w*\s*[<(]|\bType\.GetType\s*\(|BuildManager\.GetType\s*\(|"
        r"Activator\.CreateInstance\s*[<(]|Assembly\.Load(?:From)?\s*\(|\bTypeLocator\b"),
    "event_manager_and_mef_handlers": re.compile(
        r"EventManager\.Instance|\[Export\(typeof\(I\w*EventHandlers?\)\)|EventHandlersContainer<"),
    "event_queue_messages": re.compile(r"EventQueueController\.\w+\(|\bEventMessageProcessorBase\b|new\s+EventMessage\b"),
    "scheduler_clients": re.compile(r":\s*SchedulerClient\b"),
    "service_route_mappers": re.compile(r":\s*IServiceRouteMapper\b|\.MapHttpRoute\s*\("),
    "dnn_startup_classes": re.compile(r":\s*(?:[\w.]+\s*,\s*)*IDnnStartup\b"),
}
DI_SERVICES = re.compile(r"\bservices?\s*\.|\bIServiceCollection\b")
JS_PAT = re.compile(r"getServiceRoot\s*\(|ServicesFramework\s*\(|\$\.dnnSF\s*\(")
STR = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
FQ = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+")
IVT = re.compile(r'InternalsVisibleTo(?:Attribute)?\(\s*"([^",]+)|<InternalsVisibleTo\s+Include="([^"]+)"')
MARKUP_EXT = {".ascx", ".aspx", ".ashx", ".asmx", ".cshtml", ".vbhtml", ".dnn", ".config", ".master"}

c = Counter()                  # channel -> sites in named modules
c_res = Counter()              # channel -> sites in residual
cross_str = Counter()          # (kind) cross-module FQ type-name literals
cross_examples = []
ivt_total = ivt_cross = ivt_tests = 0
ivt_cross_list = []
for p in sorted(REPO.rglob("*")):
    if not p.is_file():
        continue
    rel = str(p.relative_to(REPO))
    ext = p.suffix.lower()
    if ext not in MARKUP_EXT | {".cs", ".js", ".jsx", ".ts", ".tsx", ".csproj"}:
        continue
    if ext == ".designer.cs":
        continue
    mod = module_of(rel)
    if mod is None:
        continue
    text = p.read_text(encoding="utf-8-sig", errors="replace")
    tgt = c_res if mod == RES else c
    if ext in (".cs", ".csproj"):
        for a, b in IVT.findall(text):
            name = (a or b).strip()
            ivt_total += 1
            if "test" in name.lower():
                ivt_tests += 1
                continue
            tmod = asm.get(name.lower())
            if tmod and tmod != mod:
                ivt_cross += 1
                ivt_cross_list.append([rel, name, mod, tmod])
    if ext == ".cs":
        code = re.sub(r"//[^\n]*", "", text)
        for k, pat in PAT.items():
            n = len(pat.findall(code))
            if k == "di_registrations":
                n = sum(1 for line in code.split("\n") if pat.search(line) and DI_SERVICES.search(line))
            tgt[k] += n
        cands = [(m.group(1)) for m in STR.finditer(text)]
        kind = "string_type_names_cross_module_cs"
    elif ext in (".js", ".jsx", ".ts", ".tsx"):
        tgt["js_services_framework_calls"] += len(JS_PAT.findall(text))
        continue
    else:
        cands = [text]
        kind = "string_type_names_cross_module_markup_manifest_config"
    for s in cands:
        for m in FQ.finditer(s):
            owners = OWN.get(m.group(0))
            if owners and mod not in owners:
                dst = owners[0]
                bucket = ("named_to_named" if mod != RES and dst != RES else
                          "named_to_residual" if dst == RES else "residual_to_named")
                cross_str[(kind, bucket)] += 1
                if bucket != "named_to_residual" and len(cross_examples) < 40:
                    cross_examples.append([rel, m.group(0), mod, dst])

out = {
    "_meta": {"repo": "dnnsoftware/Dnn.Platform",
              "url": "https://github.com/dnnsoftware/Dnn.Platform.git",
              "sha": "cd16387d02cbb224fd187f68efa034b352b09c8d", "clone_date": "2026-07-17",
              "script": "scripts/dnn_channels.py"},
    "named_modules": dict(c),
    "residual": dict(c_res),
    "string_type_names": {f"{k}:{b}": v for (k, b), v in sorted(cross_str.items())},
    "string_type_name_examples_touching_named_targets": cross_examples,
    "internals_visible_to": {"total": ivt_total, "to_test_assemblies": ivt_tests,
                             "cross_module": ivt_cross, "cross_module_list": ivt_cross_list},
}
json.dump(out, open("data/raw/dnn/channels.json", "w"), indent=1)
print(json.dumps(out, indent=1))
