#!/usr/bin/env python3
"""Deterministic reliability computation for the ISI rulebook pass.

Reads the per-repo JSON emitted by the rulebook classification pass and computes,
with no LLM involvement:

  * observed agreement, Cohen's kappa (plain) and ordinal-weighted kappa
    between the LLM first pass (already author-verified on 12 repos) and the
    independent rulebook pass;
  * the same statistics restricted to the binary distinction the ISI metric
    actually uses (contract vs not-contract);
  * ISI per repo under both utility-function conventions;
  * the adjudication worklist (disagreements + Section-6 residue sites).

Ordinal weights use Khononov's numeric integration strengths:
contract = 1, model = 3, functional = 8, intrusive = 10.

Usage: python3 kappa.py <isi_json_dir> <out_json>
"""
import json
import os
import sys
import glob

LEVELS = ["contract", "model", "functional", "intrusive"]
STRENGTH = {"contract": 1, "model": 3, "functional": 8, "intrusive": 10}

# verified_share == 1.0 in data/raw/<repo>/metrics.json at the time of this pass
VERIFIED = [
    "datatracker", "discourse", "home-assistant", "kibana", "koel", "mastodon",
    "orchardcore", "outline", "plausible", "strapi", "vendure", "zulip",
]
PENDING = [
    "abp", "backstage", "canvas-lms", "documenso", "elasticsearch", "forem",
    "ghost", "gitlabhq", "keycloak", "magento2", "n8n", "ofbiz-framework",
    "openproject", "posthog", "shopware", "solidus", "spree", "sylius", "wagtail",
]


def norm(lbl):
    if lbl is None:
        return None
    l = str(lbl).strip().lower()
    for lv in LEVELS:
        if l.startswith(lv):
            return lv
    return None


def kappa(pairs, weights=None, cats=None):
    """Cohen's kappa. pairs = [(a, b), ...]. weights[i][j] = disagreement weight."""
    cats = cats or LEVELS
    n = len(pairs)
    if n == 0:
        return None
    k = len(cats)
    idx = {c: i for i, c in enumerate(cats)}
    if weights is None:
        weights = [[0.0 if i == j else 1.0 for j in range(k)] for i in range(k)]
    obs = [[0.0] * k for _ in range(k)]
    for a, b in pairs:
        obs[idx[a]][idx[b]] += 1
    ra = [sum(obs[i]) for i in range(k)]
    cb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    do = sum(weights[i][j] * obs[i][j] for i in range(k) for j in range(k)) / n
    de = sum(weights[i][j] * ra[i] * cb[j] for i in range(k) for j in range(k)) / (n * n)
    if de == 0:
        return 1.0 if do == 0 else 0.0
    return 1.0 - do / de


def ordinal_weights():
    span = max(STRENGTH.values()) - min(STRENGTH.values())
    return [
        [abs(STRENGTH[a] - STRENGTH[b]) / span for b in LEVELS]
        for a in LEVELS
    ]


def binarize(lbl):
    return "contract" if lbl == "contract" else "other"


def load(d):
    repos = {}
    for f in sorted(glob.glob(os.path.join(d, "*.json"))):
        name = os.path.splitext(os.path.basename(f))[0]
        try:
            data = json.load(open(f))
        except Exception:
            continue
        if not isinstance(data, dict) or "sites" not in data:
            continue
        repos[name] = data
    return repos


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__.strip().splitlines()[-1])
    src, out = sys.argv[1], sys.argv[2]
    repos = load(src)
    ow = ordinal_weights()
    bw = None

    per_repo = {}
    pooled_v, pooled_p = [], []
    worklist = []

    for name in sorted(repos):
        d = repos[name]
        pairs, n_res, n_util = [], 0, 0
        c_cons = c_book = 0
        for s in d.get("sites", []):
            fp, rb = norm(s.get("first_pass")), norm(s.get("rulebook"))
            if fp and rb:
                pairs.append((fp, rb))
            if s.get("residue"):
                n_res += 1
            if s.get("utility_case"):
                n_util += 1
            lc = norm(s.get("label_conservative")) or rb
            lb = norm(s.get("label_bookfaithful")) or rb
            if lc == "contract":
                c_cons += 1
            if lb == "contract":
                c_book += 1
            if (fp and rb and fp != rb) or s.get("residue"):
                worklist.append({
                    "repo": name, "site": s.get("n"),
                    "first_pass": fp, "rulebook": rb,
                    "disagree": bool(fp and rb and fp != rb),
                    "residue": bool(s.get("residue")),
                    "residue_item": s.get("residue_item"),
                    "utility_case": bool(s.get("utility_case")),
                    "branch": s.get("branch"), "pages": s.get("pages"),
                    "rationale": s.get("rationale"),
                })
        n = len(pairs)
        agree = sum(1 for a, b in pairs if a == b)
        bpairs = [(binarize(a), binarize(b)) for a, b in pairs]
        per_repo[name] = {
            "status": "author-verified" if name in VERIFIED else "pending",
            "n_sites": n,
            "agreement": round(agree / n, 4) if n else None,
            "n_disagree": n - agree,
            "kappa_plain": round(kappa(pairs), 4) if n else None,
            "kappa_ordinal": round(kappa(pairs, ow), 4) if n else None,
            "kappa_contract_binary": round(
                kappa(bpairs, bw, ["contract", "other"]), 4) if n else None,
            "n_residue": n_res,
            "n_utility_case": n_util,
            "isi_conservative": round(c_cons / n, 4) if n else None,
            "isi_bookfaithful": round(c_book / n, 4) if n else None,
            "isi_delta": round((c_book - c_cons) / n, 4) if n else None,
        }
        (pooled_v if name in VERIFIED else pooled_p).extend(pairs)

    def block(pairs):
        if not pairs:
            return None
        agree = sum(1 for a, b in pairs if a == b)
        bp = [(binarize(a), binarize(b)) for a, b in pairs]
        return {
            "n_sites": len(pairs),
            "agreement": round(agree / len(pairs), 4),
            "n_disagree": len(pairs) - agree,
            "kappa_plain": round(kappa(pairs), 4),
            "kappa_ordinal": round(kappa(pairs, ow), 4),
            "kappa_contract_binary": round(kappa(bp, bw, ["contract", "other"]), 4),
        }

    result = {
        "method": {
            "description": "Independent rulebook pass vs. the recorded first-pass "
                           "labels. On the 12 author-verified repositories the "
                           "first-pass column IS the author-verified label, so the "
                           "statistics there are a true inter-rater comparison; on "
                           "the 19 pending repositories they measure classifier "
                           "stability only.",
            "levels": LEVELS,
            "ordinal_weights_source": "Khononov numeric integration strength "
                                      "(contract 1, model 3, functional 8, intrusive 10), "
                                      "linear disagreement weight normalised to [0,1]",
            "utility_convention": {
                "conservative": "shared domain-free utility -> functional "
                                "(the lab's logged convention; deflates ISI)",
                "bookfaithful": "shared domain-free utility -> contract "
                                "(strict Khononov: Q2 requires shared *business* "
                                "logic; generic helpers passing primitives are data "
                                "coupling, pp. 134, 143)",
            },
            "computed_by": "scripts/isi_reliability.py (deterministic, no LLM)",
        },
        "pooled_author_verified": block(pooled_v),
        "pooled_pending": block(pooled_p),
        "pooled_all": block(pooled_v + pooled_p),
        "per_repo": per_repo,
        "worklist_size": len(worklist),
        "worklist": worklist,
    }
    with open(out, "w") as f:
        json.dump(result, f, indent=2)

    print("== pooled, 12 author-verified repos ==")
    print(json.dumps(result["pooled_author_verified"], indent=2))
    print("== pooled, 19 pending repos ==")
    print(json.dumps(result["pooled_pending"], indent=2))
    print("== pooled, all 31 ==")
    print(json.dumps(result["pooled_all"], indent=2))
    print("worklist sites:", len(worklist))


if __name__ == "__main__":
    main()
