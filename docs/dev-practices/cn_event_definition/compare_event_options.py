#!/usr/bin/env python
"""Build candidate copy-number event tables from one outdir and count what each would show.

Research script for docs/dev-practices/cn_event_definition.md section 4. Nothing here is used by the
pipeline. Plain-text report on stdout.

Usage:
    python compare_event_options.py --outdir <outdir> --parent <sample>
        [--truth pilot_truth_set.csv] [--gff3 S288C_R64.gff3]

Options built (a "row" is one line of the would-be table; every sample gets the mean bin log2 over the row):
    W    the current cn_cohort_collapsed.csv windows (bins with |log2| >= 0.3 in any sample, touching joined)
    B    W filtered to windows overlapping a changed germline segment of some sample
    C    W rebuilt so that a window never joins a bin >= +0.3 and a bin <= -0.3 of the same sample
    A    union over samples of changed segments, .md.germline.call.cns (after CNVKit's ci merge)
    A0   the same from .md.cns (CBS segments, before the ci merge)
    A+   the union of A and A0 (changed segments from either file)
    A+cn A+, but segments are joined only when they have the same integer copy number (from the segment's
         log2: 0 below -1.1, 1 below the loss cut-off, else ceil(2 * 2^log2) above the gain cut-off, as
         CNVKit does), not merely the same direction
    D    per evolved sample: changed .md.cns segments plus changed .md.bintest.cns bins outside them,
         minus what the parent carries in the same direction; union over evolved samples
    D2   D, but an event is kept only when the evolved sample's mean minus the parent's mean over it
         passes the rule in the event's direction (parent-relative)
"Changed" uses the index rule (log2 < -0.4 or > 0.3) unless --rule says otherwise.
"""
import argparse
import hashlib
import math
import sys
from pathlib import Path

import pandas as pd

RULES = {"index": (-0.4, 0.3), "symmetric": (-0.3, 0.3), "cnvkit_tumour": (-0.25, 0.2)}
BUILDER = 0.3


def read_tsv(p):
    return pd.read_csv(p, sep="\t", dtype={"chromosome": str})


class Ctx:
    def __init__(self, outdir, parent, rule):
        self.out = Path(outdir)
        data = self.out / "mutation_reports/data"
        self.full = pd.read_csv(data / "cn_cohort_full.csv", dtype={"chromosome": str})
        coll = data / "cn_cohort_collapsed.csv"   # not published since the changed regions replaced it (2026-11-18)
        self.coll = pd.read_csv(coll, dtype={"chromosome": str}) if coll.exists() else None
        self.samples = [c[:-5] for c in self.full.columns if c.endswith("_log2")]
        self.parent = parent
        self.evolved = [s for s in self.samples if s != parent]
        self.loss, self.gain = RULES[rule]
        self.chrom_order = list(dict.fromkeys(self.full.chromosome))
        self.seg = {}
        for s in self.samples:
            d = self.out / "variant_calling/cnvkit" / s
            self.seg[s] = {k: read_tsv(d / f"{s}.{k}") for k in
                           ("md.cns", "md.germline.call.cns", "md.bintest.cns")}

    def direction(self, v):
        return 1 if v > self.gain else (-1 if v < self.loss else 0)

    def bins(self, chrom, start, end):
        f = self.full
        return f[(f.chromosome == chrom) & (f.start < end) & (f.end > start)]

    def row(self, chrom, start, end, source=""):
        b = self.bins(chrom, start, end)
        r = {"chromosome": chrom, "start": int(start), "end": int(end), "n_bins": len(b), "source": source}
        for s in self.samples:
            r[s] = b[f"{s}_log2"].mean() if len(b) else float("nan")
        return r


def union(intervals):
    """Merge overlapping or touching (chrom, start, end, direction, source) intervals of the same direction."""
    out = []
    for chrom, start, end, d, src in sorted(intervals, key=lambda x: (x[0], x[3], x[1])):
        if out and out[-1][0] == chrom and out[-1][3] == d and start <= out[-1][2]:
            o = out[-1]
            out[-1] = (chrom, o[1], max(o[2], end), d, o[4] | {src})
        else:
            out.append((chrom, start, end, d, {src}))
    return out


def seg_cn(ctx, v):
    if v < -1.1:
        return 0
    if v < ctx.loss:
        return 1
    return max(3, math.ceil(2 * 2 ** v))


def segment_events(ctx, s, key, by_cn=False):
    df = ctx.seg[s][key]
    return [(r.chromosome, r.start, r.end, seg_cn(ctx, r.log2) if by_cn else ctx.direction(r.log2), f"{s}:seg")
            for _, r in df.iterrows() if ctx.direction(r.log2) != 0]


def option_W(ctx):
    if ctx.coll is None:
        return []
    return [ctx.row(r.chromosome, r.start, r.end, "window") for _, r in ctx.coll.iterrows()]


def option_B(ctx):
    rows = []
    for r in option_W(ctx):
        hit = False
        for s in ctx.samples:
            g = ctx.seg[s]["md.germline.call.cns"]
            ov = g[(g.chromosome == r["chromosome"]) & (g.start < r["end"]) & (g.end > r["start"])]
            hit |= ov.log2.map(lambda v: ctx.direction(v) != 0).any()
        if hit:
            rows.append(r)
    return rows


def option_C(ctx):
    f = ctx.full
    l2 = [f"{s}_log2" for s in ctx.samples]
    keep = f[(f[l2].abs() >= BUILDER).any(axis=1)]
    rows, group, signs = [], [], {}
    for _, b in keep.iterrows():
        bs = {s: (1 if b[f"{s}_log2"] >= BUILDER else (-1 if b[f"{s}_log2"] <= -BUILDER else 0))
              for s in ctx.samples}
        touch = group and b.chromosome == group[-1].chromosome and b.start == group[-1].end
        flip = any(bs[s] and signs.get(s) and bs[s] != signs[s] for s in ctx.samples)
        if touch and not flip:
            group.append(b)
            for s in ctx.samples:
                signs[s] = signs.get(s) or bs[s]
        else:
            if group:
                rows.append(ctx.row(group[0].chromosome, group[0].start, group[-1].end, "window"))
            group, signs = [b], {s: bs[s] for s in ctx.samples}
    if group:
        rows.append(ctx.row(group[0].chromosome, group[0].start, group[-1].end, "window"))
    return rows


def option_A(ctx, key, by_cn=False):
    keys = key if isinstance(key, tuple) else (key,)
    ev = []
    for s in ctx.samples:
        for k in keys:
            ev += segment_events(ctx, s, k, by_cn)
    return [dict(ctx.row(c, a, b, ",".join(sorted(src))), dir=d) for c, a, b, d, src in union(ev)]


def a_plus_inputs(ctx):
    """The changed segments A+ starts from, per sample and file."""
    print("sample\tfile\tchromosome\tstart\tend\tbins\tlog2\tfold_change\tdirection\tcn")
    for s in ctx.samples:
        for k in ("md.cns", "md.germline.call.cns"):
            for _, r in ctx.seg[s][k].iterrows():
                d = ctx.direction(r.log2)
                if d:
                    print(f"{s}\t{k}\t{r.chromosome}\t{r.start}\t{r.end}\t{r.probes}\t{r.log2:+.3f}"
                          f"\t{2 ** r.log2:.2f}\t{'gain' if d > 0 else 'loss'}\t{seg_cn(ctx, r.log2)}")


def option_D(ctx, relative=False):
    ev = []
    for s in ctx.evolved:
        segs = segment_events(ctx, s, "md.cns")
        ev += segs
        bt = ctx.seg[s]["md.bintest.cns"]
        for _, r in bt.iterrows():
            v = ctx.bins(r.chromosome, r.start, r.end)[f"{s}_log2"]
            if not len(v):
                continue
            d = ctx.direction(v.iloc[0])
            inside = any(c == r.chromosome and a <= r.start and r.end <= b and dd == d
                         for c, a, b, dd, _ in segs)
            if d != 0 and not inside:
                ev.append((r.chromosome, r.start, r.end, d, f"{s}:bin"))
    # drop what the parent carries in the same direction (parent mean over the event)
    kept = []
    for c, a, b, d, src in ev:
        bb = ctx.bins(c, a, b)
        pv = bb[f"{ctx.parent}_log2"].mean()
        if relative:
            s = src.split(":")[0]
            if ctx.direction(bb[f"{s}_log2"].mean() - pv) == d:
                kept.append((c, a, b, d, src))
        elif ctx.direction(pv) != d:
            kept.append((c, a, b, d, src))
    return [dict(ctx.row(c, a, b, ",".join(sorted(src))), dir=d) for c, a, b, d, src in union(kept)]


def summarise(ctx, name, rows, truth):
    df = pd.DataFrame(rows)
    if df.empty:
        print(f"{name}\t0")
        return df
    df["chromosome"] = pd.Categorical(df.chromosome, ctx.chrom_order, ordered=True)
    df = df.sort_values(["chromosome", "start"]).reset_index(drop=True)
    df["chromosome"] = df.chromosome.astype(str)
    dirs = df.apply(lambda r: {s: ctx.direction(r[s]) for s in ctx.samples}, axis=1)
    par = dirs.map(lambda d: d[ctx.parent])
    evo_dirs = dirs.map(lambda d: {d[s] for s in ctx.evolved} - {0})
    df["class"] = [
        "none" if not e and p == 0 else
        "parent" if p != 0 and p in e else
        "parent_only" if p != 0 else
        "evolved"
        for e, p in zip(evo_dirs, par)]
    mixed = 0
    for _, r in df.iterrows():
        b = ctx.bins(r.chromosome, r.start, r.end)
        mixed += any((b[f"{s}_log2"] >= BUILDER).any() and (b[f"{s}_log2"] <= -BUILDER).any()
                     for s in ctx.samples) and r.n_bins <= 13
    t = ""
    for ts, tc in truth:
        on = df[(df.chromosome == tc) & df.apply(lambda r: ctx.direction(r[ts]) != 0, axis=1)]
        nb = len(ctx.full[ctx.full.chromosome == tc])
        best = on.n_bins.max() if len(on) else 0
        t += f"{len(on)} rows, largest {best}/{nb} bins"
    c = df["class"].value_counts()
    ev = df[df["class"] == "evolved"]
    n_one = sum(sum(ctx.direction(r[s]) != 0 for s in ctx.evolved) == 1 for _, r in ev.iterrows())
    ends = ctx.full.groupby("chromosome").end.max()
    n_end = sum(r.start < 20000 or ends[r.chromosome] - r.end < 20000 for _, r in ev.iterrows())
    t = f"{n_one}\t{n_end}\t" + t
    print(f"{name}\t{len(df)}\t{(df.n_bins == 1).sum()}\t{c.get('evolved', 0)}\t{c.get('parent', 0)}"
          f"\t{c.get('parent_only', 0)}\t{c.get('none', 0)}\t{mixed}\t{t}")
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--parent", required=True)
    ap.add_argument("--truth")
    ap.add_argument("--gff3")
    a = ap.parse_args()
    ctx = Ctx(a.outdir, a.parent, "index")
    data = ctx.out / "mutation_reports/data"
    h = hashlib.md5()
    inputs = sorted((ctx.out / "variant_calling/cnvkit").glob("*/*.cn[rs]")) + [
        p for p in (data / "cn_cohort_full.csv", data / "cn_cohort_collapsed.csv") if p.exists()]
    for f in inputs:
        h.update(f.read_bytes())
    print(f"outdir: {ctx.out}")
    print(f"md5 over the {len(inputs)} input files: {h.hexdigest()}")
    print(f"samples: {', '.join(ctx.samples)}; parent: {ctx.parent}")
    truth = []
    if a.truth:
        t = pd.read_csv(a.truth, dtype=str)
        t = t[(t.event_type == "CNV") & t["sample"].isin(ctx.samples)]
        truth = list(zip(t["sample"], t.chrom))
        print("truth: " + ", ".join(f"{s} {c}" for s, c in truth))

    print("\n## 1. Row counts per option (index rule: log2 < -0.4 or > 0.3 on the row mean)")
    print("columns: option, rows, single-bin rows, evolved (an evolved sample changed, the parent not the"
          " same way), parent (parent and an evolved sample, same direction), parent_only, none (no sample"
          " passes on the row mean), mixed (a window of <= 13 bins with a +0.3 and a -0.3 bin of one"
          " sample), truth rows changed in the truth sample on its chromosome and the largest one's bins")
    print("evolved_one: evolved rows changed in exactly one evolved sample; evolved_end: evolved rows within"
          " 20 kb of a chromosome end")
    print("option\trows\tsingle\tevolved\tparent\tparent_only\tnone\tmixed\tevolved_one\tevolved_end\ttruth")
    out = {}
    for name, fn in (("W", option_W), ("B", option_B), ("C", option_C),
                     ("A", lambda c: option_A(c, "md.germline.call.cns")),
                     ("A0", lambda c: option_A(c, "md.cns")),
                     ("A+", lambda c: option_A(c, ("md.germline.call.cns", "md.cns"))),
                     ("A+cn", lambda c: option_A(c, ("md.germline.call.cns", "md.cns"), by_cn=True)),
                     ("D", option_D),
                     ("D2", lambda c: option_D(c, relative=True))):
        out[name] = summarise(ctx, name, fn(ctx), truth)

    print("\n## 2. Options A, A0, A+, D and D2 under three cut-off rules")
    print("option\trows\tsingle\tevolved\tparent\tparent_only\tnone\tmixed\tevolved_one\tevolved_end\ttruth")
    for rule in RULES:
        c2 = Ctx(a.outdir, a.parent, rule)
        summarise(c2, f"A[{rule} {RULES[rule]}]", option_A(c2, "md.germline.call.cns"), truth)
        summarise(c2, f"A0[{rule} {RULES[rule]}]", option_A(c2, "md.cns"), truth)
        summarise(c2, f"A+[{rule} {RULES[rule]}]", option_A(c2, ("md.germline.call.cns", "md.cns")), truth)
        summarise(c2, f"D[{rule} {RULES[rule]}]", option_D(c2), truth)
        summarise(c2, f"D2[{rule} {RULES[rule]}]", option_D(c2, relative=True), truth)

    genes = []
    if a.gff3:
        with open(a.gff3) as fh:
            for line in fh:
                f = line.rstrip("\n").split("\t")
                if len(f) == 9 and f[2] == "gene":
                    name = next((x[5:] for x in f[8].split(";") if x.startswith("Name=")), "")
                    genes.append((f[0], int(f[3]) - 1, int(f[4]), name))

    def gene_names(r):
        return " ".join(g[3] for g in genes if g[0] == r.chromosome and g[1] < r.end and g[2] > r.start)

    print("\n## 4. The changed segments A+ and A+cn start from (index rule)")
    a_plus_inputs(ctx)

    for name in ("A", "A0", "A+", "A+cn", "D", "D2"):
        print(f"\n## 3. Rows of option {name} (fold change per sample = 2^mean bin log2)")
        df = out[name]
        key = "cn" if name == "A+cn" else "direction"
        print(f"chromosome\tstart\tend\tbins\t{key}\tclass\tsource\t" + "\t".join(ctx.samples) + "\tgenes")
        for _, r in df.iterrows():
            fc = "\t".join(f"{2 ** r[s]:.2f}" for s in ctx.samples)
            g = gene_names(r) if r.n_bins <= 4 else f"({r.n_bins} bins)"
            dv = r.get("dir", "")
            dv = "" if pd.isna(dv) else (int(dv) if key == "cn" else ("gain" if dv > 0 else "loss"))
            print(f"{r.chromosome}\t{r.start}\t{r.end}\t{r.n_bins}\t{dv}\t{r['class']}\t{r.source}\t{fc}\t{g}")


if __name__ == "__main__":
    sys.exit(main())
