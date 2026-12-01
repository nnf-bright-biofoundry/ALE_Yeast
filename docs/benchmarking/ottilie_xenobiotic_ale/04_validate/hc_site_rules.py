#!/usr/bin/env python
"""What a stricter site rule would tag in a joint HaplotypeCaller VCF, and whether a published mutation is among it.

Research script for the review of the HaplotypeCaller soft filter (a rule on the carrier's own evidence, which the
cohort FILTER lacks). Nothing here is used by the pipeline, and nothing is written into a VCF.

For every candidate rule it counts the PASS records the rule would tag, and the truth mutations whose record is
among them. A carrier is a sample whose genotype holds a non-reference allele; its ALT reads are the ALT part of
its AD. Every rule here looks at carriers only: a non-carrier's DP and AD in a joint VCF made from gVCFs can be
the minimum of a reference block, not the depth at the site.

Truth, one of:
  --truth-csv   a table with sample, chrom, pos, ref, alt, event_type (the pilot's pilot_truth_set.csv; CNV rows
                are skipped)
  --sup4 + --sample-dictionary + --outdir   the paper's Supplementary Data 4 through the loader of
                snv_indel_concordance.py (Tier 2)
A truth mutation is matched as snv_indel_concordance.find_match does (SNP: position, REF and an ALT allele;
indel: an indel record within 5 bp), preferring a record its own sample carries.

--sor-fs-gated counts a record as PASS when its only tag is SOR_filter and FS is 0: the Tier 2 VCF was made under
the plain SOR rule that the pipeline has since replaced by the FS-gated one.

--list RULE --tsv FILE writes the records RULE would tag, one line each with every sample's GT:AD:DP:GQ, for a
read-level look (hc_tagged_rows_reads.py).

Usage:
    hc_site_rules.py --vcf joint_soft_filtered.vcf.gz --truth-csv pilot_truth_set.csv [--list alt5 --tsv out.tsv]
"""
import argparse
import csv
import sys
from pathlib import Path

import pysam

sys.path.insert(0, str(Path(__file__).resolve().parent))
import snv_indel_concordance as sc  # noqa: E402

RULES = [   # (key, text, test on a record)
    ("qual50", "QUAL < 50", lambda r: r["qual"] < 50),
    ("qual100", "QUAL < 100", lambda r: r["qual"] < 100),
    ("qual200", "QUAL < 200", lambda r: r["qual"] < 200),
    ("alt3", "best carrier has < 3 ALT reads", lambda r: r["best_alt"] < 3),
    ("alt5", "best carrier has < 5 ALT reads", lambda r: r["best_alt"] < 5),
    ("alt8", "best carrier has < 8 ALT reads", lambda r: r["best_alt"] < 8),
    ("alt10", "best carrier has < 10 ALT reads", lambda r: r["best_alt"] < 10),
    ("dp10", "best carrier has DP < 10", lambda r: r["best_dp"] < 10),
    ("alt5_frac", "no carrier with >= 5 ALT reads and ALT fraction >= 0.8", lambda r: not r["solid"]),
]


def load_records(vcf_path, sor_fs_gated):
    recs = []
    with pysam.VariantFile(vcf_path) as vf:
        samples = list(vf.header.samples)
        for v in vf:
            flt = ";".join(v.filter.keys()) or "PASS"
            fs = v.info.get("FS", 0) or 0
            is_pass = flt == "PASS" or (sor_fs_gated and flt == "SOR_filter" and fs == 0)
            ss = {}
            for s in samples:
                g = v.samples[s]
                ad = [x or 0 for x in (g.get("AD") or ())]
                gt = g.get("GT") or ()
                ss[s] = {"gt": "/".join("." if a is None else str(a) for a in gt), "ad": ad, "alt": sum(ad[1:]),
                         "dp": g.get("DP") or 0, "gq": g.get("GQ") or 0,
                         "carrier": any(a not in (None, 0) for a in gt)}
            car = [x for x in ss.values() if x["carrier"]]
            ann = v.info.get("ANN")
            first = ann[0].split("|") if ann else []
            recs.append({
                "chrom": v.chrom, "pos": v.pos, "ref": v.ref, "alt": ",".join(v.alts or ()), "filter": flt,
                "pass": is_pass, "qual": v.qual or 0.0, "ss": ss,
                "indel": any(len(a) != len(v.ref) for a in (v.alts or ())),
                "best_alt": max((x["alt"] for x in car), default=0),
                "best_dp": max((x["dp"] for x in car), default=0),
                "solid": any(x["alt"] >= 5 and x["alt"] / max(1, sum(x["ad"])) >= 0.8 for x in car),
                "n_carriers": len(car),
                "effect": first[1] if len(first) > 3 else "", "impact": first[2] if len(first) > 3 else "",
                "gene": first[3] if len(first) > 3 else ""})
    return samples, recs


def truth_from_csv(path):
    out = []
    for r in csv.DictReader(open(path)):
        if r["event_type"] not in ("SNP", "INDEL") or not r["pos"]:
            continue
        out.append({"sample": r["sample"], "chrom": r["chrom"], "pos": int(float(r["pos"])), "ref": r["ref"],
                    "alt": r["alt"], "type": r["event_type"]})
    return out


def truth_from_sup4(xlsx, dictionary, outdir):
    smap = sc.build_sup4_map(dictionary, outdir)
    truth, _ = sc.load_truth_set(xlsx, smap)
    return [dict(t, sample=s) for s, tv in truth.items() for t in tv]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--vcf", required=True)
    ap.add_argument("--truth-csv")
    ap.add_argument("--sup4")
    ap.add_argument("--sample-dictionary")
    ap.add_argument("--outdir", help="the run's outdir (the Sup Data 4 loader reads its sample list)")
    ap.add_argument("--sample-prefix", default="", help="prefix of the VCF's sample columns over the truth's names")
    ap.add_argument("--sor-fs-gated", action="store_true")
    ap.add_argument("--list", choices=[k for k, _, _ in RULES])
    ap.add_argument("--tsv")
    a = ap.parse_args()

    samples, recs = load_records(a.vcf, a.sor_fs_gated)
    P = [r for r in recs if r["pass"]]
    print(f"VCF: {a.vcf}")
    print(f"records {len(recs)}, PASS {len(P)} (SNP {sum(not r['indel'] for r in P)}, indel {sum(r['indel'] for r in P)}), "
          f"samples {len(samples)}; PASS records with no carrier: {sum(r['n_carriers'] == 0 for r in P)}")

    truth = truth_from_csv(a.truth_csv) if a.truth_csv else truth_from_sup4(a.sup4, a.sample_dictionary, a.outdir)
    matched, no_record, not_pass, no_column = [], 0, 0, set()
    for t in truth:
        col = next((c for c in (a.sample_prefix + t["sample"], t["sample"]) if c in samples), None)
        if col is None:
            no_column.add(t["sample"])
        own = [r for r in recs if col and r["ss"][col]["carrier"] and sc.find_match(t, [r])]
        m = own[0] if own else sc.find_match(t, recs)
        if not m:
            no_record += 1
        elif not m["pass"]:
            not_pass += 1
        else:
            matched.append((t, col, m))
    print(f"truth mutations (SNP + indel) {len(truth)}; no joint record {no_record}; record not PASS {not_pass}; "
          f"at a PASS record {len(matched)} ({len({id(m) for _, _, m in matched})} distinct records)"
          + (f"; no VCF column for {sorted(no_column)}" if no_column else ""))

    print(f"\n{'site tagged when':56s} {'rows':>5s} {'SNP':>5s} {'indel':>5s} {'HIGH':>5s} {'MOD':>5s} {'truth lost':>10s}")
    for key, text, test in RULES:
        sub = [r for r in P if test(r)]
        ids = {id(r) for r in sub}
        lost = [(t, m) for t, _, m in matched if id(m) in ids]
        print(f"{text:56s} {len(sub):5d} {sum(not r['indel'] for r in sub):5d} {sum(r['indel'] for r in sub):5d} "
              f"{sum(r['impact'] == 'HIGH' for r in sub):5d} {sum(r['impact'] == 'MODERATE' for r in sub):5d} {len(lost):10d}  "
              + "; ".join(f"{t['sample']} {t['chrom']}:{t['pos']} QUAL {m['qual']:.0f}" for t, m in lost[:4]))

    own = [(m["ss"][col], t) for t, col, m in matched if col]
    if not own:
        sys.exit("no truth sample has a column in the VCF: check --sample-prefix")
    print("\nthe truth sample's own evidence at its PASS truth record:")
    for label, fn in (("ALT reads", lambda x: x["alt"]), ("DP", lambda x: x["dp"]), ("GQ", lambda x: x["gq"])):
        v = sorted(fn(x) for x, _ in own)
        print(f"  {label}: min {v[0]}, 1st percentile {v[len(v) // 100]}, 5th {v[len(v) // 20]}, median {v[len(v) // 2]}; "
              f"n {len(v)}; below 5: {sum(x < 5 for x in v)}, below 10: {sum(x < 10 for x in v)}")
    print(f"  truth sample not a carrier in its record: {sum(not x['carrier'] for x, _ in own)}")

    if a.list:
        test = next(f for k, _, f in RULES if k == a.list)
        truth_ids = {id(m) for _, _, m in matched}
        with open(a.tsv, "w") as f:
            f.write("\t".join(["chrom", "pos", "ref", "alt", "type", "qual", "filter", "best_carrier_alt", "carriers",
                               "at_truth", "impact", "effect", "gene"] + samples) + "\n")
            n = 0
            for r in P:
                if not test(r):
                    continue
                n += 1
                f.write("\t".join(map(str, [r["chrom"], r["pos"], r["ref"], r["alt"], "indel" if r["indel"] else "SNP",
                                            f"{r['qual']:.0f}", r["filter"], r["best_alt"], r["n_carriers"],
                                            "yes" if id(r) in truth_ids else "no", r["impact"], r["effect"], r["gene"]]
                                      + [f"{x['gt']}:{','.join(map(str, x['ad']))}:{x['dp']}:{x['gq']}"
                                         for x in (r["ss"][s] for s in samples)])) + "\n")
        print(f"\n{n} records tagged by '{a.list}' -> {a.tsv}")


if __name__ == "__main__":
    sys.exit(main())
