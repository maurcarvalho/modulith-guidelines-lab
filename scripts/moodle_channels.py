#!/usr/bin/env python3.13
"""moodle/moodle: count the runtime-coupling channels the static graph cannot see.

Repo: https://github.com/moodle/moodle.git
Pinned SHA: 23f47c2e4349231defd8cf56935558e41242ea8e (clone date 2026-07-17)

Counts only; nothing here is merged into graph edges. Every count is a number of
wiring SITES in the application scope of data/module-maps/moodle.json. A site is
"cross-component" when the component it names maps to a module other than the
module that owns the file (longest-prefix-wins). PHP is scanned with comments
blanked and strings kept; JS and Mustache are scanned raw.

Usage (lab root):
  python3.13 scripts/moodle_channels.py workdir/moodle data/raw/moodle/channels.json
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from moodle_graph import HEADER, PhpFile, in_scope, load_map, module_of, strip_php  # noqa: E402

root, out = sys.argv[1], sys.argv[2]
mm, prefixes = load_map()
mods = set(mm["modules"])
tracked = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True,
                         text=True, check=True).stdout.splitlines()
scope = [f for f in tracked if in_scope(f, mm["exclude"])]
read = lambda f: open(os.path.join(root, f), encoding="utf-8", errors="replace").read()
core_lang = {os.path.basename(f)[:-4] for f in tracked if f.startswith("public/lang/en/")}


def component(c):
    """Frankenstyle or legacy component string -> module name, or None if unknown."""
    c = c.lower()
    if c in ("", "moodle", "core"):
        return "core"
    for cand in (c, "mod_" + c, "core_" + c):
        if cand in mods:
            return cand
    if c.startswith("core_") or c in core_lang:
        return "core"                       # null-directory subsystem: strings live in core
    return None


n = Counter()


def tally(key, src, dst):
    """total / cross-component / cross-component with a NAMED target."""
    n[key + "_total"] += 1
    if dst and dst != src:
        n[key + "_cross_component"] += 1
        if dst != "core":
            n[key + "_cross_to_named_module"] += 1


php = {f: strip_php(read(f), keep_strings=True) for f in scope if f.endswith(".php")}

# ---- class index for hook/event class ownership --------------------------------
cls_owner = {}
for f in php:
    for name, _ in PhpFile(read(f)).classes:
        cls_owner.setdefault(name, module_of(f, prefixes))


def class_module(fq):
    fq = fq.replace("\\\\", "\\").lstrip("\\").lower()
    if fq in cls_owner:
        return cls_owner[fq]
    seg = fq.split("\\", 1)[0]
    return "core" if seg == "core" else seg if seg in mods else None


# ---- tables: db/install.xml ownership ------------------------------------------------
table_owner = {}
for f in scope:
    if f.endswith("db/install.xml"):
        for t in re.findall(r'<TABLE NAME="(\w+)"', read(f)):
            table_owner[t.lower()] = module_of(f, prefixes)

# ---- external functions registry: db/services.php ------------------------------------
ws_owner = {}
for f, text in php.items():
    if f.endswith("db/services.php"):
        for name in re.findall(r"['\"]([a-z0-9_]+)['\"]\s*=>\s*(?:\[|array\s*\()\s*['\"]classname['\"]", text):
            ws_owner[name] = module_of(f, prefixes)
        n["external_functions_declared"] += len(re.findall(r"['\"]classname['\"]\s*=>", text))

CALLBACK_RE = re.compile(r"(?<![\w>:])(component_callback|component_callback_exists|component_class_callback|"
                         r"get_plugins_with_function|get_plugin_list_with_function|plugin_callback|"
                         r"plugin_supports|get_plugin_list_with_file)\s*\(")
GETSTR_RE = re.compile(r"(?<![\w>:$])(?:get_string|lang_string|get_strings|print_string)\s*\(\s*"
                       r"(?:'[^']*'|\"[^\"]*\")\s*(?:,\s*(?:'([a-zA-Z0-9_]*)'|\"([a-zA-Z0-9_]*)\"|([^'\")]))|(\)))")
DB_RE = re.compile(r"\$DB->\w+\(\s*['\"]([a-z0-9_]+)['\"]")
SQL_RE = re.compile(r"\{([a-z0-9_]+)\}")
CAP_RE = re.compile(r"['\"]([a-z]+)/([a-z0-9_]+):[a-z0-9_]+['\"]")
INC_RE = re.compile(r"\b(?:require|include)(?:_once)?\b([^;]*?)['\"](/?[\w./\-]+\.php)['\"]")

for f, text in php.items():
    src = module_of(f, prefixes)
    n["legacy_callback_dispatch_sites"] += sum(1 for m in CALLBACK_RE.finditer(text)
                                               if not text[max(0, m.start() - 10):m.start()].rstrip().endswith("function"))
    n["event_trigger_sites"] += len(re.findall(r"->trigger\(\)", text))
    n["hook_dispatch_sites"] += len(re.findall(r"->dispatch\(", text))
    for m in GETSTR_RE.finditer(text):
        if m.group(3):                                   # component is an expression
            n["get_string_dynamic_component"] += 1
            continue
        comp = m.group(1) if m.group(1) is not None else m.group(2) or ""
        tally("get_string", src, component(comp))
    for m in DB_RE.finditer(text):
        if m.group(1) in table_owner:
            tally("db_table_api_access", src, table_owner[m.group(1)])
    for m in SQL_RE.finditer(text):
        if m.group(1) in table_owner:
            tally("db_table_sql_access", src, table_owner[m.group(1)])
    for m in CAP_RE.finditer(text):
        dst = "core" if m.group(1) == "moodle" else component(m.group(1) + "_" + m.group(2))
        if dst:
            tally("capability_string", src, dst)
    for m in INC_RE.finditer(text):
        pre, path = m.group(1), m.group(2)
        if "__DIR__" in pre or "dirname(__FILE__)" in pre:
            target = os.path.normpath(os.path.join(os.path.dirname(f), path.lstrip("/")))
        elif "libdir" in pre:
            target = os.path.normpath("public/lib/" + path.lstrip("/"))
        elif "dirroot" in pre and "admin" not in pre:
            target = os.path.normpath("public/" + path.lstrip("/"))
        else:
            n["include_path_unresolved"] += 1
            continue
        if target in php:
            tally("include_path", src, module_of(target, prefixes))
        else:
            n["include_path_unresolved"] += 1
    if f.endswith("db/hooks.php"):
        pf = PhpFile(read(f))
        for m in re.finditer(r"['\"]hook['\"]\s*=>\s*(?:(\\?[\w\\]+)::class|['\"]([\w\\]+)['\"])", text):
            fq = pf.fq_class(m.group(1)) if m.group(1) else m.group(2)
            tally("hook_callback_registrations", src, class_module(fq))
    if f.endswith("db/events.php"):
        for m in re.finditer(r"['\"]eventname['\"]\s*=>\s*['\"]([\w\\*]+)['\"]", text):
            tally("event_observer_registrations", src, class_module(m.group(1)))

# ---- JS (AMD/ES sources) and Mustache ---------------------------------------------------
for f in scope:
    src = module_of(f, prefixes)
    if f.endswith(".js") and "/amd/src/" in f:
        text = read(f)
        for m in re.finditer(r"methodname\s*:\s*['\"]([a-z0-9_]+)['\"]", text):
            tally("ajax_external_function_calls", src, ws_owner.get(m.group(1)))
        deps = re.findall(r"\bfrom\s+['\"]([a-z0-9_]+)/[^'\"]+['\"]", text)
        for block in re.findall(r"\b(?:define|require)\s*\(\s*\[([^\]]*)\]", text):
            deps += re.findall(r"['\"]([a-z0-9_]+)/[^'\"]+['\"]", block)
        for d in deps:
            dst = component(d)
            if dst:
                tally("amd_js_imports", src, dst)
    elif f.endswith(".mustache"):
        text = read(f)
        for m in re.finditer(r"\{\{>\s*([a-z0-9_]+)/", text):
            dst = component(m.group(1))
            if dst:
                tally("mustache_partial_includes", src, dst)
        for m in re.finditer(r"\{\{#\s*str\s*\}\}\s*\w+\s*,\s*([a-z0-9_]+)", text):
            tally("get_string", src, component(m.group(1)))

json.dump({**HEADER, "scope_note": "application scope of the frozen map; counts are sites, never merged into edges",
           "tables_indexed": len(table_owner), "external_functions_indexed": len(ws_owner),
           "channels": dict(sorted(n.items()))}, open(out, "w"), indent=1)
print(json.dumps(dict(sorted(n.items())), indent=1))
