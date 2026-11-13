#!/usr/bin/env bash
# Measurement, not pipeline code: does CNVKit name bins from a GFF3 (`--annotate`), and what does
# `genemetrics` then write? The run's own bins are re-annotated and the gene column is put into the
# run's .cnr files (same bins, same order), which is what `batch --annotate` would have produced.
#
# Usage: try_cnvkit_annotate.sh <outdir of a finished run> <GFF3> <result dir>
set -euo pipefail
OUT=$(realpath "$1"); GFF=$(realpath "$2"); RES=$3
IMG=quay.io/biocontainers/cnvkit:0.9.10--pyhdfd78af_0
mkdir -p "$RES"; RES=$(realpath "$RES")
run() { docker run --rm -u "$(id -u):$(id -g)" -v "$OUT":/out:ro -v "$GFF":/genes.gff3:ro -v "$RES":/res -w /res "$IMG" "$@"; }

first=$(ls -d "$OUT"/variant_calling/cnvkit/*/ | head -1)
bed=$(basename "$(ls "$first"/*.target.bed)")
run cnvkit.py target "/out/variant_calling/cnvkit/$(basename "$first")/$bed" --annotate /genes.gff3 -o /res/target.annotated.bed \
    2> "$RES/target.log"
echo "bins: $(wc -l < "$RES/target.annotated.bed"); bins with a name: $(awk -F'\t' '$4!="-"' "$RES/target.annotated.bed" | wc -l)"
echo "longest name field: $(awk -F'\t' '{print length($4)}' "$RES/target.annotated.bed" | sort -n | tail -1) characters"
echo "first named bins:"; awk -F'\t' '$4!="-" && n<5 {print substr($0,1,200); n++}' "$RES/target.annotated.bed"

for d in "$OUT"/variant_calling/cnvkit/*/; do
    s=$(basename "$d"); cnr=$(ls "$d"/*.cnr); cns=$(ls "$d"/*.md.cns)
    # put the annotated names into the run's .cnr (key: chromosome, start, end)
    awk -F'\t' -v OFS='\t' 'NR==FNR{g[$1":"$2":"$3]=$4; next} FNR==1{print; next} {k=$1":"$2":"$3; if(k in g) $4=g[k]; print}' \
        "$RES/target.annotated.bed" "$cnr" > "$RES/$s.cnr"
    run cnvkit.py genemetrics "/res/$s.cnr" -o "/res/$s.genemetrics.bins.tsv" 2>> "$RES/genemetrics.log"
    run cnvkit.py genemetrics "/res/$s.cnr" -s "/out/variant_calling/cnvkit/$s/$(basename "$cns")" \
        -o "/res/$s.genemetrics.segments.tsv" 2>> "$RES/genemetrics.log"
    echo "$s: genemetrics rows without -s: $(( $(wc -l < "$RES/$s.genemetrics.bins.tsv") - 1 )), with -s: $(( $(wc -l < "$RES/$s.genemetrics.segments.tsv") - 1 ))"
done
echo "header and first rows (last sample, without -s):"; head -4 "$RES/$s.genemetrics.bins.tsv"
