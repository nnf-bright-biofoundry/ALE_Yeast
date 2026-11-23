#!/usr/bin/env python
"""Benchmark the pipeline's changed regions against options A+ and A0 of compare_event_options.py.

Research script for docs/dev-practices/cn_event_definition.md section 5.2. Nothing here is used by the
pipeline. Plain-text report on stdout.

Usage:
    python benchmark_regions.py --outdir <outdir> --parent <sample> --fai <ref.fa.fai> [--regions <csv>]

Without --regions, bin/cn_changed_regions.py is run on <outdir>/variant_calling/cnvkit into a temporary
file. The A+ and A0 rows come from compare_event_options.py (same folder) on the same outdir.

  1. Builder rows against A+: matched on chromosome, start, end and direction; for matched rows, the
     largest |log2| difference per sample (the builder averages .md.cnr bins, the research script the
     4-decimal cn_cohort_full.csv, so differences up to ~1e-4 are rounding). Since 2026-11-23 the builder
     joins a sample's own segments and then cuts the rows at every sample's ends, so that rows do not
     overlap (section 5.10 of the note): an A+ row, joined over all samples, can come out as several
     builder rows. Each unmatched A+ row is listed with the builder rows inside it and whether they
     cover it end to end; a builder row inside no A+ row is listed on its own.
  2. Builder rows against A0: every row present in one and not the other.
  3. The builder's rows as written (per-sample fold change, call, interval).
"""
import argparse
import csv
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare_event_options as ceo  # noqa: E402

BUILDER = HERE.parents[2] / "bin" / "cn_changed_regions.py"


def key(chrom, start, end, d):
    return (str(chrom), int(start), int(end), d)


def research_rows(ctx, files):
    rows = {}
    for r in ceo.option_A(ctx, files):
        rows[key(r["chromosome"], r["start"], r["end"], "gain" if r["dir"] > 0 else "loss")] = r
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--parent", required=True)
    ap.add_argument("--fai", required=True)
    ap.add_argument("--regions")
    a = ap.parse_args()

    cnvkit = Path(a.outdir) / "variant_calling/cnvkit"
    if a.regions:
        regions = Path(a.regions)
    else:
        regions = Path(tempfile.mkdtemp()) / "cn_changed_regions.csv"
        subprocess.run([sys.executable, str(BUILDER), "--cnvkit-dir", str(cnvkit), "--fai", a.fai,
                        "--csv", str(regions)], check=True, stdout=subprocess.DEVNULL)
    built = list(csv.DictReader(open(regions)))
    h = hashlib.md5(BUILDER.read_bytes())
    print(f"outdir: {a.outdir}")
    print(f"builder: bin/cn_changed_regions.py md5 {h.hexdigest()}; regions CSV md5 "
          f"{hashlib.md5(regions.read_bytes()).hexdigest()}")

    ctx = ceo.Ctx(a.outdir, a.parent, "index")
    b = {key(r["chromosome"], r["start"], r["end"], r["direction"]): r for r in built}
    ap_rows = research_rows(ctx, ("md.germline.call.cns", "md.cns"))
    a0_rows = research_rows(ctx, "md.cns")

    print(f"\n## 1. Builder ({len(b)} rows) against A+ ({len(ap_rows)} rows)")
    only_b, only_ap = sorted(set(b) - set(ap_rows)), sorted(set(ap_rows) - set(b))
    print(f"matched {len(set(b) & set(ap_rows))}; builder only {only_b or 'none'}; A+ only {only_ap or 'none'}")
    left = set(only_b)
    for k in only_ap:
        parts = [x for x in only_b if x[0] == k[0] and k[1] <= x[1] and x[2] <= k[2]]
        left -= set(parts)
        whole = bool(parts) and parts[0][1] == k[1] and parts[-1][2] == k[2] and all(
            x[2] == y[1] for x, y in zip(parts, parts[1:]))
        print(f"A+ row {k[0]}:{k[1]}-{k[2]} {k[3]} = {len(parts)} builder rows, "
              f"{'covering it end to end' if whole else 'NOT covering it end to end'}: "
              + ", ".join(f"{x[1]}-{x[2]} {x[3]}" for x in parts))
    print(f"builder rows inside no A+ row: {sorted(left) or 'none'}")
    print("sample\tlargest |log2 builder - log2 A+| over matched rows")
    for s in ctx.samples:
        diffs = [abs(float(b[k][f"{s}_log2"]) - ap_rows[k][s]) for k in set(b) & set(ap_rows)]
        print(f"{s}\t{max(diffs) if diffs else float('nan'):.5f}")

    print(f"\n## 2. Builder ({len(b)} rows) against A0 ({len(a0_rows)} rows): rows in one only")
    print("in\tchromosome\tstart\tend\tdirection\tbins\tsource")
    for k in sorted(set(b) - set(a0_rows)):
        print(f"builder\t{k[0]}\t{k[1]}\t{k[2]}\t{k[3]}\t{b[k]['bins']}\t{b[k]['source']}")
    for k in sorted(set(a0_rows) - set(b)):
        r = a0_rows[k]
        print(f"A0\t{k[0]}\t{k[1]}\t{k[2]}\t{k[3]}\t{r['n_bins']}\t{r['source']}")

    print("\n## 3. Builder rows")
    print("chromosome\tstart\tend\tbins\tdirection\tsamples_called\tdiffers\t"
          + "\t".join(f"{s} fc/call/ci" for s in ctx.samples))
    for r in built:
        cells = []
        for s in ctx.samples:
            ci = f"{r[f'{s}_ci_lo']}..{r[f'{s}_ci_hi']}" if r[f"{s}_ci_lo"] else "-"
            cells.append(f"{r[f'{s}_fold_change']}/{r[f'{s}_call']}/{ci}")
        print(f"{r['chromosome']}\t{r['start']}\t{r['end']}\t{r['bins']}\t{r['direction']}\t"
              f"{r['samples_called']}\t{r['differs_between_samples']}\t" + "\t".join(cells))


if __name__ == "__main__":
    sys.exit(main())
