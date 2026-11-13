#!/usr/bin/env bash
# Measurement, not pipeline code: what does snpEff 5.1 write on the SVDB-merged cohort SV VCF?
# Runs the pipeline's own snpEff image and arguments (conf/modules/annotate.config: -nodownload -canon -v)
# on the cohort VCFs of a finished run, then summarises with summarise_sv_ann.py.
#
# Usage: run_snpeff_on_cohort_sv.sh <outdir of a finished run> <snpeff_cache dir> <snpeff_db> <result dir>
# Example (the 4-sample pilot of 2026-09-09, pre-built reference files):
#   run_snpeff_on_cohort_sv.sh /…/output_ottilie_pilot_2026-09-09 \
#       /…/data/ottilie/S288C_reference/snpeff_cache R64-1-1.105 /tmp/sv_ann
set -euo pipefail
OUT=$(realpath "$1"); CACHE=$(realpath "$2"); DB=$3; RES=$4
IMG=quay.io/biocontainers/snpeff:5.1--hdfd78af_2
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$RES"; RES=$(realpath "$RES")

for name in sv_cohort_merged_union sv_cohort_merged_union_pass; do
    in=$OUT/mutation_reports/data/$name.vcf.gz
    start=$(date +%s)
    docker run --rm -u "$(id -u):$(id -g)" -v "$CACHE":/cache:ro -v "$(dirname "$in")":/in:ro -v "$RES":/res -w /res \
        "$IMG" snpEff -Xmx4g "$DB" -nodownload -canon -v -csvStats "/res/$name.csv" -dataDir /cache \
        "/in/$name.vcf.gz" > "$RES/$name.ann.vcf" 2> "$RES/$name.snpeff.log"
    echo "$name: $(( $(date +%s) - start )) s, $(stat -c %s "$RES/$name.ann.vcf") bytes annotated, $(zcat "$in" | wc -c) bytes in" \
        | tee -a "$RES/timing.txt"
done

python "$HERE/summarise_sv_ann.py" "$OUT" "$RES" | tee "$RES/summary.txt"
