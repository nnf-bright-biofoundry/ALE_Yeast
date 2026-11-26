#!/usr/bin/env python
"""A read-level look at the records a site rule would tag (the table hc_site_rules.py --list writes).

Research script for the review of the HaplotypeCaller soft filter. Nothing here is used by the pipeline.

The joint VCF gives a carrier's ALT reads after HaplotypeCaller's local assembly. This script goes back to the
aligned reads (the run's CRAMs, duplicates, secondary and failed reads left out) and counts, at each tagged
record and in every sample:
  depth      reads over the position
  alt        reads that show the record's change: for a SNP the ALT base, for an indel an insertion or deletion
             of the record's length starting at the record's position
  alt_mapq   median mapping quality of those reads
  low_mapq   share of all reads over the position with mapping quality below 20
and from the reference the longest run of one base that starts within 2 bp after the position (an indel in a long
run is the classic polymerase and assembly error).

Every record then gets one label, by its best carrier (the carrier with most ALT reads in the VCF) and the other
samples. The labels are rules of thumb for CLONAL HAPLOID samples, where a real mutation is in every read:
  artefact-like   the best carrier's reads do not carry the change as a clonal mutation would: under half of the
                  reads over a position of depth 10 or more show it; or the reads that show it map with a median
                  quality below 20; or half or more of all reads there map below 20; or it is an indel in a run of
                  8 or more with under 80 % of the reads showing it
  plausible       80 % or more of the best carrier's reads show the change, they map with a median quality of 30 or
                  more, and no non-carrier with depth 10 or more shows it in 20 % or more of its reads: few ALT
                  reads because the position is shallow
  unclear         anything else
A label is a reading of counts, not a verdict: nobody looked at these alignments by eye.

Usage:
    hc_tagged_rows_reads.py --rows alt5_rows.tsv --outdir <pipeline outdir> --fasta ref.fa \
        --sample-prefix Ottilie_pilot_ --tsv reads.tsv
"""
import argparse
import csv
import statistics
import sys
from pathlib import Path

import pysam

FIXED = ["chrom", "pos", "ref", "alt", "type", "qual", "filter", "best_carrier_alt", "carriers", "at_truth",
         "impact", "effect", "gene"]


def site_counts(bam, chrom, pos, ref, alt):
    """depth, alt reads, their MAPQs, MAPQs of all reads, at a 1-based VCF position."""
    is_indel = len(ref) != len(alt)
    want = len(alt) - len(ref)          # > 0 insertion, < 0 deletion
    depth, alt_mq, all_mq = 0, [], []
    for col in bam.pileup(chrom, pos - 1, pos, truncate=True, stepper="all", min_base_quality=0,
                          ignore_overlaps=False, max_depth=100000):
        for pr in col.pileups:
            if pr.is_refskip:
                continue
            depth += 1
            mq = pr.alignment.mapping_quality
            all_mq.append(mq)
            if is_indel:
                hit = pr.indel == want
            else:
                hit = (not pr.is_del) and pr.query_position is not None and \
                    pr.alignment.query_sequence[pr.query_position].upper() == alt.upper()
            if hit:
                alt_mq.append(mq)
    return depth, alt_mq, all_mq


def run_after(fa, chrom, pos):
    """Longest run of one base starting 1 or 2 bp after the position (the bases an indel would add or remove)."""
    seq = fa.fetch(chrom, pos, min(pos + 60, fa.get_reference_length(chrom))).upper()
    best = 0
    for start in (0, 1):
        n = 0
        while start + n < len(seq) and seq[start + n] == seq[start]:
            n += 1
        best = max(best, n)
    return best


def label(row, best, others):
    f = best["alt"] / best["depth"] if best["depth"] else 0.0
    if (best["depth"] >= 10 and f < 0.5) or (best["alt"] and best["alt_mapq"] < 20) or best["low_mapq"] >= 0.5 \
            or (row["type"] == "indel" and row["run"] >= 8 and f < 0.8):
        return "artefact-like"
    shown_elsewhere = any(o["depth"] >= 10 and o["alt"] / o["depth"] >= 0.2 for o in others)
    if best["alt"] and f >= 0.8 and best["alt_mapq"] >= 30 and not shown_elsewhere:
        return "plausible"
    return "unclear"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rows", required=True, help="table written by hc_site_rules.py --list")
    ap.add_argument("--outdir", required=True, help="pipeline outdir (preprocessing/markduplicates/<sample>/<sample>.md.cram)")
    ap.add_argument("--fasta", required=True)
    ap.add_argument("--sample-prefix", default="", help="prefix of the VCF's sample columns over the sample ids")
    ap.add_argument("--tsv", required=True)
    a = ap.parse_args()

    rows = list(csv.DictReader(open(a.rows), delimiter="\t"))
    cols = [c for c in rows[0] if c not in FIXED]
    ids = {c: c[len(a.sample_prefix):] if c.startswith(a.sample_prefix) else c for c in cols}
    fa = pysam.FastaFile(a.fasta)
    bams = {c: pysam.AlignmentFile(str(Path(a.outdir) / "preprocessing/markduplicates" / ids[c] / f"{ids[c]}.md.cram"),
                                   reference_filename=a.fasta) for c in cols}
    out, tally = [], {}
    for r in rows:
        r["run"] = run_after(fa, r["chrom"], int(r["pos"]))
        alt = r["alt"].split(",")[0]
        per = {}
        for c in cols:
            depth, alt_mq, all_mq = site_counts(bams[c], r["chrom"], int(r["pos"]), r["ref"], alt)
            gt, ad = r[c].split(":")[:2]
            per[c] = {"depth": depth, "alt": len(alt_mq), "alt_mapq": statistics.median(alt_mq) if alt_mq else 0,
                      "low_mapq": sum(m < 20 for m in all_mq) / len(all_mq) if all_mq else 0.0,
                      "carrier": any(x not in "0./|" for x in gt), "vcf_alt": sum(int(x) for x in ad.split(",")[1:] if x.isdigit())}
        carriers = [c for c in cols if per[c]["carrier"]]
        best_c = max(carriers, key=lambda c: per[c]["vcf_alt"])
        best = per[best_c]
        lab = label(r, best, [per[c] for c in cols if not per[c]["carrier"]])
        tally[(r["type"], lab)] = tally.get((r["type"], lab), 0) + 1
        out.append([r["chrom"], r["pos"], r["ref"][:12], alt[:12], r["type"], r["qual"], r["impact"], r["gene"], r["at_truth"],
                    r["run"], ids[best_c], best["vcf_alt"], f"{best['alt']}/{best['depth']}", f"{best['alt_mapq']:.0f}",
                    f"{best['low_mapq']:.2f}", lab]
                   + [f"{per[c]['alt']}/{per[c]['depth']}" + ("*" if per[c]["carrier"] else "") for c in cols])

    with open(a.tsv, "w") as f:
        f.write("\t".join(["chrom", "pos", "ref", "alt", "type", "qual", "impact", "gene", "at_truth", "base_run",
                           "best_carrier", "vcf_alt_reads", "reads_alt/depth", "alt_mapq_median", "share_mapq_below_20",
                           "label"] + [ids[c] + " alt/depth (* carrier)" for c in cols]) + "\n")
        for o in out:
            f.write("\t".join(map(str, o)) + "\n")

    print(f"rows: {a.rows}\nrecords {len(rows)} -> {a.tsv}")
    for kind in ("SNP", "indel"):
        n = sum(v for (k, _), v in tally.items() if k == kind)
        print(f"{kind:6s} {n:3d}: " + ", ".join(f"{lab} {tally.get((kind, lab), 0)}" for lab in ("artefact-like", "plausible", "unclear")))
    print("all    %3d: " % len(rows) + ", ".join(
        f"{lab} {sum(v for (_, l), v in tally.items() if l == lab)}" for lab in ("artefact-like", "plausible", "unclear")))
    hi = [o for o in out if o[6] in ("HIGH", "MODERATE")]
    print(f"HIGH or MODERATE impact among them: {len(hi)}: " + "; ".join(f"{o[0]}:{o[1]} {o[7]} {o[15]}" for o in hi))


if __name__ == "__main__":
    sys.exit(main())
