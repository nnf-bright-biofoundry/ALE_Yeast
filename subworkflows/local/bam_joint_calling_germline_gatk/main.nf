//
// JOINT GERMLINE CALLING
//
// Merge samples with genomicsdbimport, perform joint genotyping with genotypeGVCFS
//

include { BCFTOOLS_SORT                                          } from '../../../modules/nf-core/bcftools/sort/main'
include { GATK4_APPLYVQSR           as GATK4_APPLYVQSR_INDEL     } from '../../../modules/nf-core/gatk4/applyvqsr/main'
include { GATK4_APPLYVQSR           as GATK4_APPLYVQSR_SNP       } from '../../../modules/nf-core/gatk4/applyvqsr/main'
include { GATK4_GENOMICSDBIMPORT                                 } from '../../../modules/nf-core/gatk4/genomicsdbimport/main'
include { GATK4_GENOTYPEGVCFS                                    } from '../../../modules/nf-core/gatk4/genotypegvcfs/main'
include { GATK4_MERGEVCFS           as MERGE_GENOTYPEGVCFS       } from '../../../modules/nf-core/gatk4/mergevcfs/main'
include { GATK4_MERGEVCFS           as MERGE_VQSR                } from '../../../modules/nf-core/gatk4/mergevcfs/main'
include { GATK4_VARIANTRECALIBRATOR as VARIANTRECALIBRATOR_INDEL } from '../../../modules/nf-core/gatk4/variantrecalibrator/main'
include { GATK4_VARIANTRECALIBRATOR as VARIANTRECALIBRATOR_SNP   } from '../../../modules/nf-core/gatk4/variantrecalibrator/main'
include { GATK4_VARIANTFILTRATION   as VARIANTFILTRATION_FALLBACK } from '../../../modules/nf-core/gatk4/variantfiltration/main'
include { LOW_ALT_SUPPORT_FILTER                                 } from '../../../modules/local/low_alt_support_filter/main'

workflow BAM_JOINT_CALLING_GERMLINE_GATK {
    take:
    input                // channel: [ meta, [ input ], [ input_index ], intervals ]
    fasta                // channel: [ fasta ]
    fai                  // channel: [ fasta_fai ]
    dict                 // channel: [ dict ]
    dbsnp
    dbsnp_tbi
    dbsnp_vqsr
    resource_indels_vcf
    resource_indels_tbi
    known_indels_vqsr
    resource_snps_vcf
    resource_snps_tbi
    known_snps_vqsr

    main:
    versions = Channel.empty()

    // Map input for GenomicsDBImport
    // Rename based on num_intervals, group all samples by their interval_name/interval_file and restructure for channel
    // Group by [0, 3] to avoid a list of metas and make sure that any intervals
    gendb_input = input
        .map{ meta, gvcf, tbi, intervals -> [ [ id:'joint_variant_calling', intervals_name:intervals.baseName, num_intervals:meta.num_intervals ], gvcf, tbi, intervals ] }
        .groupTuple(by:3) //join on interval file
        .map{ meta_list, gvcf, tbi, intervals ->
            // meta is now a list of [meta1, meta2] but they are all the same. So take the first element.
            [ meta_list[0], gvcf, tbi, intervals, [], [] ]
        }

    // Convert all sample vcfs into a genomicsdb workspace using genomicsdbimport
    GATK4_GENOMICSDBIMPORT(gendb_input, false, false, false)

    genotype_input = GATK4_GENOMICSDBIMPORT.out.genomicsdb.map{ meta, genomicsdb -> [ meta, genomicsdb, [], [], [] ] }

    // Joint genotyping performed using GenotypeGVCFs
    // Sort vcfs called by interval within each VCF

    GATK4_GENOTYPEGVCFS(genotype_input, fasta, fai, dict, dbsnp.map{ it -> [ [:], it ] }, dbsnp_tbi.map{ it -> [ [:], it ] })

    BCFTOOLS_SORT(GATK4_GENOTYPEGVCFS.out.vcf)
    gvcf_to_merge = BCFTOOLS_SORT.out.vcf.map{ meta, vcf -> [ meta.subMap('num_intervals') + [ id:'joint_variant_calling', patient:'all_samples', variantcaller:'haplotypecaller' ], vcf ]}.groupTuple()

    // Merge scatter/gather vcfs & index
    // Rework meta for variantscalled.csv and annotation tools
    MERGE_GENOTYPEGVCFS(gvcf_to_merge, dict)

    vqsr_input = MERGE_GENOTYPEGVCFS.out.vcf.join(MERGE_GENOTYPEGVCFS.out.tbi, failOnDuplicate: true)
    indels_resource_label = known_indels_vqsr.mix(dbsnp_vqsr).collect()
    snps_resource_label = known_snps_vqsr.mix(dbsnp_vqsr).collect()

    // Filter annotation as fallback when VQSR fails (populates FILTER column, retains all variants)
    VARIANTFILTRATION_FALLBACK(
        vqsr_input,
        fasta,
        fai,
        dict,
        [[:], []])

    // Second soft filter on the same VCF: a site none of whose carriers shows the change in
    // params.hc_min_alt_reads reads or more is tagged LowAltSupport (a rule over genotypes, which
    // VariantFiltration's site expressions cannot express). Its output is the published soft-filtered VCF.
    LOW_ALT_SUPPORT_FILTER(
        VARIANTFILTRATION_FALLBACK.out.vcf.join(VARIANTFILTRATION_FALLBACK.out.tbi, failOnDuplicate: true),
        params.hc_min_alt_reads)

    // Recalibrate INDELs and SNPs separately
    VARIANTRECALIBRATOR_INDEL(
        vqsr_input,
        resource_indels_vcf,
        resource_indels_tbi,
        indels_resource_label,
        fasta.map{ meta, fasta -> [ fasta ] },
        fai.map{ meta, fai -> [ fai ] },
        dict.map{ meta, dict -> [ dict ] })

    VARIANTRECALIBRATOR_SNP(
        vqsr_input,
        resource_snps_vcf,
        resource_snps_tbi,
        snps_resource_label,
        fasta.map{ meta, fasta -> [ fasta ] },
        fai.map{ meta, fai -> [ fai ] },
        dict.map{ meta, dict -> [ dict ] })

    //Prepare SNPs and INDELs for ApplyVQSR
    // Step 1. : ApplyVQSR to SNPs
    // Step 2. : Use ApplyVQSR_SNP output and run ApplyVQSR_INDEL. This avoids duplicate entries in the vcf as described here: https://hpc.nih.gov/training/gatk_tutorial/vqsr.html

    // Join results of variant recalibration into a single channel tuple
    // Rework meta for variantscalled.csv and annotation tools
    vqsr_input_snp = vqsr_input.join(VARIANTRECALIBRATOR_SNP.out.recal, failOnDuplicate: true)
        .join(VARIANTRECALIBRATOR_SNP.out.idx, failOnDuplicate: true)
        .join(VARIANTRECALIBRATOR_SNP.out.tranches, failOnDuplicate: true)
        .map{ meta, vcf, tbi, recal, index, tranche -> [ meta + [ id:'recalibrated_joint_variant_calling' ], vcf, tbi, recal, index, tranche ] }

    GATK4_APPLYVQSR_SNP(
        vqsr_input_snp,
        fasta.map{ meta, fasta -> [ fasta ] },
        fai.map{ meta, fai -> [ fai ] },
        dict.map{ meta, dict -> [ dict ] })

    // Join results of ApplyVQSR_SNP and use as input for Indels to avoid duplicate entries in the result
    // Rework meta for variantscalled.csv and annotation tools
    vqsr_input_indel = GATK4_APPLYVQSR_SNP.out.vcf.join(GATK4_APPLYVQSR_SNP.out.tbi).map{ meta, vcf, tbi -> [ meta + [ id:'joint_variant_calling' ], vcf, tbi ]}
        .join(VARIANTRECALIBRATOR_INDEL.out.recal, failOnDuplicate: true)
        .join(VARIANTRECALIBRATOR_INDEL.out.idx, failOnDuplicate: true)
        .join(VARIANTRECALIBRATOR_INDEL.out.tranches, failOnDuplicate: true)
        .map{ meta, vcf, tbi, recal, index, tranche -> [ meta + [ id:'recalibrated_joint_variant_calling' ], vcf, tbi, recal, index, tranche ] }

    GATK4_APPLYVQSR_INDEL(
        vqsr_input_indel,
        fasta.map{ meta, fasta -> [ fasta ] },
        fai.map{ meta, fai -> [ fai ] },
        dict.map{ meta, dict -> [ dict ] })


    // The following logic determines output priority:
    // 1st priority: VQSR filtered VCF (if VQSR succeeds with known variant resources)
    // 2nd priority: Filter-annotated VCF (fallback when VQSR fails - custom genomes)
    // 3rd priority: Unfiltered VCF (only if the fallback step produced nothing, e.g. switched off by config)

    merge_vcf_for_join = MERGE_GENOTYPEGVCFS.out.vcf.map{meta, vcf -> [[id: 'joint_variant_calling'] , vcf]}
    merge_tbi_for_join = MERGE_GENOTYPEGVCFS.out.tbi.map{meta, tbi -> [[id: 'joint_variant_calling'] , tbi]}

    // Remap for both to have the same key, if ApplyVQSR is not run, the channel is empty --> populate with empty elements
    vqsr_vcf_for_join = GATK4_APPLYVQSR_INDEL.out.vcf.ifEmpty([[:], []]).map{meta, vcf -> [[id: 'joint_variant_calling'] , vcf]}
    vqsr_tbi_for_join = GATK4_APPLYVQSR_INDEL.out.tbi.ifEmpty([[:], []]).map{meta, tbi -> [[id: 'joint_variant_calling'] , tbi]}

    // Add filter-annotated VCF as fallback option
    fallback_vcf_for_join = LOW_ALT_SUPPORT_FILTER.out.vcf.map{meta, vcf -> [[id: 'joint_variant_calling'] , vcf]}
    fallback_tbi_for_join = LOW_ALT_SUPPORT_FILTER.out.tbi.map{meta, tbi -> [[id: 'joint_variant_calling'] , tbi]}

    // Join on metamap with three-tier priority: VQSR > Filter Annotation > Unfiltered.
    // Both joins need remainder: true, or an absent VCF on the right drops the row and nothing is emitted.
    // The filter keeps the starvation contract (--qc_only, or any run where joint calling never happened):
    // the ifEmpty placeholder above exists even then, the first join emits it as a remainder, and without
    // the filter a [meta, null] row would reach the consumers (found by tests/qc_gate.sh a, 2026-10-19).
    genotype_vcf = merge_vcf_for_join.join(vqsr_vcf_for_join, remainder: true).join(fallback_vcf_for_join, remainder: true)
        .filter{ meta, joint_vcf, recal_vcf, fallback_vcf -> joint_vcf != null }
        .map{
        meta, joint_vcf, recal_vcf, fallback_vcf ->

        // Priority: VQSR > Filter Annotation > Unfiltered
        vcf_out = recal_vcf ?: fallback_vcf ?: joint_vcf

        [[id:"joint_variant_calling", patient:"all_samples", variantcaller:"haplotypecaller"], vcf_out]
    }

    genotype_index = merge_tbi_for_join.join(vqsr_tbi_for_join, remainder: true).join(fallback_tbi_for_join, remainder: true)
        .filter{ meta, joint_tbi, recal_tbi, fallback_tbi -> joint_tbi != null }
        .map{
        meta, joint_tbi, recal_tbi, fallback_tbi ->

        // Priority: VQSR > Filter Annotation > Unfiltered
        tbi_out = recal_tbi ?: fallback_tbi ?: joint_tbi

        [[id:"joint_variant_calling", patient:"all_samples", variantcaller:"haplotypecaller"], tbi_out]
    }

    versions = versions.mix(GATK4_GENOMICSDBIMPORT.out.versions)
    versions = versions.mix(GATK4_GENOTYPEGVCFS.out.versions)
    versions = versions.mix(VARIANTRECALIBRATOR_SNP.out.versions)
    versions = versions.mix(GATK4_APPLYVQSR_SNP.out.versions)
    versions = versions.mix(VARIANTFILTRATION_FALLBACK.out.versions)
    versions = versions.mix(LOW_ALT_SUPPORT_FILTER.out.versions)

    emit:
    genotype_index  // channel: [ val(meta), [ tbi ] ]
    genotype_vcf    // channel: [ val(meta), [ vcf ] ]

    versions        // channel: [ versions.yml ]
}
