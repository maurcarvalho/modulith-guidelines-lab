#!/usr/bin/env python3.13
"""joomla/joomla-cms: count the runtime-coupling channels the static graph cannot see.

Repo: https://github.com/joomla/joomla-cms.git
Pinned SHA: 32122f5d747dcf485e6c4e944a426f18b44e1fc9 (clone date 2026-07-17)

Counts only; nothing here is merged into graph edges. Every count is a number of
wiring SITES in the application scope of data/module-maps/joomla.json; a site is
"cross-extension" when the extension it names maps to a module other than the
module owning the file. PHP is scanned with comments blanked and strings kept;
XML is scanned raw. Rules:

EVENTS   dispatch site = dispatch( / triggerEvent( / dispatchEvent( with a string
         literal 'onXxx' first argument. Subscription = a key of a plugin's
         getSubscribedEvents() array, or (legacy plugins without that method) a
         public function onXxx. Cross-extension pair = distinct (dispatching
         module, subscribing plugin, event name) with different modules.
BOOT     bootComponent('com_x') / bootModule('mod_x', client) / bootPlugin(name,
         group) with literal names; variable arguments are counted as dynamic.
HTML     HTMLHelper::_('key.method'): key owner = the module whose file calls
         getRegistry()->register('key', ...); keys registered by several modules
         are ambiguous; unregistered keys are framework helpers (residual).
FORMXML  addfieldprefix / addruleprefix / addfilterprefix namespaces resolved
         through the manifest namespace map; addfieldpath / addrulepath /
         addformpath resolved by directory.
TABLES   '#__name' in PHP strings. Owner = the single named module with a
         */Table/*.php class whose constructor names the table; else the residual
         when a framework Table class names it; else unowned (schema lives in the
         shared installer SQL, so no other ownership artifact exists).

Usage (lab root):
  python3.13 scripts/joomla_channels.py workdir/joomla data/raw/joomla/channels.json
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from joomla_graph import HEADER, RESIDUAL, load_map, module_of, namespace_map, scope_files  # noqa: E402
from moodle_graph import strip_php  # noqa: E402

root, out = sys.argv[1], sys.argv[2]
mm, prefixes = load_map()
scope = scope_files(root, mm)
read = lambda f: open(os.path.join(root, f), encoding="utf-8", errors="replace").read()
nsmap = namespace_map(root, scope, prefixes)
ns_sorted = sorted(nsmap, key=len, reverse=True)
php = {f: strip_php(read(f), keep_strings=True) for f in scope if f.endswith(".php")}
mod = {f: module_of(f, prefixes) for f in scope}
n = Counter()


def tally(key, src, dst):
    n[key + "_total"] += 1
    if dst and dst != src:
        n[key + "_cross_extension"] += 1
        if dst != RESIDUAL and src != RESIDUAL:
            n[key + "_cross_named_to_named"] += 1


# ---- plugin events -----------------------------------------------------------
DISPATCH = re.compile(r"(?:->dispatch|triggerEvent|dispatchEvent)\(\s*['\"](on[A-Z]\w*)['\"]")
SUBS = re.compile(r"function\s+getSubscribedEvents\s*\([^)]*\)[^{]*\{(.*?)\n    \}", re.S)
dispatchers, subscribers = defaultdict(set), defaultdict(set)
for f, code in php.items():
    for m in DISPATCH.finditer(code):
        n["plugin_event_dispatch_sites"] += 1
        n["plugin_event_dispatch_sites_in_" + ("residual" if mod[f] == RESIDUAL else "named")] += 1
        dispatchers[m.group(1).lower()].add(mod[f])
    if mod[f].startswith("plg_"):
        s = SUBS.search(code)
        names = (re.findall(r"['\"](on[A-Z]\w*)['\"]\s*=>", s.group(1)) if s else
                 re.findall(r"public\s+function\s+(on[A-Z]\w*)\s*\(", code))
        n["plugin_event_subscriptions"] += len(names)
        n["plugin_event_subscriptions_legacy_method"] += 0 if s else len(names)
        for e in names:
            subscribers[e.lower()].add(mod[f])
pairs = {(d, p, e) for e, ps in subscribers.items() for p in ps for d in dispatchers.get(e, ()) if d != p}
n["plugin_event_cross_extension_pairs"] = len(pairs)
n["plugin_event_cross_pairs_named_dispatcher"] = sum(1 for d, _, _ in pairs if d != RESIDUAL)
n["plugin_event_subscriptions_without_literal_dispatch"] = sum(
    len(ps) for e, ps in subscribers.items() if e not in dispatchers)

# ---- string boots --------------------------------------------------------------
for f, code in php.items():
    for m in re.finditer(r"\bboot(Component|Module|Plugin)\(\s*(['\"]([\w-]+)['\"])?"
                         r"(?:\s*,\s*['\"](\w+)['\"])?", code):
        kind, lit, second = m.group(1), m.group(3), m.group(4)
        key = "boot_" + kind.lower()
        if not lit:
            n[key + "_dynamic"] += 1
            continue
        if kind == "Component":
            dst = lit if lit in mm["modules"] else None
        elif kind == "Module":
            dst = {"site": "site/", "administrator": "admin/"}.get(second or "", "?") + lit
            dst = dst if dst in mm["modules"] else None
        else:
            dst = f"plg_{second}_{lit}" if second and f"plg_{second}_{lit}" in mm["modules"] else None
        tally(key, mod[f], dst)

# ---- HTMLHelper string service lookups -------------------------------------------
owners = defaultdict(set)
for f, code in php.items():
    for m in re.finditer(r"getRegistry\(\)->register\(\s*['\"](\w+)['\"]", code):
        owners[m.group(1).lower()].add(mod[f])
for f, code in php.items():
    for m in re.finditer(r"HTMLHelper::_\(\s*['\"]([\w.]+)['\"]", code):
        key = m.group(1).lower().split(".")[0] if "." in m.group(1) else None
        own = owners.get(key, set())
        if len(own) > 1:
            n["htmlhelper_ambiguous_key"] += 1
            n["htmlhelper_total"] += 1
        else:
            tally("htmlhelper", mod[f], next(iter(own)) if own else RESIDUAL)

# ---- form / manifest XML class references -----------------------------------------
dirs = sorted(((p, m_) for p, m_ in prefixes), key=lambda x: -len(x[0]))
for f in scope:
    if not f.endswith(".xml"):
        continue
    for m in re.finditer(r"\badd(field|rule|filter|form)(prefix|path)\s*=\s*\"([^\"]+)\"", read(f)):
        val = m.group(3).strip()
        if m.group(2) == "prefix":
            low = val.strip("\\").lower() + "\\"
            dst = next((nsmap[p] for p in ns_sorted if low.startswith(p + "\\")), None)
            dst = dst or (RESIDUAL if low.startswith("joomla\\cms\\") else None)
        else:
            d = val.strip("/") + "/"
            dst = next((m_ for p, m_ in dirs if d.startswith(p)), RESIDUAL)
        tally("form_xml_class_ref", mod[f], dst)
        if dst is None:
            n["form_xml_class_ref_unresolved"] += 1

# ---- cross-extension table access ---------------------------------------------------
claims = defaultdict(set)
for f, code in php.items():
    if "/Table/" in f:
        for m in re.finditer(r"parent::__construct\(\s*['\"](#__\w+)['\"]", code):
            claims[m.group(1).lower()].add(mod[f])
owner = {}
for t, ms in claims.items():
    named = ms - {RESIDUAL}
    owner[t] = next(iter(named)) if len(named) == 1 else (RESIDUAL if RESIDUAL in ms else None)
tables_cross = Counter()
for f, code in php.items():
    for m in re.finditer(r"#__[a-z0-9_]*[a-z0-9]", code):
        own = owner.get(m.group(0).lower())
        n["table_access_total"] += 1
        if own is None:
            n["table_access_unowned_table"] += 1
        elif own != mod[f]:
            n["table_access_cross_extension"] += 1
            if own != RESIDUAL and mod[f] != RESIDUAL:
                n["table_access_cross_named_to_named"] += 1
                tables_cross[m.group(0).lower()] += 1

n["di_service_provider_files"] = sum(1 for f in php if f.endswith("services/provider.php"))
res = {**HEADER, "channels": dict(sorted(n.items())),
       "tables_with_owner": {"named": sum(1 for o in owner.values() if o not in (None, RESIDUAL)),
                             "residual": sum(1 for o in owner.values() if o == RESIDUAL),
                             "conflicting_named_claims": sum(1 for o in owner.values() if o is None)},
       "top_cross_named_tables": tables_cross.most_common(10),
       "htmlhelper_registered_keys": {k: sorted(v) for k, v in sorted(owners.items())}}
json.dump(res, open(out, "w"), indent=1)
print(json.dumps({k: res[k] for k in ("channels", "tables_with_owner", "top_cross_named_tables")}, indent=1))
