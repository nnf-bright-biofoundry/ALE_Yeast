#!/usr/bin/env python
"""Measurement, not pipeline code: how many genes does a changed copy-number window cover?

Usage: measure_cn_gene_overlap.py <cn_cohort_collapsed.csv | cn_changed_regions.csv> <report GFF3>
(Written for the windows; on the changed regions, every row passes the rule and only the per-row block applies.)
A window is "changed" by the index's own rule (generate_index.py, CN_THRESHOLDS): any sample with
log2 < -0.4 or log2 > 0.3. A "run" joins changed windows of one contig that touch or follow each
other in the table without an unchanged window between them. Genes = GFF3 column 3 ending in "gene".
"""
import collections
import csv
import statistics
import sys

LOSS, GAIN = -0.4, 0.3


def load_genes(path):
    genes = collections.defaultdict(list)
    with open(path) as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            f = line.rstrip("\n").split("\t")
            if len(f) > 8 and f[2].endswith("gene"):
                attr = dict(kv.split("=", 1) for kv in f[8].split(";") if "=" in kv)
                name = attr.get("Name") or attr.get("gene_id") or attr.get("ID", "")
                genes[f[0]].append((int(f[3]) - 1, int(f[4]), name))  # 0-based half-open, as the CSV
    return genes


def overlap(genes, chrom, start, end):
    """(fully covered, partly covered) gene names."""
    full, part = [], []
    for s, e, n in genes.get(chrom, ()):
        if s < end and e > start:
            (full if s >= start and e <= end else part).append(n)
    return full, part


def stats(xs):
    xs = sorted(xs)
    return f"median {statistics.median(xs):g}, max {xs[-1]}, zero in {sum(x == 0 for x in xs)}" if xs else "none"


def main():
    cn_path, gff = sys.argv[1], sys.argv[2]
    genes = load_genes(gff)
    rows = list(csv.DictReader(open(cn_path)))
    samples = [c[:-5] for c in rows[0] if c.endswith("_log2")]
    print(f"{sum(len(v) for v in genes.values())} genes on {len(genes)} contigs; "
          f"{len(rows)} windows, {len(samples)} samples")

    changed, runs, prev = [], [], None
    for r in rows:
        is_changed = any(float(r[f"{s}_log2"]) < LOSS or float(r[f"{s}_log2"]) > GAIN for s in samples)
        w = (r["chromosome"], int(r["start"]), int(r["end"]), int(r["chr_length"] or 0))
        if is_changed:
            changed.append(w)
            if prev and prev[0] == w[0]:
                runs[-1] = (w[0], runs[-1][1], w[2], w[3])
            else:
                runs.append(w)
        prev = w if is_changed else None

    for label, items in (("changed windows", changed), ("runs of changed windows", runs)):
        fulls, parts, alls = [], [], []
        for c, s, e, _ in items:
            full, part = overlap(genes, c, s, e)
            fulls.append(len(full)); parts.append(len(part)); alls.append(len(full) + len(part))
        print(f"\n{label}: {len(items)}")
        print(f"  span bp: {stats([e - s for _, s, e, _ in items])}")
        print(f"  genes overlapped: {stats(alls)}")
        print(f"  of them fully inside: {stats(fulls)}")
        print(f"  of them cut by a window edge: {stats(parts)}")
        print(f"  items where a gene is cut by an edge: {sum(p > 0 for p in parts)}")
        print(f"  items with more than 10 genes: {sum(a > 10 for a in alls)}; more than 50: {sum(a > 50 for a in alls)}")
    print("\nruns, largest first (contig, start, end, share of contig, genes full + cut):")
    for c, s, e, L in sorted(runs, key=lambda x: x[1] - x[2])[:8]:
        full, part = overlap(genes, c, s, e)
        print(f"  {c}\t{s}\t{e}\t{(e - s) / L:.0%}\t{len(full)} + {len(part)}")
    per_contig = collections.Counter(c for c, *_ in changed)
    print("changed windows per contig:", dict(per_contig))


if __name__ == "__main__":
    main()
