#!/usr/bin/env python
"""Where the CNVKit segments and the CNVKit VCF come from: checked file against file.

Research script for docs/dev-practices/cn_event_definition.md section 5. Nothing here is used by the
pipeline. Plain-text report on stdout.

Usage:
    python segment_provenance.py --outdir <outdir>

Per sample, under <outdir>/variant_calling/cnvkit/<sample>/:
  1. .md.cns against .md.cnr: does every segment start and end on a bin edge, does its `probes` equal the
     number of bins in its span, is its log2 the weighted mean (column `weight`) of those bins' log2, and is
     every bin inside a segment?
  2. .cnvcall.vcf against .md.germline.call.cns: is there one record per segment with cn != 2, with the same
     end, log2, bins and cn? Also the record's GT.
"""
import argparse
import gzip
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def read_tsv(p):
    return pd.read_csv(p, sep="\t", dtype={"chromosome": str})


def read_vcf(p):
    op = gzip.open if str(p).endswith(".gz") else open
    rows = []
    with op(p, "rt") as f:
        for line in f:
            if line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            info = dict(kv.split("=", 1) for kv in c[7].split(";") if "=" in kv)
            fmt = dict(zip(c[8].split(":"), c[9].split(":")))
            rows.append({"chromosome": c[0], "pos": int(c[1]), "alt": c[4], "end": int(info["END"]),
                         "log2": float(info["FOLD_CHANGE_LOG"]), "probes": int(info["PROBES"]),
                         "cn": int(fmt["CN"]), "gt": fmt["GT"]})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    a = ap.parse_args()
    base = Path(a.outdir) / "variant_calling/cnvkit"
    samples = sorted(p.name for p in base.iterdir() if (p / f"{p.name}.md.cnr").exists())
    inputs = []
    for s in samples:
        d = base / s
        vcf = d / f"{s}.cnvcall.vcf"
        if not vcf.exists():
            vcf = d / f"{s}.cnvcall.vcf.gz"
        inputs += [d / f"{s}.md.cnr", d / f"{s}.md.cns", d / f"{s}.md.germline.call.cns", vcf]
    h = hashlib.md5()
    for p in sorted(inputs):
        h.update(p.read_bytes())
    print(f"outdir: {a.outdir}")
    print(f"md5 over the {len(inputs)} input files (.cnr, .cns, .germline.call.cns, VCF per sample, sorted): "
          f"{h.hexdigest()}")

    print("\n## 1. .md.cns segments against .md.cnr bins")
    print("sample\tbins\tsegments\ton_bin_edges\tprobes_eq_bins_in_span\tmax_abs(weighted_mean-log2)"
          "\tbins_inside_a_segment")
    for s in samples:
        r = read_tsv(base / s / f"{s}.md.cnr")
        g = read_tsv(base / s / f"{s}.md.cns")
        starts, ends = set(zip(r.chromosome, r.start)), set(zip(r.chromosome, r.end))
        edges = eq = inside = 0
        diff = 0.0
        for _, x in g.iterrows():
            edges += (x.chromosome, x.start) in starts and (x.chromosome, x.end) in ends
            b = r[(r.chromosome == x.chromosome) & (r.start >= x.start) & (r.end <= x.end)]
            eq += len(b) == x.probes
            inside += len(b)
            diff = max(diff, abs(np.average(b.log2, weights=b.weight) - x.log2))
        print(f"{s}\t{len(r)}\t{len(g)}\t{edges}/{len(g)}\t{eq}/{len(g)}\t{diff:.4f}\t{inside}/{len(r)}")

    print("\n## 2. CNVKit VCF records against .md.germline.call.cns segments with cn != 2")
    print("sample\tgermline_segments\tcn!=2\tvcf_records\trecords_matching_a_segment\tGT values")
    for s in samples:
        g = read_tsv(base / s / f"{s}.md.germline.call.cns")
        ch = g[g.cn != 2]
        vp = base / s / f"{s}.cnvcall.vcf"
        v = read_vcf(vp if vp.exists() else base / s / f"{s}.cnvcall.vcf.gz")
        match = 0
        for _, x in v.iterrows():
            m = ch[(ch.chromosome == x.chromosome) & (ch.end == x.end) & (ch.probes == x.probes)
                   & (ch.cn == x.cn) & ((ch.log2 - x.log2).abs() < 1e-5)]
            match += len(m) == 1
        gts = ",".join(sorted(set(v["gt"]))) if len(v) else "-"
        print(f"{s}\t{len(g)}\t{len(ch)}\t{len(v)}\t{match}/{len(v)}\t{gts}")


if __name__ == "__main__":
    sys.exit(main())
