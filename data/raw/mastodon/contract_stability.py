#!/usr/bin/env python3
"""Contract-stability proxy for mastodon/mastodon
(SHA 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456, cloned 2026-07-17 from
https://github.com/mastodon/mastodon.git).

Path-derived defined-symbol surface (Zeitwerk camelization of app/**/*.rb minus
app/javascript, Mastodon inflection acronyms) at the two latest repo-global
minor tags (v4.5.0 -> v4.6.0; patches and prereleases skipped per the playbook
tag rule). Stability = retained symbols / previous symbols. Adapter delta:
vanilla Rails has no public-surface convention (logged in the module-map md).
Run from the lab root: python3.13 data/raw/mastodon/contract_stability.py
"""
import json
import subprocess

ACR = {"activitypub": "ActivityPub", "activitystreams": "ActivityStreams",
       "ascii": "ASCII", "cli": "CLI", "deepl": "DeepL", "dsl": "DSL",
       "oauth": "OAuth", "oembed": "OEmbed", "ostatus": "OStatus",
       "pubsubhubbub": "PubSubHubbub", "rest": "REST", "rss": "RSS",
       "statsd": "StatsD", "seo": "SEO", "toc": "TOC", "url": "URL"}


def cam(seg):
    if seg in ACR:
        return ACR[seg]
    return "".join(ACR.get(p, p.capitalize()) for p in seg.split("_"))


LAYERS = {"chewy", "controllers", "helpers", "inputs", "lib", "mailers", "models",
          "policies", "presenters", "serializers", "services", "validators", "workers"}


def syms(tag):
    files = subprocess.run(["git", "ls-tree", "-r", "--name-only", tag, "--", "app"],
                           cwd="workdir/mastodon", capture_output=True, text=True,
                           check=True).stdout.split()
    out = set()
    for f in files:
        if not f.endswith(".rb") or f.startswith("app/javascript"):
            continue
        parts = f.split("/")
        if len(parts) < 3 or parts[1] not in LAYERS:
            continue
        segs = parts[2:]
        if segs[0] == "concerns":
            segs = segs[1:]
        if not segs:
            continue
        segs[-1] = segs[-1][:-3]
        out.add("::".join(cam(s) for s in segs))
    return out


prev, new = syms("v4.5.0"), syms("v4.6.0")
retained = len(prev & new)
print(json.dumps({"tag_prev": "v4.5.0", "tag_new": "v4.6.0",
                  "prev_symbols": len(prev), "new_symbols": len(new),
                  "retained": retained,
                  "contract_stability": round(retained / len(prev), 4),
                  "removed_examples": sorted(prev - new)[:10]}, indent=1))
