#!/usr/bin/env python3
"""Apply the adopted utility-function convention to every ISI sample.

Convention (ISI_Classification_Rulebook.md §4, "Shared utility functions",
adopted 3 Oct 2026): a cross-module call into a domain-free helper passing
primitives classifies as CONTRACT (Khononov pp. 134, 143). The lab's first pass
had logged the stricter reading (utility -> functional) but applied it to only
18 of the 26 affected repositories; this script applies the book reading to all
of them so the frozen data follows one definition.

Inputs : analysis/isi_rulebook_raw/<repo>.json  (per-site first_pass label and
         the rulebook pass's utility_case flag)
Outputs: data/raw/<repo>/metrics.json  -> isi block rewritten:
           value, levels, sample_size recomputed from the first-pass labels
           with the convention applied; the previous block is preserved under
           isi.pre_convention for provenance. verified_share is NOT changed:
           it records author verification, which this script does not perform.

Label handling:
  * first_pass 'implementation' (ofbiz-framework, a lab-local level meaning
    reliance on another component's concrete internals) maps to 'intrusive'.
  * first_pass 'false_positive' (discourse S19) is excluded from the denominator.
  * utility_case sites become 'contract' regardless of first_pass.

Deterministic, stdlib only. Run from the lab root:
    python3 scripts/isi_apply_convention.py [--dry-run]
"""
import glob, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(ROOT, "analysis", "isi_rulebook_raw")
LEVELS = ["contract", "model", "functional", "intrusive"]
MAP = {"implementation": "intrusive"}
SKIP = {"false_positive"}
CONVENTION = ("shared domain-free utility call passing primitives = contract "
              "(Khononov pp. 134, 143); adopted 2026-10-03, see "
              "analysis/ISI_Classification_Rulebook.md section 4")

def main(dry=False):
    rows = []
    for f in sorted(glob.glob(os.path.join(RAW_DIR, "*.json"))):
        d = json.load(open(f))
        repo = d["repo"]
        counts = {k: 0 for k in LEVELS}
        n = 0
        for s in d["sites"]:
            fp = s["first_pass"]
            if fp in SKIP:
                continue
            lab = "contract" if s.get("utility_case") else MAP.get(fp, fp)
            if lab not in LEVELS:
                raise SystemExit(f"{repo} site {s['n']}: unknown label {fp!r}")
            counts[lab] += 1
            n += 1
        value = round(counts["contract"] / n, 4)
        mpath = os.path.join(ROOT, "data", "raw", repo, "metrics.json")
        m = json.load(open(mpath))
        old = m["isi"]
        new = {
            "value": value,
            "sample_size": n,
            "verified_share": old.get("verified_share", 0.0),
            "levels": counts,
            "seed": old.get("seed"),
            "convention": CONVENTION,
            "utility_sites": sum(1 for s in d["sites"] if s.get("utility_case")),
            "note": old.get("note"),
            "pre_convention": {k: old.get(k) for k in ("value", "sample_size", "levels") if k in old},
        }
        rows.append((repo, old["value"], value, n, new["utility_sites"]))
        if not dry:
            m["isi"] = new
            with open(mpath, "w") as fh:
                json.dump(m, fh, indent=2, ensure_ascii=False)
                fh.write("\n")
    print(f"{'repo':18s} {'before':>7} {'after':>7}  n  utility")
    for r in rows:
        flag = "" if abs(r[1] - r[2]) < 1e-9 else "  *"
        print(f"{r[0]:18s} {r[1]:7.4f} {r[2]:7.4f} {r[3]:3d} {r[4]:5d}{flag}")
    print(f"{len(rows)} repos; {sum(1 for r in rows if abs(r[1]-r[2])>1e-9)} changed")

if __name__ == "__main__":
    main(dry="--dry-run" in sys.argv)
