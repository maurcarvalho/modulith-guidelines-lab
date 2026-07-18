#!/usr/bin/env python3
"""Aggregate data/screening/*.json into data/repos.csv and apply the corpus selection.

Selection (stratification to 30) is encoded here explicitly; rationale in
analysis/SELECTION.md. Gates-passed repos not drawn get exclusion_reason
not-selected-stratification per the closed vocabulary.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

SELECTED = {
    # ruby-rails (8): 4 enforced vs 4 unenforced = the within-Rails contrast
    "gitlabhq/gitlabhq", "spree/spree", "solidusio/solidus", "instructure/canvas-lms",
    "opf/openproject", "discourse/discourse", "mastodon/mastodon", "forem/forem",
    # ts-js (8)
    "elastic/kibana", "n8n-io/n8n", "TryGhost/Ghost", "strapi/strapi",
    "backstage/backstage", "vendure-ecommerce/vendure", "documenso/documenso",
    "outline/outline",
    # python (5)
    "home-assistant/core", "PostHog/posthog", "zulip/zulip", "wagtail/wagtail",
    "ietf-tools/datatracker",
    # php (4)
    "shopware/shopware", "Sylius/Sylius", "magento/magento2", "koel/koel",
    # jvm (3)
    "keycloak/keycloak", "elastic/elasticsearch", "apache/ofbiz-framework",
    # other (2): dotnet + elixir
    "OrchardCMS/OrchardCore", "plausible/analytics",
}


def normalize_ecosystem(raw: str) -> str:
    s = (raw or "").lower()
    if "ruby" in s or "rails" in s:
        return "ruby-rails"
    if "clojure" in s:
        return "other"
    if "ts" in s and "js" in s or "typescript" in s or "javascript" in s:
        return "ts-js"
    if "python" in s:
        return "python"
    if "php" in s:
        return "php"
    if "jvm" in s or "java" in s:
        return "jvm"
    if "c#" in s or "dotnet" in s or ".net" in s:
        return "dotnet"
    if "go" == s or s.startswith("go"):
        return "go"
    if "elixir" in s:
        return "elixir"
    return "other"


def main() -> None:
    rows = []
    for f in sorted((DATA / "screening").glob("*.json")):
        j = json.loads(f.read_text())
        name = j["name"]
        gates = j.get("gates_passed", False)
        included = gates and name in SELECTED
        if included:
            reason = ""
        elif gates:
            reason = "not-selected-stratification"
        else:
            reason = j.get("exclusion_reason") or "out-of-population"
        rows.append({
            "name": name,
            "url": j.get("url", ""),
            "sha": j.get("sha", ""),
            "group": j.get("group", ""),
            "ecosystem": normalize_ecosystem(j.get("ecosystem", "")),
            "loc": j.get("loc_application", ""),
            "commits24mo": j.get("commits24mo", ""),
            "modules": j.get("modules_named") if j.get("modules_named") is not None else "",
            "map_method": (j.get("map_method") or "").split(" ")[0].split("(")[0] or "",
            "merge_convention": j.get("merge_convention") or "",
            "included": "true" if included else "false",
            "exclusion_reason": reason,
        })

    # map_method must fit the enum; normalize the free-text variants
    for r in rows:
        m = r["map_method"].lower()
        if m.startswith("explicit"):
            r["map_method"] = "explicit-config"
        elif m.startswith("structural"):
            r["map_method"] = "structural"
        elif m.startswith("documented"):
            r["map_method"] = "documented"
        else:
            r["map_method"] = ""

    header = ["name", "url", "sha", "group", "ecosystem", "loc", "commits24mo",
              "modules", "map_method", "merge_convention", "included", "exclusion_reason"]
    with open(DATA / "repos.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header)
        w.writeheader()
        w.writerows(rows)

    inc = [r for r in rows if r["included"] == "true"]
    print(f"rows={len(rows)} included={len(inc)}")
    from collections import Counter
    print("ecosystems:", dict(Counter(r['ecosystem'] for r in inc)))
    print("groups:", dict(Counter(r['group'] for r in inc)))


if __name__ == "__main__":
    main()
