#!/usr/bin/env python
"""Compare CNVKit's per-sample segments with the cohort windows of cn_cohort_collapsed.csv.

Research script for docs/dev-practices/cn_event_definition.md (sections 2 and 3). Reads one pipeline
outdir, writes a plain-text report to stdout. Nothing here is used by the pipeline.

Usage:
    python compare_segments_windows.py --outdir <outdir> [--truth <pilot_truth_set.csv>]
        [--region XV:705835-715846 ...] [--parent NODRUG-GM2] [--gff3 <S288C_R64.gff3>]

Inputs read from <outdir>:
    variant_calling/cnvkit/<sample>/<sample>.md.cns, .md.call.cns, .md.germline.call.cns, .md.bintest.cns
    mutation_reports/data/cn_cohort_full.csv, cn_cohort_collapsed.csv

Thresholds (log2):
    BUILDER = 0.3              bin/cn_cohort_matrix.py BASELINE_THRESH (|log2| >= 0.3 in some sample)
    INDEX_LOSS, INDEX_GAIN     docs/igvreports/generate_index.py CN_THRESHOLDS (< -0.4 loss, > 0.3 gain)
"""
import argparse
import hashlib
import statistics
import sys
from pathlib import Path

import pandas as pd

BUILDER = 0.3
INDEX_LOSS = -0.4
INDEX_GAIN = 0.3
SEG_FILES = ["md.cns", "md.call.cns", "md.germline.call.cns"]


def index_changed(x):
    return x < INDEX_LOSS or x > INDEX_GAIN


def read_tsv(p):
    return pd.read_csv(p, sep="\t", dtype={"chromosome": str})


def overlapping(df, chrom, start, end):
    return df[(df.chromosome == chrom) & (df.start < end) & (df.end > start)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--truth")
    ap.add_argument("--region", action="append", default=[])
    ap.add_argument("--parent", help="parent (unevolved) sample: count windows shared with it")
    ap.add_argument("--gff3", help="name the genes under the windows the parent carries")
    a = ap.parse_args()
    out = Path(a.outdir)
    data = out / "mutation_reports/data"
    full = pd.read_csv(data / "cn_cohort_full.csv", dtype={"chromosome": str})
    coll = pd.read_csv(data / "cn_cohort_collapsed.csv", dtype={"chromosome": str})
    samples = [c[: -len("_log2")] for c in full.columns if c.endswith("_log2")]
    pr = print

    pr(f"outdir: {out}")
    h = hashlib.md5()
    inputs = sorted((out / "variant_calling/cnvkit").glob("*/*.cn[rs]")) + [data / "cn_cohort_full.csv",
                                                                             data / "cn_cohort_collapsed.csv"]
    for f in inputs:
        h.update(f.read_bytes())
    pr(f"md5 over the {len(inputs)} input files (.cnr/.cns per sample, both cohort CSVs, sorted): {h.hexdigest()}")
    pr(f"samples ({len(samples)}): {', '.join(samples)}")
    pr(f"bins in cn_cohort_full.csv: {len(full)}")
    widths = (full.end - full.start)
    pr(f"bin width: median {widths.median():.0f} bp, min {widths.min()}, max {widths.max()}")

    # ---------------------------------------------------------------- 1. per-sample segment files
    pr("\n## A. Segments per sample")
    segs = {}
    for s in samples:
        d = out / "variant_calling/cnvkit" / s
        segs[s] = {f: read_tsv(d / f"{s}.{f}") for f in SEG_FILES}
        segs[s]["bintest"] = read_tsv(d / f"{s}.md.bintest.cns")
    hdr = ("sample", "md.cns", "call", "germline", "bintest", "same_bounds", "centre_shift",
           "md|l2|>=0.3", "germ|l2|>=0.3", "germ_index", "germ_cn!=2", "call_cn!=2")
    pr("\t".join(hdr))
    for s in samples:
        md, call, germ, bt = (segs[s][k] for k in SEG_FILES + ["bintest"])
        same = (len(call) == len(germ)
                and (call[["chromosome", "start", "end"]].values == germ[["chromosome", "start", "end"]].values).all())
        shift = (call.log2 - germ.log2).median() if same else float("nan")
        pr("\t".join(str(x) for x in (
            s, len(md), len(call), len(germ), len(bt), same, f"{shift:+.4f}",
            int((md.log2.abs() >= BUILDER).sum()), int((germ.log2.abs() >= BUILDER).sum()),
            int(germ.log2.map(index_changed).sum()), int((germ.cn != 2).sum()), int((call.cn != 2).sum()))))
    pr("\nGermline segments that are not flat (|log2| >= 0.3 or cn != 2):")
    pr("sample\tchrom\tstart\tend\tbins\tlog2\tfold_change\tcn\tcall_cn")
    for s in samples:
        germ, call = segs[s]["md.germline.call.cns"], segs[s]["md.call.cns"]
        for i, r in germ.iterrows():
            if abs(r.log2) >= BUILDER or r.cn != 2:
                pr(f"{s}\t{r.chromosome}\t{r.start}\t{r.end}\t{r.probes}\t{r.log2:+.3f}\t{2 ** r.log2:.3f}"
                   f"\t{r.cn}\t{call.cn.iat[i] if len(call) == len(germ) else 'NA'}")

    pr("\nWhat the ci filter merged (germline segments made of more than one .md.cns segment;"
       " level = +1 if ci_lo > 0, -1 if ci_hi < 0, else 0):")
    for s in samples:
        md, germ = segs[s]["md.cns"], segs[s]["md.germline.call.cns"]
        lev = md.apply(lambda r: 1 if r.ci_lo > 0 else (-1 if r.ci_hi < 0 else 0), axis=1)
        pr(f"  {s}: .md.cns segments by level: +1 {(lev == 1).sum()}, 0 {(lev == 0).sum()},"
           f" -1 {(lev == -1).sum()}")
        for _, g in germ.iterrows():
            parts = md[(md.chromosome == g.chromosome) & (md.start >= g.start) & (md.end <= g.end)]
            if len(parts) > 1:
                desc = "; ".join(f"{p.start}-{p.end} {p.probes} bins {p.log2:+.3f} (ci {p.ci_lo:+.3f}..{p.ci_hi:+.3f})"
                                 for _, p in parts.iterrows())
                pr(f"    {g.chromosome}:{g.start}-{g.end} -> log2 {g.log2:+.3f} cn {g.cn} from: {desc}")

    # ---------------------------------------------------------------- 2. the cohort windows
    pr("\n## B. Cohort windows (cn_cohort_collapsed.csv)")
    l2 = [f"{s}_log2" for s in samples]
    nbins = []
    mixed = []
    for _, r in coll.iterrows():
        b = overlapping(full, r.chromosome, r.start, r.end)
        nbins.append(len(b))
        mixed.append(any((b[c] >= BUILDER).any() and (b[c] <= -BUILDER).any() for c in l2))
    coll["n_bins"] = nbins
    coll["mixed_dir"] = mixed
    coll["max_abs"] = coll[l2].abs().max(axis=1)
    coll["index_changed"] = coll[l2].apply(lambda row: any(index_changed(v) for v in row), axis=1)
    pr(f"windows: {len(coll)}")
    pr(f"  single-bin: {(coll.n_bins == 1).sum()}")
    pr(f"  bins per window: median {coll.n_bins.median():.0f}, max {coll.n_bins.max()}")
    pr(f"  changed by the index rule in some sample (window mean): {coll.index_changed.sum()}")
    pr(f"  max |log2| over samples < 0.4: {(coll.max_abs < 0.4).sum()}; > 1.0: {(coll.max_abs > 1.0).sum()}")
    pr(f"  windows with a bin >= +0.3 and a bin <= -0.3 in one sample: {coll.mixed_dir.sum()}")
    gaps = []
    for _, g in coll.groupby("chromosome", sort=False):
        g = g.sort_values("start")
        gaps += list(g.start.values[1:] - g.end.values[:-1])
    if gaps:
        q = statistics.quantiles(gaps, n=4)
        pr(f"  gaps between consecutive windows: n {len(gaps)}, median {statistics.median(gaps):.0f} bp,"
           f" quartiles {q[0]:.0f} / {q[2]:.0f} bp")

    # ---------------------------------------------------------------- 3. windows vs segments
    pr("\n## C. Windows vs the germline segments (.md.germline.call.cns)")
    inside_flat_all = 0
    in_changed = {s: 0 for s in samples}
    in_changed_any = 0
    with_bintest = 0
    status = []
    for _, r in coll.iterrows():
        any_changed = False
        flat_all = True
        for s in samples:
            ov = overlapping(segs[s]["md.germline.call.cns"], r.chromosome, r.start, r.end)
            ch = (ov.log2.abs() >= BUILDER).any()
            if ch:
                in_changed[s] += 1
                any_changed = True
                flat_all = False
        inside_flat_all += flat_all
        in_changed_any += any_changed
        bt = any(len(overlapping(segs[s]["bintest"], r.chromosome, r.start, r.end)) for s in samples)
        with_bintest += bt
        status.append((any_changed, bt))
    coll["in_changed_seg"] = [x[0] for x in status]
    coll["has_bintest"] = [x[1] for x in status]
    pr(f"windows inside segments with |log2| < 0.3 in every sample: {inside_flat_all} of {len(coll)}")
    pr(f"windows overlapping a segment with |log2| >= 0.3 in some sample: {in_changed_any}")
    for s in samples:
        pr(f"  {s}: {in_changed[s]}")
    pr(f"windows holding a bintest bin of some sample: {with_bintest}")
    pr(f"  of these, inside flat segments in every sample: {((~coll.in_changed_seg) & coll.has_bintest).sum()}")
    pr("\nCross-table: in a changed segment x index-changed window")
    pr(pd.crosstab(coll.in_changed_seg, coll.index_changed).to_string())
    pr("\nCross-table: in a changed segment x single-bin window")
    pr(pd.crosstab(coll.in_changed_seg, coll.n_bins == 1).to_string())

    # ---------------------------------------------------------------- 4. truth
    if a.truth:
        pr("\n## D. Truth CNVs")
        t = pd.read_csv(a.truth, dtype=str)
        t = t[(t.event_type == "CNV") & t["sample"].isin(samples)]
        for _, r in t.iterrows():
            s, chrom = r["sample"], r.chrom
            pr(f"\n{s} {chrom}: {r.effect}")
            germ = segs[s]["md.germline.call.cns"]
            for _, g in germ[germ.chromosome == chrom].iterrows():
                pr(f"  germline segment {g.start}-{g.end} bins {g.probes} log2 {g.log2:+.3f}"
                   f" fold {2 ** g.log2:.3f} cn {g.cn}")
            md = segs[s]["md.cns"]
            for _, g in md[md.chromosome == chrom].iterrows():
                pr(f"  md.cns segment   {g.start}-{g.end} bins {g.probes} log2 {g.log2:+.3f}"
                   f" ci {g.ci_lo:+.3f}..{g.ci_hi:+.3f}")
            cb = full[full.chromosome == chrom]
            col = f"{s}_log2"
            pr(f"  bins on {chrom}: {len(cb)}; sample bins >= 0.3: {(cb[col] >= BUILDER).sum()};"
               f" median bin log2 {cb[col].median():+.3f}")
            prof = []
            for st in range(0, int(cb.end.max()), 50000):
                sub = cb[(cb.start >= st) & (cb.start < st + 50000)]
                if len(sub):
                    prof.append(f"{st // 1000}k {sub[col].median():+.2f}")
            pr(f"  {s} median bin log2 per 50 kb: " + ", ".join(prof))
            cw = coll[coll.chromosome == chrom]
            covered = cw.n_bins.sum()
            pr(f"  windows on {chrom}: {len(cw)}, covering {covered} of {len(cb)} bins;"
               f" index-changed in {s}: {(cw[col].map(index_changed)).sum()}")
            for _, w in cw.iterrows():
                pr(f"    {w.start}-{w.end} bins {w.n_bins} {s} log2 {w[col]:+.3f}")
            others = [x for x in samples if x != s]
            for o in others:
                og = segs[o]["md.germline.call.cns"]
                og = og[og.chromosome == chrom]
                pr(f"  other sample {o}: segment log2 " + ", ".join(f"{v:+.3f}" for v in og.log2))

    # ---------------------------------------------------------------- 5. named regions
    for reg in a.region:
        chrom, rng = reg.split(":")
        st, en = (int(x.replace(",", "")) for x in rng.split("-"))
        pr(f"\n## E. Region {reg}")
        b = overlapping(full, chrom, st - 1, en)
        pr("bins:")
        pr(b[["chromosome", "start", "end"] + l2].to_string(index=False))
        w = overlapping(coll, chrom, st - 1, en)
        pr("window(s):")
        pr(w[["chromosome", "start", "end", "n_bins"] + l2].to_string(index=False))
        for s in samples:
            for k in ("md.cns", "md.germline.call.cns"):
                ov = overlapping(segs[s][k], chrom, st - 1, en)
                for _, g in ov.iterrows():
                    pr(f"  {s} {k}: {g.start}-{g.end} bins {g.probes} log2 {g.log2:+.4f}")
            bt = overlapping(segs[s]["bintest"], chrom, st - 1, en)
            for _, g in bt.iterrows():
                pr(f"  {s} bintest: {g.start}-{g.end} residual log2 {g.log2:+.3f} p {g.p_bintest:.2g}")

    # ---------------------------------------------------------------- 6. shared with the parent
    if a.parent:
        pr(f"\n## G. Windows by who carries them (parent = {a.parent}, index rule on the window mean)")
        evolved = [s for s in samples if s != a.parent]

        def sign(v):
            return 1 if v > INDEX_GAIN else (-1 if v < INDEX_LOSS else 0)

        cats = {}
        for _, r in coll.iterrows():
            sg = {s: sign(r[f"{s}_log2"]) for s in samples}
            ev = [sg[s] for s in evolved]
            if all(v == 0 for v in sg.values()):
                c = "no sample changed"
            elif sg[a.parent] != 0 and all(v == sg[a.parent] for v in ev):
                c = "parent and every evolved sample, same direction"
            elif sg[a.parent] != 0:
                c = "parent and some evolved samples"
            elif all(v != 0 and v == ev[0] for v in ev):
                c = "every evolved sample, not the parent"
            elif sum(v != 0 for v in ev) == 1:
                c = "one evolved sample only, not the parent"
            else:
                c = "two or more evolved samples (not all, or mixed direction), not the parent"
            cats[c] = cats.get(c, 0) + 1
            coll.loc[_, "carried_by"] = c
        for c, n in sorted(cats.items(), key=lambda x: -x[1]):
            pr(f"  {c}: {n}")
        if a.gff3:
            genes = []
            with open(a.gff3) as fh:
                for line in fh:
                    f = line.rstrip("\n").split("\t")
                    if len(f) == 9 and f[2] == "gene":
                        name = next((x[5:] for x in f[8].split(";") if x.startswith("Name=")), "")
                        genes.append((f[0], int(f[3]) - 1, int(f[4]), name))
            pr("\n  Windows the parent carries, with the genes they overlap (GFF3 'gene' features):")
            for _, r in coll[coll.carried_by.str.startswith("parent")].iterrows():
                names = [g[3] for g in genes if g[0] == r.chromosome and g[1] < r.end and g[2] > r.start]
                vals = " ".join(f"{r[c]:+.2f}" for c in l2)
                pr(f"  {r.chromosome}:{r.start}-{r.end} ({vals}) {' '.join(names) or '-'}")

        # bin-level similarity between samples, all bins of cn_cohort_full.csv
        pr("\n  Pearson correlation of bin log2 between samples (all bins):")
        corr = full[l2].corr()
        corr.index = corr.columns = samples
        pr("  " + corr.round(3).to_string().replace("\n", "\n  "))
        pr("  Spearman (rank) correlation, robust to the few extreme bins:")
        corr = full[l2].corr(method="spearman")
        corr.index = corr.columns = samples
        pr("  " + corr.round(3).to_string().replace("\n", "\n  "))
        # parent-relative: evolved minus parent per window
        rel = coll[[f"{s}_log2" for s in evolved]].sub(coll[f"{a.parent}_log2"], axis=0)
        relc = rel.apply(lambda row: any(index_changed(v) for v in row), axis=1)
        pr(f"  windows where some evolved sample minus the parent passes the index rule: {relc.sum()}")
        pr(f"    of these, inside a changed segment: {(relc & coll.in_changed_seg).sum()}")

    # ---------------------------------------------------------------- 7. windows table
    pr("\n## F. All windows")
    cols = ["chromosome", "start", "end", "n_bins", "mixed_dir", "index_changed", "in_changed_seg",
            "has_bintest"] + (["carried_by"] if a.parent else []) + l2
    pr(coll[cols].to_csv(sep="\t", index=False, float_format="%.3f"))


if __name__ == "__main__":
    sys.exit(main())
