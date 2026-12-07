#!/bin/bash
# Ottilie Benchmark - Full-depth pilot run (4 samples)
# Reference: S288C R64-1-1 (Ensembl) with locally built SnpEff R64-1-1.105 cache
# Samples: 1 parent (NODRUG-GM2) + 3 evolved (Doxorubicin16-R2b, Carmaphycin-R9-2, CBR110-15-R3a)
# Tools: the shared ottilie recipe (conf/test/ottilie_common.config) — snpeff, cnvkit, tiddit,
#        manta, haplotypecaller. Control-FREEC dropped 2026-08-26: Tier-2, not in the recipe the
#        Azure baselines were produced with, and 04_validate skips it.
#
# Each launch gets a DATED outdir + work dir. publishDir overwrites but never deletes, so reusing
# an outdir across pipeline versions silently mixes stale files into the result. No -resume for
# the same reason: a fresh run is the provenance. To resume a specific launch instead, pass its
# session id explicitly (`-resume <id>`, from .nextflow/history in the repo root) — a bare
# -resume picks up whatever ran last there, which is usually an unrelated test.
#
# Launch DETACHED (about 75 min on the dev VM; a dropped shell or Claude Code session SIGTERMs a child
# run, seen 2026-11-10): setsid nohup bash run_ottilie_pilot.sh > pilot.log 2>&1 < /dev/null & disown
# Recipe + how to resume a killed run with its session id: docs/usage/long_runs_detached.md
#
# Runs on any machine: nothing below names a path of the dev VM.
#   bash run_ottilie_pilot.sh                    # dev VM: data/ottilie/ of this checkout, profile azureD4as
#   PROFILE=docker EXTRA_CONFIG=/path/to/mymachine.config bash run_ottilie_pilot.sh   # another machine
#   bash run_ottilie_pilot.sh -resume <session id>   # further arguments go to nextflow as given
# Variables (all optional):
#   DATA          folder with samplesheet_pilot.csv and S288C_reference/   (default: <repo>/data/ottilie)
#   OUT_BASE      where the dated outdir and work dir are made            (default: <repo>)
#   PROFILE       nextflow -profile                                        (default: azureD4as,docker)
#   EXTRA_CONFIG  a resources file passed with -c. azureD4as is the dev VM's size (4 vCPU / 16 GB):
#                 elsewhere copy conf/mymachine.config, set your CPUs and memory, and use PROFILE=docker
# The data, without Azure access: download_test_data.sh (the full reference and its snpEff cache come in
# the test-data bundle), then 01_data_retrieval/fastq/download_pilot_fastq.sh (the four SRA runs and
# samplesheet_pilot.csv). The samplesheet holds absolute paths, so DATA must be where that script wrote.
#
# Previous run: 2026-07-10, session feea0f276c82158b2065aad5a6bac696 -> output_ottilie/
#               (its CRAMs were the source of test data v1; v2 is cut from the SRA FASTQs)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
pipeline_folder="$(cd "$SCRIPT_DIR/../../../.." && pwd)"
[[ -f "${pipeline_folder}/main.nf" ]] || { echo "ERROR: no main.nf in ${pipeline_folder}: run this script from inside a checkout of the pipeline." >&2; exit 1; }

DATA="${DATA:-${pipeline_folder}/data/ottilie}"
OUT_BASE="${OUT_BASE:-${pipeline_folder}}"
PROFILE="${PROFILE:-azureD4as,docker}"
EXTRA_CONFIG="${EXTRA_CONFIG:-}"

stamp="$(date +%Y-%m-%d)"
outdir="${OUT_BASE}/output_ottilie_pilot_${stamp}"
workdir="${OUT_BASE}/work_ottilie_pilot_${stamp}"

# Every input is checked before the launch: a missing one otherwise shows as a Nextflow error far from its cause.
ref="${DATA}/S288C_reference"
for f in "${DATA}/samplesheet_pilot.csv" "${ref}/S288C_R64.fa" "${ref}/S288C_R64.gff3" "${ref}/snpeff_cache"; do
    [[ -e "$f" ]] || { echo "ERROR: $f not found. Fetch the reference with 01_data_retrieval/release/download_test_data.sh and the reads with 01_data_retrieval/fastq/download_pilot_fastq.sh, or set DATA." >&2; exit 1; }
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
    -w "${workdir}" \
    --input "${DATA}/samplesheet_pilot.csv" \
    --outdir "${outdir}" \
    --genome null \
    --igenomes_ignore \
    --fasta "${ref}/S288C_R64.fa" \
    --skip_tools baserecalibrator \
    --tools snpeff,cnvkit,tiddit,manta,haplotypecaller \
    --split_fastq 0 \
    --joint_germline \
    --joint_manta \
    --save_mapped \
    --split_haplotypecaller_joint_vcf \
    --snpeff_db R64-1-1.105 \
    --snpeff_cache "${ref}/snpeff_cache" \
    --generate_reports \
    --report_gff3 "${ref}/S288C_R64.gff3" \
    "$@"

echo "Pilot outputs: ${outdir}"
