#!/usr/bin/env python3
"""Runtime-coupling channel counts for netbox-community/netbox (extension E1).

Repo: https://github.com/netbox-community/netbox.git
SHA: 5d05fcc9832b6e039c174ab8afbaa2a9b1ad3579 (cloned 2026-07-17, group B)

Counts wiring sites invisible to the static import graph, in the same file
scope as the graph (13 top-level packages under netbox/, migrations/ and tests/
excluded). Counts are matching source LINES per regex (multi-line field
declarations are handled for string FKs by scanning the whole call). Channels
are reported separately and never merged into graph edges.

Run from the lab root:
    python3.13 scripts/netbox_channels.py [--show <channel>]
Output: data/raw/netbox/channels.json
"""
import json
import pathlib
import re
import sys
from collections import defaultdict

sys.path.insert(0, "scripts")
from netbox_graph import PACKAGES, SRC, owner

# relation field call with a quoted 'app.Model' target (first positional or to=/through=)
REL = re.compile(
    r"\b(ForeignKey|OneToOneField|ManyToManyField|GenericRelation)\(\s*"
    r"(?:to\s*=\s*)?['\"]([A-Za-z_]+)\.([A-Za-z_]+)['\"]", re.S)
THROUGH = re.compile(r"\bthrough\s*=\s*['\"]([A-Za-z_]+)\.([A-Za-z_]+)['\"]")
APPS = "circuits|dcim|ipam|tenancy|virtualization|vpn|wireless|extras|core|users|account"

LINE_PATTERNS = {
    # signals
    "signal_receiver_decorators": r"@receiver\(",
    "signal_connect_calls": r"\b((pre|post)_[a-z_]+|m2m_changed)\.connect\(",  # not proxy.connect
    "signal_definitions": r"=\s*Signal\(",
    "signal_send_calls": r"(?<!session)\.send(_robust)?\(\s*(sender|self|[A-Za-z_.]+,)",
    # registries
    "registry_subscript_sites": r"\bregistry\[",
    # Django Field.register_lookup and RQ register_birth/register_worker are framework-internal
    "register_decorator_or_call_sites":
        r"\bregister_(?!lookup|birth|worker)[a-z_]+\(|@register_(?!lookup)[a-z_]+\b",
    # ContentType / ObjectType lookups and generic relations
    "contenttype_lookup_sites":
        r"\b(ContentType|ObjectType)\.objects\b|\bget_for_models?\(|\bget_by_natural_key\(|\.model_class\(\)",
    "generic_foreign_key_fields": r"\bGenericForeignKey\(",
    # other string references
    "apps_get_model_sites": r"\bapps\.get_model\(|\bget_model\(",
    "import_string_or_module_sites": r"\bimport_module\(|\bimport_string\(",
    "app_label_dotted_string_literals": rf"['\"]({APPS})\.[a-z_]+['\"]",
    "rq_job_wiring_sites": r"@system_job\(|\.enqueue(_once)?\(",
}


def main():
    show = sys.argv[2] if len(sys.argv) == 3 and sys.argv[1] == "--show" else None
    counts = defaultdict(int)
    per_module = defaultdict(lambda: defaultdict(int))
    fk_total = fk_cross = through_total = through_cross = 0
    fk_cross_pairs = defaultdict(int)
    compiled = {k: re.compile(v) for k, v in LINE_PATTERNS.items()}
    base = pathlib.Path(SRC)
    for pkg in PACKAGES:
        for p in sorted(base.joinpath(pkg).rglob("*.py")):
            rel = p.relative_to(base)
            mod = owner(str(rel)[:-3].replace("/", "."))
            if mod is None:
                continue
            text = p.read_text(encoding="utf-8")
            for m in REL.finditer(text):
                fk_total += 1
                if m.group(2) != pkg:
                    fk_cross += 1
                    fk_cross_pairs[f"{mod}->{m.group(2)}"] += 1
                    if show == "string_fk_cross_app":
                        print(rel, m.group(0).replace("\n", " "))
            for m in THROUGH.finditer(text):
                through_total += 1
                through_cross += m.group(1) != pkg
            for i, line in enumerate(text.splitlines(), 1):
                if line.lstrip().startswith("#"):
                    continue
                for k, rx in compiled.items():
                    if rx.search(line):
                        counts[k] += 1
                        per_module[k][mod] += 1
                        if show == k:
                            print(f"{rel}:{i}: {line.strip()}")
    out = {
        "repo": "netbox-community/netbox",
        "url": "https://github.com/netbox-community/netbox.git",
        "sha": "5d05fcc9832b6e039c174ab8afbaa2a9b1ad3579",
        "clone_date": "2026-07-17",
        "scope": "netbox/{13 packages}/**/*.py excluding migrations/ and tests/; "
                 "comment lines skipped; counts are matching lines per pattern",
        "patterns": dict(LINE_PATTERNS, string_fk=REL.pattern, string_m2m_through=THROUGH.pattern),
        "channels": {
            "string_fk_total": fk_total,
            "string_fk_cross_app": fk_cross,
            "string_m2m_through_total": through_total,
            "string_m2m_through_cross_app": through_cross,
            **{k: counts[k] for k in LINE_PATTERNS},
        },
        "string_fk_cross_app_pairs": dict(sorted(fk_cross_pairs.items())),
        "per_module": {k: dict(sorted(v.items())) for k, v in per_module.items()},
    }
    if not show:
        json.dump(out, open("data/raw/netbox/channels.json", "w"), indent=1)
        print(json.dumps({k: out[k] for k in ("channels", "string_fk_cross_app_pairs")}, indent=1))


if __name__ == "__main__":
    main()
