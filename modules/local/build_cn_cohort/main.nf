// Build the cohort's bin-level CN matrix (every CNVKit bin, every sample) for the report's download
// Wraps bin/cn_cohort_matrix.py. The report's copy-number rows are the changed regions of BUILD_CN_MATRIX.
process BUILD_CN_COHORT {
    tag 'cn_cohort'
    label 'process_low'

    conda 'conda-forge::pandas'
    container 'quay.io/biocontainers/pandas:2.2.1'

    input:
    path cn_matrices_dir   // directory containing cn_bins_continuous.csv

    output:
    path "cn_cohort_full.csv",      emit: full
    path "versions.yml",            emit: versions

    when:
    task.ext.when == null || task.ext.when

    script:
    """
    cn_cohort_matrix.py \\
        --cn-dir ${cn_matrices_dir} \\
        --csv cn_cohort_full.csv

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \$(python --version 2>&1 | sed 's/Python //')
        cn_cohort_matrix: "1.0"
    END_VERSIONS
    """
}
