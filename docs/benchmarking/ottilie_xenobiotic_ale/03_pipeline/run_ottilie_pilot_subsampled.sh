#!/bin/bash
# Ottilie Benchmark - Subsampled validation run (4 samples, ~16x coverage)
# Purpose: Verify reference genome, SnpEff cache, and pipeline configuration
# Status: COMPLETED SUCCESSFULLY - all 4 samples pass (a record of mid-2026; `controlfreec` is still in
#         --tools as it was then, and has run nothing on an all-germline samplesheet since 2026-09-09)
# Subsampled with: seqtk sample -s42 <fastq> 1000000 (1M read pairs per sample)
# Output: output_ottilie_sub/
#
# Runs on any machine: nothing below names a path of the dev VM (same variables as run_ottilie_pilot.sh).
#   bash run_ottilie_pilot_subsampled.sh                 # dev VM: data/ottilie/ of this checkout, profile azureD4as
#   PROFILE=docker EXTRA_CONFIG=/path/to/mymachine.config bash run_ottilie_pilot_subsampled.sh   # another machine
# Variables (all optional):
#   DATA          folder with samplesheet_pilot_subsampled.csv and S288C_reference/   (default: <repo>/data/ottilie)
#   OUT_BASE      where output_ottilie_sub/ and work_ottilie_sub/ are made            (default: <repo>)
#   PROFILE       nextflow -profile                                                   (default: azureD4as,docker)
#   EXTRA_CONFIG  a resources file passed with -c. azureD4as is the dev VM's size (4 vCPU / 16 GB):
#                 elsewhere copy conf/mymachine.config, set your CPUs and memory, and use PROFILE=docker
# The data on another machine: the reference from download_test_data.sh, the reads from
# download_pilot_fastq.sh, then 01_data_retrieval/fastq/subsample_fastq.sh. NO SCRIPT WRITES
# samplesheet_pilot_subsampled.csv: copy samplesheet_pilot.csv and point its FASTQ columns at the subsampled
# files (absolute paths). The subsampled reads are not published anywhere.
# Unlike the pilot launcher this one keeps a fixed outdir and a bare -resume: it resumes whatever ran last in
# OUT_BASE, so run nothing else from that folder in between, or pass `-resume <session id>` as an argument.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
pipeline_folder="$(cd "$SCRIPT_DIR/../../../.." && pwd)"
[[ -f "${pipeline_folder}/main.nf" ]] || { echo "ERROR: no main.nf in ${pipeline_folder}: run this script from inside a checkout of the pipeline." >&2; exit 1; }

DATA="${DATA:-${pipeline_folder}/data/ottilie}"
OUT_BASE="${OUT_BASE:-${pipeline_folder}}"
PROFILE="${PROFILE:-azureD4as,docker}"
EXTRA_CONFIG="${EXTRA_CONFIG:-}"

# Every input is checked before the launch: a missing one otherwise shows as a Nextflow error far from its cause.
ref="${DATA}/S288C_reference"
for f in "${DATA}/samplesheet_pilot_subsampled.csv" "${ref}/S288C_R64.fa" "${ref}/snpeff_cache"; do
    [[ -e "$f" ]] || { echo "ERROR: $f not found. See the header of this script for where the data comes from (the samplesheet is written by hand), or set DATA." >&2; exit 1; }
done
config_args=()
if [[ -n "$EXTRA_CONFIG" ]]; then
    [[ -f "$EXTRA_CONFIG" ]] || { echo "ERROR: EXTRA_CONFIG=$EXTRA_CONFIG is not a file." >&2; exit 1; }
    config_args=(-c "$(cd "$(dirname "$EXTRA_CONFIG")" && pwd)/$(basename "$EXTRA_CONFIG")")
fi

# nextflow from the shell that launched the script; if there is none, the nf-env conda environment by name.
if ! command -v nextflow >/dev/null; then
    command -v conda >/dev/null && eval "$(conda shell.bash hook 2>/dev/null)" && conda activate nf-env || true
    command -v nextflow >/dev/null || { echo "ERROR: nextflow not found. Run 'conda activate nf-env' first (environment.yml)." >&2; exit 1; }
fi
# Pin the Nextflow runtime: 25.10.x is the validated line; 26.x can't parse this config.
export NXF_VER="${NXF_VER:-25.10.4}"

mkdir -p "${OUT_BASE}"
cd "${OUT_BASE}"   # .nextflow/history and .nextflow.log live here

nextflow run "${pipeline_folder}/main.nf" \
    -profile "${PROFILE}" \
    "${config_args[@]}" \
    -w "${OUT_BASE}/work_ottilie_sub" \
    --input "${DATA}/samplesheet_pilot_subsampled.csv" \
    --outdir "${OUT_BASE}/output_ottilie_sub" \
    --genome null \
    --igenomes_ignore \
    --fasta "${ref}/S288C_R64.fa" \
    --skip_tools baserecalibrator \
    --tools snpeff,cnvkit,tiddit,manta,controlfreec,haplotypecaller \
    --split_fastq 0 \
    --joint_germline \
    --save_mapped \
    --split_haplotypecaller_joint_vcf \
    --snpeff_db R64-1-1.105 \
    --snpeff_cache "${ref}/snpeff_cache" \
    -resume \
    "$@"
