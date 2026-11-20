#!/usr/bin/env bash
# CNVKit at several bin sizes on one outdir's CRAMs, laid out like the pipeline's variant_calling/cnvkit/.
#
# Research script for docs/dev-practices/cn_event_definition.md. Nothing here is used by the pipeline.
# Runs the pipeline's own CNVKit container and the two commands the pipeline runs per sample
# (CNVKIT_BATCH: batch --method wgs with an empty --normal, so a flat reference; CNVKIT_CALL: call --filter ci),
# adding only --target-avg-size. Score the result with score_bin_sizes.py.
#
# Usage: bin_size_test.sh <outdir> <fasta> <out_root> <size> [<size> ...]
#   writes <out_root>/bin<size>/variant_calling/cnvkit/<sample>/<sample>.md.{cnr,cns,bintest.cns,germline.call.cns}
#   The targets BED is every contig of the .fai end to end (what the pipeline hands CNVKit).
set -euo pipefail
outdir=$(readlink -f "$1"); fasta=$(readlink -f "$2"); root=$(readlink -m "$3"); shift 3
img=quay.io/biocontainers/mulled-v2-780d630a9bb6a0ff2e7b6f730906fd703e40e98f:c94363856059151a2974dc501fb07a0360cc60a3-0
mkdir -p "$root/bam"
awk -v OFS='\t' '{print $1, 0, $2}' "$fasta.fai" > "$root/targets.bed"
run() { docker run --rm -u "$(id -u):$(id -g)" -e MPLCONFIGDIR=/tmp -v "$outdir:$outdir:ro" \
          -v "$(dirname "$fasta"):$(dirname "$fasta"):ro" -v "$root:$root" -w "$root" "$img" bash -c "$1"; }
for cram in "$outdir"/preprocessing/markduplicates/*/*.md.cram; do
    s=$(basename "$cram" .md.cram)
    [ -s "$root/bam/$s.md.bam.bai" ] || run "samtools view -T $fasta $cram -@ 4 -o bam/$s.md.bam && samtools index bam/$s.md.bam"
done
for size in "$@"; do
    for bam in "$root"/bam/*.md.bam; do
        s=$(basename "$bam" .md.bam); d=bin$size/variant_calling/cnvkit/$s
        [ -s "$root/$d/$s.md.germline.call.cns" ] && continue
        mkdir -p "$root/$d"
        run "cnvkit.py batch bam/$s.md.bam --normal --fasta $fasta --targets targets.bed --processes 4 \
               --method wgs --target-avg-size $size -d $d > $d/batch.log 2>&1 \
             && cnvkit.py call $d/$s.md.cns --filter ci -o $d/$s.md.germline.call.cns"
        echo "bin $size $s: $(grep -m1 'Summary' "$root/$d/batch.log")"
    done
done
