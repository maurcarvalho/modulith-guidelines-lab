#!/usr/bin/env python3.13
"""getsentry/sentry runtime-coupling channels invisible to the import graph.

Repo: https://github.com/getsentry/sentry
Pinned SHA: cd97a3d139ee7bbd1f8c983824435d574fd0d578 (clone 2026-07-17)

Counts wiring sites per channel over the mapped backend files of the frozen
map (data/module-maps/sentry.json; same classifier as scripts/sentry_graph.py).
Channel-scan rule: files under any migrations/ directory are skipped (frozen
schema snapshots repeat every historical FK string; they are not wiring sites).
Counts are reported, never merged into graph edges.

String FK resolution: a relational-field call whose first argument (or `to=`)
is a "label.Model" string is resolved through an index of class definitions in
mapped files (model files preferred); the site is cross-module when the
defining module differs from the declaring module. Names defined in more than
one module are counted as unresolved, never guessed.

Usage: python3.13 scripts/sentry_channels.py <repo_dir> <map_json> <graph_sites_json>
"""
import ast
import json
import os
import re
import sys
from collections import Counter, defaultdict

from sentry_graph import make_classifier

repo, map_path, sites_path = sys.argv[1:4]
mm = json.load(open(map_path))
classify = make_classifier(mm)
RES = mm["residual"]

FK_RE = re.compile(r"(ForeignKey|OneToOne\w*|ManyToManyField)$")
DJANGO_SIGNALS = {"pre_save", "post_save", "pre_delete", "post_delete", "m2m_changed",
                  "pre_init", "post_init", "pre_migrate", "post_migrate", "request_started",
                  "request_finished", "got_request_exception", "setting_changed",
                  "user_logged_in", "user_logged_out", "user_login_failed",
                  "connection_created", "class_prepared"}
SILO_DECO = re.compile(r"^(internal_)?(cell|control|all|region)_silo_(model|endpoint|view|function)$")

files = {}
for d, _dirs, fs in os.walk(os.path.join(repo, "src", "sentry")):
    for f in fs:
        if not f.endswith(".py"):
            continue
        rel = os.path.relpath(os.path.join(d, f), repo)
        mod = classify(rel)
        if mod is None or "/migrations/" in rel:
            continue
        files[rel] = mod

trees = {}
for rel in sorted(files):
    try:
        trees[rel] = ast.parse(open(os.path.join(repo, rel), encoding="utf8").read())
    except SyntaxError:
        pass


def name_of(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Call):
        return name_of(node.func)
    return None


# pass 1: class index + custom signal names
class_idx = defaultdict(set)        # class name -> {(module, is_model_file)}
signal_names = set(DJANGO_SIGNALS)
custom_signal_defs = 0
for rel, tree in trees.items():
    is_model_file = "/models/" in rel or rel.endswith("/models.py")
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            class_idx[node.name.lower()].add((files[rel], is_model_file))
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Call) \
                and (name_of(node.value.func) or "").endswith("Signal"):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Name):
                    signal_names.add(t.id)
                    custom_signal_defs += 1


def resolve_model(model_name):
    cands = class_idx.get(model_name.lower(), set())
    model_mods = {m for m, is_model in cands if is_model}
    mods = model_mods or {m for m, _ in cands}
    return next(iter(mods)) if len(mods) == 1 else None


c = Counter({"string_fk_unresolved": 0, "hybrid_cloud_fk_unresolved": 0})
per_module = defaultdict(Counter)
fk_pairs = Counter()
silo_kinds = Counter()


def bump(key, mod, n=1):
    c[key] += n
    per_module[key]["named" if mod != RES else "residual"] += n


def classify_fk(key, src_mod, target):
    c[key + "_sites"] += 1
    tgt_mod = resolve_model(target.split(".")[-1])
    if tgt_mod is None:
        c[key + "_unresolved"] += 1
    elif tgt_mod != src_mod:
        c[key + "_cross_module"] += 1
        kind = ("named_to_named" if RES not in (src_mod, tgt_mod)
                else "named_to_residual" if tgt_mod == RES else "residual_to_named")
        c[f"{key}_cross_{kind}"] += 1
        fk_pairs[f"{src_mod}->{tgt_mod}"] += 1


for rel, tree in trees.items():
    mod = files[rel]
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for deco in node.decorator_list:
                dn = name_of(deco) or ""
                if dn == "receiver":
                    bump("signal_receiver_decorator_sites", mod)
                    sig = name_of(deco.args[0]) if isinstance(deco, ast.Call) and deco.args else ""
                    if sig and "outbox" in sig:
                        bump("outbox_receiver_sites", mod)
                elif dn == "instrumented_task":
                    bump("task_definitions", mod)
                    if isinstance(deco, ast.Call) and any(
                            k.arg == "name" and isinstance(k.value, ast.Constant) for k in deco.keywords):
                        bump("task_name_string_registrations", mod)
                elif SILO_DECO.match(dn):
                    bump("silo_decorator_sites", mod)
                    silo_kinds[SILO_DECO.match(dn).group(3)] += 1
                elif dn in ("rpc_method", "cell_rpc_method", "regional_rpc_method"):
                    bump("rpc_method_decorator_sites", mod)
                elif dn == "register":
                    bump("registry_register_decorator_sites", mod)
            if isinstance(node, ast.ClassDef):
                bases = {name_of(b) for b in node.bases}
                if "RpcService" in bases:
                    bump("rpc_service_classes", mod)
                if "RpcModel" in bases:
                    bump("rpc_model_classes", mod)
        elif isinstance(node, ast.Call):
            fn = name_of(node.func) or ""
            if FK_RE.search(fn):
                target = node.args[0] if node.args else next(
                    (k.value for k in node.keywords if k.arg == "to"), None)
                if isinstance(target, ast.Constant) and isinstance(target.value, str) \
                        and "." in target.value:
                    key = "hybrid_cloud_fk" if fn == "HybridCloudForeignKey" else "string_fk"
                    classify_fk(key, mod, target.value)
            elif fn == "get_model" and isinstance(node.func, ast.Attribute) \
                    and name_of(node.func.value) == "apps":
                bump("apps_get_model_sites", mod)
            elif fn in ("import_string", "import_module"):
                bump("import_string_or_import_module_sites", mod)
            elif fn == "create_delegation":
                bump("rpc_create_delegation_sites", mod)
            elif fn in ("connect", "send", "send_robust") and isinstance(node.func, ast.Attribute) \
                    and name_of(node.func.value) in signal_names:
                bump("signal_connect_sites" if fn == "connect" else "signal_send_sites", mod)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
                and node.value.id == "OutboxCategory":
            bump("outbox_category_reference_sites", mod)

# settings-string channel (conf/server.py): dotted-path strings and task wiring
conf = open(os.path.join(repo, "src/sentry/conf/server.py"), encoding="utf8").read()
conf_tree = ast.parse(conf)
dotted = [n.value for n in ast.walk(conf_tree)
          if isinstance(n, ast.Constant) and isinstance(n.value, str)
          and re.fullmatch(r"sentry(\.\w+)+", n.value)]
c["settings_dotted_path_strings"] = len(dotted)
for node in ast.walk(conf_tree):
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        tgt = node.targets[0] if isinstance(node, ast.Assign) else node.target
        if isinstance(tgt, ast.Name) and tgt.id == "TASKWORKER_IMPORTS" and node.value is not None:
            c["taskworker_import_strings"] = sum(
                1 for n in ast.walk(node.value) if isinstance(n, ast.Constant))
    if isinstance(node, ast.Dict):
        for k, v in zip(node.keys, node.values):
            if isinstance(k, ast.Constant) and k.value == "task" and isinstance(v, ast.Constant):
                c["taskworker_schedule_task_name_strings"] += 1

# RPC service packages as import targets (already-visible edges; texture only)
sites = json.load(open(sites_path))
svc = [s for s in sites if "/services/" in s["imported"] and "services/nodestore" not in s["imported"]]
c["cross_module_import_sites_total"] = len(sites)
c["cross_module_import_sites_into_rpc_service_packages"] = len(svc)

out = {
    "repo": "getsentry/sentry", "url": "https://github.com/getsentry/sentry",
    "sha": "cd97a3d139ee7bbd1f8c983824435d574fd0d578", "clone_date": "2026-07-17",
    "scope": f"{len(files)} mapped non-migration .py files under src/sentry (frozen map exclusions)",
    "custom_signal_definitions": custom_signal_defs,
    "counts": dict(sorted(c.items())),
    "silo_decorator_kinds": dict(silo_kinds),
    "named_vs_residual": {k: dict(v) for k, v in sorted(per_module.items())},
    "cross_module_fk_pairs_top_string_plus_hybrid": dict(fk_pairs.most_common(25)),
}
print(json.dumps(out, indent=1))
