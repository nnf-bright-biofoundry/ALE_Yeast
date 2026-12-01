#!/usr/bin/env python
"""Score CNVKit runs at several bin sizes (from bin_size_test.sh) against what is known about the samples.

Research script for docs/dev-practices/cn_event_definition.md. Nothing here is used by the pipeline.
For each <root>/bin<size>/, the changed regions are built by the pipeline's bin/cn_changed_regions.py
(same rule as the report), then:
  noise     per sample, the robust spread of bin log2: median absolute difference of neighbouring bins
            / sqrt(2) * 1.4826 (a real change moves few neighbour pairs, so this reads the noise floor)
  known     the strain's deleted genes on the outdir's contigs (depth_check.py shows depth 0 over each, in
            every sample): per gene, the loss region that overlaps it in each sample, and its length.
            "found" = some loss region overlaps the gene; "clean" = one that is at most twice the gene's length
            (a region much longer than the gene is a merge with intact DNA, not the deletion)
  chr I     whether a gain region covers chr I in the evolved sample (the truth set's one CNV)
  other     every other region, shared by all samples or differing between them, with length and fold changes.
            A region that overlaps a known deletion is not listed here even when it is not "clean", so the line
            "rows that differ between samples" counts every region of the CSV with differs_between_samples = yes:
            that is what the report's *Differ between samples* filter would show
  Mito      the Mito bins that pass CNVKit's GC mask (in .md.cnr), of the bins in the targets, with their GC
  --outdir  the pipeline outdir the runs were made from: the bin5000 run's four files per sample are compared
            byte for byte with the pipeline's own

--cns-only scores rule A0 instead (cn_event_definition.md section 5.2): the regions are built from .md.cns alone,
by handing the builder .md.cns in place of .md.germline.call.cns.

Usage:
    python score_bin_sizes.py --root <out_root> --fai <ref.fa.fai> --gff3 <gff3> [--outdir <outdir>]
                              [--evolved <sample>] [--cns-only]
"""
import argparse
import csv
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from depth_check import ABC16, genes_from_gff3  # noqa: E402

BUILDER = HERE.parents[2] / "bin" / "cn_changed_regions.py"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--fai", required=True)
    ap.add_argument("--gff3", required=True)
    ap.add_argument("--outdir", help="pipeline outdir the runs were made from (identity check of bin5000)")
    ap.add_argument("--evolved", default="CBR110-15-R3a")
    ap.add_argument("--cns-only", action="store_true")
    a = ap.parse_args()

    contigs = [l.split("\t")[0] for l in open(a.fai)]
    genes = {n: g for n, g in genes_from_gff3(a.gff3, set(ABC16)).items() if g[0] in contigs}
    runs = sorted((int(p.name[3:]), p) for p in Path(a.root).glob("bin*") if p.name[3:].isdigit())
    print(f"rule: {'A0 (.md.cns only)' if a.cns_only else 'A+ (.md.cns and .md.germline.call.cns, as the pipeline)'}")
    print(f"runs: {Path(a.root).name}/bin<size>/ (a scratch directory, not kept: bin_size_test.sh rebuilds it from "
          f"the outdir's CRAMs); fai {Path(a.fai).name}, gff3 {Path(a.gff3).name}")
    print(f"known deletions on these contigs: {', '.join(sorted(genes))}")
    if a.outdir:
        files = [f for f in sorted(Path(a.root, "bin5000/variant_calling/cnvkit").glob("*/*"))
                 if f.name.endswith((".md.cnr", ".md.cns", ".md.bintest.cns", ".md.germline.call.cns"))]
        same = sum(Path(a.outdir, "variant_calling/cnvkit", f.parent.name, f.name).exists()
                   and f.read_bytes() == Path(a.outdir, "variant_calling/cnvkit", f.parent.name, f.name).read_bytes()
                   for f in files)
        print(f"outdir: {a.outdir}; bin5000 against its variant_calling/cnvkit: {same} of {len(files)} files "
              f"(.md.cnr, .md.cns, .md.bintest.cns, .md.germline.call.cns per sample) byte-identical")

    summary = []
    for size, p in runs:
        cdir = p / "variant_calling/cnvkit"
        samples = sorted(x.name for x in cdir.iterdir() if x.is_dir())
        tdir = Path(tempfile.mkdtemp())
        tmp = tdir / "r.csv"
        bdir = cdir
        if a.cns_only:
            bdir = tdir / "cnvkit"
            for s in samples:
                (bdir / s).mkdir(parents=True)
                for e in ("cnr", "cns", "bintest.cns"):
                    (bdir / s / f"{s}.md.{e}").symlink_to((cdir / s / f"{s}.md.{e}").resolve())
                (bdir / s / f"{s}.md.germline.call.cns").symlink_to((cdir / s / f"{s}.md.cns").resolve())
        subprocess.run([sys.executable, str(BUILDER), "--cnvkit-dir", str(bdir), "--fai", a.fai, "--csv", str(tmp)],
                       check=True, stdout=subprocess.DEVNULL)
        regs = list(csv.DictReader(open(tmp)))
        md5 = hashlib.md5(tmp.read_bytes()).hexdigest()[:8]
        shutil.rmtree(tdir)
        print(f"\n## bin {size} bp: {len(regs)} regions (regions CSV md5 {md5})")

        noise = {}
        for s in samples:
            c = pd.read_csv(cdir / s / f"{s}.md.cnr", sep="\t")
            c = c[c.chromosome != "Mito"]
            diffs = c.groupby("chromosome").log2.diff().dropna().abs()
            noise[s] = float(np.median(diffs) / np.sqrt(2) * 1.4826)
            nb = len(c)
        print("noise (robust SD of bin log2): " + ", ".join(f"{s} {v:.3f}" for s, v in noise.items())
              + f"; nuclear bins per sample {nb}")
        s0 = samples[0]
        ref = pd.read_csv(cdir / s0 / "reference.cnn", sep="\t")
        kept = pd.read_csv(cdir / s0 / f"{s0}.md.cnr", sep="\t").query("chromosome == 'Mito'")
        n_mito = sum(l.startswith("Mito\t") for l in open(cdir / s0 / "targets.target.bed"))
        gc = ref.set_index(["chromosome", "start"]).gc
        print(f"Mito bins kept (GC mask): {len(kept)} of {n_mito}"
              + "".join(f"; Mito:{r.start}-{r.end} GC {gc[('Mito', r.start)]:.3f}" for r in kept.itertuples()))

        print("known deletion\tgene bp\t" + "\t".join(f"{s} loss region (bp)" for s in samples))
        found = {s: 0 for s in samples}
        clean = {s: 0 for s in samples}
        used = set()
        for n, (c, st, en) in sorted(genes.items()):
            cells = []
            for s in samples:
                hit = [r for r in regs if r["chromosome"] == c and r["direction"] == "loss"
                       and int(r["start"]) < en and int(r["end"]) > st and r[f"{s}_call"] == "loss"]
                for r in hit:
                    used.add((r["chromosome"], r["start"], r["end"], r["direction"]))
                if hit:
                    found[s] += 1
                    clean[s] += any(int(r["end"]) - int(r["start"]) <= 2 * (en - st) for r in hit)
                    cells.append(", ".join(f"{int(r['end']) - int(r['start'])} fc {float(r[f'{s}_fold_change']):.2f}"
                                           for r in hit))
                else:
                    cells.append("-")
            print(f"{n}\t{en - st}\t" + "\t".join(cells))

        chr1 = [r for r in regs if r["chromosome"] == "I" and r["direction"] == "gain"
                and r.get(f"{a.evolved}_call") == "gain"]
        for r in chr1:
            used.add((r["chromosome"], r["start"], r["end"], r["direction"]))
        cov = sum(int(r["end"]) - int(r["start"]) for r in chr1)
        print(f"chr I gain in {a.evolved}: {len(chr1)} region(s) covering {cov} bp of 230218"
              + "".join(f"; {r['start']}-{r['end']} fc {float(r[f'{a.evolved}_fold_change']):.2f}" for r in chr1))

        other = [r for r in regs if (r["chromosome"], r["start"], r["end"], r["direction"]) not in used]
        shared = [r for r in other if r["differs_between_samples"] != "yes"]
        differ = [r for r in other if r["differs_between_samples"] == "yes"]
        alld = [r for r in regs if r["differs_between_samples"] == "yes"]
        key = lambda r: (r["chromosome"], r["start"], r["end"], r["direction"])  # noqa: E731
        d_chr1 = sum(r in chr1 for r in alld)
        print(f"rows that differ between samples (all regions): {len(alld)} = {d_chr1} chr I gain + "
              f"{len(alld) - d_chr1 - len(differ)} overlapping a known deletion + {len(differ)} other"
              + "".join(f"; {r['chromosome']}:{r['start']}-{r['end']} {r['direction']}" for r in alld
                        if key(r) in used and r not in chr1))
        print(f"other regions: {len(other)} ({len(shared)} shared by every sample, {len(differ)} differ)")
        for r in other:
            # a sample has no value where none of its bins lies in the region (CNVKit dropped them: seen at 100 bp)
            fc = " ".join(f"{s} " + (f"{float(r[f'{s}_fold_change']):.2f}" if r[f'{s}_fold_change'] else "no bins")
                          + f"/{r[f'{s}_call']}" for s in samples)
            print(f"  {r['chromosome']}:{r['start']}-{r['end']}\t{int(r['end']) - int(r['start'])} bp\t"
                  f"{r['direction']}\t{'differs' if r['differs_between_samples'] == 'yes' else 'shared'}\t{fc}")
        summary.append((size, noise, found, clean, len(chr1), cov, len(shared), len(differ), len(alld)))

    print("\n## Summary")
    print("bin bp\t" + "\t".join(f"noise {s}" for s in samples) + "\t"
          + "\t".join(f"known found/clean {s}" for s in samples) + "\tchr I regions\tchr I bp\tother shared\tother differ\tall rows that differ")
    for size, noise, found, clean, n1, cov, sh, di, ad in summary:
        print(f"{size}\t" + "\t".join(f"{noise[s]:.3f}" for s in samples) + "\t"
              + "\t".join(f"{found[s]}/{clean[s]} of {len(genes)}" for s in samples) + f"\t{n1}\t{cov}\t{sh}\t{di}\t{ad}")


if __name__ == "__main__":
    sys.exit(main())
