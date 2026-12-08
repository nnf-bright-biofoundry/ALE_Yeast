# Test data: the two public sets and how to get them

Two datasets come with the pipeline. Both are public and neither needs an Azure login or any other credential.
This page is the entry point: what each set is for, the commands, and where the detail lives.

| | 2-sample test set | 4-sample pilot |
|---|---|---|
| Use it to | check that the pipeline runs on your machine and gives the expected output | look at the mutation report on real data; judge a caller, a filter or a threshold |
| Samples | the parent `NODRUG-GM2` and one evolved clone, `CBR110-15-R3a` | the same two, plus `Doxorubicin16-R2b` and `Carmaphycin-R9-2` |
| Reads | a seeded 0.67 of the read pairs, on chromosomes I, IV, VII, XV and Mito (about 30x and 60x) | as sequenced, all chromosomes (53x to 213x) |
| Known mutations | 4 SNVs and a duplication of chromosome I | 43 published events: 42 SNVs / InDels and the chromosome I duplication |
| Where it comes from | one public download, 325 MB | the four runs from SRA, about 4 GB of FASTQ; the reference is in the download of the test set |
| Run time on 4 CPUs / 16 GB | about 10 minutes | about 75 minutes |
| Disk | about 10 GB | about 20 GB, plus about 12 GB of temporary space while the reads are fetched (measured mid-2026) |

Both are *S. cerevisiae* S288C data from Ottilie et al., *Commun Biol* 5:128 (2022), SRA project PRJNA590203. The
strain carries an engineered background (16 deleted ABC transporter genes), which shows in every sample as shared
structural variants. That is expected.

**The test set says whether the pipeline runs. It says nothing about quality:** it is a read subsample on five
contigs with 5 known events. Judge calls and the report on the pilot.

## Before you start

- A clone of the repository, Docker running, and the `nf-env` conda environment
  ([`new_machine_setup.md`](new_machine_setup.md)).
- A resources file for your machine. Copy [`conf/mymachine.config`](../../conf/mymachine.config) and set your
  CPUs and memory (`README.md` → *Quick start*, step 1). The profile `azureD4as` is the project's own 4-CPU
  machine: do not use it elsewhere.

Commands below are run from the repository root.

## 1. The 2-sample test set

```bash
bash docs/benchmarking/ottilie_xenobiotic_ale/01_data_retrieval/release/download_test_data.sh
```

Needs `curl` and `tar`. It downloads one archive from public storage, checks its checksum, unpacks it into
`data/ottilie/` and writes a samplesheet with the paths of your machine. What arrives:

| In `data/ottilie/` | What |
|---|---|
| `fastq_test/` | the reads of the two samples, with the record of how they were cut |
| `S288C_reference_test/` | the five-contig reference: FASTA, the GenBank file the test run reads, a snpEff cache |
| `S288C_reference/` | the full genome: FASTA, GFF3, GenBank, a snpEff cache. The pilot uses this one |
| `pilot_truth_set.csv`, `sample_name_dictionary.csv` | the published mutations of the pilot's clones, and the sample names across the paper's tables and SRA |
| `download_pilot_fastq.sh` | a copy of the script of step 2 |
| `samplesheet_test.csv` | written by the script |

Then run the test:

```bash
export NXF_VER=25.10.4
nextflow -c conf/<your machine>.config run main.nf -profile ottilie_test,docker \
    --outdir ./output_ottilie_test --generate_reports
```

The report is `output_ottilie_test/mutation_reports/index.html`. It opens from disk, with no server.

Without the download: `bash bin/test_ottilie_blob.sh` runs the same test with every input read from the public
URLs (`README.md` → *Quick start*, *No-download variant*).

## 2. The 4-sample pilot

The pilot's reads are not hosted by the project. They are public on SRA, and a script fetches them. Do step 1
first: the full reference and the truth set come from that download.

```bash
# the reads: four SRA runs, and data/ottilie/samplesheet_pilot.csv
bash docs/benchmarking/ottilie_xenobiotic_ale/01_data_retrieval/fastq/download_pilot_fastq.sh

# the run
PROFILE=docker EXTRA_CONFIG=conf/<your machine>.config \
    bash docs/benchmarking/ottilie_xenobiotic_ale/03_pipeline/run_ottilie_pilot.sh
```

- **The download needs `sra-tools` 3.2.1** (`fasterq-dump`). Version 3.4.1 crashes. The script's header gives the
  conda command. The runs are `SRR10985539`, `SRR10985527`, `SRR10985678` and `SRR10985585`.
- **Launch the run detached** (`setsid nohup … &`, or inside tmux): it takes over an hour, and a dropped shell
  stops it ([`long_runs_detached.md`](long_runs_detached.md)).
- **The launcher** takes four optional variables: `DATA` (where the data is, default `data/ottilie/` of the
  checkout), `OUT_BASE` (where the output and work folders are made, default the checkout), `PROFILE` and
  `EXTRA_CONFIG`. Anything after the script name goes to Nextflow, for example `-resume <session id>`.
- **Each launch writes a dated folder**, `output_ottilie_pilot_<date>/`. The report is
  `output_ottilie_pilot_<date>/mutation_reports/index.html`.
- **The reference route differs from the test set's.** The test run builds its reference from one GenBank file.
  The pilot launcher gives the full genome as pre-built files (FASTA, GFF3, snpEff cache `R64-1-1.105`). Both
  routes are supported ([`prepare_reference.md`](prepare_reference.md)).

A pilot run has no stored expected output, so it cannot fail a comparison. To check its calls against the paper,
compare with `data/ottilie/pilot_truth_set.csv`; the project's own scoring of 2026-09-09 found 41 of the 42 SNVs /
InDels and the duplication
([`pilot_results_v3/NOTES.md`](../benchmarking/ottilie_xenobiotic_ale/04_validate/pilot_results_v3/NOTES.md)).

## What to look at after a run

| Question | Page |
|---|---|
| What the report shows and what its buttons do | [`README.md`](../../README.md#output) → *Output* |
| How the coverage plot above the Mutations table is designed, and why | [`coverage_view_design.md`](../dev-practices/coverage_view_design.md) |
| How the plot's data is packed into the page | [`igvreports/templates/README.md`](../igvreports/templates/README.md), note 10 |
| Where a row's gene and effect come from | [`mutation_annotation.md`](mutation_annotation.md) |

## Not available without the project's Azure access

- The project's own copies of both sets for cloud runs (`az://aletest/ottilie/…`). They hold the same data as
  above.
- The larger tiers of the same study (86 and 363 samples). Their reads are on SRA too, but nothing is staged or
  maintained for them.

## Detail pages

| Page | What |
|---|---|
| [`DATA_PROVENANCE.md`](../benchmarking/ottilie_xenobiotic_ale/DATA_PROVENANCE.md) | how the test set was cut from the SRA reads, and what was checked before it was published |
| [`bundle_README.md`](../benchmarking/ottilie_xenobiotic_ale/01_data_retrieval/release/bundle_README.md) | the README inside the download: every file, the truth set column by column |
| [`ottilie_xenobiotic_ale/README.md`](../benchmarking/ottilie_xenobiotic_ale/README.md) | the benchmark: tiers, which dataset answers which question, results |
| [`blob_layout.md`](../benchmarking/ottilie_xenobiotic_ale/blob_layout.md) | what is on which storage account (for the project's own cloud runs) |
