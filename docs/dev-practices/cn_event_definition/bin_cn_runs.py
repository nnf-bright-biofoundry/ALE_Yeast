#!/usr/bin/env python
"""Events as runs of adjacent bins with the same integer copy number: how noisy is that?

Research script for docs/dev-practices/cn_event_definition.md section 6. Nothing here is used by the
pipeline. Plain-text report on stdout.

Usage:
    python bin_cn_runs.py --outdir <outdir> [--truth pilot_truth_set.csv]

Per sample, every 5 kb bin of cn_cohort_full.csv gets an integer copy number from its own log2, then
adjacent bins (same chromosome, touching) with the same copy number other than 2 are joined into one run.
Two cut-off rules: index (gain > 0.3, loss < -0.4) and CNVKit's tumour default (gain > 0.2, loss < -0.25);
above the gain cut-off the copy number is ceil(2 * 2^log2), as CNVKit does. The bin noise is measured inside
each sample's flat germline segments (|log2| < 0.3), as the standard deviation and as 1.4826 * MAD.
"""
import argparse
import math
import sys
from pathlib import Path

import pandas as pd

RULES = {"index": (-0.4, 0.3), "cnvkit_tumour": (-0.25, 0.2)}


def cn_of(v, loss, gain):
    if v < -1.1:
        return 0
    if v < loss:
        return 1
    if v <= gain:
        return 2
    return max(3, math.ceil(2 * 2 ** v))


def runs(df, col):
    """Runs of touching bins with the same value of col, cn != 2: list of (chrom, start, end, cn, n_bins)."""
    out = []
    cur = None
    for _, b in df.iterrows():
        c = b[col]
        if cur and c == cur[3] and b.chromosome == cur[0] and b.start == cur[2]:
            cur = (cur[0], cur[1], b.end, c, cur[4] + 1)
        else:
            if cur and cur[3] != 2:
                out.append(cur)
            cur = (b.chromosome, b.start, b.end, c, 1)
    if cur and cur[3] != 2:
        out.append(cur)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--truth")
    a = ap.parse_args()
    out = Path(a.outdir)
    full = pd.read_csv(out / "mutation_reports/data/cn_cohort_full.csv", dtype={"chromosome": str})
    samples = [c[:-5] for c in full.columns if c.endswith("_log2")]
    truth = []
    if a.truth:
        t = pd.read_csv(a.truth, dtype=str)
        t = t[(t.event_type == "CNV") & t["sample"].isin(samples)]
        truth = list(zip(t["sample"], t.chrom))
    print(f"outdir: {out}")
    print(f"bins: {len(full)}; samples: {', '.join(samples)}")

    print("\n## 1. Bin noise inside flat germline segments (|segment log2| < 0.3)")
    print("sample\tbins\tsd\trobust_sd\tP(bin > +0.3 | true 0)\tP(bin < -0.4 | true 0)")
    for s in samples:
        g = pd.read_csv(out / f"variant_calling/cnvkit/{s}/{s}.md.germline.call.cns", sep="\t",
                        dtype={"chromosome": str})
        g = g[g.log2.abs() < 0.3]
        inside = pd.Series(False, index=full.index)
        for _, r in g.iterrows():
            inside |= (full.chromosome == r.chromosome) & (full.start >= r.start) & (full.end <= r.end)
        v = full.loc[inside, f"{s}_log2"]
        v = v - v.median()
        sd = v.std()
        rsd = 1.4826 * (v - v.median()).abs().median()
        print(f"{s}\t{len(v)}\t{sd:.3f}\t{rsd:.3f}\t{(v > 0.3).mean():.3f}\t{(v < -0.4).mean():.3f}")

    for rule, (loss, gain) in RULES.items():
        print(f"\n## 2. Runs of same-cn bins, rule {rule} (loss < {loss}, gain > {gain})")
        print("sample\tbins_cn!=2\truns\tsingle_bin_runs\truns_>=3_bins\tlongest")
        allruns = {}
        for s in samples:
            full[f"{s}_cn"] = full[f"{s}_log2"].map(lambda v: cn_of(v, loss, gain))
            r = runs(full, f"{s}_cn")
            allruns[s] = r
            n = [x[4] for x in r]
            print(f"{s}\t{(full[f'{s}_cn'] != 2).sum()}\t{len(r)}\t{sum(x == 1 for x in n)}"
                  f"\t{sum(x >= 3 for x in n)}\t{max(n) if n else 0}")
        for ts, tc in truth:
            cb = full[full.chromosome == tc]
            seq = "".join(str(min(c, 9)) for c in cb[f"{ts}_cn"])
            tr = [x for x in allruns[ts] if x[0] == tc]
            print(f"truth {ts} {tc}: {len(cb)} bins, cn per bin = {seq}")
            print(f"  runs on {tc}: {len(tr)}; lengths {[x[4] for x in tr]}; bins in a cn 3 run:"
                  f" {sum(x[4] for x in tr if x[3] == 3)}")


if __name__ == "__main__":
    sys.exit(main())
