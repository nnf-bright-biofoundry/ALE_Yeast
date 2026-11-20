#!/usr/bin/env python
"""Read depth (mosdepth, 500 bp windows) over the strain's deleted genes and around chosen regions.

Research script for docs/dev-practices/cn_event_definition.md. Nothing here is used by the pipeline.
Depth is a second measurement, independent of CNVKit: mosdepth's per-window mean depth from
reports/mosdepth/<sample>/<sample>.md.regions.bed.gz, divided by that sample's median window depth over
the nuclear contigs (every contig but Mito), so 1.0 is the genome's usual depth.

Usage:
    python depth_check.py --outdir <outdir> --gff3 <gff3> [--genes A,B,...] [--region IX:389900-439888 ...]
                          [--ends 50000] [--plot out.png]

Part 1, genes: for each gene (GFF3 Name) on a contig the outdir covers, the median normalised depth of the
windows inside the gene ("in"), of the windows within 10 kb on either side ("flank"), and their ratio.
A gene replaced by a cassette reads in/flank near 0.
Part 2, regions: per region, the median normalised depth inside and in the 50 kb on each side on the same
contig (clipped at the contig ends), and inside / outside; then the profile in 5 kb steps from 50 kb before
to 50 kb after. --plot draws the same profiles.
Part 3, SV calls at the region edges: every row of mutation_reports/data/sv_cohort_matrix_union.csv (all SV calls,
PASS or not) with a breakend within 10 kb of a region's start or end, contig ends excluded (a region that starts at
0 or ends at the contig's length has no breakpoint there).
Part 4, --ends N: the yardstick for part 2's end regions. For every nuclear contig end, the median normalised depth
of the last N bp / that of the next N bp inwards, per sample, and the same ratio for every N bp tile inside the
contigs against the mean of its two neighbours. A region's inside / outside ratio means something only against these.
"""
import argparse
import gzip
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# ABC16 Green Monster deletions (Suzuki et al. 2011, Nat Methods). Assumed list: the depth test below is what
# decides whether each one is deleted in these samples.
ABC16 = ("ADP1 AUS1 BPT1 NFT1 PDR5 PDR10 PDR11 PDR12 PDR15 PDR18 SNQ2 VMR1 YBT1 YCF1 YOL075C YOR1").split()


def load_depth(outdir):
    out = {}
    for f in sorted(Path(outdir, "reports/mosdepth").glob("*/*.md.regions.bed.gz")):
        s = f.name[: -len(".md.regions.bed.gz")]
        d = pd.read_csv(f, sep="\t", header=None, names=["chrom", "start", "end", "depth"],
                        dtype={"chrom": str})
        med = d.loc[d.chrom != "Mito", "depth"].median()
        d["norm"] = d.depth / med
        out[s] = (d, med, hashlib.md5(f.read_bytes()).hexdigest()[:8])
    return out


def med(d, chrom, lo, hi):
    """Median normalised depth of the windows that lie wholly inside lo-hi."""
    sel = d[(d.chrom == chrom) & (d.start >= lo) & (d.end <= hi)]
    return sel.norm.median() if len(sel) else np.nan


def ends_null(dep, n_bp):
    """Part 4: end / next-inward ratio at every nuclear contig end, and tile / neighbours ratio inside."""
    print(f"\n## 4. Yardstick: every nuclear contig end, {n_bp} bp at the end / the next {n_bp} bp inwards (L, R),"
          f"\n   and every {n_bp} bp tile / the mean of its two neighbours")
    samples = list(dep)
    ends, tiles = {}, {}
    for s in samples:
        d = dep[s][0]
        tiles[s] = []
        for c in [c for c in d.chrom.unique() if c != "Mito"]:
            cl = int(d[d.chrom == c].end.max())
            if cl < 4 * n_bp:
                continue
            ends.setdefault(f"{c}:L", {})[s] = med(d, c, 0, n_bp) / med(d, c, n_bp, 2 * n_bp)
            ends.setdefault(f"{c}:R", {})[s] = med(d, c, cl - n_bp, cl) / med(d, c, cl - 2 * n_bp, cl - n_bp)
            for lo in range(n_bp, cl - 2 * n_bp, n_bp):
                tiles[s].append(med(d, c, lo, lo + n_bp)
                                / np.mean([med(d, c, lo - n_bp, lo), med(d, c, lo + n_bp, lo + 2 * n_bp)]))
    print("end\t" + "\t".join(samples))
    for e, row in ends.items():
        print(f"{e}\t" + "\t".join(f"{row[s]:.2f}" for s in samples))
    print("ends at or above 1.25\t" + "\t".join(f"{sum(r[s] >= 1.25 for r in ends.values())} of {len(ends)}"
                                                 for s in samples))
    for label, q in (("tiles, median", 50), ("tiles, 95th percentile", 95), ("tiles, 99th percentile", 99)):
        print(f"{label}\t" + "\t".join(f"{np.percentile(tiles[s], q):.2f}" for s in samples))
    print("tiles at or above 1.25\t" + "\t".join(f"{sum(np.array(tiles[s]) >= 1.25)} of {len(tiles[s])}"
                                                  for s in samples))


def genes_from_gff3(path, names):
    found = {}
    op = gzip.open if str(path).endswith(".gz") else open
    with op(path, "rt") as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if len(f) != 9 or f[2] != "gene":
                continue
            attrs = dict(x.split("=", 1) for x in f[8].split(";") if "=" in x)
            n = attrs.get("Name", attrs.get("ID", "").replace("gene:", ""))
            if n in names and n not in found:
                found[n] = (f[0], int(f[3]) - 1, int(f[4]))
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--gff3", required=True)
    ap.add_argument("--genes", default=",".join(ABC16))
    ap.add_argument("--region", action="append", default=[])
    ap.add_argument("--ends", type=int, help="part 4: yardstick of this many bp at every nuclear contig end")
    ap.add_argument("--plot")
    a = ap.parse_args()

    dep = load_depth(a.outdir)
    samples = list(dep)
    print(f"outdir: {a.outdir}")
    print(f"gff3: {Path(a.gff3).name}, md5 {hashlib.md5(Path(a.gff3).read_bytes()).hexdigest()[:8]}")
    for s in samples:
        print(f"  {s}: median window depth {dep[s][1]:.1f}x (nuclear), regions.bed.gz md5 {dep[s][2]}")
    contigs = set(dep[samples[0]][0].chrom)

    names = a.genes.split(",")
    genes = genes_from_gff3(a.gff3, set(names))
    print("\n## 1. Genes: normalised depth in the gene / within 10 kb either side (in/flank)")
    print("gene\tlocus\tlength\t" + "\t".join(samples))
    for n in names:
        if n not in genes:
            print(f"{n}\tnot in GFF3")
            continue
        c, st, en = genes[n]
        if c not in contigs:
            print(f"{n}\t{c}:{st}-{en}\t{en - st}\tcontig not in this outdir")
            continue
        cells = []
        for s in samples:
            d = dep[s][0]
            i = med(d, c, st, en)
            fl = pd.concat([d[(d.chrom == c) & (d.end <= st) & (d.start >= st - 10000)],
                            d[(d.chrom == c) & (d.start >= en) & (d.end <= en + 10000)]]).norm.median()
            cells.append(f"{i:.2f}/{fl:.2f}={i / fl:.2f}")
        print(f"{n}\t{c}:{st}-{en}\t{en - st}\t" + "\t".join(cells))

    if not a.region:
        if a.ends:
            ends_null(dep, a.ends)
        return
    print("\n## 2. Regions: median normalised depth inside, 50 kb before, 50 kb after; inside / outside")
    print("region\t" + "\t".join(samples))
    profiles = []
    for r in a.region:
        c, span = r.split(":")
        st, en = (int(x) for x in span.split("-"))
        cl = int(dep[samples[0]][0].query("chrom == @c").end.max())
        cells, prof = [], {}
        for s in samples:
            d = dep[s][0]
            i = med(d, c, st, en)
            before = med(d, c, max(0, st - 50000), st) if st > 0 else np.nan
            after = med(d, c, en, min(cl, en + 50000)) if en < cl else np.nan
            sides = [x for x in (before, after) if not np.isnan(x)]
            out = np.mean(sides) if sides else np.nan
            cells.append(f"{i:.2f} ({before:.2f} | {after:.2f}) {i / out:.2f}")
            sub = d[(d.chrom == c) & (d.start >= max(0, st - 50000)) & (d.end <= min(cl, en + 50000))].copy()
            sub["step"] = sub.start // 5000 * 5000
            prof[s] = sub.groupby("step").norm.median()
        print(f"{r}\t" + "\t".join(cells))
        profiles.append((r, st, en, prof))
    for r, st, en, prof in profiles:
        print(f"\n### {r}: median normalised depth per 5 kb step (step start; * = inside the region)")
        tab = pd.DataFrame(prof)
        print("step\t" + "\t".join(samples))
        for step, row in tab.iterrows():
            mark = "*" if st <= step < en else " "
            print(f"{step}{mark}\t" + "\t".join(f"{v:.2f}" for v in row))

    sv = Path(a.outdir, "mutation_reports/data/sv_cohort_matrix_union.csv")
    if sv.exists():
        print(f"\n## 3. SV calls with a breakend within 10 kb of a region edge ({sv.name}, md5 "
              f"{hashlib.md5(sv.read_bytes()).hexdigest()[:8]})")
        rows = pd.read_csv(sv, dtype={"chrom": str, "chrom2": str})
        print("columns: " + ",".join(rows.columns))
        for r, st, en, _ in profiles:
            c = r.split(":")[0]
            cl = int(dep[samples[0]][0].query("chrom == @c").end.max())
            edges = [e for e in (st, en) if 0 < e < cl]
            hit = rows[rows.apply(lambda x: any((x.chrom == c and abs(x.pos - e) <= 10000)
                                                or (x.chrom2 == c and abs(x.end - e) <= 10000) for e in edges), axis=1)]
            print(f"{r} (edges {', '.join(map(str, edges)) or 'none: whole contig'}): {len(hit)} call(s)")
            for _, x in hit.iterrows():
                print("  " + ",".join(str(v) for v in x.values))

    if a.ends:
        ends_null(dep, a.ends)

    if a.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axs = plt.subplots(len(profiles), 1, figsize=(9, 3.2 * len(profiles)), squeeze=False)
        for ax, (r, st, en, prof) in zip(axs[:, 0], profiles):
            for s, p in prof.items():
                ax.plot(p.index / 1000, p.values, label=s, lw=1.2)
            ax.axvspan(st / 1000, en / 1000, color="0.85", zorder=0)
            ax.axhline(1, color="0.5", lw=0.6)
            ax.set_title(f"{r} (grey: the region); median of 500 bp windows per 5 kb, / sample median")
            ax.set_xlabel("position (kb)")
            ax.set_ylabel("depth / median")
            ax.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(a.plot, dpi=110)
        print(f"\nplot: {a.plot}")


if __name__ == "__main__":
    sys.exit(main())
