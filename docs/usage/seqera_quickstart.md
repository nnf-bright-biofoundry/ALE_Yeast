# Run yAMP on your own Seqera workspace

This page takes a Seqera Platform workspace that has never seen yAMP to a complete run on the
public test data (2 yeast samples, 5 contigs, 267 MB of reads). Nothing of ours is needed: the
repository is public, the containers are public, and the test data is read over https without
credentials.

**Status (2026-12-17):** the entry file below is checked on every pull request (in step with the
pipeline, nothing private in it, every input URL answers). Imported with the command below and
launched once on an Azure Batch compute environment, it ran to the end: 162 tasks, 25 minutes.
Not tried yet: another cloud, and the browser route.

## What you need

- A workspace with a compute environment that runs Docker containers. Tasks ask for up to 4 CPUs
  and 28 GB of memory (a 32 GB node).
- A folder in your own cloud storage for the results (`outdir`).
- No GitHub credential and no storage credential for the inputs.

On **Azure Batch**, read these two before the first run:

- Create the compute environment with separate head and worker pools and an enlarged worker boot
  disk. On a single pool the head job can die near the end of the run, with no failed task.
- Write paths as `az://<container>/…`, never `az://<account>.<container>/…`.

Detail: [`azure_batch_execution.md`](../dev-practices/azure_batch_execution.md).

## Why not just register the GitHub link

An entry made from the bare link stops at start-up or opens an empty form, for three reasons:

| Missing | Effect |
|---|---|
| The engine version, Nextflow 25.10.4 | Platform's default engine is newer and cannot read this pipeline's configuration |
| The profiles `docker,ottilie_test_ci` | No container engine and no inputs |
| The parameters | The launch form does not show what a profile sets, so `input` looks empty |

[`deploy/seqera-public/yAMP-test-data.entry.json`](../../deploy/seqera-public/yAMP-test-data.entry.json)
carries the three, pinned to the latest release, and nothing that belongs to one workspace.

## With the `tw` command line

```bash
curl -sLO https://raw.githubusercontent.com/nnf-bright-biofoundry/ALE_Yeast/main/deploy/seqera-public/yAMP-test-data.entry.json
tw pipelines import -n yAMP-test-data -w <organisation>/<workspace> -c <compute environment> yAMP-test-data.entry.json
```

Open the entry in the Launchpad, fill in `outdir` (the form asks for it) and launch.

## In the browser

*Launchpad* → *Add pipeline*, then:

| Field | Value |
|---|---|
| Pipeline to launch | `https://github.com/nnf-bright-biofoundry/ALE_Yeast` |
| Revision | the `revision` of the entry file (the latest release tag) |
| Config profiles | `docker`, `ottilie_test_ci` |
| Pipeline parameters | the `paramsText` of the entry file, plus your `outdir` |
| Pre-run script | `export NXF_VER=25.10.4` |

## What a good run looks like

162 tasks and about 25 minutes on 4-CPU nodes. In `outdir`:

- `mutation_reports/index.html`: the report. Its *Mutations* table holds the 4 known SNVs of the
  evolved sample and the duplication on chromosome I.
- `multiqc/`: three reports, the first of them ready a few minutes into the run.
- `reference/S288C_R64_test/`: the FASTA, snpEff database and gene track built from the GenBank file.

## Your own data

Replace `input` (a sample sheet, [`input_samplesheet.md`](input_samplesheet.md)) and `genbank`
([`prepare_reference.md`](prepare_reference.md)) in the form, and remove the profile
`ottilie_test_ci` from the entry, keeping `docker`. The other parameters of the entry are the
recipe and stay. To look at read quality before the long part of the run, tick `qc_only`
([`qc_first_run.md`](qc_first_run.md)).

## When it does not work

| What you see | Cause |
|---|---|
| The run stops at start-up, before any task, with a configuration error | The engine pin is missing: the entry was made from the bare link |
| `Status code 400, InvalidResourceName` at start-up | An Azure path with the account in front of the container |
| A run that sits at `RUNNING` with the task counter still | A task is pulling a large container image. Wait before cancelling |
