#!/usr/bin/env python3.13
"""String-reference (static-graph-invisible) channel counts for saleor/saleor.

Repo: https://github.com/saleor/saleor.git
SHA: 5656e26e190fd42a022145591e01edec264ae398 (cloned 2026-07-17)

Counts wiring sites per channel over the files the frozen module map keeps
(scripts/saleor_graph.owner: tests, conftest, test_* excluded). Migrations are
counted apart where the channel is migration-heavy. Counts are reported in
data/raw/saleor/channels.json and never merged into graph edges.

Run from the lab root:
    python3.13 scripts/saleor_channels.py
"""
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, "scripts")
from saleor_graph import HEADER, REPO, owner  # noqa: E402

FILES = {}
for dp, _, fns in os.walk(os.path.join(REPO, "saleor")):
    for fn in fns:
        rel = os.path.relpath(os.path.join(dp, fn), REPO)
        if owner(rel):
            FILES[rel] = open(os.path.join(dp, fn), encoding="utf-8").read()
APP = {rel: FILES[rel] for rel in FILES if "/migrations/" not in rel}
MIG = {rel: FILES[rel] for rel in FILES if "/migrations/" in rel}


def hits(pattern, files=APP, flags=re.M):
    """[(relpath, match)] for every regex match."""
    rx = re.compile(pattern, flags)
    return [(rel, m) for rel, src in sorted(files.items()) for m in rx.finditer(src)]


def by_module(found):
    return dict(sorted(Counter(owner(rel) for rel, _ in found).items()))


out = dict(HEADER, scope="files kept by the frozen map; non-migration unless noted")
ch = {}

# 1. Django string foreign keys ("app.Model" / "Model" / "self")
fk = hits(r"(?:ForeignKey|OneToOneField|ManyToManyField)\(\s*[\"']([A-Za-z_]+(?:\.[A-Za-z_]+)?)[\"']")
cross = [(rel, m) for rel, m in fk
         if "." in m.group(1) and m.group(1).split(".")[0] != owner(rel)]
ch["string_fk_total"] = len(fk)
ch["string_fk_cross_app"] = len(cross)
out["string_fk_cross_app_pairs"] = dict(sorted(Counter(
    owner(rel) + "->" + m.group(1).split(".")[0] for rel, m in cross).items()))

# 2. apps.get_model("app", "Model")
gm = r"apps\.get_model\(\s*[\"'](\w+)[\"']"
ch["apps_get_model_runtime"] = len(hits(gm))
ch["apps_get_model_migrations"] = len(hits(gm, MIG))

# 3. dotted-path dynamic imports
ch["import_string_or_import_module_sites"] = len(hits(r"\bimport_string\(|\bimport_module\("))

# 4. Django signals (AGENTS.md bans them except post_migrate)
sig = hits(r"@receiver\(|=\s*Signal\(|\b(?:pre|post|m2m)_\w+\.connect\(")
ch["django_signal_wiring_sites"] = len(sig)
out["django_signal_wiring_by_module"] = by_module(sig)

# 5. Celery
ch["celery_task_defs"] = len(hits(r"^\s*@(?:app|celery_app)\.task\b|^\s*@shared_task\b"))
ch["celery_task_defs_migrations"] = len(
    hits(r"^\s*@(?:app|celery_app)\.task\b|^\s*@shared_task\b", MIG))
ch["celery_explicit_task_name_strings"] = len(hits(r"\.task\([^)]*\bname=[\"']"))
ch["celery_send_task_by_name_sites"] = len(hits(r"\bsend_task\("))
ch["celery_beat_schedule_task_strings"] = len(
    hits(r"[\"']task[\"']:\s*[\"']saleor\.", {"saleor/settings.py": FILES["saleor/settings.py"]}))

# 6. Webhook event names (string event codes, saleor/webhook/event_types.py)
ev_src = {"saleor/webhook/event_types.py": FILES["saleor/webhook/event_types.py"]}
ch["webhook_event_names_defined"] = len(hits(r"^    [A-Z][A-Z_0-9]+ = \"[a-z_0-9]+\"$", ev_src))
ev = [(rel, m) for rel, m in hits(r"WebhookEvent(?:Async|Sync)Type\.[A-Z][A-Z_0-9]+")
      if owner(rel) != "webhook"]
ch["webhook_event_name_reference_sites_outside_webhook"] = len(ev)
out["webhook_event_name_reference_sites_by_module"] = by_module(ev)

# 7. GraphQL type-registry strings (graphene lazy dotted type paths) and
#    dataloader context keys (string registry on the request context)
lazy = [(rel, m) for rel, m in hits(r"[\"'](saleor\.graphql\.[A-Za-z_.]+\.[A-Z]\w+)[\"']")]
ch["graphql_lazy_type_path_strings"] = len(lazy)
ch["graphql_dataloader_context_keys"] = len(hits(r"^\s*context_key\s*=\s*[\"']"))

# 8. Plugin manager hook dispatch (method name passed as a string)
mgr = {"saleor/plugins/manager.py": FILES["saleor/plugins/manager.py"]}
ch["plugin_manager_string_method_dispatch_sites"] = len(hits(
    r"self\.__run_(?:method_on_plugins|method_on_single_plugin|"
    r"plugin_method_until_first_success|tax_method_until_first_success|payment_method)\(",
    mgr))
ch["get_plugins_manager_call_sites_outside_plugins"] = len(
    [1 for rel, _ in hits(r"\bget_plugins_manager\(") if owner(rel) != "plugins"])

# 9. Settings dotted strings ("saleor.x.y"), INSTALLED_APPS entries excluded
st = FILES["saleor/settings.py"]
total = len(re.findall(r"[\"']saleor\.[A-Za-z_.]+[\"']", st))
installed = len(re.findall(r"[\"']saleor\.[A-Za-z_.]+[\"']",
                           st[st.index("INSTALLED_APPS = ["):st.index("]", st.index("INSTALLED_APPS = ["))]))
ch["settings_dotted_string_refs"] = total - installed

out["string_reference_channels"] = ch
json.dump(out, open("data/raw/saleor/channels.json", "w"), indent=1)
print(json.dumps(out, indent=1))
