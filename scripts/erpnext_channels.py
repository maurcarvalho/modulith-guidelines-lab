#!/usr/bin/env python3
"""String-reference channel counts for frappe/erpnext (held-out replication, E1).

Repo: https://github.com/frappe/erpnext.git
SHA: ca5bec2b77b34c92f48eaa89ab258806c952dd3b (cloned 2026-07-17, group B)

The Frappe framework resolves most cross-module coupling by string. This script
COUNTS the wiring sites of four channels, each kept separate and none merged
into the import graph:
  1. DocType-name strings passed to the frappe document/query API in Python
     (get_doc family, get_all family, db.get_value family, query-builder
     DocType(), plus raw-SQL `tabX` references)
  2. dotted `erpnext.*` paths in erpnext/hooks.py
  3. dotted `erpnext.*` method strings in JS/TS/Vue/HTML (whitelisted-method
     calls) and in Python outside hooks.py
  4. DocType schema JSON Link / Table / Table MultiSelect field options
A site is cross-module when the referenced DocType (or dotted path) belongs to
a different module of the frozen map (data/module-maps/erpnext.json) than the
referencing file; the residual `core` counts as a module here and the
named-to-named subset is reported next to it. DocTypes not defined in this
repository (framework DocTypes such as User) are counted as `framework`.

Run from the lab root:
    python3.13 scripts/erpnext_channels.py   # writes data/raw/erpnext/channels.json
"""
import ast
import fnmatch
import json
import pathlib
import re
from collections import Counter, defaultdict

REPO = pathlib.Path("workdir/erpnext")
mm = json.load(open("data/module-maps/erpnext.json"))
NAMED, RESIDUAL, EXCL = set(mm["modules"]), mm["residual"], mm["exclude"]

FAMILIES = {
    "get_doc": {"frappe.get_doc", "frappe.new_doc", "frappe.get_cached_doc",
                "frappe.get_last_doc", "frappe.get_lazy_doc", "frappe.delete_doc",
                "frappe.get_meta", "frappe.copy_doc"},
    "get_all": {"frappe.get_all", "frappe.get_list", "frappe.db.get_all",
                "frappe.db.get_list"},
    "db_get_value": {"frappe.db.get_value", "frappe.db.get_values", "frappe.get_value",
                     "frappe.get_cached_value", "frappe.db.get_single_value",
                     "frappe.db.set_value", "frappe.db.set_single_value",
                     "frappe.db.exists", "frappe.db.count", "frappe.db.delete",
                     "frappe.db.get_cached_value"},
    "qb_doctype": {"frappe.qb.DocType", "frappe.qb.from_", "DocType"},
}
DOTTED = re.compile(r"^erpnext(\.[A-Za-z_]\w*)+$")
JS_DOTTED = re.compile(r"""["'`](erpnext(?:\.[A-Za-z_]\w*){2,})["'`]""")
SQL_TAB = re.compile(r"`tab([^`]+)`")


def module_of(rel):
    """Repo-relative path -> frozen-map module; None = excluded or out of scope."""
    if any(fnmatch.fnmatch(rel, g) for g in EXCL):
        return None
    parts = rel.split("/")
    if parts[0] == "erpnext" and len(parts) > 2 and parts[1] in NAMED:
        return parts[1]
    return RESIDUAL if parts[0] in ("erpnext", "banking") else None


def dotted_module(path):
    seg = path.split(".")
    return seg[1] if len(seg) > 1 and seg[1] in NAMED else RESIDUAL


def name_of(node):
    out = []
    while isinstance(node, ast.Attribute):
        out.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        out.append(node.id)
        return ".".join(reversed(out))
    return None


class Tally:
    """sites / cross-module / named-to-named / framework, plus top pairs."""

    def __init__(self):
        self.c = Counter()
        self.pairs = Counter()

    def add(self, src, dst):
        self.c["sites"] += 1
        if dst is None:
            self.c["framework_or_unresolved_target"] += 1
        elif src == dst:
            self.c["same_module"] += 1
        else:
            self.c["cross_module"] += 1
            self.pairs[f"{src}->{dst}"] += 1
            if RESIDUAL not in (src, dst):
                self.c["cross_module_named_to_named"] += 1

    def out(self):
        keys = ["sites", "same_module", "cross_module", "cross_module_named_to_named",
                "framework_or_unresolved_target"]
        return {**{k: self.c[k] for k in keys},
                "distinct_cross_module_pairs": len(self.pairs),
                "top_pairs": dict(self.pairs.most_common(10))}


def main():
    files = sorted(str(p.relative_to(REPO)) for root in ("erpnext", "banking")
                   for p in REPO.joinpath(root).rglob("*") if p.is_file())

    # DocType index: name -> frozen-map module (by path; module field cross-checked).
    doctype, schemas, mismatch = {}, [], 0
    for rel in files:
        if not re.fullmatch(r"erpnext/.*/doctype/([^/]+)/\1\.json", rel):
            continue
        d = json.loads(REPO.joinpath(rel).read_text(encoding="utf-8"))
        if d.get("doctype") != "DocType":
            continue
        mod = module_of(rel)
        doctype[d["name"]] = mod
        schemas.append((rel, mod, d))
        if d.get("module", "").lower().replace(" ", "_") != mod:
            mismatch += 1

    api = {k: Tally() for k in FAMILIES}
    sql, hooks, py_dotted, js_dotted, links = Tally(), Tally(), Tally(), Tally(), Tally()
    hook_kinds, whitelist, dyn_links = Counter(), Counter(), 0

    for rel in files:
        src = module_of(rel)
        if src is None:
            continue
        if rel.endswith(".py"):
            tree = ast.parse(REPO.joinpath(rel).read_text(encoding="utf-8"))
            is_hooks = rel == "erpnext/hooks.py"
            if is_hooks:
                for top in tree.body:
                    if isinstance(top, ast.Assign) and isinstance(top.targets[0], ast.Name):
                        n = sum(1 for x in ast.walk(top) if isinstance(x, ast.Constant)
                                and isinstance(x.value, str) and DOTTED.match(x.value))
                        if n:
                            hook_kinds[top.targets[0].id] += n
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if any((name_of(d.func if isinstance(d, ast.Call) else d) or "")
                           .endswith("frappe.whitelist") for d in node.decorator_list):
                        whitelist[src] += 1
                elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                    if DOTTED.match(node.value):
                        (hooks if is_hooks else py_dotted).add(src, dotted_module(node.value))
                    for t in SQL_TAB.findall(node.value):
                        if t in doctype:
                            sql.add(src, doctype[t])
                elif isinstance(node, ast.Call) and node.args:
                    fam = next((k for k, v in FAMILIES.items() if name_of(node.func) in v), None)
                    if not fam:
                        continue
                    a = node.args[0]
                    if isinstance(a, ast.Dict):  # frappe.get_doc({"doctype": "X", ...})
                        a = next((v for k, v in zip(a.keys, a.values)
                                  if isinstance(k, ast.Constant) and k.value == "doctype"), None)
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        api[fam].add(src, doctype.get(a.value))
        elif rel.rsplit(".", 1)[-1] in ("js", "ts", "vue", "html"):
            text = REPO.joinpath(rel).read_text(encoding="utf-8", errors="replace")
            for m in JS_DOTTED.findall(text):
                js_dotted.add(src, dotted_module(m))

    for rel, mod, d in schemas:
        if module_of(rel) is None:
            continue
        for f in d.get("fields", []):
            if f.get("fieldtype") in ("Link", "Table", "Table MultiSelect") and f.get("options"):
                links.add(mod, doctype.get(f["options"]))
            elif f.get("fieldtype") == "Dynamic Link":
                dyn_links += 1

    out = {
        "repo": "frappe/erpnext", "url": "https://github.com/frappe/erpnext.git",
        "sha": "ca5bec2b77b34c92f48eaa89ab258806c952dd3b", "clone_date": "2026-07-17",
        "rule": "counts only; no channel is merged into graph edges. cross_module = "
                "referenced DocType/path owned by another frozen-map module (residual "
                "core counts as a module); framework_or_unresolved_target = DocType not "
                "defined in this repository.",
        "doctypes_indexed": len(doctype),
        "doctypes_per_module": dict(sorted(Counter(doctype.values()).items())),
        "doctype_module_field_vs_path_mismatches": mismatch,
        "py_doctype_string_api": {k: v.out() for k, v in api.items()},
        "py_raw_sql_tab_refs": sql.out(),
        "hooks_dotted_paths": {**hooks.out(), "by_hook": dict(hook_kinds.most_common())},
        "js_whitelisted_method_strings": js_dotted.out(),
        "py_dotted_path_strings_outside_hooks": py_dotted.out(),
        "whitelisted_functions_defined": {"total": sum(whitelist.values()),
                                          "per_module": dict(sorted(whitelist.items()))},
        "doctype_json_link_fields": {**links.out(), "dynamic_link_fields": dyn_links},
    }
    json.dump(out, open("data/raw/erpnext/channels.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
