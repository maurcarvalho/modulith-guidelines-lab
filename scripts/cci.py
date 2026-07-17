#!/usr/bin/env python3
"""Change Coupling Index per MEASUREMENT_PLAYBOOK.md section 4.

Usage: python3 scripts/cci.py <repo_root> <module_map_json> <out_json> [since_iso]

Denominator rule: a window counts the last N non-merge commits touching >= 1
mapped module file; commits touching only unmapped paths are skipped. Module
test files count as module files. Lockfiles and generated dirs excluded.
Windows: N=50, N=200, and 12 months (since_iso, default 12 months before HEAD).
Per-PR variant computed only when >= 50% of counted window commits carry
'(#NNNN)' squash linkage in the subject; else nc no-pr-linkage.
"""
import json, re, subprocess, sys
from collections import Counter

repo, map_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
since = sys.argv[4] if len(sys.argv) > 4 else None
mm = json.load(open(map_path))
prefixes = {}
for name, globs in mm["modules"].items():
    for g in globs:
        prefixes[g.split("**")[0].rstrip("/") + "/"] = name

EXCL = re.compile(r"(package-lock\.json|yarn\.lock|\.min\.(js|css)$|/Migrations/|/bin/|/obj/|/node_modules/)")

def module_of(path):
    if EXCL.search("/" + path):
        return None
    for p, name in prefixes.items():
        if path.startswith(p):
            return name
    return None

def run(args):
    return subprocess.run(["git", "-C", repo, "-c", "core.commitGraph=false"] + args, capture_output=True, text=True, check=True).stdout

def commits(extra):
    raw = run(["log", "--no-renames", "--name-only", "--no-merges", "--pretty=format:@%H|%cI|%s"] + extra)
    out = []
    cur = None
    for line in raw.splitlines():
        if line.startswith("@") and "|" in line:
            cur = {"sha": line[1:41], "subject": line.split("|", 2)[2], "files": []}
            out.append(cur)
        elif line.strip() and cur is not None:
            cur["files"].append(line.strip())
    return out

def window(cs, n=None):
    counted = []
    for c in cs:
        mods = {m for m in (module_of(f) for f in c["files"]) if m}
        if mods:
            counted.append((c, mods))
            if n and len(counted) == n:
                break
    return counted

def cci_of(counted):
    if not counted:
        return None
    multi = sum(1 for _, mods in counted if len(mods) >= 2)
    spans = Counter(len(mods) for _, mods in counted)
    mean_span = sum(len(mods) for _, mods in counted) / len(counted)
    return {"cci": multi / len(counted), "commits_counted": len(counted),
            "multi_module": multi, "mean_span": round(mean_span, 3),
            "span_histogram": dict(sorted(spans.items()))}

all_recent = commits(["-n", "8000"])
w50 = window(all_recent, 50)
w200 = window(all_recent, 200)
since_arg = since or "12 months ago"
w12 = window(commits(["--since", since_arg]))

res = {"n50": cci_of(w50), "n200": cci_of(w200), "months12": cci_of(w12), "since": since_arg}

# per-PR variant on the N=200 window
linked = [(c, mods, re.search(r"\(#(\d+)\)", c["subject"]) or re.search(r"#(\d+)", c["subject"]))
          for c, mods in w200]
share = sum(1 for _, _, m in linked if m) / len(linked) if linked else 0
res["pr_linkage_share_n200"] = round(share, 3)
if share >= 0.5:
    groups = {}
    for c, mods, m in linked:
        key = m.group(1) if m else c["sha"]
        groups.setdefault(key, set()).update(mods)
    multi = sum(1 for mods in groups.values() if len(mods) >= 2)
    res["per_pr"] = {"cci": multi / len(groups), "units": len(groups)}
else:
    res["per_pr"] = {"nc": "no-pr-linkage"}

json.dump(res, open(out_path, "w"), indent=2)
print(json.dumps(res, indent=1))
