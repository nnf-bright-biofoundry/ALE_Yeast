# yAMP documentation index

A map of `docs/`. **This page links; it does not explain.** For what yAMP is, how to install it, and
how to run it, start at the [**root README**](../README.md).

| If you want to… | Go to |
|---|---|
| **Find out whether yAMP still works, and what to do if not** (no knowledge of the repo needed) | [`HANDOVER.md`](HANDOVER.md) |
| Install / run the pipeline | [`../README.md`](../README.md) |
| Get the test data (2-sample test set, 4-sample pilot; no Azure access needed) | [`usage/test_data.md`](usage/test_data.md) |
| Set up a brand-new machine | [`usage/new_machine_setup.md`](usage/new_machine_setup.md) |
| Write the input samplesheet | [`usage/input_samplesheet.md`](usage/input_samplesheet.md) |
| Prepare your reference (FASTA, GFF3, SnpEff cache) | [`usage/prepare_reference.md`](usage/prepare_reference.md) |
| Run it on your own Seqera workspace (importable Launchpad entry, public test data) | [`usage/seqera_quickstart.md`](usage/seqera_quickstart.md) |
| Launch with a params file (template, precedence, traps) | [`usage/launch_params_file.md`](usage/launch_params_file.md) |
| Know what's in this release (incl. tool tiers) | [`../CHANGELOG.md`](../CHANGELOG.md) |
| Know what changed vs upstream Sarek | [`dev-practices/SAREK_MODIFICATIONS.md`](dev-practices/SAREK_MODIFICATIONS.md) |
| Understand a specific tool's behaviour | [Variant calling & CNV/SV](#variant-calling--cnvsv) |
| Interpret the outputs | [Output & reporting](#output--reporting) |
| Question a mutation's gene, effect or protein change | [`usage/mutation_annotation.md`](usage/mutation_annotation.md) |
| Work on the pipeline itself | [Development & maintenance](#development--maintenance) |
| Cut a release | [`dev-practices/release_process.md`](dev-practices/release_process.md) |

---

## Input & preparation

| Doc | What it covers |
|---|---|
| [`usage/test_data.md`](usage/test_data.md) | **Test data, the entry page**: the 2-sample test set and the 4-sample pilot, what each is for, the commands to get and run them without Azure access, sizes and prerequisites, pointers to the detail pages |
| [`usage/input_samplesheet.md`](usage/input_samplesheet.md) | Samplesheet columns (`experiment`, `sample`, `ploidy`, `clonal_or_population`, …), the optional `status` / `sex` columns and their defaults, conventions, and the one-normal-per-experiment rule |
| [`usage/prepare_reference.md`](usage/prepare_reference.md) | **Preparing a reference**: GenBank → FASTA + GFF3 + SnpEff cache (`prepare_input/process_GeneBank/process_genbank_auto.sh`), or FASTA + GFF3 → cache (`prepare_input/build_snpeff_cache.sh`); snpEff 5.1 lock, flat layout, chromosome-name rule, GenBank-converter limitation |
| [`prepare_input/sarek_csv_to_XPMD/README.md`](prepare_input/sarek_csv_to_XPMD/README.md) | Samplesheet conversion to XPMD format |
| [`benchmarking/ottilie_xenobiotic_ale/DATA_PROVENANCE.md`](benchmarking/ottilie_xenobiotic_ale/DATA_PROVENANCE.md) | Test-data lineage, truth set, and how to regenerate or download it |

### Running & deployment

| Doc | What it covers |
|---|---|
| [`usage/qc_first_run.md`](usage/qc_first_run.md) | **QC-first run (`--qc_only`)**: stop after read QC, sign the reports off, continue the same run with `-resume`; what to look at, the errors, how the gate works and the test that guards it |
| [`usage/launch_params_file.md`](usage/launch_params_file.md) · [`usage/params_template.yml`](usage/params_template.yml) | **Launching with a params file**: generated template of every launch-form field (+ the hidden Tier-1 ones) in form order; `-params-file` / Seqera upload / `tw launch`; precedence; the `null`-is-a-string and directory-cache traps |
| [`dev-practices/compute_resources.md`](dev-practices/compute_resources.md) | Resource model, `resourceLimits` clamp, per-VM porting, cloud notes |
| [`dev-practices/azure_batch_execution.md`](dev-practices/azure_batch_execution.md) | **Start here for Azure Batch.** Why the config differs from the stock tutorial (4 settings), plus the execution gotchas: work-dir/container rule, node-agent SKU, pool ids, `-resume`, cost |
| [`seqera_cloud/seqera_cloud_deployment_checklist.md`](seqera_cloud/seqera_cloud_deployment_checklist.md) | Seqera Platform + Azure Batch deployment checklist (April 2026, predates the service-principal work; verify against `deploy/azure/seqera-sp/RUNBOOK.md`) |
| [`seqera_cloud/azure_batch_recommendations.md`](seqera_cloud/azure_batch_recommendations.md) | ⚠️ Stale (April 2026): VM-sizing background only. Its config advice recommends **account keys**, which the current setup deliberately replaced with an Entra service principal |
| [`usage/azure_vm_swap_setup.md`](usage/azure_vm_swap_setup.md) · [`usage/azure_blob_large_file_upload.md`](usage/azure_blob_large_file_upload.md) | VM swap; uploading >50 GB files to blob |
| [`usage/long_runs_detached.md`](usage/long_runs_detached.md) | Launch any run longer than a few minutes detached (`setsid nohup`, or tmux) so a dropped SSH / VS Code / Claude Code session does not SIGTERM it; how to resume a killed run with its session id (2026-11-10: the 75-min pilot died with a Claude Code session) |
| [`usage/nextflow_local_executor_deadlock.md`](usage/nextflow_local_executor_deadlock.md) | Local-executor deadlock and how to avoid it; second occurrence 2026-11-09 with the replay evidence in [`dev-practices/local_scheduler_stall_2026-11-09/`](dev-practices/local_scheduler_stall_2026-11-09/) |
| [`dev-practices/troubleshooting.md`](dev-practices/troubleshooting.md) | Common run failures (starting with misleading samplesheet errors) |

---

## Output & reporting

Output-directory layout is in the [root README](../README.md#output).

| Doc | What it covers |
|---|---|
| [`usage/mutation_annotation.md`](usage/mutation_annotation.md) | **How a mutation gets its annotation, and how to check one**: GenBank → snpEff database → `ANN` → the report's one annotation per variant; commands to list every annotation of a variant, the gene models at its position and to re-annotate it with the run's own database; the known limits, each with its source; the code path for a coding agent |
| [`igvreports/README.md`](igvreports/README.md) | igv-reports report structure, templates, and the static assets the pipeline consumes |
| [`igvreports/check_mutations.md`](igvreports/check_mutations.md) | How the report is assembled for ALE variant review |
| [`igvreports/templates/README.md`](igvreports/templates/README.md) | The `index.html.j2` contract: the context the renderer builds, what changed in the 2026-10-06 redesign, presentation mode |
| [`generate_mutation_report/README.md`](generate_mutation_report/README.md) | MUTATION_REPORT integration design |
| [`generate_mutation_report/generate_index_container.md`](generate_mutation_report/generate_index_container.md) | The `ale-reports` container (pandas + jinja2) used by GENERATE_INDEX |
| [`qc-reporting/multiqc_mosdepth_coverage.md`](qc-reporting/multiqc_mosdepth_coverage.md) | How to read MultiQC/mosdepth coverage numbers |
| [`manual_vcf_operations.md`](manual_vcf_operations.md) | bcftools recipes for slicing pipeline VCFs by hand |

---

## Variant calling & CNV/SV

### SNV / INDEL: HaplotypeCaller (Tier 1)

| Doc | What it covers |
|---|---|
| [`variant-calling/haplotypecaller/haplotypecaller_workflow_analysis.md`](variant-calling/haplotypecaller/haplotypecaller_workflow_analysis.md) | Joint vs individual calling; the known-sites starvation pattern on custom genomes (why BQSR/VQSR are off) |
| [`variant-calling/haplotypecaller/SOFT_FILTER_HAPLOTYPECALLER_JOINT.md`](variant-calling/haplotypecaller/SOFT_FILTER_HAPLOTYPECALLER_JOINT.md) | `VARIANTFILTRATION_FALLBACK`: thresholds, FILTER tags, PASS extraction |
| [`variant-calling/haplotypecaller/HARD_FILTER_HAPLOTYPECALLER_JOINT.md`](variant-calling/haplotypecaller/HARD_FILTER_HAPLOTYPECALLER_JOINT.md) | `--hard_filter_haplotypecaller_joint` (clonal/population AF thresholds): opt-in, off in every ALE recipe since 2026-09-08 |
| [`variant-calling/haplotypecaller/SPLIT_JOINT_VCF_PIPELINE.md`](variant-calling/haplotypecaller/SPLIT_JOINT_VCF_PIPELINE.md) | `--split_haplotypecaller_joint_vcf`: per-sample extraction, channel flow |
| [`compare_single_pop_HpCaller/README.md`](compare_single_pop_HpCaller/README.md) | Single-sample vs joint calling comparison |

### CNV: CNVKit (Tier 1)

| Doc | What it covers |
|---|---|
| [`variant-calling/cnvkit/cnvkit_cn_calculation.md`](variant-calling/cnvkit/cnvkit_cn_calculation.md) | **Canonical** CN-matrix reference: `fold_change = 2^log2`, cohort collapse, column schema |
| [`variant-calling/cnvkit/cnvkit_ploidy_behavior.md`](variant-calling/cnvkit/cnvkit_ploidy_behavior.md) | Why integer `cn` is always diploid-baseline regardless of ploidy; VCF export |
| [`variant-calling/cnvkit/cnvkit_sarek_dual_call.md`](variant-calling/cnvkit/cnvkit_sarek_dual_call.md) | `.call.cns` vs `.germline.call.cns` |
| [`variant-calling/cnvkit/cnvkit_small_chr_exclusion.md`](variant-calling/cnvkit/cnvkit_small_chr_exclusion.md) | Small-chromosome exclusion in WGS mode |
| [`variant-calling/cnvkit/cnvkit_sex_chromosome_heuristic.md`](variant-calling/cnvkit/cnvkit_sex_chromosome_heuristic.md) | CNVKit treats a contig literally named `X`/`chrX` as the sex chromosome (measured in 0.9.11): the guess touches only the diagram PDF and the CNVKit VCF export, never `.cnr`/`.cns` or the fold-change matrices; a real loss of yeast chr X reads as "male" there. Moot under LOCUS names |

### SV: Manta + TIDDIT + SURVIVOR (Tier 1)

| Doc | What it covers |
|---|---|
| [`variant-calling/sv_merge.md`](variant-calling/sv_merge.md) | **Maintainer reference** for the SURVIVOR merge chain: CLI params, `SUPP_VEC`, `proximity_match`, CSV schema, gotchas |
| [`variant-calling/tiddit/tiddit_ploidy_behavior.md`](variant-calling/tiddit/tiddit_ploidy_behavior.md) | TIDDIT `-n` ploidy effects on normalization and GT thresholds |
| [`variant-calling/manta/manta_filter_vs_ft.md`](variant-calling/manta/manta_filter_vs_ft.md) | `FILTER` vs `FORMAT/FT` in single-sample Manta |
| [`variant-calling/manta/manta_calling_modes.md`](variant-calling/manta/manta_calling_modes.md) | **Which Manta mode to use**: joint per-experiment is the default and why; large-cohort limit; why `--manta_high_sensitivity` stays opt-in |
| [`variant-calling/sv_uniform_genotyping_roadmap.md`](variant-calling/sv_uniform_genotyping_roadmap.md) | **Roadmap (not implemented)**: GVCF-style split of SV discovery from genotyping; why joint Manta covers small cohorts but not large ones, and the trigger to build it |

### Tier 2 tools

| Doc | What it covers |
|---|---|
| [`archive/tier2/tier2_af_filters.md`](archive/tier2/tier2_af_filters.md) | AF-based somatic filters for Mutect2 & FreeBayes, and why they're Tier 2 |
| [`variant-calling/mutect2/mutect2_custom_genome_resources.md`](variant-calling/mutect2/mutect2_custom_genome_resources.md) | Running Mutect2 without germline-resource / panel-of-normals |
| [`variant-calling/mutect2/MUTECT2_JOINT_CALLING_TIMEOUT.md`](variant-calling/mutect2/MUTECT2_JOINT_CALLING_TIMEOUT.md) | Joint-Mutect2 timeout behavior |
| [`archive/tier2/FREEBAYES_FILTERING_PIPELINE.md`](archive/tier2/FREEBAYES_FILTERING_PIPELINE.md) | FreeBayes filtering chain (germline mode only) |
| [`archive/tier2/controlfreec_germline_changes.md`](archive/tier2/controlfreec_germline_changes.md) | Control-FREEC single-sample germline mode |
| [`variant-calling/breseq/BRESEQ_LOW_COVERAGE_BEHAVIOR.md`](variant-calling/breseq/BRESEQ_LOW_COVERAGE_BEHAVIOR.md) | ⚠️ breseq calls **false whole-chromosome deletions** on low-coverage / subsampled data. Read before trusting any breseq output |
| [`variant-calling/breseq/BRESEQ_INTEGRATION_PLAN.md`](variant-calling/breseq/BRESEQ_INTEGRATION_PLAN.md) | breseq subworkflow design & integration record (as-built) |
| [`investigate_filter/mutect2_filter/README.md`](investigate_filter/mutect2_filter/README.md) | Mutect2 filtering-strategy investigation |
| [`compare_mutect2_HpCaller/CENPK_all/paper_a_benchmark/README.md`](compare_mutect2_HpCaller/CENPK_all/paper_a_benchmark/README.md) | VCF filtering guidelines from the Mutect2-vs-HC benchmark |

### Background reading

[`usage/variantcalling/`](usage/variantcalling/) is the nf-core/sarek training workshop for **human** data,
kept as background only: its commands and file names do not apply to a yAMP run, and each page says so at
its top (for a yAMP mutation read [`usage/mutation_annotation.md`](usage/mutation_annotation.md))
([introduction](usage/variantcalling/introduction.md) · [theory](usage/variantcalling/theory.md) ·
[Sarek](usage/variantcalling/sarek.md) · [interpretation](usage/variantcalling/interpretation.md)).

---

## Development & maintenance

| Doc | What it covers |
|---|---|
| [`dev-practices/release_process.md`](dev-practices/release_process.md) | **SOP for cutting a release**: checklist, tag → container-image flow, verification, and the CI/registry gotchas |
| [`images/pipeline_map/README.md`](images/pipeline_map/README.md) | The map in the main README: its source and how to draw it again when the default recipe changes |
| [`dev-practices/check_docs.py`](dev-practices/check_docs.py) | Doc consistency checker (broken markdown links + stale backticked repo paths); used by the release checklist |
| [`dev-practices/SAREK_MODIFICATIONS.md`](dev-practices/SAREK_MODIFICATIONS.md) | Full inventory of fork changes vs pristine sarek 3.5.1 |
| [`dev-practices/ale_sarek_upgrade_runbook.md`](dev-practices/ale_sarek_upgrade_runbook.md) | How to rebase onto a newer sarek; the Nextflow 26.x blocker inventory |
| [`dev-practices/testing_and_coverage_overview.md`](dev-practices/testing_and_coverage_overview.md) | **Start here for testing.** One-page overview of testing and code coverage: the five testing documents in reading order, the results so far, the three tools, the test levels and their case counts, the four coverage measures with the current fork figures, the limits of the measurement, and the decisions taken; the short version of `testing_best_practices.md` and `nextflow_code_coverage.md` |
| [`dev-practices/testing_best_practices.md`](dev-practices/testing_best_practices.md) | nf-test strategy, what is (and isn't) tested here, coverage targets |
| [`dev-practices/nextflow_code_coverage.md`](dev-practices/nextflow_code_coverage.md) | **Which lines of our `.nf` / `.config` files the test suite executes.** JaCoCo on the Nextflow head JVM (`tests/nf_coverage.sh`): lines, data-driven closures, branch coverage (the headline; JaCoCo branches, two per conditional jump) and fully covered decision lines (the worklist); the first measurement and the list of fork code no test runs |
| [`dev-practices/test_inventory_2026-10-19.md`](dev-practices/test_inventory_2026-10-19.md) | **Test inventory per scope** (`bin/test_inventory.py`): every file under `main.nf`, `nextflow.config`, `workflows/`, `subworkflows/`, `modules/`, `conf/`, `bin/` classified ADDED / MODIFIED / PRISTINE against pristine sarek 3.5.1 by byte comparison, with whether any run of the 2026-10-13 coverage measurement reached it; the fork files no test executes, the disagreements with `SAREK_MODIFICATIONS.md`, and the one-line sentence that replaces the folder-based "6 of 89" |
| [`dev-practices/sarek_351_benchmark_2026-10-20.md`](dev-practices/sarek_351_benchmark_2026-10-20.md) | **Benchmark: pristine nf-core/sarek 3.5.1 under the yAMP coverage method** (issue #14, item 5; script in [`dev-practices/sarek_351_benchmark_2026-10-20/`](dev-practices/sarek_351_benchmark_2026-10-20/)): sarek's own `default.nf.test` on its own code (13.7 % branches) against our e2e on fork code (42.0 %) and our whole suite (56.7 %), each tree on its own-code denominator, plus our e2e on our whole tree (20.7 %) as context; the floor pair, the joint-germline route, an all-code-to-all-code table, and why the denominators differ by a factor of six |
| [`dev-practices/nextflow_branch_counting.md`](dev-practices/nextflow_branch_counting.md) | **How JaCoCo counts branches in Groovy / Nextflow code** (probe of 2026-10-13, sources and data in [`dev-practices/nextflow_branch_counting/`](dev-practices/nextflow_branch_counting/)): two per conditional jump, so `if (a && b)` is six where Java gives four, `if (!a)` four, `x?.y` none, and a `branch` operator default adds one branch no run can take. The measured basis for reading the branch-coverage figure in `nextflow_code_coverage.md`; the per-construct table, the bytecode, and how much of the fork denominator the compiler artefacts are |
| [`dev-practices/output_comparison.md`](dev-practices/output_comparison.md) | **Which outputs are deterministic and which are not**: the classes of run-to-run noise (timestamps, gzip framing, embedded paths, MultiQC renders, igv-reports blobs) with normalisation recipes, plus the 3-tier method for diffing two runs. The *why* behind `tests/.nftignore` |
| [`dev-practices/compute_resources.md`](dev-practices/compute_resources.md) | Resource model and config layout |
| [`dev-practices/roadmap.md`](dev-practices/roadmap.md) | Prioritized post-1.0.0 work |
| [`dev-practices/genbank_reference_input.md`](dev-practices/genbank_reference_input.md) | **Design note: the reference genome from one GenBank file** (design agreed 2026-11-02; the codon-table fix, the two build tasks and the `--genbank` wiring are in, 2026-11-09; the output scripts, the contract test on this route, the launch form and `ottilie/v2` follow; task `PLAN_next_checklist.md` §O): the 17 decisions, why one GenBank covers every microbe, `snpEff build -genbank` measured against Path A's lossy converter (gene symbols 88 vs 7 /100, introns kept, protein check 0 errors), the contig-name rule (LOCUS is the identifier; snpEff names from VERSION, then `/chromosome`, then LOCUS, so the builder rewrites VERSION in the copy it hands snpEff), the published contig manifest for a future ALEdb registration, the in-run build with two gates, and the genetic-code gotcha: `/transl_table` is ignored, the `codonTable` line must sit in the per-genome `snpEff.config`, and the shipped Ensembl cache mis-annotates mitochondrial variants today |
| [`dev-practices/genbank_noncoding_models.md`](dev-practices/genbank_noncoding_models.md) | **GenBank route: non-coding gene models and a GenBank plausibility check** (open, re-investigate after O.9): the pre-built Ensembl cache stores all 299 tRNA transcripts as protein-coding (snpEff 5.1's GFF3 parser does not know the `tRNA` biotype; the "frameshift in a tRNA" rows), the GenBank route gives 120 of 2,070 genes no transcript model (`-genbank` builds transcripts from CDS only), the 12 annotation differences of the test set by cause, and the proposed fifth input-checks row plus lineage-based plausibility candidates |
| [`dev-practices/merged_mutation_table.md`](dev-practices/merged_mutation_table.md) | **Design: the mutation report's merged table** (agreed 2026-11-17 and 2026-11-20; built 2026-11-20 and 2026-11-23): SNV / InDel, SV and copy-number rows in one table; Class + Type columns, the gene cell (15-gene display limit, brackets on SV rows only), per-class sample cells, the SV and CNV row details, which sections stay, what is open, build order. Kept up to date as needs are added |
| [`dev-practices/cn_sv_gene_annotation.md`](dev-practices/cn_sv_gene_annotation.md) | **Research note: genes affected by cohort SV and copy-number rows** (2026-11-13, nothing built): what snpEff 5.1 writes on the merged cohort SV VCF, genes under changed copy-number windows, which tools fit a GenBank-only genome, how papers and breseq present affected genes, and a recommendation; §6.5 repeats the measurements on the GenBank route's database (full-genome file ready, snpEff names 32 genes by a synonym). Scripts and outputs in `dev-practices/cn_sv_gene_annotation/` |
| [`dev-practices/coverage_view_design.md`](dev-practices/coverage_view_design.md) | **Design: coverage along the genome in the mutation report** (decided and built 2026-12-02): CNVKit bins at 500 bp with a 1,000 bp view computed in the page, measured against mosdepth on the pilot; what the plot expects from `cnvkit_bin_size`; the mock and its scripts in [`dev-practices/coverage_view_design/`](dev-practices/coverage_view_design/) |
| [`dev-practices/cn_event_definition.md`](dev-practices/cn_event_definition.md) | **Research note: what is a copy-number event?** (2026-11-17, decided and built 2026-11-18): how CNVKit 0.9.10 segments under our call (CBS, `min.width 2`, the `ci` filter merges by direction), CNVKit segments vs the cohort windows of `cn_cohort_collapsed.csv` on the pilot and the test set, the candidate event tables counted, and the decision of 2026-11-18: a copy-number event is a "changed region", the changed segments of `.md.cns` and `.md.germline.call.cns` joined across samples by direction, with `.md.cns` alone as the benchmark. Scripts and outputs in `dev-practices/cn_event_definition/` |
| [`dev-practices/history_rewrite_2026-08.md`](dev-practices/history_rewrite_2026-08.md) | The 2026-08-31 history rewrite (private-data purge before open-sourcing): old ↔ new SHA map and the purge list. Every pre-rewrite commit SHA is stale |
| [`usage/preflight_checks.md`](usage/preflight_checks.md) | **Start-up preflight**: the `[yAMP preflight]` errors (no experiment id, duplicate input files, impossible `--qc_only` combinations) and warnings (Tier-1 recipe drift, mixed ploidy/clonal flag within an experiment) that run before the first task, plus the task-level reference check (FASTA vs `report_gff3` contig names) that runs as the first task |
| [`usage/read_preprocessing.md`](usage/read_preprocessing.md) | **Read preprocessing, user view**: the opt-in steps in run order (UMI consensus · adapter trimming · fixed-count clipping · quality trimming per end · read filtering), parameters, recommended recipe, schematic |
| [`dev-practices/fastq_preprocessing_audit.md`](dev-practices/fastq_preprocessing_audit.md) | **What happens to reads before bwa-mem**: audit of the FastQC/fastp path, the 2026-09 trimming design, fastp measurements on the test set, validation, and the open Trimmomatic question |
| [`dev-practices/troubleshooting.md`](dev-practices/troubleshooting.md) | Debugging guide |
| [`dev-practices/container_null_cloud_portability.md`](dev-practices/container_null_cloud_portability.md) | Replacing `container null` processes for cloud portability |
| [`pipeline-guides/NEXTFLOW_EXT_PREFIX_GUIDE.md`](pipeline-guides/NEXTFLOW_EXT_PREFIX_GUIDE.md) | How `ext.prefix` works in nf-core module configs |
| [`fixes/`](fixes/) | Write-ups of individual resolved defects (MultiQC versions map, `bin/` staging tar paths, VM resource limits) |
| [`yAMP_docs/yAMP_design.md`](yAMP_docs/yAMP_design.md) | Design overview / project write-up |

Project-level operational notes for contributors live in [`../CLAUDE.md`](../CLAUDE.md).

---

## Benchmarking & validation

| Doc | What it covers |
|---|---|
| [`benchmarking/README.md`](benchmarking/README.md) | Index of benchmark studies and their conventions |
| [`benchmarking/ottilie_xenobiotic_ale/README.md`](benchmarking/ottilie_xenobiotic_ale/README.md) | The release benchmark: *S. cerevisiae* S288C xenobiotic ALE (Ottilie et al. 2022); truth set = 4 SNVs + a chr I duplication |
| [`benchmarking/ottilie_xenobiotic_ale/DATA_PROVENANCE.md`](benchmarking/ottilie_xenobiotic_ale/DATA_PROVENANCE.md) | SRA → CRAM → test-FASTQ lineage and durability |
| [`benchmarking/adipic_acid_ale/README.md`](benchmarking/adipic_acid_ale/README.md) | breseq vs HaplotypeCaller on CEN.PK113-7D |

---

## Archive

[`archive/`](archive/) holds superseded designs and closed investigations, kept for provenance only;
they do **not** describe current behavior. Notably
[`archive/variant_dashboard_system.md`](archive/variant_dashboard_system.md) (the pre-MUTATION_REPORT
dashboard design), [`archive/sarek_fork_ideas.md`](archive/sarek_fork_ideas.md) (deferred fork ideas),
and per-tool investigation notes under `archive/cnvkit/` and `archive/igvreports/`.

---

## Credits

yAMP is a fork of [nf-core/sarek](https://nf-co.re/sarek) 3.5.1; all upstream credits and tool
citations are retained in [`../CITATIONS.md`](../CITATIONS.md). ALE-specific development is by the
Aletech team (https://github.com/Aletechdev); the pipeline is maintained at
https://github.com/nnf-bright-biofoundry/ALE_Yeast.
