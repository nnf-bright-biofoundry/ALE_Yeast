#!/usr/bin/env python
"""Do the SV callers report the strain's known gene deletions, and as what?

Research script for docs/dev-practices/cn_event_definition.md. Nothing here is used by the pipeline.
A known-answer test for changes of 3 to 5 kb: the 16 ABC16 genes read depth 0 in every sample (depth_check.py),
so every sample carries every deletion. For each gene and each SV matrix
(mutation_reports/data/sv_cohort_matrix_{union,union_pass}.csv: all calls, and PASS calls only) this lists

  rows at the gene     rows with a breakend within --window bp of the gene (either end of the row)
  as a deletion        of those, DEL rows whose two ends both lie within --window bp of the gene's two ends
  per sample           the genes with at least one row at the gene that the sample is called in

Usage:
    python sv_at_known_deletions.py --outdir <outdir> --gff3 <gff3> [--window 1000]
"""
import argparse
import hashlib
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from depth_check import ABC16, genes_from_gff3  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--gff3", required=True)
    ap.add_argument("--window", type=int, default=1000)
    a = ap.parse_args()
    w = a.window

    genes = genes_from_gff3(a.gff3, set(ABC16))
    print(f"outdir: {a.outdir}")
    print(f"gff3: {Path(a.gff3).name}, md5 {hashlib.md5(Path(a.gff3).read_bytes()).hexdigest()[:8]}; "
          f"window {w} bp")
    summary = []
    for kind in ("union", "union_pass"):
        f = Path(a.outdir, f"mutation_reports/data/sv_cohort_matrix_{kind}.csv")
        d = pd.read_csv(f, dtype={"chrom": str, "chrom2": str})
        samples = list(d.columns[6:])
        contigs = set(d.chrom) | set(d.chrom2)
        print(f"\n## {f.name} ({len(d)} rows, md5 {hashlib.md5(f.read_bytes()).hexdigest()[:8]})")
        print("columns: " + ",".join(d.columns))
        with_row, as_del, per_sample, types = 0, 0, {s: 0 for s in samples}, {}
        for n in ABC16:
            if n not in genes:
                print(f"{n}\tnot in GFF3")
                continue
            c, st, en = genes[n]
            at1 = (d.chrom == c) & (d.pos >= st - w) & (d.pos <= en + w)
            at2 = (d.chrom2 == c) & (d.end >= st - w) & (d.end <= en + w)
            h = d[at1 | at2]
            dels = h[(h.svtype == "DEL") & (h.chrom == c) & (h.chrom2 == c)
                     & ((h.pos - st).abs() <= w) & ((h.end - en).abs() <= w)]
            with_row += len(h) > 0
            as_del += len(dels) > 0
            for s in samples:
                per_sample[s] += bool((h[s] != "-").any()) if len(h) else 0
            for t in h.svtype:
                types[t] = types.get(t, 0) + 1
            note = "" if c in contigs else " (contig not in this matrix)"
            print(f"{n}\t{c}:{st}-{en}\t{len(h)} row(s) at the gene, {len(dels)} as a deletion of it{note}")
            for _, x in h.iterrows():
                print(f"  {x.svtype}\t{x.chrom}:{x.pos}\t{x.chrom2}:{x.end}\tsvlen {x.svlen}\t"
                      + "\t".join(str(x[s]) for s in samples))
        n_genes = sum(n in genes for n in ABC16)
        print(f"genes with a row at the gene: {with_row} of {n_genes}; as a deletion of the gene: {as_del} of {n_genes}")
        print("row types at the genes (a row at two genes counts twice): "
              + ", ".join(f"{t} {k}" for t, k in sorted(types.items())))
        print("genes with a row the sample is called in: "
              + ", ".join(f"{s} {per_sample[s]} of {n_genes}" for s in samples))
        summary.append((kind, with_row, as_del, per_sample))

    print("\n## Summary")
    print("matrix\tgenes with a row\tas a deletion\t" + "\t".join(summary[0][3]))
    for kind, wr, ad, ps in summary:
        print(f"{kind}\t{wr}\t{ad}\t" + "\t".join(str(v) for v in ps.values()))


if __name__ == "__main__":
    sys.exit(main())
