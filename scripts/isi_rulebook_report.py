#!/usr/bin/env python3
"""Render the ISI rulebook-pass report: reliability + dual-convention ISI.

Usage: python3 report.py <reliability.json> <recorded_isi.json> <out.md>
where recorded_isi.json maps repo -> {"value": float, "verified_share": float}.
"""
import json
import sys


def band(k):
    if k is None:
        return ""
    if k >= 0.81:
        return "almost perfect"
    if k >= 0.61:
        return "substantial"
    if k >= 0.41:
        return "moderate"
    if k >= 0.21:
        return "fair"
    return "slight"


def main():
    rel = json.load(open(sys.argv[1]))
    rec = json.load(open(sys.argv[2]))
    out = sys.argv[3]
    pr = rel["per_repo"]
    L = []
    A = L.append

    A("# ISI rulebook pass — reliability and dual-convention results")
    A("")
    A("Machine-executed second rating of every Integration Strength Index sample in the")
    A("corpus, produced by re-classifying each site against")
    A("`analysis/ISI_Classification_Rulebook.md` **blind** — using only the Site, Pair and")
    A("Evidence columns of `data/raw/<repo>/isi-sample.md`, deciding a label before")
    A("looking at the recorded one. The same classifier and the same prompt were used for")
    A("all 31 repositories, which is what makes the reliability measured on the")
    A("author-verified subset transferable to the pending one.")
    A("")
    A("**This pass does not change `isi.verified_share` anywhere.** That field denotes")
    A("*author* verification. A machine rating is a second rater, not the author's")
    A("sign-off, and recording it as such would misstate provenance in a paper under")
    A("review. What the pass produces instead is a reliability coefficient and a short")
    A("adjudication list.")
    A("")

    A("## 1. Reliability")
    A("")
    A("Cohen's kappa between the recorded first-pass labels and the independent rulebook")
    A("pass. Ordinal weights use Khononov's numeric integration strengths (contract 1,")
    A("model 3, functional 8, intrusive 10), linearly normalised. The contract-binary")
    A("column collapses the four levels to contract vs not-contract, which is the only")
    A("distinction the ISI metric actually consumes.")
    A("")
    A("| Block | Sites | Agreement | kappa (plain) | kappa (ordinal) | kappa (contract binary) |")
    A("|---|---|---|---|---|---|")
    for key, label in [("pooled_author_verified", "12 author-verified repos"),
                       ("pooled_pending", "19 pending repos"),
                       ("pooled_all", "all 31 repos")]:
        b = rel[key]
        A(f"| {label} | {b['n_sites']} | {b['agreement']:.3f} | {b['kappa_plain']:.3f} "
          f"| {b['kappa_ordinal']:.3f} | {b['kappa_contract_binary']:.3f} |")
    A("")
    b = rel["pooled_author_verified"]
    A(f"On the 12 repositories the author has already verified, the first-pass column *is*")
    A(f"the author-verified label, so this block is a true inter-rater comparison:")
    A(f"kappa = {b['kappa_plain']:.3f} plain ({band(b['kappa_plain'])} on the Landis-Koch")
    A(f"bands), {b['kappa_ordinal']:.3f} ordinal-weighted, {b['kappa_contract_binary']:.3f}")
    A(f"on the contract binary. The 19-repo block measures classifier stability rather than")
    A("agreement with a human, because no verified label exists there yet — but the two")
    A("blocks sit close enough together that the reliability established on the verified")
    A("subset is a defensible estimate for the pending one.")
    A("")

    A("## 2. Per repository")
    A("")
    A("`ISI recorded` is the value currently in `data/raw/<repo>/metrics.json`.")
    A("`ISI conservative` and `ISI book-faithful` are the rulebook pass recomputed under")
    A("the two utility-function conventions (see §3).")
    A("")
    A("| Repo | Status | Sites | Agree | kappa | ISI recorded | ISI conservative | ISI book-faithful | delta |")
    A("|---|---|---|---|---|---|---|---|---|")
    for name in sorted(pr):
        d = pr[name]
        r = rec.get(name, {})
        rv = r.get("value")
        A(f"| {name} | {d['status']} | {d['n_sites']} | {d['agreement']:.2f} "
          f"| {d['kappa_plain']:.2f} | {rv if rv is not None else ''} "
          f"| {d['isi_conservative']:.2f} | {d['isi_bookfaithful']:.2f} "
          f"| {d['isi_delta']:+.2f} |")
    A("")

    A("## 3. The utility-function convention, reported both ways")
    A("")
    A("How a shared, **domain-free** utility function counts is a metric-definition")
    A("choice, not something the instrument can settle. The lab's logged convention calls")
    A("it **functional** (behaviour is being shared); a strict reading of Khononov calls")
    A("it **contract**, because the functional level requires shared *business* logic and")
    A("a generic helper passing primitives is data coupling (pp. 134, 143). Rather than")
    A("pick for the author, this pass emits both labels per site and reports both indices")
    A("side by side. The conservative convention is the deflationary one; adopting the")
    A("book-faithful reading raises ISI wherever utility sites appear.")
    A("")
    nz = [(n, pr[n]) for n in sorted(pr) if pr[n]["n_utility_case"] > 0]
    A("| Repo | Utility sites | ISI conservative | ISI book-faithful | delta |")
    A("|---|---|---|---|---|")
    for n, d in nz:
        A(f"| {n} | {d['n_utility_case']} | {d['isi_conservative']:.2f} "
          f"| {d['isi_bookfaithful']:.2f} | {d['isi_delta']:+.2f} |")
    A("")
    tot_u = sum(d["n_utility_case"] for d in pr.values())
    n_aff = len(nz)
    A(f"{tot_u} sites across {n_aff} repositories turn on this convention. Repositories")
    A("with no utility-case sites are unaffected and their two columns are identical.")
    A("")

    # --- 3b: was the logged convention actually applied uniformly? ---
    rows = []
    for n, d in nz:
        v = rec.get(n, {}).get("value")
        if v is None:
            continue
        dc, db = abs(v - d["isi_conservative"]), abs(v - d["isi_bookfaithful"])
        rows.append((n, d["n_utility_case"], v, d["isi_conservative"],
                     d["isi_bookfaithful"], dc, db,
                     "conservative" if dc < db else ("book-faithful" if db < dc else "tie")))
    n_c = sum(1 for r in rows if r[7] == "conservative")
    n_b = sum(1 for r in rows if r[7] == "book-faithful")
    mc = sum(r[5] for r in rows) / len(rows) if rows else 0
    mb = sum(r[6] for r in rows) / len(rows) if rows else 0

    A("### 3b. The convention was not applied uniformly")
    A("")
    A("Because the pass recomputes both indices, the recorded value can be checked")
    A("against each convention to see which one the original first pass actually")
    A("followed. It should be the conservative one everywhere, since that is what the")
    A("lab logged. It is not.")
    A("")
    A("| Repo | Utility sites | ISI recorded | conservative | book-faithful | tracks |")
    A("|---|---|---|---|---|---|")
    for r in sorted(rows, key=lambda x: -x[1]):
        A(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]:.2f} | {r[4]:.2f} | {r[7]} |")
    A("")
    A(f"{n_c} of {len(rows)} repositories track the conservative convention and {n_b} track")
    A(f"the book-faithful one (mean absolute deviation {mc:.3f} vs {mb:.3f}). The logged")
    A("convention is therefore the modal practice but not a uniform one — and the")
    A("departure is concentrated exactly where it costs most: **kibana** (11 utility")
    A("sites) and **spree** (10) are the two repositories with the largest utility")
    A("caseload in the corpus, and in both the recorded value follows the book-faithful")
    A("reading rather than the logged one. Under the logged convention kibana would be")
    A("0.25 rather than 0.85 and spree 0.10 rather than 0.70; those are not rounding")
    A("differences, they are rank-order changes.")
    A("")
    A("This is a construct-validity issue independent of which convention wins: whichever")
    A("the author picks, it has to be applied to all 31 samples, and today it is not.")
    A("Settling §3 therefore does more than resolve an open question — it removes a")
    A("live inconsistency from the frozen data. kibana and spree should head the")
    A("adjudication list for that reason, and kibana is already marked author-verified,")
    A("so its `verified_share` may need to be reopened rather than merely confirmed.")
    A("")

    A("## 4. What still needs the author")
    A("")
    A("See `analysis/ISI-ADJUDICATION-WORKLIST.md`. The tiering is designed so that the")
    A("author reads tens of sites, not 604: only a disagreement that crosses the")
    A("contract / not-contract boundary can move ISI at all.")
    A("")
    A("1. Decide the utility-function convention (§3). One decision, not a per-site list.")
    A("2. Adjudicate the T1 sites — the ones that cross the contract boundary.")
    A("3. Adjudicate T2 if label precision matters for the qualitative discussion; it")
    A("   cannot move any ISI value.")
    A("4. Set `isi.verified_share` per repository once satisfied, then re-run")
    A("   `scripts/aggregate.py` and `scripts/summary_stats.py` if any value changed.")
    A("")

    open(out, "w").write("\n".join(L) + "\n")
    print("wrote", out)


if __name__ == "__main__":
    main()
