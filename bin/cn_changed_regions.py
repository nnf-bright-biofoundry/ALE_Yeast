#!/usr/bin/env python
"""
CN changed regions: the copy-number rows of the report, one row per region changed in some sample.

A region is built from CNVKit segments (definition and evidence:
docs/dev-practices/cn_event_definition.md section 5):
  1. Per sample, take the segments of {sample}.md.cns (CBS segments) that the cut-off rule calls changed
     (log2 < LOSS loss, log2 > GAIN gain). {sample}.md.germline.call.cns (the same after `call --filter ci`)
     is not read: that filter merges neighbours whose intervals overlap, which at bins of 500 bp joins a
     deleted gene to the stretch next to it.
  2. Per sample, join its changed segments that overlap or touch AND change in the same direction: the
     sample's own changed stretches.
  3. Over all samples, cut at every end of every sample's stretch. The rows are the intervals between
     consecutive cuts that lie inside at least one stretch, so no two rows overlap and each sample's value on
     a row is the level of its own segment there, not an average over another sample's longer event.
  4. Every sample gets a value on every row: fold change = 2^(mean log2 of its .md.cnr bins in the region),
     its call by the same rule on that mean, and the 50 % interval (ci_lo, ci_hi) of its .md.cns segment
     when that segment spans exactly the region (a longer segment's interval describes other bins too).
  5. A contig is left out when, in some sample, the bins of .md.cnr cover less than MIN_BIN_SHARE of its
     length: CNVKit drops bins outside 0.30 to 0.70 GC, and the few that stay on an AT-rich contig (a
     mitochondrial genome) are not a measure of it.

Reads, under --cnvkit-dir, one directory per sample (the published variant_calling/cnvkit layout):
    {sample}/{sample}.md.cnr, {sample}.md.cns

Writes --csv, rows in .fai contig order (--fai) then start:
    chromosome,start,end,length,chr_length,bins,direction,
    {sample}_fold_change,{sample}_log2,{sample}_call,{sample}_ci_lo,{sample}_ci_hi  (per sample),
    samples_called,differs_between_samples,source
  chr_length       the contig's length from the .fai (a region equal to it is the whole chromosome)
  direction        gain / loss, from the stretches the row lies in; mixed when one sample's stretch is a
                   gain and another's a loss
  {sample}_call    gain / loss / none: the rule on the sample's mean bin log2 over the region
  samples_called   number of samples whose call equals the region's direction (mixed: gain or loss)
  differs_between_samples  yes when at least one sample is called in the region's direction and at
                   least one is not, or the row is mixed (no on a one-sample run)
  source           the segments that made the region, "sample:cns", ";"-joined

With --vcf-dir, also one VCF per sample, {sample}.cn_regions.vcf: the rows of the CSV on which that sample is
called, as <DUP> (gain) or <DEL> (loss) records with END, SVLEN, FOLD_CHANGE, FOLD_CHANGE_LOG (log2), PROBES (the
bins), CALLED_IN (samples called on the row) and, with --gff3, GENES (the gene features the row overlaps, Name else
ID; up to MAX_GENES names, else the first and last and the count). It is the row list of the sample's CNVKit page
in the report, which so shows the same regions as the index. It is not CNVKit's own VCF export.

Usage:
    cn_changed_regions.py --cnvkit-dir variant_calling/cnvkit --fai ref.fa.fai --csv cn_changed_regions.csv \
        [--vcf-dir cn_regions_vcf] [--gff3 genes.gff3.gz]
"""

import argparse
import bisect
import csv
import gzip
import sys
from pathlib import Path

LOSS, GAIN = -0.4, 0.3   # the report's cut-off rule (CNVKit's documented germline thresholds)
FILES = (("md.cns", "cns"),)
MIN_BIN_SHARE = 0.5      # a contig whose bins cover less of it than this, in some sample, gives no region
MAX_GENES = 15           # gene names written out in a VCF record's GENES; beyond it, first..last(count)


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
    """(chrom, start, end, direction, source) of every changed segment, all samples."""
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


def split(stretches):
    """Cut the samples' stretches at every stretch end: rows that do not overlap."""
    regions = []
    for chrom in sorted({s["chromosome"] for s in stretches}):
        here = [s for s in stretches if s["chromosome"] == chrom]
        cuts = sorted({p for s in here for p in (s["start"], s["end"])})
        for start, end in zip(cuts, cuts[1:]):
            over = [s for s in here if s["start"] <= start and s["end"] >= end]
            if over:
                dirs = {s["direction"] for s in over}
                regions.append({"chromosome": chrom, "start": start, "end": end,
                                "direction": dirs.pop() if len(dirs) == 1 else "mixed",
                                "source": set().union(*(s["source"] for s in over))})
    return regions


def load_genes(gff3):
    """Gene features per contig as (start, end, name), 1-based inclusive, sorted; Name, else ID."""
    genes = {}
    if not gff3:
        return genes
    opener = gzip.open if str(gff3).endswith(".gz") else open
    with opener(gff3, "rt") as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if line.startswith("#") or len(f) < 9 or f[2] != "gene":
                continue
            attrs = dict(kv.split("=", 1) for kv in f[8].split(";") if "=" in kv)
            name = attrs.get("Name") or attrs.get("ID")
            if name:
                genes.setdefault(f[0], []).append((int(f[3]), int(f[4]), name))
    for v in genes.values():
        v.sort()
    return genes


def genes_text(genes, chrom, start, end):
    """GENES of a region (0-based start, end exclusive, as CNVKit writes them); '.' when none or no GFF3."""
    names = [n.replace(",", "_").replace(";", "_").replace("=", "_").replace(" ", "_")
             for s, e, n in genes.get(chrom, []) if s <= end and e > start]
    if not names:
        return "."
    return ",".join(names) if len(names) <= MAX_GENES else f"{names[0]}..{names[-1]}({len(names)})"


def write_vcfs(vcf_dir, samples, lengths, rows, genes, with_genes):
    """One VCF per sample: the rows on which the sample is called (a sample with none gets the header only)."""
    Path(vcf_dir).mkdir(parents=True, exist_ok=True)
    head = ["##fileformat=VCFv4.2", "##source=cn_changed_regions.py"]
    head += [f"##contig=<ID={c},length={n}>" for c, n in lengths.items()]
    head += ['##ALT=<ID=DUP,Description="Gain: the sample\'s mean log2 over the region is above the cut-off">',
             '##ALT=<ID=DEL,Description="Loss: the sample\'s mean log2 over the region is below the cut-off">',
             '##INFO=<ID=END,Number=1,Type=Integer,Description="End of the region">',
             '##INFO=<ID=SVTYPE,Number=1,Type=String,Description="DUP (gain) or DEL (loss)">',
             '##INFO=<ID=SVLEN,Number=1,Type=Integer,Description="Length of the region, negative for a loss">',
             '##INFO=<ID=FOLD_CHANGE,Number=1,Type=Float,Description="2^(mean log2 of the sample\'s CNVKit bins in the region)">',
             '##INFO=<ID=FOLD_CHANGE_LOG,Number=1,Type=Float,Description="Mean log2 of the sample\'s CNVKit bins in the region">',
             '##INFO=<ID=PROBES,Number=1,Type=Integer,Description="CNVKit bins in the region">',
             '##INFO=<ID=CALLED_IN,Number=1,Type=String,Description="Samples called on the region, of the samples of the run">']
    if with_genes:
        head.append('##INFO=<ID=GENES,Number=.,Type=String,Description="Genes the region overlaps (GFF3 gene features)">')
    head.append('##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype (0/1 on every record: the sample is called)">')
    for s in samples:
        with open(Path(vcf_dir) / f"{s}.cn_regions.vcf", "w") as f:
            f.write("\n".join(head) + f"\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\t{s}\n")
            for row in rows:
                call = row[f"{s}_call"]
                if call == "none":
                    continue
                c, start, end = row["chromosome"], row["start"], row["end"]
                kind = "DUP" if call == "gain" else "DEL"
                info = [f"END={end}", f"SVTYPE={kind}", f"SVLEN={(end - start) * (1 if kind == 'DUP' else -1)}",
                        f"FOLD_CHANGE={row[f'{s}_fold_change']}", f"FOLD_CHANGE_LOG={row[f'{s}_log2']}",
                        f"PROBES={row['bins']}", f"CALLED_IN={sum(row[f'{x}_call'] != 'none' for x in samples)}_of_{len(samples)}"]
                if with_genes:
                    info.append("GENES=" + genes_text(genes, c, start, end))
                f.write("\t".join([c, str(start + 1), ".", "N", f"<{kind}>", ".", "PASS", ";".join(info), "GT", "0/1"]) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--cnvkit-dir", required=True, help="directory with one {sample}/ folder per sample")
    ap.add_argument("--fai", required=True, help="reference .fai: contig order of the rows")
    ap.add_argument("--csv", required=True, help="output CSV")
    ap.add_argument("--vcf-dir", help="also write {sample}.cn_regions.vcf here: the regions each sample is called on")
    ap.add_argument("--gff3", help="GFF3 (plain or gzipped) for the GENES of the VCF records")
    a = ap.parse_args()

    samples = discover_samples(a.cnvkit_dir)
    lengths = load_fai(a.fai)
    # Per sample and contig: the bins' starts, ends and log2 in file order (CNVKit writes them sorted by
    # start and not overlapping), so that a region's bins are a slice found by bisection.
    bins, sparse = {}, set()
    for s in samples:
        by = {}
        for b in read_tsv(Path(a.cnvkit_dir) / s / f"{s}.md.cnr"):
            st, en, lg = by.setdefault(b["chromosome"], ([], [], []))
            st.append(int(b["start"])); en.append(int(b["end"])); lg.append(float(b["log2"]))
        bins[s] = by
        for c, n in lengths.items():
            st, en, _ = by.get(c, ([], [], []))
            if sum(e - b for b, e in zip(st, en)) < MIN_BIN_SHARE * n:
                sparse.add(c)
    cns = {s: {(g["chromosome"], int(g["start"]), int(g["end"])): g
               for g in read_tsv(Path(a.cnvkit_dir) / s / f"{s}.md.cns")} for s in samples}
    segments = [g for g in changed_segments(a.cnvkit_dir, samples) if g[0] not in sparse]
    stretches = [r for s in samples for r in join([g for g in segments if g[4].split(":")[0] == s])]
    regions = split(stretches)

    order = {c: i for i, c in enumerate(lengths)}
    regions.sort(key=lambda r: (order.get(r["chromosome"], len(order)), r["chromosome"], r["start"], r["end"]))

    cols = ["chromosome", "start", "end", "length", "chr_length", "bins", "direction"]
    for s in samples:
        cols += [f"{s}_fold_change", f"{s}_log2", f"{s}_call", f"{s}_ci_lo", f"{s}_ci_hi"]
    cols += ["samples_called", "differs_between_samples", "source"]

    written = []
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
                st, en, lg = bins[s].get(c, ([], [], []))
                v = lg[bisect.bisect_right(en, start):bisect.bisect_left(st, end)]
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
                cover = cns[s].get((c, start, end))
                if cover and cover.get("ci_lo") not in (None, ""):
                    row[f"{s}_ci_lo"] = f"{float(cover['ci_lo']):.4f}"
                    row[f"{s}_ci_hi"] = f"{float(cover['ci_hi']):.4f}"
                else:
                    row[f"{s}_ci_lo"] = row[f"{s}_ci_hi"] = ""
            row["bins"] = n_bins
            hit = sum(x != "none" if r["direction"] == "mixed" else x == r["direction"] for x in calls)
            row["samples_called"] = hit
            row["differs_between_samples"] = "yes" if r["direction"] == "mixed" or 0 < hit < len(samples) else "no"
            row["source"] = ";".join(sorted(r["source"]))
            w.writerow(row)
            written.append(row)

    if a.vcf_dir:
        write_vcfs(a.vcf_dir, samples, lengths, written, load_genes(a.gff3), bool(a.gff3))

    skipped = f"; no region on {', '.join(sorted(sparse, key=lambda c: order[c]))} (bins cover under half)" if sparse else ""
    print(f"{len(regions)} changed regions from {len(samples)} samples -> {a.csv}{skipped}")


if __name__ == "__main__":
    sys.exit(main())
