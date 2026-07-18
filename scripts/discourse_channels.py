#!/usr/bin/env python3
"""Runtime/string coupling channels for discourse/discourse, counted per the
protocol's invisible-channels rule (counted, never merged into graph edges).

Channels:
  plugin_api_registrations      register_*/add_* Plugin-API DSL sites in plugin .rb
  discourse_plugin_registry     direct DiscoursePluginRegistry references (.rb)
  discourse_event_listeners     on(:event) sites in plugin .rb (DiscourseEvent bus)
  discourse_event_triggers      DiscourseEvent.trigger sites (core + plugins)
  site_setting_gated_cross_module   SiteSetting.<x> sites where <x> is declared in
                                    ANOTHER module's settings yml (string wiring)
  defined_guarded_cross_module  defined?(Const) sites resolving to another module
  ar_class_name_cross_module    belongs_to/has_many class_name: "X" crossing modules

Usage: python3 scripts/discourse_channels.py workdir/discourse data/module-maps/discourse.json
"""
import fnmatch
import json
import os
import re
import sys
from collections import defaultdict

ROOT, MAP = sys.argv[1], sys.argv[2]
mm = json.load(open(MAP))
MODULES, EXCLUDE = mm["modules"], mm["exclude"]


def module_of(rel):
    for g in EXCLUDE:
        if fnmatch.fnmatch(rel, g):
            return None
    for name, globs in MODULES.items():
        for g in globs:
            if fnmatch.fnmatch(rel, g):
                return name
    return None


rb_files = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = sorted(d for d in dirnames if d not in (".git", "node_modules", "vendor"))
    for fn in sorted(filenames):
        if fn.endswith((".rb", ".rake")):
            rel = os.path.relpath(os.path.join(dirpath, fn), ROOT)
            m = module_of(rel)
            if m:
                rb_files.append((rel, m))

# --- settings ownership (SiteSetting names -> module) -------------------------
SETTING_KEY = re.compile(r"^  ([a-z0-9_]+):\s*$|^  ([a-z0-9_]+):")
setting_owner = {}
for rel, mod in [("config/site_settings.yml", "core")] + \
        [(f"plugins/{p}/config/settings.yml", p) for p in MODULES if p != "core"]:
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        continue
    for line in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r"^  ([a-z0-9_]+):", line)  # two-space indent = setting key
        if m and m.group(1) not in ("default", "client", "type", "enum"):
            setting_owner.setdefault(m.group(1), mod)

# namespace roots per module (for defined? and class_name resolution)
graph = json.load(open("data/raw/discourse/graph.json"))
# rebuild a root->module map from defs: use graph defs? simpler: constant roots
# from sites.jsonl resolution are not exhaustive; use known plugin namespaces:
# derive from definition scan output is overkill here; use top-level constants
# indexed per module via a light rescan of definition lines at column 0.
DEF0 = re.compile(r"^(?:module|class)\s+(::)?([A-Z][A-Za-z0-9_]*)\b")
root_owner = defaultdict(set)
for rel, mod in rb_files:
    for line in open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace"):
        m = DEF0.match(line)
        if m:
            root_owner[m.group(2)].add(mod)
root_map = {r: list(ms)[0] for r, ms in root_owner.items() if len(ms) == 1}

RE_REG = re.compile(r"^\s*(?:register|add)_[a-z_]+\b|\bregister_svg_icon\b")
RE_DPR = re.compile(r"\bDiscoursePluginRegistry\b")
RE_ON = re.compile(r"^\s*on\(:\w+")
RE_TRIG = re.compile(r"\bDiscourseEvent\.trigger\b")
RE_SS = re.compile(r"\bSiteSetting\.([a-z0-9_]+[a-z0-9_?])")
RE_DEF = re.compile(r"defined\?\(\s*(?:::)?([A-Z][A-Za-z0-9_:]*)")
RE_CN = re.compile(r"class_name:\s*[\"']((?:::)?[A-Z][A-Za-z0-9_:]*)[\"']")

counts = defaultdict(int)
detail = defaultdict(list)
for rel, mod in rb_files:
    is_plugin = mod != "core"
    for i, line in enumerate(open(os.path.join(ROOT, rel), encoding="utf-8",
                                  errors="replace"), 1):
        if line.lstrip().startswith("#"):
            continue
        if is_plugin and RE_REG.search(line):
            counts["plugin_api_registrations"] += 1
        if RE_DPR.search(line):
            counts["discourse_plugin_registry"] += 1
        if is_plugin and RE_ON.match(line):
            counts["discourse_event_listeners"] += 1
        if RE_TRIG.search(line):
            counts["discourse_event_triggers"] += 1
        for m in RE_SS.finditer(line):
            name = m.group(1).rstrip("?")
            own = setting_owner.get(name)
            if own and own != mod:
                counts["site_setting_gated_cross_module"] += 1
                detail["site_setting"].append((rel, i, name, own))
        for m in RE_DEF.finditer(line):
            root = m.group(1).split("::")[0]
            own = root_map.get(root)
            if own and own != mod:
                counts["defined_guarded_cross_module"] += 1
                detail["defined_guard"].append((rel, i, m.group(1), own))
        for m in RE_CN.finditer(line):
            root = m.group(1).lstrip(":").split("::")[0]
            own = root_map.get(root)
            if own and own != mod:
                counts["ar_class_name_cross_module"] += 1
                detail["class_name"].append((rel, i, m.group(1), own))

out = {"counts": dict(counts),
       "settings_indexed": len(setting_owner),
       "detail_samples": {k: v[:200] for k, v in detail.items()},
       "guarded_cross_module_pairs": sorted({(module_of(r) or "?", own)
                                             for r, _, _, own in detail["defined_guard"]})}
json.dump(out, open("data/raw/discourse/channels.json", "w"), indent=2, default=list)
print(json.dumps({"counts": dict(counts),
                  "guarded_pairs": out["guarded_cross_module_pairs"]}, indent=2, default=list))
