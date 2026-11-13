#!/usr/bin/env python
"""Summarise snpEff ANN on the cohort SV VCFs and compare with the per-sample annotated VCFs.

Usage: summarise_sv_ann.py <outdir of a finished run> <result dir of run_snpeff_on_cohort_sv.sh>
Writes per-record tables (<name>.records.tsv) into the result dir and prints the summary.
Pure Python: no pysam, no bcftools.
"""
import collections
import glob
import gzip
import os
import re
import sys

IMPACT_ORDER = ["HIGH", "MODERATE", "LOW", "MODIFIER"]
# Effects that place a gene NEAR the variant, not under it (snpEff's default flank is 5 kb each side).
FLANK = {"upstream_gene_variant", "downstream_gene_variant", "intergenic_region"}


def records(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt") as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            f = line.rstrip("\n").split("\t")
            info = {}
            for kv in f[7].split(";"):
                k, _, v = kv.partition("=")
                info.setdefault(k, v)  # SVDB repeats keys (set, FOUNDBY): keep the first
            yield f, info


def alt_class(alt):
    if alt.startswith("<"):
        return alt
    if "[" in alt or "]" in alt:
        return "BND"
    return "sequence"


def ann_entries(info):
    return [a.split("|") for a in info["ANN"].split(",")] if info.get("ANN") else []


def describe(f, info):
    ann = ann_entries(info)
    genes = sorted({a[3] for a in ann if len(a) > 3 and a[3]})
    effects = collections.Counter(e for a in ann if len(a) > 1 for e in a[1].split("&"))
    impacts = {a[2] for a in ann if len(a) > 2}
    hit = sorted({g for a in ann if len(a) > 3 and not set(a[1].split("&")) <= FLANK for g in a[3].split("&") if g})
    top = next((i for i in IMPACT_ORDER if i in impacts), "")
    svlen = info.get("SVLEN", "")
    if not svlen and info.get("END", "").isdigit():
        svlen = str(int(info["END"]) - int(f[1]))
    return {
        "chrom": f[0], "pos": f[1], "alt_class": alt_class(f[4]), "svtype": info.get("SVTYPE", ""),
        "svlen": svlen.lstrip("-"), "filter": f[6], "n_ann": len(ann), "n_genes": len(genes), "n_genes_hit": len(hit),
        "top_impact": top, "effects": ";".join(f"{e}:{n}" for e, n in effects.most_common()),
        "ann_bytes": len(info.get("ANN", "")), "info_bytes": len(f[7]),
        "first_ann": "|".join(ann[0][:11]) if ann else "", "genes_head": ",".join(genes[:8]),
        "errors": ";".join(sorted({a[15] for a in ann if len(a) > 15 and a[15]})),
    }


def summarise(name, res):
    rows = [describe(f, info) for f, info in records(os.path.join(res, f"{name}.ann.vcf"))]
    cols = list(rows[0])
    with open(os.path.join(res, f"{name}.records.tsv"), "w") as out:
        out.write("\t".join(cols) + "\n")
        for r in rows:
            out.write("\t".join(str(r[c]) for c in cols) + "\n")
    print(f"\n== {name}: {len(rows)} records, {sum(r['n_ann'] > 0 for r in rows)} with ANN")
    print("'gene fields' = distinct values of ANN field 4, flanking genes included; 'genes hit' = distinct gene names "
          "in entries with an effect other than upstream / downstream / intergenic")
    print("ALT class | records | with ANN | ANN entries median / max | gene fields median / max | genes hit median / max "
          "| records with no gene hit | ANN bytes max | top impact counts")
    by = collections.defaultdict(list)
    for r in rows:
        by[r["alt_class"]].append(r)
    for k, rs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        n = sorted(r["n_ann"] for r in rs)
        g = sorted(r["n_genes"] for r in rs)
        imp = collections.Counter(r["top_impact"] or "none" for r in rs)
        h = sorted(r["n_genes_hit"] for r in rs)
        print(f"{k} | {len(rs)} | {sum(r['n_ann'] > 0 for r in rs)} | {n[len(n) // 2]} / {n[-1]} | "
              f"{g[len(g) // 2]} / {g[-1]} | {h[len(h) // 2]} / {h[-1]} | {sum(x == 0 for x in h)} | "
              f"{max(r['ann_bytes'] for r in rs)} | "
              + ", ".join(f"{i} {c}" for i, c in imp.most_common()))
    eff = collections.Counter()
    for r in rows:
        for e in r["effects"].split(";"):
            if e:
                eff[(r["alt_class"], e.split(":")[0])] += 1
    print("Effects (records carrying the effect at least once), by ALT class:")
    for (k, e), c in sorted(eff.items(), key=lambda kv: (kv[0][0], -kv[1])):
        print(f"  {k}\t{e}\t{c}")
    errs = collections.Counter(r["errors"] for r in rows if r["errors"])
    print("snpEff ERRORS / WARNINGS field:", dict(errs) or "none")
    return rows


def compare_per_sample(out, res, name):
    """Does the cohort record carry the same ANN as the per-sample annotated record at the same site?"""
    cohort = {}
    for f, info in records(os.path.join(res, f"{name}.ann.vcf")):
        cohort[(f[0], f[1], alt_class(f[4]))] = info.get("ANN", "")
    print(f"\n== {name} against the per-sample annotated VCFs (key: CHROM, POS, ALT class)")
    for caller in ("manta", "tiddit"):
        seen = same = same_genes = found = same_entries = same_but_allele = 0
        for path in sorted(glob.glob(os.path.join(out, "annotation", caller, "*", "*.ann.vcf.gz"))):
            for f, info in records(path):
                seen += 1
                key = (f[0], f[1], alt_class(f[4]))
                if key not in cohort:
                    continue
                found += 1
                a, b = info.get("ANN", ""), cohort[key]
                same += a == b
                same_entries += sorted(a.split(",")) == sorted(b.split(","))
                # field 1 (the allele) and the HGVS fields 10-11 echo the caller's own ALT string
                strip = lambda s: sorted("|".join(x.split("|")[1:9]) for x in s.split(","))
                same_but_allele += strip(a) == strip(b)
                ga = {x.split("|")[3] for x in a.split(",") if x.count("|") > 3}
                gb = {x.split("|")[3] for x in b.split(",") if x.count("|") > 3}
                same_genes += ga == gb
        print(f"{caller}: {seen} per-sample records, {found} at a cohort site, "
              f"{same} with identical ANN, {same_entries} with the same entries in any order, "
              f"{same_but_allele} with the same effect / impact / gene / feature fields (2 to 9) in any order, "
              f"{same_genes} with the same gene fields")


def main():
    out, res = sys.argv[1], sys.argv[2]
    for name in ("sv_cohort_merged_union", "sv_cohort_merged_union_pass"):
        summarise(name, res)
        compare_per_sample(out, res, name)


if __name__ == "__main__":
    main()
