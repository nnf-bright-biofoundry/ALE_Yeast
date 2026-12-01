// Soft filter on the carriers' own read support: tags a site LowAltSupport when no sample that carries
// it shows the change in at least `min_alt` reads.
//
// The cohort FILTER of the joint HaplotypeCaller VCF (GATK VariantFiltration) looks at cohort INFO
// fields only, so a site resting on one or two reads can be PASS. A rule over genotypes cannot be
// written as a VariantFiltration expression (JEXL has no loop over samples), hence this step.
//
//   carrier     a sample whose genotype holds a non-reference allele (GT="alt": "1", "0/1", "1/2", ...)
//   ALT reads   the ALT part of its AD, summed over the ALT alleles of the record
//   the rule    a site keeps its FILTER when at least one carrier has min_alt ALT reads or more;
//               else LowAltSupport is added to it (PASS becomes LowAltSupport, MQ_filter becomes
//               MQ_filter;LowAltSupport). No record is removed and no genotype is changed.
//
// Samples that do not carry the site are never looked at: their DP / AD in a joint VCF made from
// gVCFs can be the minimum of a reference block, not the depth at the site.
// min_alt = 0 tags nothing: the VCF is copied.
// Evidence and limits: docs/variant-calling/haplotypecaller/SOFT_FILTER_HAPLOTYPECALLER_JOINT.md
process LOW_ALT_SUPPORT_FILTER {
    tag "${meta.id}"
    label 'process_low'

    conda 'bioconda::bcftools=1.20'
    container 'quay.io/biocontainers/bcftools:1.20--h8b25389_0'

    input:
    tuple val(meta), path(vcf), path(tbi)
    val min_alt

    output:
    tuple val(meta), path("${prefix}.vcf.gz"),     emit: vcf
    tuple val(meta), path("${prefix}.vcf.gz.tbi"), emit: tbi
    path "versions.yml",                           emit: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    prefix = task.ext.prefix ?: "${meta.id}.low_alt_support"
    if ("${vcf}" == "${prefix}.vcf.gz") error "LOW_ALT_SUPPORT_FILTER: input and output have the same name, set ext.prefix"
    // min_alt 0: no rule, the records pass through as they are (a plain copy, so that a record with no
    // carrier at all is not tagged either)
    def filter_cmd = (min_alt as int) > 0
        ? """bcftools filter --soft-filter LowAltSupport --mode + --exclude 'N_PASS(GT="alt" & sSUM(FMT/AD[:1-]) >= ${min_alt as int}) == 0'"""
        : "bcftools view"
    """
    ${filter_cmd} \\
        --output-type z --output ${prefix}.vcf.gz \\
        ${vcf}
    bcftools index --tbi ${prefix}.vcf.gz

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        bcftools: \$(bcftools --version 2>&1 | head -n1 | sed 's/^.*bcftools //; s/ .*\$//')
    END_VERSIONS
    """

    stub:
    prefix = task.ext.prefix ?: "${meta.id}.low_alt_support"
    """
    echo '' | gzip > ${prefix}.vcf.gz
    touch ${prefix}.vcf.gz.tbi

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        bcftools: stub
    END_VERSIONS
    """
}
