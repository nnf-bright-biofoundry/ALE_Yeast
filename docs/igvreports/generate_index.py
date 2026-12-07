#!/usr/bin/env python3
"""
Multi-Caller Mutation Report Index Generator

Reads MultiQC summary TSVs and generates a rich static HTML dashboard
using Jinja2 templates with Tabulator.js tables. Links to existing
igv-reports HTML files for alignment drill-down.

Optionally includes the copy-number tables and SV cohort matrices when
--cnv-sv-data-dir is provided (expects CSV files from build_cn_matrix.py,
cn_changed_regions.py, cn_cohort_matrix.py and sv_cohort_matrix.py).

Usage (standalone):
    python generate_index.py \
        --multiqc-dir output_all/multiqc/multiqc_data \
        --output docs/igvreports/demo/index.html \
        --sample-reports-dir docs/igvreports/demo/samples \
        --cohort-report docs/igvreports/demo/cohort_report.html

Usage with CN/SV data:
    python generate_index.py \
        --multiqc-dir output_ottilie/multiqc/multiqc_data \
        --output docs/igvreports/ottilie_4samples/index.html \
        --cnv-sv-data-dir docs/igvreports/ottilie_4samples/data

Usage (from Nextflow GENERATE_INDEX process):
    Called with paths resolved by the workflow.
"""

import argparse
import base64
import struct
import csv
import gzip
import json
import re
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pandas as pd
from jinja2 import Environment, FileSystemLoader

# ---------------------------------------------------------------------------
# Caller suffix mapping: MultiQC sample name suffix -> display name
# Longest suffixes first so greedy matching works correctly.
# ---------------------------------------------------------------------------
CALLER_SUFFIXES = [
    ("haplotypecaller.from_joint_calling.hard_filtered", None),  # skip hard-filtered rows
    ("haplotypecaller.from_joint_calling", "HaplotypeCaller"),  # soft-filtered (all non-ref variants)
    ("freebayes.quality_filtered.normal", None),  # skip filtered rows
    ("manta.diploid_sv", "Manta"),
    ("deepvariant", "DeepVariant"),
    ("freebayes", "FreeBayes"),
    ("cnvcall", "CNVKit"),
    ("tiddit", "TIDDIT"),
]

# Which callers to include in the POC dashboard
TARGET_CALLERS = {"HaplotypeCaller", "CNVKit", "TIDDIT", "Manta"}


# ---------------------------------------------------------------------------
# Page constants. The QC thresholds are mirrored by params.report_qc_* (nextflow.config, hidden on the
# launch form); GENERATE_INDEX hands the live values over as qc_thresholds.json, these defaults serve a
# standalone render. cohort_cov_frac 0.33 (not 0.5): at 0.5 the pilot's parent strain, 43x against a
# cohort median of 86.5x, was flagged although 43x is ample for haploid yeast (2026-10-06).
# ---------------------------------------------------------------------------
QC_THRESHOLD_DEFAULTS = {
    "cov_pass": 30, "cov_fail": 15,          # median coverage, x
    "breadth_pass": 95, "breadth_fail": 90,  # % of the genome at >= 20x
    "map_pass": 95, "map_fail": 90,          # % reads mapped
    "dup_pass": 20, "dup_fail": 40,          # % duplicates (lower is better)
    "cohort_cov_frac": 0.33,                 # warn below this share of the cohort's median coverage
    "min_dp": 8,                             # amber depth in the SNV / InDel events table
}
CN_THRESHOLDS = {"loss": -0.4, "gain": 0.3, "amp": 2.3, "deep_loss": -1.0}  # log2; the page's colours and the counts here
# Fold changes at which the Mutations table calls a CNV row strong, the filter it opens with (the reader can change
# both). A haploid's one-copy change reads 0 and 2.0; the regions between these and CN_THRESHOLDS stay in the CSVs.
CN_STRONG = {"loss": 0.5, "gain": 2.0}
# Contig manifest types (reference/<db>/contig_manifest.csv, written by the --genbank route's extract task from the
# file's qualifiers) that are NOT multi-copy. Every other type (an /organelle value such as mitochondrion, plasmid)
# is graded in the Whole chromosomes table against the cohort median of its fold change, not against 1. Without a
# manifest (the pre-built route: a FASTA names no organelle) the list is empty and every contig, the mitochondrion
# included, is graded against 1; there is no guessing from contig names (decision 2026-11-09).
SINGLE_COPY_TYPES = {"chromosome", "other"}
IGV_LOCUS_TEMPLATE = "samples/{sample}_hc_report.html?locus={chrom}:{pos}"  # custom_template_sample.html reads ?locus=
TOOL_LINKS = {  # the header's caller line
    "HaplotypeCaller": ("GATK HaplotypeCaller", "https://gatk.broadinstitute.org/hc/en-us/articles/360037225632-HaplotypeCaller"),
    "CNVKit": ("CNVKit", "https://cnvkit.readthedocs.io/"),
    "Manta": ("Manta", "https://github.com/Illumina/manta"),
    "TIDDIT": ("TIDDIT", "https://github.com/SciLifeLab/TIDDIT"),
    "SnpEff": ("SnpEff", "https://pcingola.github.io/SnpEff/"),
}


def parse_sample_caller(name: str) -> tuple[str | None, str | None]:
    """Extract (sample_id, caller_display_name) from a MultiQC sample name.

    Examples:
        'A0-F0-I1-R1.cnvcall' -> ('A0-F0-I1-R1', 'CNVKit')
        'A0-F0-I1-R1.haplotypecaller.from_joint_calling' -> ('A0-F0-I1-R1', 'HaplotypeCaller')
        'HaplotypeCaller_joint_calling_soft_filtered' -> (None, None)  # not a per-sample row
    """
    for suffix, display in CALLER_SUFFIXES:
        if name.endswith("." + suffix):
            sample_id = name[: -(len(suffix) + 1)]
            return sample_id, display
    return None, None



# ---------------------------------------------------------------------------
# Data loading from MultiQC TSVs
# ---------------------------------------------------------------------------

def load_bcftools_stats(multiqc_dir: Path) -> pd.DataFrame:
    """Load and parse multiqc_bcftools_stats.txt.

    Returns DataFrame with columns:
        sample, caller, n_records, n_snps, n_indels, tstv
    """
    path = multiqc_dir / "multiqc_bcftools_stats.txt"
    df = pd.read_csv(path, sep="\t")

    rows = []
    for _, row in df.iterrows():
        sample_id, caller = parse_sample_caller(row["Sample"])
        if sample_id is None or caller is None:
            continue
        if caller not in TARGET_CALLERS:
            continue
        rows.append({
            "sample": sample_id,
            "caller": caller,
            "n_records": int(row.get("number_of_records", 0)),
            "n_snps": int(row.get("number_of_SNPs", 0)),
            "n_indels": int(row.get("number_of_indels", 0)),
            "tstv": float(row.get("tstv", 0)),
        })
    return pd.DataFrame(rows)


def get_joint_vcf_variant_count(multiqc_dir: Path) -> int | None:
    """Extract variant count from the joint HaplotypeCaller VCF in MultiQC.

    Looks for 'HaplotypeCaller_joint_calling_soft_filtered' in bcftools stats.
    Returns the number_of_records, or None if not found.
    """
    path = multiqc_dir / "multiqc_bcftools_stats.txt"
    if not path.exists():
        return None
    df = pd.read_csv(path, sep="\t")
    joint_rows = df[df["Sample"].str.contains("joint_calling_soft_filtered", na=False)]
    if joint_rows.empty:
        return None
    return int(joint_rows.iloc[0].get("number_of_records", 0))


def get_joint_vcf_pass_count(joint_vcf: Path | None) -> int | None:
    """Count PASS variants in the joint VCF using bcftools."""
    if joint_vcf is None or not joint_vcf.exists():
        return None
    import subprocess
    try:
        result = subprocess.run(
            ["bcftools", "view", "-f", "PASS", "-H", str(joint_vcf)],
            capture_output=True, text=True, timeout=60,
        )
        return result.stdout.count("\n")
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None


# ---------------------------------------------------------------------------
# SNV / InDel events table (from the prepared cohort VCF: post-norm, FILTER promoted, FORMAT/VAF)
# ---------------------------------------------------------------------------
IMPACT_RANK = {"HIGH": 0, "MODERATE": 1, "LOW": 2, "MODIFIER": 3}
SEQ_CHANGE_MAX_BASES = 12  # inserted or substituted bases written out up to this length, as a length beyond it


def _display_sample(vcf_name: str, known: list[str]) -> str:
    """Map a VCF sample column (Sarek names it <experiment>_<sample>) to the Samples-table id."""
    best = None
    for s in known:
        if (vcf_name == s or vcf_name.endswith("_" + s)) and (best is None or len(s) > len(best)):
            best = s
    return best or vcf_name


def _alleles(gt: str) -> list[str]:
    return re.split(r"[/|]", gt) if gt else ["."]


def _is_called(gt: str) -> bool:
    return any(a != "." for a in _alleles(gt))


def _has_alt(gt: str) -> bool:
    return any(a not in (".", "0") for a in _alleles(gt))


def _is_ref(gt: str) -> bool:
    return _is_called(gt) and all(a in ("0", ".") for a in _alleles(gt))


def _short_allele(a: str, n: int = 8) -> str:
    return a if len(a) <= n else f"{a[:n]}\u2026({len(a)})"


def _mutation_type(ref: str, alt: str) -> tuple[str, str]:
    """Mutation type and sequence change of one REF / ALT pair, in the notation of breseq and ALEdb:
    SNP `C→T`, INS `+A`, DEL `Δ1,248 bp`, SUB `2 bp→AC`.

    The pair is first reduced to the bases that change: the shared suffix, then the shared prefix, is
    dropped (a VCF indel carries an anchor base, and a split multi-allelic row can carry more). What
    is left decides the type: nothing on the REF side is an insertion, nothing on the ALT side a
    deletion, one base on each a SNP, anything else a substitution. Inserted or substituted bases are
    written out up to SEQ_CHANGE_MAX_BASES and as a length beyond it. `*` (the allele lies inside a
    deletion called on another row) is a deletion with no length of its own.
    """
    if alt == "*":
        return "DEL", "Δ (upstream)"
    if not re.fullmatch(r"[ACGTNacgtn]+", ref) or not re.fullmatch(r"[ACGTNacgtn]+", alt):
        return "", f"{_short_allele(ref)} > {_short_allele(alt)}"      # symbolic allele: no type, alleles as written
    r, a = ref.upper(), alt.upper()
    while r and a and r[-1] == a[-1]:
        r, a = r[:-1], a[:-1]
    while r and a and r[0] == a[0]:
        r, a = r[1:], a[1:]
    seq = lambda x: x if len(x) <= SEQ_CHANGE_MAX_BASES else f"{len(x):,} bp"
    if not r and not a:
        return "", f"{_short_allele(ref)} > {_short_allele(alt)}"      # REF equals ALT: not a change
    if not r:
        return "INS", f"+{seq(a)}"
    if not a:
        return "DEL", f"Δ{len(r):,} bp"
    if len(r) == 1 and len(a) == 1:
        return "SNP", f"{r}→{a}"
    return "SUB", f"{len(r):,} bp→{seq(a)}"


def _fmt_dist(bp: int) -> str:
    """A distance as the page writes it: `300 bp`, `1.2 kb`."""
    return f"{bp:,} bp" if bp < 1000 else f"{bp / 1000:.1f} kb"


FLANK_EFFECTS = {"upstream_gene_variant": "upstream", "downstream_gene_variant": "downstream"}
NOT_A_HIT = {"upstream_gene_variant", "downstream_gene_variant", "intergenic_region"}


def _details(ann: dict | None) -> str | None:
    """One text for the Details column: SnpEff's effect, then the protein change when there is one
    and the coding-sequence change otherwise (synonymous, non-coding and flanking sites). A site
    upstream or downstream of a gene names the gene and the distance SnpEff wrote (`upstream of PDR5 (1.2 kb)`)."""
    if not ann or not ann["effect"]:
        return None
    side = FLANK_EFFECTS.get(ann["effect"].split("&")[0])
    if side and ann.get("gene") and (ann.get("distance") or "").isdigit():
        return f"{side} of {ann['gene']} ({_fmt_dist(int(ann['distance']))})"
    effect = " + ".join(re.sub(r"_variant$", "", e).replace("_", " ") for e in ann["effect"].split("&"))
    change = ann["hgvs_p"] or ann["hgvs_c"]
    return f"{effect} · {change}" if change else effect


def _first_ann(info: str, alt: str) -> dict | None:
    """SnpEff's ANN entry for this row's ALT (SnpEff orders entries most-severe first)."""
    m = re.search(r"(?:^|;)ANN=([^;]*)", info)
    if not m:
        return None
    entries = [e.split("|") for e in m.group(1).split(",")]
    chosen = next((e for e in entries if e and e[0] == alt), entries[0])

    def field(i: int) -> str | None:
        return chosen[i] if len(chosen) > i and chosen[i] else None

    return {"effect": field(1), "impact": field(2), "gene": field(3), "hgvs_c": field(9), "hgvs_p": field(10),
            "distance": field(14)}


def load_snv_table(prepared_vcf: Path | None, known_samples: list[str],
                   csv_path: Path | None = None) -> dict | None:
    """Read the prepared cohort VCF once: site counts for the card, the rows of the events table and,
    when csv_path is given, a CSV of EVERY site (FILTER kept, annotation, per-sample GT / AD / VAF).

    Rows: every PASS site, with no cap (since 2026-11-10; the first 1,000 before). Each row carries
    `differs` = at least one called sample has the ALT and at least one is called REF; the page opens
    on every row (*All PASS sites*: the strain background every sample shares and carried sites
    with no comparator included) and two of its views filter on the flag. A sample with no reads at the site (AD
    sums to 0) is neither carrier nor REF: its VAF is None (the table says "no reads", the CSV leaves
    VAF empty and keeps the caller's GT verbatim) and the rule ignores it, as it ignores a missing
    genotype. So a carried site where every other sample has no reads is NOT differing. On the test
    strain those are the engineered cassette junctions (PDR15, VMR1, HIS3, CAN1): HaplotypeCaller
    assembled the soft-clipped junction reads in one sample and left a DP 0 reference block in the
    others (measured 2026-10-07), so the carrier pattern is a calling artefact, not a mutation. With a
    single sample every PASS site it carries is kept. Multi-allelic sites arrive split one row per allele (INFO/ORIG_ALT): a sample
    called for the other allele is 0 on this row, and fill-tags' VAF counts REF + this allele only,
    so the row carries the original alleles for a marker in the table and a column in the CSV. Each row
    also carries the mutation type and sequence change (_mutation_type) and a Details text (_details).
    Rows are sorted differing first, then by SnpEff impact (when annotated), contig order and position.
    Pure Python (gzip + str.split): the report container has no bcftools.
    """
    if prepared_vcf is None or not Path(prepared_vcf).exists():
        return None
    opener = gzip.open if str(prepared_vcf).endswith(".gz") else open
    samples: list[str] = []
    chrom_order: dict[str, int] = {}
    total = n_pass = 0
    has_ann = False
    base: list[dict] = []
    csv_fh = writer = None
    with opener(prepared_vcf, "rt") as fh:
        for line in fh:
            if line.startswith("##"):
                if line.startswith("##INFO=<ID=ANN,"):
                    has_ann = True
                continue
            if line.startswith("#"):
                samples = [_display_sample(n, known_samples) for n in line.rstrip("\n").split("\t")[9:]]
                if csv_path is not None:
                    Path(csv_path).parent.mkdir(parents=True, exist_ok=True)
                    csv_fh = open(csv_path, "w", newline="")
                    writer = csv.writer(csv_fh)
                    writer.writerow(["chrom", "pos", "ref", "alt", "filter", "multiallelic_site_alleles", "gene",
                                     "effect", "impact", "hgvs_c", "hgvs_p", "differs_between_samples"]
                                    + [f"{s}_{k}" for s in samples for k in ("GT", "AD", "DP", "VAF")])
                continue
            f = line.rstrip("\n").split("\t")
            if len(f) < 10:
                continue
            total += 1
            chrom_order.setdefault(f[0], len(chrom_order))
            fmt = f[8].split(":")
            gt_i = fmt.index("GT") if "GT" in fmt else None
            ad_i = fmt.index("AD") if "AD" in fmt else None
            dp_i = fmt.index("DP") if "DP" in fmt else None
            vaf_i = fmt.index("VAF") if "VAF" in fmt else None
            gts, ads, dps, vafs, depths = [], [], [], [], []
            for cell in f[9:]:
                parts = cell.split(":")
                gt = parts[gt_i] if gt_i is not None and gt_i < len(parts) else "."
                ad = parts[ad_i] if ad_i is not None and ad_i < len(parts) else "."
                dp = parts[dp_i] if dp_i is not None and dp_i < len(parts) else "."
                dps.append(int(dp) if dp.isdigit() else None)
                raw = parts[vaf_i] if vaf_i is not None and vaf_i < len(parts) else "."
                depth = sum(int(x) for x in ad.split(",") if x.isdigit()) if ad not in (".", "") else None
                if depth == 0:
                    raw = "."               # no reads: no fraction (fill-tags writes 0); the genotype stays as called
                gts.append(gt)
                ads.append(ad)
                depths.append(depth)
                try:
                    vafs.append(round(float(raw), 3))
                except ValueError:
                    vafs.append(None)
            called = [g for g, d in zip(gts, depths) if _is_called(g) and d != 0]
            carried = any(_has_alt(g) for g in called)
            differs = carried and any(_is_ref(g) for g in called)
            ann = _first_ann(f[7], f[4]) if has_ann else None
            m_orig = re.search(r"(?:^|;)ORIG_ALT=([^;]+)", f[7])
            orig_alt = None
            if m_orig:
                parts_o = m_orig.group(1).split("|")           # CHR|POS|REF|ALT1,ALT2|USED_ALT_IDX
                if len(parts_o) >= 4 and "," in parts_o[3]:
                    orig_alt = f"{parts_o[2]} > {parts_o[3].replace(',', ' / ')}"
            if writer is not None:
                writer.writerow(
                    [f[0], f[1], f[3], f[4], f[6], orig_alt]
                    + [ann[k] if ann else None for k in ("gene", "effect", "impact", "hgvs_c", "hgvs_p")]
                    + [("yes" if differs else "no") if len(samples) > 1 else ""]
                    + [v for gt, ad, dp, vaf in zip(gts, ads, dps, vafs)
                       for v in (gt, ad, "" if dp is None else dp, "" if vaf is None else vaf)]
                )
            if f[6] != "PASS":
                continue
            n_pass += 1
            if len(samples) <= 1 and not carried:
                continue
            mut_type, seq_change = _mutation_type(f[3], f[4])
            row = {
                "cls": "Short variant",
                "found_n": sum(1 for g in called if _has_alt(g)),   # carriers among the samples with reads
                "found_of": len(called),
                "chrom": f[0], "pos": int(f[1]), "ref": f[3], "alt": f[4],
                "mut_type": mut_type, "seq_change": seq_change,
                "differs": differs if len(samples) > 1 else carried,   # one sample: every kept row is a carried site
                "orig_alt": orig_alt,
                "gene": ann["gene"] if ann else None,
                "effect": ann["effect"].replace("_", " ") if ann and ann["effect"] else None,
                "impact": ann["impact"] if ann else None,
                "hgvs_c": ann["hgvs_c"] if ann else None,
                "hgvs_p": ann["hgvs_p"] if ann else None,
                "details": _details(ann),
            }
            for s, gt, ad, dp, vaf in zip(samples, gts, ads, dps, vafs):
                row[f"{s}_gt"] = gt
                row[f"{s}_ad"] = ad
                row[f"{s}_dp"] = dp
                row[f"{s}_vaf"] = vaf
            base.append(row)
    if csv_fh is not None:
        csv_fh.close()
    base.sort(key=lambda r: (0 if r["differs"] else 1, IMPACT_RANK.get(r["impact"], 4),
                             chrom_order.get(r["chrom"], 10**6), r["pos"]))
    selected = [r for r in base if r["differs"]]      # the differing views' rows (one sample: every row)
    # the Changes a protein or gene copy number view counts every PASS row, shared strain background included, not only the differing ones
    candidate = sum(1 for r in base if r["impact"] in ("HIGH", "MODERATE")) if has_ann else None
    return {
        "samples": samples, "rows": base,
        "total": total, "pass": n_pass,
        "listed": len(selected),              # rows of the differing views, whatever the sample count
        "all_listed": len(base) if len(samples) > 1 else None,   # rows of the All PASS sites view
        "contigs": list(chrom_order),         # the VCF's contig order, for the page's sort
        "differing": len(selected) if len(samples) > 1 else None,
        "candidate": candidate, "has_ann": has_ann,
        "single_sample": len(samples) <= 1,
    }


def load_pass_stats(pass_stats_files: list[Path] | None) -> dict[tuple[str, str], dict]:
    """Load PASS filter stats TSVs into a lookup dict.

    Returns {(sample, caller): {"total": int, "pass": int}}
    """
    if not pass_stats_files:
        return {}
    import csv
    lookup = {}
    for path in pass_stats_files:
        if not path.exists():
            continue
        with open(path) as f:
            reader = csv.DictReader(f, delimiter="\t")
            for row in reader:
                key = (row["sample"], row["caller"])
                lookup[key] = {"total": int(row["total"]), "pass": int(row["pass"])}
    return lookup


def load_general_stats(multiqc_dir: Path, known_samples: set[str] | None = None) -> pd.DataFrame:
    """Load multiqc_general_stats.txt, keeping only sample-level rows.

    Sample-level rows have no space+dot suffix (e.g., 'A0-F0-I1-R1').
    Per-lane rows look like 'A0-F0-I1-R1 .Lane 1 Read1'.
    Per-caller rows look like 'A0-F0-I1-R1 .cnvkit'.

    If known_samples is provided, use it to filter. Otherwise fall back to
    pattern matching (no spaces + ALE naming or known_samples).
    """
    path = multiqc_dir / "multiqc_general_stats.txt"
    df = pd.read_csv(path, sep="\t")

    # Exclude rows with spaces (per-lane, per-caller breakdown rows)
    no_space = ~df["Sample"].str.contains(" ", na=False)

    if known_samples:
        # Use the known sample set from bcftools stats
        mask = no_space & df["Sample"].isin(known_samples)
    else:
        # Fallback: ALE pattern only
        mask = no_space & df["Sample"].str.match(r"^A\d+-F\d+-I\d+-R\d+$", na=False)

    df = df[mask].copy()
    df = df.rename(columns={"Sample": "sample"})

    # Select relevant columns (they may have module prefixes)
    cols = {
        "sample": "sample",
        "gatk4_markduplicates_mark_duplicates-PERCENT_DUPLICATION": "dup_pct",
        "samtools_flagstat_stats-reads_mapped_percent": "mapped_pct",
        "mosdepth-median_coverage": "median_coverage",
        "mosdepth-20_x_pc": "breadth_20x_pct",   # share of the genome at >= 20x (MultiQC's coverage columns, whole percent)
        "samtools_flagstat_stats-reads_mapped": "mapped_reads",
    }
    available = {k: v for k, v in cols.items() if k in df.columns}
    df = df[list(available.keys())].rename(columns=available)

    # Convert numeric columns
    for col in ["dup_pct", "mapped_pct", "median_coverage", "mapped_reads", "breadth_20x_pct"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


# ---------------------------------------------------------------------------
# CN/SV data loading from cohort matrix CSVs
# ---------------------------------------------------------------------------

def _get_sample_columns(headers: list[str], suffix: str) -> list[str]:
    """Extract sample names from column headers ending with a given suffix."""
    samples = []
    for h in headers:
        if h.endswith(suffix):
            name = h[: -len(suffix)]
            if name not in samples:
                samples.append(name)
    return samples


def load_cn_chr(path: Path) -> dict | None:
    """Load chromosome-level CN summary CSV. Display value is log2 ratio."""
    if not path.exists():
        return None
    with open(path) as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return None
    samples = _get_sample_columns(list(rows[0].keys()), "_log2")
    out = []
    # every contig of the reference with its length (the table is written from the .fai), also one with no
    # value in any sample: the coverage plot's only source of true contig lengths on the pre-built route
    lengths = {r["chromosome"]: int(r["length"]) for r in rows if (r.get("length") or "0").isdigit() and int(r["length"]) > 0}
    for r in rows:
        entry = {"chromosome": r["chromosome"], "length": int(r.get("length", 0))}
        # Skip rows where all sample values are empty (e.g. Mito)
        has_data = False
        for s in samples:
            log2_raw = r.get(f"{s}_log2", "")
            if log2_raw:
                has_data = True
                entry[f"{s}_log2"] = round(float(log2_raw), 4)
            else:
                entry[f"{s}_log2"] = None
            fc = r.get(f"{s}_fold_change", "")
            entry[f"{s}_fold_change"] = round(float(fc), 2) if fc else None
        if not has_data:
            continue
        out.append(entry)
    change_count = sum(
        1 for r in out
        if any(_has_cn_change(r.get(f"{s}_log2", 0) or 0) for s in samples)
    )
    return {"rows": out, "samples": samples, "row_count": len(out),
            "change_count": change_count, "lengths": lengths}


def load_contig_cn(path: Path) -> dict | None:
    """Load the contig copy-number CSV (from TIDDIT per-contig coverage, contig_copy_number.py)."""
    if not path.exists():
        return None
    with open(path) as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return None
    samples = _get_sample_columns(list(rows[0].keys()), "_log2")
    out = []
    for r in rows:
        entry = {"chromosome": r["chromosome"]}
        for s in samples:
            log2_raw = r.get(f"{s}_log2", "")
            entry[f"{s}_log2"] = round(float(log2_raw), 4) if log2_raw else None
            fc = r.get(f"{s}_fold_change", "")
            entry[f"{s}_fold_change"] = round(float(fc), 2) if fc else None
            tp = r.get(f"{s}_tiddit_ploidy", "")
            entry[f"{s}_tiddit_ploidy"] = round(float(tp), 2) if tp else None
            cov = r.get(f"{s}_median_cov", "")
            entry[f"{s}_median_cov"] = round(float(cov), 1) if cov else None
            n = r.get(f"{s}_n", "")
            entry[f"{s}_n"] = float(n) if n else None
        out.append(entry)
    # Same thresholds as the CNVKit tables (log2 < -0.4 loss, > 0.3 gain)
    change_count = sum(
        1 for r in out
        if any(_has_cn_change(r.get(f"{s}_log2", 0) or 0) for s in samples)
    )
    return {"rows": out, "samples": samples, "row_count": len(out), "change_count": change_count}


def load_contig_manifest(path: Path | None) -> list[dict] | None:
    """Rows of the reference's contig manifest (contig, version, length, md5, type, chromosome, transl_table, order),
    in file order = the GenBank's record order; the '#' header lines are skipped. None without a manifest."""
    if path is None or not path.exists():
        return None
    with open(path) as f:
        rows = list(csv.DictReader(line for line in f if not line.startswith("#")))
    return rows


def multi_copy_contigs(manifest: list[dict] | None) -> list[str]:
    """The contigs the Whole chromosomes table grades against the cohort median (SINGLE_COPY_TYPES excluded)."""
    return [r["contig"] for r in (manifest or []) if (r.get("type") or "other") not in SINGLE_COPY_TYPES]


def load_cn_regions(path: Path) -> dict | None:
    """Load the changed-regions CSV (bin/cn_changed_regions.py). Display value is the fold change / log2 ratio.

    One row per region: CNVKit segments (.md.cns) changed by the shared thresholds,
    joined per sample by direction, then cut at every sample's ends so rows do not overlap (direction gain,
    loss or mixed); every sample's value is the mean of its bins over the region.
    """
    if not path.exists():
        return None
    with open(path) as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return None
    samples = _get_sample_columns(list(rows[0].keys()), "_log2")
    out = []
    for r in rows:
        start = int(r.get("start", 0))
        end = int(r.get("end", 0))
        chr_len = r.get("chr_length")
        entry = {
            "chromosome": r["chromosome"],
            "start": start,
            "end": end,
            "chr_length": int(chr_len) if chr_len else None,
            "span_kb": round((end - start) / 1000, 1),
            "bins": int(r["bins"]) if r.get("bins") else None,
            "direction": r.get("direction", ""),
            "differs": r.get("differs_between_samples") == "yes",
            "source": r.get("source", ""),
        }
        for s in samples:
            l2 = r.get(f"{s}_log2", "")
            entry[f"{s}_log2"] = round(float(l2), 4) if l2 else None
            fc = r.get(f"{s}_fold_change", "")
            entry[f"{s}_fold_change"] = round(float(fc), 2) if fc else None
            lo, hi = r.get(f"{s}_ci_lo", ""), r.get(f"{s}_ci_hi", "")
            entry[f"{s}_ci"] = [round(float(lo), 3), round(float(hi), 3)] if lo and hi else None
        out.append(entry)
    differ_count = sum(1 for r in out if r["differs"])
    return {"rows": out, "samples": samples, "row_count": len(out), "change_count": len(out),
            "differ_count": differ_count}


def load_sv_matrix(path: Path) -> dict | None:
    """Load SV cohort matrix CSV."""
    if not path.exists():
        return None
    with open(path) as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return None
    fixed_cols = {"chrom", "pos", "chrom2", "end", "svtype", "svlen"}
    samples = [h for h in rows[0].keys() if h not in fixed_cols]
    out = []
    for r in rows:
        entry = {
            "chrom": r["chrom"],
            "pos": int(r.get("pos", 0)),
            "chrom2": r.get("chrom2", ""),
            "end": int(r.get("end", 0)),
            "svtype": r.get("svtype", ""),
            "svlen": int(r.get("svlen", 0)),
        }
        for s in samples:
            entry[s] = r.get(s, "-")
        out.append(entry)
    both_caller_count = sum(
        1 for r in out
        if any("Manta+TIDDIT" in r.get(s, "") for s in samples)
    )
    return {"rows": out, "samples": samples, "row_count": len(out),
            "both_caller_count": both_caller_count}


def load_gff3_genes(path: Path | None) -> dict[str, list[tuple[int, int, str]]]:
    """Gene features of the run's GFF3 per contig, as (start, end, name) sorted by start; Name, else ID.
    Empty without a GFF3: SV rows then lose the brackets and the breakend ends' genes, nothing else."""
    genes: dict[str, list[tuple[int, int, str]]] = {}
    if path is None or not Path(path).is_file():
        return genes
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            f = line.rstrip("\n").split("\t")
            if len(f) < 9 or f[2] != "gene":
                continue
            attrs = dict(kv.split("=", 1) for kv in f[8].split(";") if "=" in kv)
            name = attrs.get("Name") or attrs.get("ID")
            if name:
                genes.setdefault(f[0], []).append((int(f[3]), int(f[4]), name))
    for v in genes.values():
        v.sort()
    return genes


def _genes_at(genes: dict, chrom: str, pos: int) -> list[str]:
    return [n for s, e, n in genes.get(chrom, []) if s <= pos <= e]


def _flanks(genes: dict, chrom: str, start: int, end: int) -> tuple[str | None, str | None]:
    """The nearest gene ending before `start` and the nearest starting after `end`."""
    left = right = None
    for s, e, n in genes.get(chrom, []):
        if e < start:
            left = n
        elif s > end and right is None:
            right = n
    return left, right


SV_BND_MATE_RE = re.compile(r"[\[\]]([^\[\]:]+):(\d+)[\[\]]")


def _sv_sample_support(fmt_keys: list[str], cell: str, tiddit_value: str | None, has_manta: bool) -> dict:
    """Per-sample caller fields for the row detail: Manta's GT / FT / PR / SR from FORMAT when Manta
    contributed, TIDDIT's GT / DV / RV from the `<sample>.tiddit.pass_SAMPLE` copy SVDB keeps."""
    out = {}
    vals = dict(zip(fmt_keys, cell.split(":")))
    if has_manta:                                       # FORMAT is Manta's (the priority caller)
        out["manta"] = {k: vals.get(k) for k in ("GT", "FT", "PR", "SR") if vals.get(k) not in (None, ".")}
    elif "DV" in vals:
        out["tiddit"] = {k: vals.get(k) for k in ("GT", "DV", "RV") if vals.get(k) not in (None, ".")}
    if tiddit_value:
        kv = dict(p.split(":", 1) for p in tiddit_value.split("|") if ":" in p)
        out["tiddit"] = {k: kv.get(k) for k in ("GT", "DV", "RV") if kv.get(k)}
    return out


def load_sv_events(vcf_path: Path, matrix: dict | None, genes: dict) -> list[dict] | None:
    """The merged table's SV rows: one per record of the annotated cohort SV VCF (union_pass view).

    Sample cells (which caller found it in which sample) are the matrix's, joined on chrom, pos, end and
    type: BUILD_SV_MATRIX parses the same records, so the matrix stays the one place that rule lives.
    Genes come from SnpEff's ANN (upstream, downstream and intergenic entries are not hits; a combined
    gene field `A&B&C` is split), every entry read, not the first one. A breakend's genes are the ones at
    its two ends in the GFF3 instead: SnpEff names the mate's gene (as a transcript ablation) and leaves
    the other end's fusion entries without a name. Brackets mark a gene the event starts or ends inside,
    and only in a list of several genes; a single cut gene is written plainly, as breseq does.
    """
    if matrix is None or not Path(vcf_path).exists():
        return None
    samples = matrix["samples"]
    cells: dict[tuple, list[dict]] = {}
    for r in matrix["rows"]:
        cells.setdefault((r["chrom"], r["pos"], r["end"], r["svtype"]), []).append(r)
    opener = gzip.open if str(vcf_path).endswith(".gz") else open
    rows = []
    with opener(vcf_path, "rt") as fh:
        cols: list[str] = []
        contig_case: dict[str, str] = {}                  # upper-cased contig name -> the name as the header spells it
        for line in fh:
            if line.startswith("##"):
                m = re.match(r"##contig=<ID=([^,>]+)", line)
                if m:
                    contig_case.setdefault(m.group(1).upper(), m.group(1))
                continue
            f = line.rstrip("\n").split("\t")
            if line.startswith("#"):
                cols = f[9:]
                continue
            info: dict[str, str] = {}
            for kv in f[7].split(";"):
                k, _, v = kv.partition("=")
                info[k] = v                               # SVDB repeats a few keys; the last (caller-level) one wins
            chrom, pos, alt = f[0], int(f[1]), f[4]
            svtype = info.get("SVTYPE", ".").replace("DUP:TANDEM", "DUP").replace("DUP:INV", "DUP")
            if svtype == "BND":
                m = SV_BND_MATE_RE.search(alt)
                chrom2, end = (m.group(1), int(m.group(2))) if m else (chrom, pos)
                # SnpEff writes a breakend's ALT in upper case, the mate's contig name included (Mito -> MITO)
                chrom2 = chrom2 if chrom2 in contig_case.values() else contig_case.get(chrom2.upper(), chrom2)
                svlen = 0
            else:
                chrom2 = info.get("CHR2", chrom)
                svlen = abs(int(float(info.get("SVLEN", "0").split(",")[0] or 0)))
                end = int(info.get("END", pos + svlen))
            matched = cells.get((chrom, pos, end, svtype)) or []
            mrow = matched.pop(0) if matched else {s: "-" for s in samples}

            # --- genes and effects from ANN
            hit: dict[str, tuple[str, str]] = {}         # gene -> (impact, effect) of its strongest entry
            near: dict[str, tuple[int, str]] = {}        # gene -> (distance, upstream|downstream)
            for entry in (info.get("ANN") or "").split(","):
                p = entry.split("|")
                if len(p) < 4:
                    continue
                effects = p[1].split("&")
                if set(effects) <= NOT_A_HIT:
                    side = FLANK_EFFECTS.get(effects[0])
                    if side and p[3] and len(p) > 14 and p[14].isdigit():
                        d = int(p[14])
                        if p[3] not in near or d < near[p[3]][0]:
                            near[p[3]] = (d, side)
                    continue
                for g in filter(None, p[3].split("&")):
                    effect = next(e for e in effects if e not in NOT_A_HIT)
                    if g not in hit or IMPACT_RANK.get(p[2], 4) < IMPACT_RANK.get(hit[g][0], 4):
                        hit[g] = (p[2], effect)
            near = {g: v for g, v in near.items() if g not in hit}   # SnpEff also writes flanking entries for hit genes
            impact = min((v[0] for v in hit.values()), key=lambda i: IMPACT_RANK.get(i, 4), default=None)
            if impact is None and info.get("ANN"):
                impact = "MODIFIER"
            pretty = lambda e: re.sub(r"_variant$", "", e).replace("_", " ")

            if svtype == "BND":
                g1, g2 = _genes_at(genes, chrom, pos), _genes_at(genes, chrom2, end)
                gene_list = list(dict.fromkeys(g1 + g2)) if genes else [g for g in hit]
                cut = []
                side = lambda c, g: f"{c}: in {', '.join(g)}" if g else f"{c}: intergenic"
                details = (side(chrom, g1) + " ↔ " + side(chrom2, g2)) if genes else (
                    f"{pretty(hit[gene_list[0]][1])} · {gene_list[0]}" if gene_list else None)
            else:
                order = {n: i for i, (s, e, n) in enumerate(genes.get(chrom, []))}
                gene_list = sorted(hit, key=lambda g: order.get(g, 10**9))
                span = {n: (s, e) for s, e, n in genes.get(chrom, [])}
                cut = [g for g in gene_list if g in span and not (pos <= span[g][0] and span[g][1] <= end)
                       and (span[g][0] <= pos <= span[g][1] or span[g][0] <= end <= span[g][1])]
                if not gene_list:
                    if near:
                        g, (d, s) = min(near.items(), key=lambda kv: kv[1][0])
                        details = f"{s} of {g} ({_fmt_dist(d)})"
                    elif genes:
                        left, right = _flanks(genes, chrom, pos, end)
                        details = f"intergenic, between {left or 'contig start'} and {right or 'contig end'}"
                    else:
                        details = "intergenic" if info.get("ANN") else None
                elif len(gene_list) == 1:
                    details = f"{pretty(hit[gene_list[0]][1])} · {gene_list[0]}"
                else:
                    best = min(hit.values(), key=lambda v: IMPACT_RANK.get(v[0], 4))
                    details = f"{pretty(best[1])} · {len(gene_list)} genes"

            # --- breakpoint precision, merge provenance, per-sample support
            # The position is the priority caller's (Manta's wherever Manta contributed), so Manta's part comes first.
            # Manta's CIPOS means two things: on an IMPRECISE record (no assembly, read pairs only) it is the
            # uncertainty of the position; on a precise one it is the homology at the junction (0..HOMLEN), an exact call.
            origin = set(info.get("svdb_origin", "").split("|"))
            parts = []
            if "manta" in origin or "manta_POS" in info:
                ci = info.get("CIPOS")
                a, b = (int(x) for x in ci.split(",")[:2]) if ci else (0, 0)
                if "IMPRECISE" in info:
                    # CIEND is the same uncertainty at the event's end; a breakend's far end has its own in the mate
                    # record, which the merge does not keep
                    ce = info.get("CIEND") if ci else None
                    w = max(abs(a), abs(b))
                    we = max(abs(int(x)) for x in ce.split(",")[:2]) if ce else w
                    parts.append("Manta, estimated from read pairs" + (
                        "" if not ci else f", ±{w} bp" if we == w else f", start ±{w} bp, end ±{we} bp"))
                elif b - a > 0:
                    parts.append(f"Manta, exact (split reads); {b - a} bp of identical sequence at the breakpoint")
                else:
                    parts.append("Manta, exact (split reads)")
            if info.get("REGIONA"):
                # TIDDIT gives one window per breakpoint: REGIONA at the position, REGIONB at the end (a breakend's
                # is on the other contig), so each is written with its contig
                def window(key, contig):
                    a, b = (int(x) for x in info[key].split(",")[:2])
                    return f"{contig}:{a:,}–{b:,} ({b - a:,} bp)"
                parts.append(f"TIDDIT read-pair windows {window('REGIONA', chrom)} and {window('REGIONB', chrom2)}"
                             if info.get("REGIONB") else f"TIDDIT read-pair window {window('REGIONA', chrom)}")
            precision = "; ".join(parts) or ("imprecise" if "IMPRECISE" in info else "precise")
            fmt_keys = f[8].split(":") if len(f) > 8 else []
            support = {}
            for s in samples:
                ci_ = next((i for i, c in enumerate(cols) if c == s or c.endswith("_" + s)), None)
                tv = next((v for k, v in info.items() if k.startswith(s + ".tiddit") and k.endswith("_SAMPLE")), None)
                support[s] = _sv_sample_support(fmt_keys, f[9 + ci_], tv, "manta_POS" in info) if ci_ is not None else {}
            found = sum(1 for s in samples if (mrow.get(s) or "-") != "-")
            row = {
                "cls": "SV", "mut_type": svtype, "chrom": chrom, "pos": pos, "chrom2": chrom2, "end": end,
                "svlen": svlen, "seq_change": "–" if svtype == "BND" else _fmt_dist(max(svlen, end - pos)),
                "found_n": found, "found_of": len(samples), "differs": 0 < found < len(samples),
                "gene": None, "genes": gene_list, "genes_cut": cut, "gene_effects": {g: list(hit[g]) for g in hit},
                "near": sorted(([g, d, s] for g, (d, s) in near.items()), key=lambda x: x[1]),
                "impact": impact, "details": details, "effect": None,
                "filter": f[6], "precision": precision,
                "position_from": "manta" if ("manta" in origin or "manta_POS" in info) else "tiddit",   # svdb --priority manta,tiddit
                "merged_from": info.get("svdb_origin", "").replace("|", " + "),
                "ref": f[3], "alt": alt,
            }
            for s in samples:
                row[f"{s}_sv"] = mrow.get(s) or "-"
                row[f"{s}_svsup"] = support[s]
            rows.append(row)
    return rows


CN_PLOT_FLANK = 10   # bins drawn on either side of a region in its row detail


def cn_bin_size(bins_csv: Path) -> int | None:
    """The CNVKit bin size of the run in bp: the median bin length in cn_cohort_full.csv (the last bin of a
    contig is shorter, and CNVKit evens the bins of a contig out, so few are exactly the size asked for),
    rounded to two digits. None without the file. The page words its resolution notes with it."""
    if not bins_csv.exists():
        return None
    with open(bins_csv) as f:
        sizes = sorted(int(r["end"]) - int(r["start"]) for r in csv.DictReader(f))
    if not sizes:
        return None
    m = sizes[len(sizes) // 2]
    unit = 10 ** max(len(str(m)) - 2, 0)
    return round(m / unit) * unit


def load_coverage_bins(bins_csv: Path | None, samples: list[str], contig_order: list[str] | None,
                       bin_bp: int | None, known_len: dict[str, int] | None = None) -> dict | None:
    """Every CNVKit bin of every sample for the coverage plot of the Mutations section, from cn_cohort_full.csv.

    The bins keep their own coordinates: CNVKit's bins are not on a regular grid (it evens them out along a contig,
    so a bin starts up to half a bin away from a multiple of the bin size), and a bin its GC mask left out is a gap.
    Per contig: the start of the first bin and the gaps as [bin index, bp before that bin]; `widths` holds every
    bin's length (unsigned 16-bit, base64, all contigs in a row). Per sample, in `series`: the fold change of every
    bin times 1,000 in the same layout (65535 = no value for that sample). A contig whose bins cover less than half
    of its length is left out and named in `skipped` (the mitochondrial contig, as in the changed regions). The
    contig length is the largest value known: the end of the contig's last bin, and in `known_len` the length in
    the chromosome summary table (written from the .fai, every contig, both reference routes), in the reference's
    contig manifest (--genbank route) and the one a changed region carries. The last bin's end alone is not a
    length (the bins would be compared with themselves, and a contig CNVKit masked all but the start of would be
    drawn as that start): it is what is left only when the script is run by hand on a folder without the summary
    table. None when a bin is longer than 65,534 bp (not a size the plot is made for).
    """
    if not bins_csv or not bins_csv.exists() or not bin_bp or not samples:
        return None
    per: dict[str, list[tuple[int, int, dict]]] = {}
    with open(bins_csv) as f:
        for r in csv.DictReader(f):
            per.setdefault(r["chromosome"], []).append((int(r["start"]), int(r["end"]), r))
    if not per or any(f"{s}_fold_change" not in next(iter(per.values()))[0][2] for s in samples):
        return None
    order = [c for c in (contig_order or []) if c in per] + [c for c in per if c not in (contig_order or [])]
    contigs, skipped, widths, values = [], [], [], {s: [] for s in samples}
    for c in order:
        bins = sorted(per[c], key=lambda b: b[0])
        length = max(bins[-1][1], (known_len or {}).get(c) or 0)
        if sum(e - s for s, e, _ in bins) < 0.5 * length:
            skipped.append(c)
            continue
        contigs.append({"name": c, "len": length, "n": len(bins), "first": bins[0][0],
                        "gaps": [[i, bins[i][0] - bins[i - 1][1]] for i in range(1, len(bins))
                                 if bins[i][0] != bins[i - 1][1]]})
        for start, end, r in bins:
            widths.append(end - start)
            for s in samples:
                v = r[f"{s}_fold_change"]
                values[s].append(65535 if v in ("", "NA", "nan") else min(65534, int(round(float(v) * 1000))))
    if not contigs or max(widths) > 65534 or min(widths) < 0:
        return None
    pack = lambda a: base64.b64encode(struct.pack(f"<{len(a)}H", *a)).decode()  # noqa: E731
    return {"bin": bin_bp, "contigs": contigs, "skipped": skipped, "widths": pack(widths),
            "series": [pack(values[s]) for s in samples]}


def load_cn_region_events(cn_reg: dict | None, bins_csv: Path, genes: dict) -> list[dict]:
    """The changed regions as rows of the merged table (class CNV), one per row of cn_changed_regions.csv.

    Type is the region's direction (gain / loss / mixed). Found in counts the samples called in that
    direction by the page's thresholds on their own value (gain or loss on a mixed row). Genes are the
    GFF3 genes the region overlaps, in genome order, with no cut marks: a region's ends are bin edges.
    No snpEff here: copy number stays out of the VCFs (docs/dev-practices/cn_sv_gene_annotation.md 6.3),
    so a CNV row has no impact and passes the page's Changes a protein or gene copy number filter by covering a gene.
    `cn_plot` carries the log2 of every CNVKit bin of the region and of CN_PLOT_FLANK bins on either
    side (cn_cohort_full.csv) for the plot in the row detail.
    """
    if not cn_reg:
        return []
    samples = cn_reg["samples"]
    bins: dict[str, list[dict]] = {}
    if bins_csv.exists():
        with open(bins_csv) as f:
            for r in csv.DictReader(f):
                bins.setdefault(r["chromosome"], []).append(r)
    call = lambda l2: None if l2 is None else "gain" if l2 > CN_THRESHOLDS["gain"] else "loss" if l2 < CN_THRESHOLDS["loss"] else "none"
    rows = []
    for r in cn_reg["rows"]:
        chrom, start, end = r["chromosome"], r["start"], r["end"]
        calls = {s: call(r.get(f"{s}_log2")) for s in samples}
        found = sum(1 for c in calls.values() if (c in ("gain", "loss") if r["direction"] == "mixed" else c == r["direction"]))
        whole = bool(r["chr_length"]) and start == 0 and end == r["chr_length"]
        share = f"{100 * (end - start) / r['chr_length']:.0f} % of {chrom}" if r["chr_length"] else None
        n_bins = f"{r['bins']} bins" if r["bins"] is not None else None
        at_end = None if whole or not r["chr_length"] else "contig start" if start == 0 else "contig end" if end == r["chr_length"] else None
        here = bins.get(chrom, [])
        inside = [i for i, b in enumerate(here) if int(b["start"]) < end and int(b["end"]) > start]
        plot = None
        if inside:
            a, z = max(0, inside[0] - CN_PLOT_FLANK), min(len(here), inside[-1] + 1 + CN_PLOT_FLANK)
            num = lambda v: round(float(v), 3) if v not in (None, "") else None
            plot = {"start": [int(b["start"]) for b in here[a:z]], "end": [int(b["end"]) for b in here[a:z]],
                    "lo": inside[0] - a, "hi": inside[-1] + 1 - a,
                    "first": a == 0, "last": z == len(here),   # the plot reaches the contig's first / last bin
                    "log2": {s: [num(b.get(f"{s}_log2")) for b in here[a:z]] for s in samples}}
        row = {
            "cls": "CNV", "mut_type": r["direction"], "chrom": chrom, "pos": start + 1, "chrom2": chrom, "end": end,
            "svlen": end - start, "seq_change": _fmt_dist(end - start),
            "found_n": found, "found_of": len(samples), "differs": r["differs"],
            "gene": None, "genes": [n for s_, e_, n in genes.get(chrom, []) if s_ <= end and e_ > start],
            "genes_known": bool(genes),   # False without a GFF3: the region's genes are unknown, not none
            "impact": "n/a", "effect": None,   # not graded: nothing annotates the genes of a copy-number region
            "details": " · ".join(x for x in (["whole contig", n_bins] if whole else [n_bins, share, at_end]) if x),
            "bins": r["bins"], "chr_length": r["chr_length"], "whole": whole, "source": r["source"], "cn_plot": plot,
        }
        for s in samples:
            row[f"{s}_cn_fc"] = r.get(f"{s}_fold_change")
            row[f"{s}_cn_l2"] = r.get(f"{s}_log2")
            row[f"{s}_cn_call"] = calls[s]
        rows.append(row)
    return rows


# --- The Mutations table as a CSV file. The page's own export ("CSV of this table", mutationsCsv() in the template)
# writes the same columns for the rows listed there: the two must give the same text for the same rows, so a change
# to a column goes into both.
_CSV_ASCII = ((" · ", "; "), (" ↔ ", " <-> "), ("±", "+/-"), ("–", "-"), ("—", "-"), ("→", ">"), ("Δ", "del "),
              ("…", "..."), ("×", "x"))   # Excel opens a CSV in the local code page and shows these as garbage


def _csv_text(v) -> str:
    """A cell as the page prints it: no value is empty, 1.0 reads 1, a small number has no exponent."""
    if v is None:
        t = ""
    elif isinstance(v, bool):
        t = "true" if v else "false"
    elif isinstance(v, float):
        t = str(int(v)) if v.is_integer() else format(Decimal(repr(v)), "f")
    else:
        t = str(v)
    for a, b in _CSV_ASCII:
        t = t.replace(a, b)
    return t


def _csv_sv_support(sup: dict) -> str:
    # keys in sorted order: the page reads them from JSON written with sorted keys
    parts = [label + " " + " ".join(f"{k} {v}" for k, v in sorted(sup[key].items()))
             for key, label in (("manta", "Manta"), ("tiddit", "TIDDIT")) if sup.get(key)]
    return "; ".join(p for p in parts if not re.fullmatch(r"(Manta|TIDDIT) GT \./\.", p))


def mutation_csv_table(rows: list[dict], samples: list[str]) -> list[list[str]]:
    """Header and one line per row of the Mutations table (short variants, SV, CNV), a typed column per value;
    a column a class does not have stays empty. Positions are 1-based and inclusive, as in the VCFs."""
    header = ["class", "type", "chromosome", "start", "end", "chromosome_2", "position_2", "size_bp", "change", "gene",
              "details", "effect", "impact", "found_in", "found_of", "ref", "alt", "hgvs_c", "hgvs_p",
              "sv_position_from", "sv_merged_from", "sv_breakpoint", "sv_filter", "cn_bins"]
    for s in samples:
        header += [f"{s}_{k}" for k in ("VAF", "GT", "AD", "DP", "SV_caller", "SV_support",
                                        "CN_fold_change", "CN_log2", "CN_call")]
    table = [header]
    for d in rows:
        sv, cnv = d.get("cls") == "SV", d.get("cls") == "CNV"
        short, bnd = not sv and not cnv, sv and d.get("mut_type") == "BND"
        ref, alt = d.get("ref") or "", d.get("alt") or ""
        if cnv:
            end, size = d.get("end"), d.get("svlen")
        elif sv:
            end = d.get("pos") if bnd else d.get("end")
            size = "" if bnd else (d.get("svlen") or (d["end"] - d["pos"]))
        else:
            end, size = d["pos"] + max(1, len(ref)) - 1, abs(len(alt) - len(ref))
        change = re.sub(r"(\d),(?=\d{3})", r"\1", _csv_text(d.get("seq_change") or f"{ref}>{alt}")) if short else ""
        details = d.get("details") or " · ".join(
            x for x in (re.sub(r" variant$", "", d.get("effect") or ""), d.get("hgvs_p")) if x)
        line = [d.get("cls"), d.get("mut_type"), d.get("chrom"), d.get("pos"), end,
                d.get("chrom2") if bnd else "", d.get("end") if bnd else "", size, change,
                d.get("gene") if short else ";".join(d.get("genes") or []), details,
                d.get("effect"), d.get("impact"), d.get("found_n"), d.get("found_of"),
                ref if short else "", alt if short else "", d.get("hgvs_c"), d.get("hgvs_p"),
                d.get("position_from"), d.get("merged_from"), d.get("precision"), d.get("filter") if sv else "",
                d.get("bins")]
        for s in samples:
            caller = d.get(f"{s}_sv")
            line += [d.get(f"{s}_vaf") if short else "", d.get(f"{s}_gt"), d.get(f"{s}_ad"), d.get(f"{s}_dp"),
                     caller if sv and caller != "-" else "", _csv_sv_support(d.get(f"{s}_svsup") or {}) if sv else "",
                     d.get(f"{s}_cn_fc"), d.get(f"{s}_cn_l2"), d.get(f"{s}_cn_call")]
        table.append([_csv_text(v) for v in line])
    return table


def write_mutation_csv(path: Path, rows: list[dict], samples: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh, lineterminator="\n").writerows(mutation_csv_table(rows, samples))


def _has_cn_change(log2: float) -> bool:
    """Return True if log2 ratio indicates a CN change (CN_THRESHOLDS, the same values the page colours with)."""
    return log2 < CN_THRESHOLDS["loss"] or log2 > CN_THRESHOLDS["gain"]




def load_cnv_sv_data(data_dir: Path) -> dict:
    """Load all CN/SV data from a directory. Returns dict for template context."""
    cn_chr = load_cn_chr(data_dir / "cn_chr_summary_germline.csv")
    cn_reg = load_cn_regions(data_dir / "cn_changed_regions.csv")
    contig_cn = load_contig_cn(data_dir / "contig_copy_number.csv")
    sv_pass = load_sv_matrix(data_dir / "sv_cohort_matrix_union_pass.csv")
    sv_all = load_sv_matrix(data_dir / "sv_cohort_matrix_union.csv")

    summary = {}
    if sv_pass:
        summary["sv_pass_count"] = sv_pass["row_count"]
    if sv_all:
        summary["sv_all_count"] = sv_all["row_count"]

    # Check for downloadable SV files (CSV + VCF)
    sv_downloads = {}
    for key, csv_name, vcf_name in [
        ("pass", "sv_cohort_matrix_union_pass.csv", "sv_cohort_merged_union_pass.vcf.gz"),
        ("all", "sv_cohort_matrix_union.csv", "sv_cohort_merged_union.vcf.gz"),
    ]:
        csv_path = data_dir / csv_name
        vcf_path = data_dir / vcf_name
        if csv_path.exists():
            sv_downloads[f"{key}_csv"] = f"data/{csv_name}"
        if vcf_path.exists():
            sv_downloads[f"{key}_vcf"] = f"data/{vcf_name}"

    # Check for downloadable CN files (CSV). The link is where the file is PUBLISHED in the bundle; the
    # chromosome summary is staged flat here but published with its siblings under data/cn_matrices/.
    cn_downloads = {}
    for key, csv_name, link in [
        ("regions", "cn_changed_regions.csv", "data/cn_changed_regions.csv"),
        ("chr", "cn_chr_summary_germline.csv", "data/cn_matrices/cn_chr_summary_germline.csv"),
        ("matrix", "cn_cohort_full.csv", "data/cn_cohort_full.csv"),
        ("contig", "contig_copy_number.csv", "data/contig_copy_number.csv"),
    ]:
        csv_path = data_dir / csv_name
        if csv_path.exists():
            cn_downloads[key] = link
    if "regions" in cn_downloads:
        # every CNVKit segment of every sample, changed or not: written by the task that writes the regions and
        # published next to the chromosome summary; it is not staged for this script, so it is linked unseen
        cn_downloads["segments"] = "data/cn_matrices/cn_segments_call.csv"

    return {
        "cn_chr": cn_chr,
        "cn_reg": cn_reg,
        "contig_cn": contig_cn,
        "sv_pass": sv_pass,
        "sv_all": sv_all,
        "sv_downloads": sv_downloads,
        "cn_downloads": cn_downloads,
        "cnv_sv_summary": summary,
    }


# ---------------------------------------------------------------------------
# Context building for Jinja2 template
# ---------------------------------------------------------------------------

def discover_igv_reports(sample_reports_dir: Path | None) -> dict[str, dict[str, str]]:
    """Find existing igv-reports HTML files.

    Returns {sample_id: {"hc": path, "cnvkit": path, "manta": path, ...}}.
    """
    if sample_reports_dir is None or not sample_reports_dir.is_dir():
        return {}
    links: dict[str, dict[str, str]] = {}
    caller_suffixes = ["hc", "cnvkit", "manta", "tiddit"]
    for f in sorted(sample_reports_dir.glob("*_report.html")):
        name = f.stem.replace("_report", "")
        rel = f"samples/{f.name}"
        matched = False
        for caller in caller_suffixes:
            if name.endswith(f"_{caller}"):
                sample_id = name[: -(len(caller) + 1)]
                links.setdefault(sample_id, {})
                links[sample_id][caller] = rel
                matched = True
                break
        if not matched:
            # Fallback for legacy reports without caller suffix
            links.setdefault(name, {})
            links[name]["hc"] = rel
    return links


def build_context(
    multiqc_dir: Path,
    cohort_report: Path | None,
    sample_reports_dir: Path | None,
    cnv_sv_data_dir: Path | None = None,
    multiqc_report_path: str | None = None,
    pipeline_version: str | None = None,
    snv_csv: str | None = None,
    mutations_csv: str | None = None,
    cohort_vcf_link: str | None = None,
    output_dir: Path | None = None,
    joint_vcf: Path | None = None,
    prepared_vcf: Path | None = None,
    pass_stats_files: list[Path] | None = None,
    contig_manifest: Path | None = None,
    gff3: Path | None = None,
) -> dict:
    """Build the full template context dictionary."""

    bcftools_df = load_bcftools_stats(multiqc_dir)

    # Get unique samples (sorted) from bcftools stats
    samples = sorted(bcftools_df["sample"].unique())
    callers = sorted(TARGET_CALLERS)

    # Use known samples for general stats filtering
    general_df = load_general_stats(multiqc_dir, known_samples=set(samples))

    # --- Variant counts pivot: {sample: {caller: n_records}} ---
    variant_pivot = {}
    for _, row in bcftools_df.iterrows():
        variant_pivot.setdefault(row["sample"], {})[row["caller"]] = row["n_records"]

    # --- Combined QC + variant summary table ---
    igv_links = discover_igv_reports(sample_reports_dir)

    # Build QC lookup from general_stats
    qc_lookup = {}
    for _, row in general_df.iterrows():
        qc_lookup[row["sample"]] = {
            "dup_pct": round(row.get("dup_pct", 0), 1) if pd.notna(row.get("dup_pct")) else None,
            "mapped_pct": round(row.get("mapped_pct", 0), 1) if pd.notna(row.get("mapped_pct")) else None,
            "median_coverage": int(row.get("median_coverage", 0)) if pd.notna(row.get("median_coverage")) else None,
            "mapped_reads_m": round(row.get("mapped_reads", 0), 1) if pd.notna(row.get("mapped_reads")) else None,
            "breadth_20x_pct": round(float(row.get("breadth_20x_pct")), 1) if pd.notna(row.get("breadth_20x_pct")) else None,
        }

    # Load PASS filter stats (from FILTER_PASS_VCF)
    pass_stats = load_pass_stats(pass_stats_files)

    summary_data = []
    for sample in samples:
        counts = variant_pivot.get(sample, {})
        qc = qc_lookup.get(sample, {})

        # HC variant count from MultiQC bcftools_stats (soft-filtered, all non-ref)
        hc_variants = counts.get("HaplotypeCaller", 0)

        # TIDDIT: use PASS stats if available, otherwise fall back to raw count
        tiddit_ps = pass_stats.get((sample, "tiddit"), {})
        tiddit_total = tiddit_ps.get("total", counts.get("TIDDIT", 0))
        tiddit_pass = tiddit_ps.get("pass")  # None if no pass stats

        # Manta: same PASS/all split (the Manta IGV report itself keeps all calls)
        manta_ps = pass_stats.get((sample, "manta"), {})
        manta_total = manta_ps.get("total", counts.get("Manta", 0))
        manta_pass = manta_ps.get("pass")

        entry = {
            "sample": sample,
            # QC fields
            "median_coverage": qc.get("median_coverage"),
            "breadth_20x_pct": qc.get("breadth_20x_pct"),
            "dup_pct": qc.get("dup_pct"),
            "mapped_pct": qc.get("mapped_pct"),
            "mapped_reads_m": qc.get("mapped_reads_m"),
            # Variant fields
            "hc_variants": hc_variants,
            "cnvkit_events": counts.get("CNVKit", 0),
            "tiddit_svs": tiddit_total,
            "tiddit_pass": tiddit_pass,
            "manta_svs": manta_total,
            "manta_pass": manta_pass,
            "igv_link": igv_links.get(sample, {}).get("hc"),
            "cnvkit_igv_link": igv_links.get(sample, {}).get("cnvkit"),
            "manta_igv_link": igv_links.get(sample, {}).get("manta"),
            "tiddit_igv_link": igv_links.get(sample, {}).get("tiddit"),
        }
        summary_data.append(entry)

    # --- Cohort report path ---
    cohort_link = None
    cohort_variant_count = 0
    if cohort_report and cohort_report.exists():
        cohort_link = cohort_report.name

    # Post-norm counts + the SNV/InDel events rows from the prepared VCF (match cohort report table rows)
    snv = load_snv_table(prepared_vcf, [s["sample"] for s in summary_data],
                         csv_path=(output_dir / snv_csv) if snv_csv and output_dir is not None else None)
    if snv is not None:
        cohort_variant_count = snv["total"]
        cohort_pass_count = snv["pass"]
        snv["csv_link"] = snv_csv if snv_csv else None   # relative to index.html, like multiqc_report_path
        snv["vcf_link"] = cohort_vcf_link or None
    else:
        # Fallback to pre-norm counts from MultiQC
        joint_count = get_joint_vcf_variant_count(multiqc_dir)
        if joint_count is not None:
            cohort_variant_count = joint_count
        else:
            cohort_variant_count = sum(s.get("hc_variants", 0) for s in summary_data)
        cohort_pass_count = get_joint_vcf_pass_count(joint_vcf)

    # Pre-norm count for context (shown as subtitle on card)
    cohort_prenorm_count = get_joint_vcf_variant_count(multiqc_dir)

    # --- CN/SV data (optional) ---
    cnv_sv = {}
    if cnv_sv_data_dir and cnv_sv_data_dir.is_dir():
        cnv_sv = load_cnv_sv_data(cnv_sv_data_dir)
    # The Samples table's CNVKit count is the number of changed regions the sample is called on: the rows of
    # its CNVKit page (bin/cn_changed_regions.py --vcf-dir), by the same rule on its mean log2 over the region.
    # Without the regions CSV it stays the record count of CNVKit's own VCF, from MultiQC.
    if cnv_sv.get("cn_reg"):
        for entry in summary_data:
            l2s = [r.get(f"{entry['sample']}_log2") for r in cnv_sv["cn_reg"]["rows"]]
            entry["cnvkit_events"] = sum(l2 is not None and (l2 > CN_THRESHOLDS["gain"] or l2 < CN_THRESHOLDS["loss"]) for l2 in l2s)

    # --- The merged table: SV rows from the annotated cohort SV VCF next to the short-variant rows,
    # in genomic order (contig order, then position), as breseq and ALEdb list mutations
    # and the changed copy-number regions (class CNV)
    sv_events, cn_events, cn_bin_bp = None, [], None
    if cnv_sv_data_dir and cnv_sv_data_dir.is_dir():
        genes = load_gff3_genes(gff3)
        sv_events = load_sv_events(cnv_sv_data_dir / "sv_cohort_merged_union_pass.vcf.gz", cnv_sv.get("sv_pass"), genes)
        cn_events = load_cn_region_events(cnv_sv.get("cn_reg"), cnv_sv_data_dir / "cn_cohort_full.csv", genes)
        cn_bin_bp = cn_bin_size(cnv_sv_data_dir / "cn_cohort_full.csv")
    if snv is not None and (sv_events or cn_events):
        order = {c: i for i, c in enumerate(snv["contigs"])}
        rank = {"Short variant": 0, "SV": 1, "CNV": 2}
        snv["n_short"] = len(snv["rows"])
        snv["n_sv"] = len(sv_events or [])
        snv["n_cnv"] = len(cn_events)
        snv["rows"] = sorted(snv["rows"] + (sv_events or []) + cn_events,
                             key=lambda r: (order.get(r["chrom"], 10**6), r["pos"], rank.get(r["cls"], 3)))
    if snv is not None and mutations_csv and output_dir is not None:
        # every row of the Mutations table, in its order, as a file of the bundle
        write_mutation_csv(output_dir / mutations_csv, snv["rows"], [s["sample"] for s in summary_data])
        snv["mutations_csv_link"] = mutations_csv

    return {
        "title": "yAMP mutation report",
        "pipeline_version": pipeline_version,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "n_samples": len(samples),
        "callers": callers,
        "cohort_link": cohort_link,
        "cohort_variant_count": cohort_variant_count,
        "cohort_pass_count": cohort_pass_count,
        "cohort_prenorm_count": cohort_prenorm_count,
        "snv": snv,
        "multiqc_report_path": multiqc_report_path,   # None = no MultiQC link (the nav shows one only when the report exists)
        "summary_data_json": json.dumps(summary_data),
        # CN/SV data (None if not provided)
        "cn_chr": cnv_sv.get("cn_chr"),
        "cn_reg": cnv_sv.get("cn_reg"),
        "contig_cn": cnv_sv.get("contig_cn"),
        "cn_bin_bp": cn_bin_bp,
        "cn_bins_csv": (cnv_sv_data_dir / "cn_cohort_full.csv") if cnv_sv_data_dir else None,
        "sv_pass": cnv_sv.get("sv_pass"),
        "sv_all": cnv_sv.get("sv_all"),
        "sv_downloads": cnv_sv.get("sv_downloads", {}),
        "cn_downloads": cnv_sv.get("cn_downloads", {}),
        "cnv_sv_summary": cnv_sv.get("cnv_sv_summary", {}),
        # the reference's contig manifest (--genbank route) or None: contig order + the multi-copy contigs
        "contig_manifest": load_contig_manifest(contig_manifest),
    }


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def load_run_info(path: Path | None) -> dict | None:
    """Which run produced the bundle: the JSON GENERATE_INDEX writes from the workflow's metadata.

    Returns the fields of the index's *Run* line, or None without a usable file (a standalone render).
    The Seqera run id is present only when Seqera Platform launched the run; it becomes a link only
    when the run was also given its workspace's browser URL (--seqera_workspace_url), because a run
    cannot learn that address by itself. Every field is optional.
    """
    if path is None or not Path(path).is_file():
        return None
    try:
        info = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(info, dict) or not info.get("run_name"):
        return None

    start = None
    if info.get("start"):
        try:  # Nextflow prints nanoseconds; drop the fraction, show UTC
            parsed = datetime.fromisoformat(re.sub(r"\.\d+", "", str(info["start"])).replace("Z", "+00:00"))
            if parsed.tzinfo is not None:
                parsed = parsed.astimezone(timezone.utc)
            start = parsed.strftime("%Y-%m-%d %H:%M") + (" UTC" if parsed.tzinfo is not None else "")
        except ValueError:
            start = str(info["start"])

    commit = str(info["commit_id"]) if info.get("commit_id") else None
    repository = str(info.get("repository") or "")
    seqera_id = str(info["seqera_run_id"]) if info.get("seqera_run_id") else None
    workspace_url = str(info.get("seqera_workspace_url") or "").strip()
    return {
        "name": str(info["run_name"]),
        "session": info.get("session_id"),
        "start": start,
        "commit": commit[:7] if commit else None,
        "commit_url": f"{repository.removesuffix('.git').rstrip('/')}/commit/{commit}"
                      if commit and re.match(r"https://github\.com/[\w.-]+/[\w.-]+?(\.git)?/?$", repository) else None,
        "revision": info.get("revision"),
        "nextflow": info.get("nextflow_version"),
        "seqera_id": seqera_id,
        "seqera_url": f"{workspace_url.rstrip('/')}/watch/{seqera_id}"
                      if seqera_id and re.match(r"https?://[^\s\"'<>]+$", workspace_url) else None,
    }


def load_qc_thresholds(path: Path | None) -> dict:
    """QC_THRESHOLD_DEFAULTS overridden by the JSON GENERATE_INDEX writes from params.report_qc_* (a key per
    threshold, same names). A missing file or key keeps the default; whole numbers print as integers."""
    values = dict(QC_THRESHOLD_DEFAULTS)
    if path is None or not Path(path).is_file():
        return values
    try:
        given = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return values
    for key, raw in (given or {}).items():
        if key not in values or raw is None:
            continue
        try:
            v = float(raw)
        except (TypeError, ValueError):
            continue
        values[key] = int(v) if v.is_integer() and key != "cohort_cov_frac" else v
    return values


def _tool(name: str) -> dict:
    label, url = TOOL_LINKS[name]
    return {"name": label, "url": url}


def template_context(ctx: dict, run: dict | None, outdir: str | None, report_dir: str | None,
                     qc_thresholds: dict) -> dict:
    """Map the loaded data onto the template's contract (docs/igvreports/templates/README.md)."""
    summary = json.loads(ctx["summary_data_json"])
    samples = [s["sample"] for s in summary]
    snv, sv = ctx.get("snv"), ctx.get("sv_pass")
    cn_chr, cn_reg, contig = ctx.get("cn_chr"), ctx.get("cn_reg"), ctx.get("contig_cn")
    run = run or {}

    # The header's caller line names what produced something in this run.
    def used(key: str) -> bool:
        return any((s.get(key) or 0) > 0 for s in summary)
    tools = [{"label": "SNV/InDel", "links": [_tool("HaplotypeCaller")]}]
    if cn_chr or cn_reg or used("cnvkit_events"):
        tools.append({"label": "CNV", "links": [_tool("CNVKit")]})
    sv_links = [_tool(c) for c, key in (("Manta", "manta_svs"), ("TIDDIT", "tiddit_svs")) if used(key)]
    if sv_links or sv:
        tools.append({"label": "SV", "links": sv_links or [_tool("Manta"), _tool("TIDDIT")]})
    if snv and snv.get("has_ann"):
        tools.append({"label": "annotation", "links": [_tool("SnpEff")]})

    # Download links only for files that exist in the bundle; the template falls back to the bundle's
    # fixed names for the rest, so a missing optional file costs at most one dead link, never a crash.
    downloads = {}
    if snv:
        if snv.get("csv_link"):
            downloads["snv_csv"] = snv["csv_link"]
        if snv.get("vcf_link"):
            downloads["snv_vcf"] = snv["vcf_link"]
        if snv.get("mutations_csv_link"):
            downloads["mut_csv"] = snv["mutations_csv_link"]
    if ctx.get("cohort_link"):
        downloads["cohort_igv"] = ctx["cohort_link"]
    sv_dl, cn_dl = ctx.get("sv_downloads") or {}, ctx.get("cn_downloads") or {}
    for key, src in (("sv_csv", sv_dl.get("pass_csv")), ("sv_vcf", sv_dl.get("pass_vcf")),
                     ("contig_cn_csv", cn_dl.get("contig")), ("cn_chr_csv", cn_dl.get("chr")),
                     ("cn_reg_csv", cn_dl.get("regions")), ("cn_full_csv", cn_dl.get("matrix")),
                     ("cn_seg_csv", cn_dl.get("segments"))):
        if src:
            downloads[key] = src

    # Contig order for the page's sorts: the manifest's (the reference's record order, complete) when the run
    # had one, else the order the contigs first appear in the cohort VCF (reference order too), else the TIDDIT
    # table's rows (.fai order). All three are the reference's order; the first two cover every contig.
    manifest = ctx.get("contig_manifest")
    chromosomes = ([r["contig"] for r in manifest] if manifest else None) \
        or (snv or {}).get("contigs") or [r["chromosome"] for r in (contig or {}).get("rows", [])]
    return {
        "report": {
            "title": ctx["title"], "pipeline_name": "yAMP", "version": ctx.get("pipeline_version"),
            "run_name": run.get("name") or "standalone render", "started": run.get("start"),
            "generated": ctx["generated_at"],
            "commit": run.get("commit"), "commit_url": run.get("commit_url"), "branch": run.get("revision"),
            "nextflow_version": run.get("nextflow"),
            "seqera_run_id": run.get("seqera_id"), "seqera_url": run.get("seqera_url"),
            "session_id": run.get("session"), "output_dir": outdir or None, "report_dir": report_dir or None,
        },
        "tools": tools,
        "multiqc_href": ctx.get("multiqc_report_path") or None,
        "load_web_fonts": False,
        "samples": samples,
        "chromosomes": chromosomes,
        "multi_copy_contigs": multi_copy_contigs(manifest),
        # a manifest that names no multi-copy contig is not "no manifest": the legend and Methods word the two apart
        "has_contig_manifest": bool(manifest),
        "igv_locus_template": IGV_LOCUS_TEMPLATE,
        "qc_thresholds": qc_thresholds,
        "cn_thresholds": CN_THRESHOLDS,
        "cn_strong": CN_STRONG,
        "cn_bin_bp": ctx.get("cn_bin_bp"),
        "coverage": load_coverage_bins(
            ctx.get("cn_bins_csv"), samples, chromosomes, ctx.get("cn_bin_bp"),
            {**{r["chromosome"]: r["chr_length"] for r in (cn_reg or {}).get("rows", []) if r.get("chr_length")},
             **(cn_chr or {}).get("lengths", {}),
             **{r["contig"]: int(r["length"]) for r in (manifest or []) if r.get("length")}}) if snv else None,
        "counts": {
            "snv_called": snv["total"] if snv else None, "snv_pass": snv["pass"] if snv else None,
            "snv_listed": snv["listed"] if snv else None, "snv_coding": snv["candidate"] if snv else None,
            "snv_all": snv["all_listed"] if snv else None,
        },
        "snv_single_sample": bool(snv and snv["single_sample"]),
        "snv_has_ann": bool(snv and snv["has_ann"]),
        "summary_data": summary,
        "snv_rows": snv["rows"] if snv else None,
        "sv_rows": sv["rows"] if sv else None,
        "contig_cn_rows": contig["rows"] if contig else [],
        "cn_chr_rows": cn_chr["rows"] if cn_chr else [],
        "cn_reg_rows": cn_reg["rows"] if cn_reg else [],
        "downloads": downloads,
    }


TABULATOR_VENDOR_DIR = "vendor/tabulator-6.3.0"  # under the templates dir; pristine upstream files + LICENSE


def load_vendored(template_dir: Path, name: str) -> str | None:
    """A vendored Tabulator file to inline into the page, so the index needs no network.

    None when the file is absent (a templates dir without the vendor folder): the template then
    links the CDN copy as before. The trailing sourceMappingURL comment is dropped, as no map ships.
    """
    path = template_dir / TABULATOR_VENDOR_DIR / name
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    return re.sub(r"\s*/[/*]# sourceMappingURL=\S+(?: \*/)?\s*$", "", text)


def render(context: dict, template_dir: Path, output_path: Path) -> None:
    """Render the Jinja2 template and write to output."""
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=True,  # the template marks the inlined Tabulator files | safe and injects data with | tojson
    )
    template = env.get_template("index.html.j2")
    html = template.render(
        tabulator_css=load_vendored(template_dir, "tabulator.min.css"),
        tabulator_js=load_vendored(template_dir, "tabulator.min.js"),
        **context,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html)
    print(f"Generated: {output_path} ({len(html):,} bytes)")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Generate multi-caller variant dashboard index.html"
    )
    parser.add_argument(
        "--multiqc-dir", required=True, type=Path,
        help="Path to multiqc_data/ directory containing TSV summary files",
    )
    parser.add_argument(
        "--output", required=True, type=Path,
        help="Output path for the generated index.html",
    )
    parser.add_argument(
        "--cohort-report", type=Path, default=None,
        help="Path to cohort_report.html (for linking)",
    )
    parser.add_argument(
        "--sample-reports-dir", type=Path, default=None,
        help="Path to directory containing per-sample igv-reports HTML files",
    )
    parser.add_argument(
        "--templates-dir", type=Path, default=None,
        help="Path to Jinja2 templates directory (default: templates/ next to this script)",
    )
    parser.add_argument(
        "--cnv-sv-data-dir", type=Path, default=None,
        help="Directory containing CN/SV cohort matrix CSVs (from cn_cohort_matrix.py, sv_cohort_matrix.py)",
    )
    parser.add_argument(
        "--multiqc-report-path", type=str, default=None,
        help="Relative path to multiqc_report.html from the output index.html location",
    )
    parser.add_argument(
        "--joint-vcf", type=Path, default=None,
        help="Path to joint HaplotypeCaller VCF (.vcf.gz) for PASS variant counting",
    )
    parser.add_argument(
        "--prepared-vcf", type=Path, default=None,
        help="Path to prepared (post-norm) cohort VCF for accurate row counting matching cohort report table",
    )
    parser.add_argument(
        "--pass-stats", type=Path, nargs="*", default=None,
        help="PASS filter stats TSV files from FILTER_PASS_VCF (sample, caller, total, pass)",
    )
    parser.add_argument(
        "--contig-manifest", type=Path, default=None,
        help="The reference's contig_manifest.csv (reference/<db>/, --genbank route): its type column names the "
             "multi-copy contigs the Whole chromosomes table grades against the cohort median, and its row order is "
             "the page's contig order. Absent on the pre-built route: every contig is then graded against 1.",
    )
    parser.add_argument(
        "--gff3", type=Path, default=None,
        help="The run's GFF3 (reference/<db>/ on the --genbank route, report_gff3 on the pre-built route): gene "
             "coordinates for the merged table's SV rows (the brackets of a gene an event starts or ends inside, "
             "the genes at a breakend's two ends). Without it SV rows keep SnpEff's genes and lose those two.",
    )
    parser.add_argument(
        "--outdir", type=str, default=None,
        help="Where the complete pipeline output lands (local path or az:// URL); printed in the header",
    )
    parser.add_argument(
        "--report-dir", type=str, default=None,
        help="Where this report bundle lands when it is not <outdir>/mutation_reports; printed next to --outdir",
    )
    parser.add_argument(
        "--run-info", type=Path, default=None,
        help="JSON written by GENERATE_INDEX from the workflow's metadata (run_name, session_id, start, commit_id, "
             "revision, repository, nextflow_version, seqera_run_id, seqera_workspace_url); printed as the Run line",
    )
    parser.add_argument(
        "--qc-thresholds", type=Path, default=None,
        help="JSON written by GENERATE_INDEX from params.report_qc_* (cov_pass, cov_fail, breadth_pass, breadth_fail, map_pass, "
             "map_fail, dup_pass, dup_fail, cohort_cov_frac, min_dp); the Samples-table grading. Defaults apply when absent.",
    )
    parser.add_argument(
        "--pipeline-version", type=str, default=None,
        help="Pipeline version shown as a chip next to the title (the workflow's manifest version); omitted when not given",
    )
    parser.add_argument(
        "--snv-csv", type=str, default=None,
        help="Write every site of the prepared cohort VCF as CSV at this path RELATIVE to the index (e.g. data/snv_indel_sites.csv); "
             "the SNV/InDel section links it",
    )
    parser.add_argument(
        "--mutations-csv", type=str, default=None,
        help="Write every row of the Mutations table (short variants, SV, CNV) as CSV at this path RELATIVE to the index "
             "(e.g. data/mutations_all.csv); Files and read-level views links it. Without it the page writes that CSV itself",
    )
    parser.add_argument(
        "--cohort-vcf-link", type=str, default="vcf/haplotypecaller/cohort_haplotypecaller_annotated.vcf.gz",
        help="Relative link from the index to the published cohort VCF (the bundle keeps this name whether or not an "
             "annotator ran; see vcf/README.md); empty string disables the VCF button",
    )
    args = parser.parse_args()

    context = build_context(
        multiqc_dir=args.multiqc_dir,
        cohort_report=args.cohort_report,
        sample_reports_dir=args.sample_reports_dir,
        cnv_sv_data_dir=args.cnv_sv_data_dir,
        multiqc_report_path=args.multiqc_report_path,
        pipeline_version=args.pipeline_version,
        snv_csv=args.snv_csv,
        mutations_csv=args.mutations_csv,
        cohort_vcf_link=args.cohort_vcf_link,
        output_dir=args.output.parent,
        joint_vcf=args.joint_vcf,
        prepared_vcf=args.prepared_vcf,
        pass_stats_files=args.pass_stats,
        contig_manifest=args.contig_manifest,
        gff3=args.gff3,
    )
    context = template_context(context, run=load_run_info(args.run_info), outdir=args.outdir,
                               report_dir=args.report_dir, qc_thresholds=load_qc_thresholds(args.qc_thresholds))

    # Template directory: explicit arg or relative to this script
    template_dir = args.templates_dir or (Path(__file__).parent / "templates")
    render(context, template_dir, args.output)


if __name__ == "__main__":
    main()