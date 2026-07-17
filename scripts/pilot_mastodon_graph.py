#!/usr/bin/env python3
"""Pilot: constant-resolution module graph for mastodon/mastodon (group C control).

Module map: data/module-maps/mastodon.md (frozen). Zeitwerk path->constant
convention derives defined constants; a whole-word scan (comments and most string
literals stripped, class_name:/to_s-style string constants counted separately)
resolves references. Precision limits documented in the module-map log.

Outputs (stdout JSON): module graph, fan metrics, SCC cycles, instability,
newman_q (file-level graph, module partition), dependency_attraction,
god_modules, cross-module reference sites (for ISI sampling).
"""
import os, re, sys, json, fnmatch, collections

REPO = sys.argv[1] if len(sys.argv) > 1 else "workdir/mastodon"

# ---- module map: ordered (module, glob) rules; first match wins ----
RULES = [
    ("cli", "lib/mastodon/cli/**"),
    ("fasp", "app/controllers/api/fasp/**"),
    ("fasp", "app/lib/fasp/**"), ("fasp", "app/models/fasp/**"),
    ("fasp", "app/models/fasp.rb"), ("fasp", "app/workers/fasp/**"),
    ("trends", "app/models/trends/**"), ("trends", "app/models/trends.rb"),
    ("trends", "app/controllers/api/v1/trends/**"),
    ("web_push", "app/controllers/api/web/**"), ("web_push", "app/controllers/api/v1/push/**"),
    ("web_push", "app/models/web/**"), ("web_push", "app/models/web.rb"),
    ("web_push", "app/serializers/web/**"), ("web_push", "app/workers/web/**"),
    ("search", "app/chewy/**"), ("search", "app/lib/importer/**"),
    ("admin", "app/controllers/admin/**"), ("admin", "app/controllers/api/v1/admin/**"),
    ("admin", "app/helpers/admin/**"), ("admin", "app/lib/admin/**"),
    ("admin", "app/models/admin/**"), ("admin", "app/policies/admin/**"),
    ("admin", "app/views/admin/**"), ("admin", "app/views/admin_mailer/**"),
    ("admin", "app/workers/admin/**"), ("admin", "app/mailers/admin_mailer.rb"),
    ("activitypub", "app/controllers/activitypub/**"), ("activitypub", "app/lib/activitypub/**"),
    ("activitypub", "app/presenters/activitypub/**"), ("activitypub", "app/serializers/activitypub/**"),
    ("activitypub", "app/services/activitypub/**"), ("activitypub", "app/workers/activitypub/**"),
    ("settings", "app/controllers/settings/**"), ("settings", "app/views/settings/**"),
    ("settings", "app/models/user_settings/**"), ("settings", "app/models/user_settings.rb"),
    ("auth", "app/controllers/auth/**"), ("auth", "app/views/auth/**"),
    ("auth", "app/controllers/oauth/**"), ("auth", "app/views/oauth/**"),
    ("core", "app/chewy/**"), ("core", "app/controllers/**"), ("core", "app/helpers/**"),
    ("core", "app/inputs/**"), ("core", "app/lib/**"), ("core", "app/mailers/**"),
    ("core", "app/models/**"), ("core", "app/policies/**"), ("core", "app/presenters/**"),
    ("core", "app/serializers/**"), ("core", "app/services/**"), ("core", "app/validators/**"),
    ("core", "app/workers/**"), ("core", "app/views/**"), ("core", "lib/mastodon/**"),
]

def module_of(rel):
    for mod, pat in RULES:
        if fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(rel, pat.replace("/**", "/*")):
            return mod
    return None

# Zeitwerk-ish camelize with mastodon inflections that matter for matching
ACRONYMS = {"cli": "CLI", "activitypub": "ActivityPub", "oauth": "OAuth", "rest": "REST",
            "api": "Api", "ostatus": "OStatus", "rss": "RSS", "url": "URL", "ip": "Ip",
            "dsl": "DSL", "csv": "CSV", "css": "CSS", "seo": "SEO", "sso": "SSO"}
def camelize(seg):
    if seg in ACRONYMS: return ACRONYMS[seg]
    return "".join(p.capitalize() for p in seg.split("_"))

LAYER_DIRS = {"controllers", "models", "services", "workers", "serializers", "policies",
              "presenters", "validators", "helpers", "mailers", "lib", "chewy", "inputs"}

def defined_constant(rel):
    """top-level (root) constant a .rb file defines per Zeitwerk, plus full name."""
    parts = rel.split("/")
    if parts[0] == "app" and len(parts) > 2 and parts[1] in LAYER_DIRS:
        segs = parts[2:]
    elif parts[0] == "lib":
        segs = parts[1:]
    else:
        return None, None
    if segs[0] == "concerns": segs = segs[1:]
    segs = [s for s in segs if s]
    if not segs or not segs[-1].endswith(".rb"): return None, None
    segs[-1] = segs[-1][:-3]
    names = [camelize(s) for s in segs]
    return names[0], "::".join(names)

# ---- collect files ----
rb_files, all_mapped = {}, {}
for root, dirs, files in os.walk(REPO):
    dirs[:] = [d for d in dirs if d not in {".git", "node_modules", "vendor", "spec",
               "javascript", "tasks", "templates", "generators"}]
    for f in files:
        p = os.path.join(root, f)
        rel = os.path.relpath(p, REPO)
        m = module_of(rel)
        if m is None: continue
        all_mapped[rel] = m
        if f.endswith(".rb"): rb_files[rel] = m

# ---- defined constants ----
const_owner = {}          # root or full constant -> (file, module)
mod_roots = collections.defaultdict(set)
for rel, mod in rb_files.items():
    root_c, full_c = defined_constant(rel)
    if root_c is None: continue
    const_owner.setdefault(full_c, (rel, mod))
    if "::" not in full_c:
        const_owner.setdefault(root_c, (rel, mod))
    mod_roots[mod].add(root_c.split("::")[0])

# namespace roots per non-core module (used to attribute namespaced references)
NS_ROOTS = {"activitypub": {"ActivityPub"}, "admin": {"Admin", "AdminMailer"},
            "fasp": {"Fasp"}, "trends": {"Trends"}, "web_push": {"Web"},
            "settings": {"UserSettings"}, "auth": {"Auth", "OAuth", "Oauth"},
            "cli": {"CLI"},
            "search": {"AccountsIndex", "StatusesIndex", "InstancesIndex", "TagsIndex",
                        "PublicStatusesIndex", "Importer"}}
ROOT2MOD = {}
for mod, roots in NS_ROOTS.items():
    for r in roots: ROOT2MOD[r] = mod
# core flat top-level constants (single-segment only, defined in core files)
core_consts = {c for c, (f, m) in const_owner.items() if m == "core" and "::" not in c}
# drop namespace roots owned by other modules and ubiquitous FP-prone names
core_consts -= set(ROOT2MOD)
FP_BLACKLIST = {"Base", "Concerns", "V1", "V2", "Api"}
core_consts -= FP_BLACKLIST

CONST_RE = re.compile(r"\b([A-Z][A-Za-z0-9_]*(?:::[A-Z][A-Za-z0-9_]*)*)\b")
COMMENT_RE = re.compile(r"(^|\s)#.*$", re.M)
STRING_RE = re.compile(r"'[^']*'|\"[^\"]*\"")
CLASSNAME_RE = re.compile(r"class_name:\s*['\"]([A-Za-z0-9:]+)['\"]")

file_edges = collections.defaultdict(int)     # (src_file, dst_file) -> count
mod_edges = collections.defaultdict(int)      # (src_mod, dst_mod) -> ref count
sites = collections.defaultdict(list)         # (src_mod, dst_mod) -> [(file, line, text)]
classname_cross = []

for rel, mod in sorted(rb_files.items()):
    try:
        src = open(os.path.join(REPO, rel), encoding="utf-8", errors="replace").read()
    except OSError:
        continue
    # class_name string refs (counted as edges; statically resolvable)
    for m_ in CLASSNAME_RE.finditer(src):
        root = m_.group(1).split("::")[0]
        tmod = ROOT2MOD.get(root) or (const_owner.get(m_.group(1), (None, None))[1]
                                       or const_owner.get(root, (None, None))[1])
        if tmod and tmod != mod:
            classname_cross.append((rel, m_.group(1), tmod))
    code = STRING_RE.sub("''", COMMENT_RE.sub("", src))
    own_root, _ = defined_constant(rel)
    for ln, line in enumerate(code.splitlines(), 1):
        for m_ in CONST_RE.finditer(line):
            name = m_.group(1)
            root = name.split("::")[0]
            tgt = None
            if root in ROOT2MOD:
                tmod = ROOT2MOD[root]
                if tmod != mod:
                    tgt = (const_owner.get(name, (None,))[0], tmod)
                else:
                    ownerf = const_owner.get(name, (None,))[0]
                    if ownerf and ownerf != rel:
                        file_edges[(rel, ownerf)] += 1
            elif root in core_consts and mod != "core":
                tgt = (const_owner.get(root, (None,))[0], "core")
            elif mod == "core" and root in core_consts:
                ownerf = const_owner.get(root, (None,))[0]
                if ownerf and ownerf != rel:
                    file_edges[(rel, ownerf)] += 1   # intra-core file edge (for Q)
                continue
            if tgt:
                ownerf, tmod = tgt
                mod_edges[(mod, tmod)] += 1
                if ownerf: file_edges[(rel, ownerf)] += 1
                if len(sites[(mod, tmod)]) < 40:
                    sites[(mod, tmod)].append((rel, ln, line.strip()[:160]))
    # intra-module file edges for non-core modules (namespaced refs to same module)
    # already skipped above; acceptable for Q (Q uses file graph below)

# ---- module graph metrics ----
mods = sorted(set(all_mapped.values()))
E = {(a, b) for (a, b) in mod_edges if a != b}
fan_out = {m: sum(1 for (a, b) in E if a == m) for m in mods}
fan_in = {m: sum(1 for (a, b) in E if b == m) for m in mods}

def median(xs):
    xs = sorted(xs); n = len(xs)
    return (xs[n//2 - 1] + xs[n//2]) / 2 if n % 2 == 0 else xs[n//2]

# Tarjan SCC on module graph
adj = collections.defaultdict(list)
for (a, b) in E: adj[a].append(b)
idx, low, onstk, stk, sccs, counter = {}, {}, set(), [], [], [0]
def strongconnect(v):
    idx[v] = low[v] = counter[0]; counter[0] += 1
    stk.append(v); onstk.add(v)
    for w in adj[v]:
        if w not in idx:
            strongconnect(w); low[v] = min(low[v], low[w])
        elif w in onstk:
            low[v] = min(low[v], idx[w])
    if low[v] == idx[v]:
        comp = []
        while True:
            w = stk.pop(); onstk.discard(w); comp.append(w)
            if w == v: break
        sccs.append(comp)
sys.setrecursionlimit(10000)
for v in mods:
    if v not in idx: strongconnect(v)
cycles = [c for c in sccs if len(c) > 1]

# Martin instability per module: Ce=fan_out, Ca=fan_in (module-level, unweighted)
inst = {m: (fan_out[m] / (fan_in[m] + fan_out[m])) if (fan_in[m] + fan_out[m]) else None
        for m in mods}
inst_vals = [v for v in inst.values() if v is not None]

# Newman Q on undirected weighted FILE graph, module partition
und = collections.defaultdict(float)
for (a, b), w in file_edges.items():
    if a == b: continue
    und[tuple(sorted((a, b)))] += w
m2 = sum(und.values())
deg = collections.defaultdict(float)
for (a, b), w in und.items():
    deg[a] += w; deg[b] += w
Q = 0.0
if m2 > 0:
    for (a, b), w in und.items():
        if all_mapped.get(a) == all_mapped.get(b):
            Q += w / m2
    Q -= sum((sum(deg[f] for f in all_mapped if all_mapped.get(f) == mod and f in deg)
              / (2 * m2)) ** 2 for mod in mods)

med_in, med_out = median(list(fan_in.values())), median(list(fan_out.values()))
god = [m for m in mods if (med_in and fan_in[m] > 3 * med_in) or (med_out and fan_out[m] > 3 * med_out)]

out = {
    "files_mapped_total": len(all_mapped),
    "rb_files_in_graph": len(rb_files),
    "files_per_module": dict(collections.Counter(all_mapped.values())),
    "modules": mods,
    "module_edges": {f"{a}->{b}": c for (a, b), c in sorted(mod_edges.items()) if a != b},
    "edges_actual": len(E),
    "fan_in": fan_in, "fan_out": fan_out,
    "fan_in_max": max(fan_in.values()), "fan_in_median": med_in,
    "fan_out_max": max(fan_out.values()), "fan_out_median": med_out,
    "cycles": len(cycles), "largest_cycle_size": max((len(c) for c in cycles), default=0),
    "cycle_members": cycles,
    "instability": inst, "instability_mean": sum(inst_vals) / len(inst_vals),
    "newman_q_file_graph_module_partition": round(Q, 4),
    "dependency_attraction": max(fan_in.values()) / len(mods),
    "god_modules": god,
    "classname_cross_module_refs": classname_cross[:20],
    "classname_cross_count": len(classname_cross),
    "sample_sites": {f"{a}->{b}": v[:3] for (a, b), v in sites.items()},
}
print(json.dumps(out, indent=1))
