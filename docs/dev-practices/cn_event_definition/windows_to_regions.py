#!/usr/bin/env python
"""Where each old cohort window went under the changed regions: covered by a region, or dropped and why.

Research script for docs/dev-practices/cn_event_definition.md section 5.8. Nothing here is used by the
pipeline. Plain-text report on stdout.

Usage:
    python windows_to_regions.py --outdir <outdir> --parent <sample> --fai <ref.fa.fai> [--gff3 <gff3>]

<outdir> must still hold mutation_reports/data/cn_cohort_collapsed.csv (outputs before 2026-11-18). The
regions are built by bin/cn_changed_regions.py from the same outdir. A window is "changed" when some sample's
window log2 passes the index rule (< -0.4 or > +0.3); its class (evolved / parent / parent_only) is that of
compare_event_options.py. For a window no region covers, the reason is the first that applies:
  single_bin           the window is 1 bin: CNVKit never makes a 1-bin segment (min.width 2)
  no_changed_segment   no sample has a changed segment there in either file (the window's bins pass the rule,
                       the segments they sit in do not)
  other                anything else (listed in full)
bintest_in: how many samples have a .md.bintest.cns bin (CNVKit's per-bin significance test) in the window.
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--parent", required=True)
    ap.add_argument("--fai", required=True)
    ap.add_argument("--gff3")
    a = ap.parse_args()

    ctx = ceo.Ctx(a.outdir, a.parent, "index")
    if ctx.coll is None:
        sys.exit("this outdir has no cn_cohort_collapsed.csv")
    tmp = Path(tempfile.mkdtemp()) / "cn_changed_regions.csv"
    subprocess.run([sys.executable, str(BUILDER), "--cnvkit-dir", str(ctx.out / "variant_calling/cnvkit"),
                    "--fai", a.fai, "--csv", str(tmp)], check=True, stdout=subprocess.DEVNULL)
    regions = list(csv.DictReader(open(tmp)))
    print(f"outdir: {a.outdir}; parent: {a.parent}")
    print(f"regions CSV md5 {hashlib.md5(tmp.read_bytes()).hexdigest()}; windows CSV md5 "
          f"{hashlib.md5((ctx.out / 'mutation_reports/data/cn_cohort_collapsed.csv').read_bytes()).hexdigest()}")

    genes = []
    if a.gff3:
        with open(a.gff3) as fh:
            for line in fh:
                f = line.rstrip("\n").split("\t")
                if len(f) == 9 and f[2] == "gene":
                    name = next((x[5:] for x in f[8].split(";") if x.startswith("Name=")), "")
                    genes.append((f[0], int(f[3]) - 1, int(f[4]), name))

    df = ceo.summarise(ctx, "W", ceo.option_W(ctx), [])
    changed_segs = []
    for s in ctx.samples:
        for k in ("md.cns", "md.germline.call.cns"):
            changed_segs += ceo.segment_events(ctx, s, k)

    rows = []
    for _, w in df.iterrows():
        if w["class"] == "none":
            continue
        cov = [r for r in regions if r["chromosome"] == w.chromosome and int(r["start"]) < w.end
               and int(r["end"]) > w.start]
        if cov:
            fate = "in region " + ",".join(f"{r['chromosome']}:{r['start']}-{r['end']}" for r in cov)
        elif w.n_bins == 1:
            fate = "single_bin"
        elif not any(c == w.chromosome and st < w.end and en > w.start for c, st, en, _, _ in changed_segs):
            fate = "no_changed_segment"
        else:
            fate = "other"
        g = [x[3] for x in genes if x[0] == w.chromosome and x[1] < w.end and x[2] > w.start]
        bt = [s for s in ctx.samples if len(ctx.seg[s]["md.bintest.cns"].query(
            "chromosome == @w.chromosome and start < @w.end and end > @w.start"))]
        rows.append((w, fate, g, bt))

    print("\n## 1. Changed windows by class and fate (rows: class; columns: fate)")
    fates = ["in region", "single_bin", "no_changed_segment", "other"]
    print("class\twindows\t" + "\t".join(fates) + "\tdropped_with_a_bintest_bin")
    for cl in ("evolved", "parent", "parent_only"):
        sel = [r for r in rows if r[0]["class"] == cl]
        cnt = [sum(r[1].startswith(f) for r in sel) for f in fates]
        nbt = sum(bool(r[3]) for r in sel if not r[1].startswith("in region"))
        print(f"{cl}\t{len(sel)}\t" + "\t".join(map(str, cnt)) + f"\t{nbt}")

    print("\n## 2. Windows carried by the parent (class parent or parent_only), one per line")
    print("chromosome\tstart\tend\tbins\tclass\tfate\tbintest_in\t" + "\t".join(f"{s} fc" for s in ctx.samples)
          + "\tgenes")
    for w, fate, g, bt in rows:
        if w["class"] not in ("parent", "parent_only"):
            continue
        fc = "\t".join(f"{2 ** w[s]:.2f}" for s in ctx.samples)
        gl = " ".join(g) if len(g) <= 6 else f"{len(g)} genes"
        print(f"{w.chromosome}\t{w.start}\t{w.end}\t{w.n_bins}\t{w['class']}\t{fate}\t{len(bt)}\t{fc}\t{gl}")

    other = [r for r in rows if r[1] == "other"]
    if other:
        print("\n## 3. Windows with fate 'other'")
        for w, fate, g, bt in other:
            print(f"{w.chromosome}\t{w.start}\t{w.end}\t{w.n_bins}\t{w['class']}")


if __name__ == "__main__":
    sys.exit(main())
