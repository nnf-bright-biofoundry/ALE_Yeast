#!/usr/bin/env python
"""
CN changed regions: the copy-number rows of the report, one row per region changed in some sample.

A region is built from CNVKit segments (definition and evidence:
docs/dev-practices/cn_event_definition.md section 5):
  1. Per sample, take the segments the cut-off rule calls changed (log2 < LOSS loss, log2 > GAIN gain) in
     EITHER {sample}.md.cns (CBS segments) OR {sample}.md.germline.call.cns (the same after
     `call --filter ci`).
  2. Over all samples and both files, join segments that overlap or touch AND change in the same direction.
     A region's ends are those of the furthest-reaching segment in it.
  3. Every sample gets a value on every row: fold change = 2^(mean log2 of its .md.cnr bins in the region),
     its call by the same rule on that mean, and the 50 % interval (ci_lo, ci_hi) of its .md.cns segment
     when that segment spans exactly the region (a longer segment's interval describes other bins too).

Reads, under --cnvkit-dir, one directory per sample (the published variant_calling/cnvkit layout):
    {sample}/{sample}.md.cnr, {sample}.md.cns, {sample}.md.germline.call.cns

Writes --csv, rows in .fai contig order (--fai) then start:
    chromosome,start,end,length,chr_length,bins,direction,
    {sample}_fold_change,{sample}_log2,{sample}_call,{sample}_ci_lo,{sample}_ci_hi  (per sample),
    samples_called,differs_between_samples,source
  chr_length       the contig's length from the .fai (a region equal to it is the whole chromosome)
  direction        gain / loss (the region's, from its segments)
  {sample}_call    gain / loss / none: the rule on the sample's mean bin log2 over the region
  samples_called   number of samples whose call equals the region's direction
  differs_between_samples  yes when at least one sample is called in the region's direction and at
                   least one is not (no on a one-sample run)
  source           the segments that made the region, "sample:cns" / "sample:germline", ";"-joined

Usage:
    cn_changed_regions.py --cnvkit-dir variant_calling/cnvkit --fai ref.fa.fai --csv cn_changed_regions.csv
"""

import argparse
import csv
import sys
from pathlib import Path

LOSS, GAIN = -0.4, 0.3   # the report's cut-off rule (CNVKit's documented germline thresholds)
FILES = (("md.cns", "cns"), ("md.germline.call.cns", "germline"))


def read_tsv(path):
    with open(path) as f:
        return list(csv.DictReader(f, delimiter="\t"))


def direction(log2):
    if log2 > GAIN:
        return "gain"
    if log2 < LOSS:
        return "loss"
    return "none"


def load_fai(fai):
    """Contig names in .fai order, with their lengths."""
    with open(fai) as f:
        rows = [line.split("\t") for line in f if line.strip()]
    return {r[0]: int(r[1]) for r in rows}


def discover_samples(cnvkit_dir):
    samples = sorted(d.name for d in Path(cnvkit_dir).iterdir()
                     if d.is_dir() and (d / f"{d.name}.md.cnr").exists())
    if not samples:
        sys.exit(f"No {{sample}}/{{sample}}.md.cnr found under {cnvkit_dir}")
    return samples


def changed_segments(cnvkit_dir, samples):
    """(chrom, start, end, direction, source) of every changed segment, both files, all samples."""
    out = []
    for s in samples:
        for suffix, tag in FILES:
            p = Path(cnvkit_dir) / s / f"{s}.{suffix}"
            if not p.exists():
                sys.exit(f"Missing {p}")
            for r in read_tsv(p):
                d = direction(float(r["log2"]))
                if d != "none":
                    out.append((r["chromosome"], int(r["start"]), int(r["end"]), d, f"{s}:{tag}"))
    return out


def join(segments):
    """Join segments of one chromosome and direction that overlap or touch."""
    regions = []
    for chrom, start, end, d, src in sorted(segments, key=lambda x: (x[0], x[3], x[1], x[2])):
        last = regions[-1] if regions else None
        if last and last["chromosome"] == chrom and last["direction"] == d and start <= last["end"]:
            last["end"] = max(last["end"], end)
            last["source"].add(src)
        else:
            regions.append({"chromosome": chrom, "start": start, "end": end, "direction": d, "source": {src}})
    return regions


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--cnvkit-dir", required=True, help="directory with one {sample}/ folder per sample")
    ap.add_argument("--fai", required=True, help="reference .fai: contig order of the rows")
    ap.add_argument("--csv", required=True, help="output CSV")
    a = ap.parse_args()

    samples = discover_samples(a.cnvkit_dir)
    bins = {s: read_tsv(Path(a.cnvkit_dir) / s / f"{s}.md.cnr") for s in samples}
    cns = {s: read_tsv(Path(a.cnvkit_dir) / s / f"{s}.md.cns") for s in samples}
    regions = join(changed_segments(a.cnvkit_dir, samples))

    lengths = load_fai(a.fai)
    order = {c: i for i, c in enumerate(lengths)}
    regions.sort(key=lambda r: (order.get(r["chromosome"], len(order)), r["chromosome"], r["start"], r["end"]))

    cols = ["chromosome", "start", "end", "length", "chr_length", "bins", "direction"]
    for s in samples:
        cols += [f"{s}_fold_change", f"{s}_log2", f"{s}_call", f"{s}_ci_lo", f"{s}_ci_hi"]
    cols += ["samples_called", "differs_between_samples", "source"]

    Path(a.csv).parent.mkdir(parents=True, exist_ok=True)
    with open(a.csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in regions:
            c, start, end = r["chromosome"], r["start"], r["end"]
            row = {"chromosome": c, "start": start, "end": end, "length": end - start,
                   "chr_length": lengths.get(c, ""), "direction": r["direction"]}
            n_bins, calls = None, []
            for s in samples:
                v = [float(b["log2"]) for b in bins[s]
                     if b["chromosome"] == c and int(b["start"]) < end and int(b["end"]) > start]
                n_bins = len(v) if n_bins is None else n_bins
                if v:
                    m = sum(v) / len(v)
                    row[f"{s}_log2"] = f"{m:.4f}"
                    row[f"{s}_fold_change"] = f"{2 ** m:.3f}"
                    row[f"{s}_call"] = direction(m)
                else:
                    row[f"{s}_log2"] = row[f"{s}_fold_change"] = ""
                    row[f"{s}_call"] = "none"
                calls.append(row[f"{s}_call"])
                cover = [g for g in cns[s] if g["chromosome"] == c
                         and int(g["start"]) == start and int(g["end"]) == end]
                if len(cover) == 1 and cover[0].get("ci_lo") not in (None, ""):
                    row[f"{s}_ci_lo"] = f"{float(cover[0]['ci_lo']):.4f}"
                    row[f"{s}_ci_hi"] = f"{float(cover[0]['ci_hi']):.4f}"
                else:
                    row[f"{s}_ci_lo"] = row[f"{s}_ci_hi"] = ""
            row["bins"] = n_bins
            hit = sum(x == r["direction"] for x in calls)
            row["samples_called"] = hit
            row["differs_between_samples"] = "yes" if 0 < hit < len(samples) else "no"
            row["source"] = ";".join(sorted(r["source"]))
            w.writerow(row)

    print(f"{len(regions)} changed regions from {len(samples)} samples -> {a.csv}")


if __name__ == "__main__":
    sys.exit(main())
