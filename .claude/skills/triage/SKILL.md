---
name: triage
description: First response to a pipeline run, test, commit or push that failed, stalled or looks wrong in this repo (local, nf-test, Azure Batch, Seqera Platform). Matches the symptom against the incidents already diagnosed here and gives the first check to run, before any new theory is formed. Use when a run sits still, ends with errors, a task exits 1 with nothing in stderr, Platform shows UNKNOWN, a start-up error makes no sense, or a report value looks wrong.
---

# Triage: match the symptom before forming a theory

Most failures in this repo have happened before, and several of them print a message that points
away from the cause. Work in this order.

1. **Keep the evidence.** Copy `.nextflow.log` and the trace file before a rerun overwrites them.
   For a Platform run, note the run id and the outdir.
2. **Take no irreversible step yet**: no cancel, no delete of a work dir, no `-resume` without a
   session id.
3. **Find the symptom below** and run its first check. Say in the reply which row matched and what
   the check returned.
4. **No row matches**: read the first error in `.nextflow.log` (not the last line on the console),
   then `docs/dev-practices/troubleshooting.md`. Label what you conclude as measured, inferred or
   assumed.
5. **A new cause, once confirmed, becomes a row here** and a section in the doc it belongs to, in
   the same commit as the fix.

## Local runs and nf-test

| Symptom | Cause seen here | First check | Detail |
|---|---|---|---|
| Tasks queued, none running, no error | The local scheduler's CPU or memory budget cannot fit a queued task | `executor { cpus }` against the per-task cap in the resource config in use | `docs/usage/nextflow_local_executor_deadlock.md` |
| `Pipeline completed with errors`, zero failed tasks | The session that launched the run ended and sent SIGTERM | `grep -n SIGTERM .nextflow.log`; resume with the explicit session id, same outdir and work dir | `docs/usage/long_runs_detached.md` |
| Every containerised nf-test task exits 1 in seconds, `.command.err` empty | The test ran without `-c tests/nf-test-ottilie.config`, so without Docker | Look for a docker line in `.command.run` | `troubleshooting.md`, last section |
| `nextflow.config` does not parse | Nextflow 26.x | `nextflow -version`; run with `NXF_VER=25.10.4` | `ale_sarek_upgrade_runbook.md` |
| "sample-sheet only contains normal/tumor-samples" | A misdirection: an earlier abort left a dangling `ifEmpty`. Often an optional file param given as `null` or a placeholder name instead of `[]` | The first ERROR in `.nextflow.log` | `troubleshooting.md`, first section |
| A join error around BaseRecalibrator | `skip_tools = 'baserecalibrator'` was dropped. No known-sites file exists for the custom genome | `nextflow config` for `skip_tools` | `haplotypecaller_workflow_analysis.md` §4 |
| `-resume` reruns everything or continues another run | Bare `-resume` took the last entry of `.nextflow/history`, or `workDir` changed | `nextflow log`; pass the session id | `CLAUDE.md`, Azure rules |
| A `--qc_only` run starts alignment or later processes, or a full run stops after QC | Something downstream of the gate fires on empty input (`toList`, `ifEmpty`, a value channel, a plain file) | `tests/qc_gate.sh a` | `SAREK_MODIFICATIONS.md`, `workflows/sarek/main.nf` |
| `Unknown method invocation … on _parse_closureN` | A closure in a config file | | `troubleshooting.md` |
| Manta: `Too many open files` | A large experiment group | | `troubleshooting.md` |
| `the tag "FT" is not defined in the VCF header` when splitting a joint VCF | | | `troubleshooting.md` |
| VCFtools: polyploidy error, or exit 139 on the joint VCF | Known limits, already skipped by `ext.when` | The `ext.when` in `conf/modules/modules.config` | `CLAUDE.md`, VCFtools |

## Azure Batch and Seqera Platform

| Symptom | Cause seen here | First check | Detail |
|---|---|---|---|
| Stops at start-up: `Status code 400, InvalidResourceName` | A path written `az://<account>.<container>/…` | `grep 'az://' ` in the params sent | `azure_batch_execution.md` §19 |
| Stops at start-up with `fasta` next to `genbank` | The Launchpad params box is older than the profile | `14_register_pipeline.sh` (its drift guard), then `--update` | `genbank_reference_input.md` |
| A Batch task exits 1, stderr empty | `workDir` is in another container than the inputs: the delegated SAS covers one container | The container of `workDir` against the container of each input | `azure_batch_execution.md`, orientation |
| `RUNNING`, task counter stopped, nothing failing | A task is still pulling a large image | The task dir has no `.command.log`; measure the registry's blob speed. Do not cancel on an inference | `azure_batch_execution.md` §18 |
| Platform shows `UNKNOWN` | Platform lost the head job's events. The run may be finishing | Head job `stdout.txt` and the outdir (commands in `16_watch_run.sh`); then the head pool for a hung node | `azure_batch_execution.md` §15 |
| Head job dies near the end, zero failed tasks | The node's OS disk filled with images on a single-pool compute environment | The compute environment: dual pool and enlarged worker boot disk | `azure_batch_execution.md` §9, §10 |
| A scripted launch stops after read QC | Intended: the entry's box carries `qc_only: true` | `--set qc_only=false`, or `--resume` | `docs/usage/qc_first_run.md` |
| A launch ran other code than expected | Without `--version` the default is the latest release, not `main` | `15_launch_run.sh --version yAMP-main` | `azure_batch_execution.md` §14.1 |
| `az` login expired in the middle of a comparison | The tenant's 14-day sign-in policy | `17_download_outdir.sh` uses the service principal | its header |
| `azcopy` fails on a file over 50 GB | MSAL lock contention | `az storage blob upload --max-connections 1 --auth-mode login` | `docs/usage/azure_blob_large_file_upload.md` |

## Results that look wrong

| Symptom | Cause seen here | First check | Detail |
|---|---|---|---|
| A PASS row carried by some samples, `AD 0,0` in every other | A cassette junction HaplotypeCaller assembled in one sample, not a mutation | The row's `AD` per sample | `CHANGELOG.md`, 2026-10-07 |
| The mitochondrial contig is missing from CNVKit output | `cnvkit.py fix` drops bins outside 0.30 to 0.70 GC | Read Mito from `contig_copy_number.csv` | `cnvkit_gc_bin_mask.md` |
| CNVKit `cn` is 2 for a haploid sample | The integer scale always has 2 as baseline | Use `fold_change` or `log2` | `cnvkit_ploidy_behavior.md` |
| Two runs of the same input give igv-report HTML of different size | The gzip of `sessionDictionary` is not deterministic | Compare `grep -o 'const tableJson = .*' report.html` | |
| `versions.yml` differs from a baseline in one line | The manifest name, version or commit suffix moved | The status notes under *Pipeline Identity* in `CLAUDE.md` | `output_comparison.md` §2.10 |
| A gene name that belongs to another gene | snpEff printing `/gene_synonym` (fixed 2026-11-17) | The reference was built before that date | `genbank_reference_input.md` §4b |

## Commit and push

| Symptom | Cause seen here | First check |
|---|---|---|
| The commit gate reports every trailer missing on a valid message | `-F` was given a `$VAR` path | Pass a literal absolute path |
| The gate asks for a `.snap` or a trailer | The staged paths can change outputs | `CLAUDE.md`, *What counts as validated* |
| `DRIFT: <file>: <fix>` | A doc that copies the tree is behind it | Apply the fix the line names, stage it |
| `git push`: "Could not read from remote repository" | No forwarded SSH agent in this shell | HTTPS with the `gh` credential helper (`.claude/rules/commits.md`) |
