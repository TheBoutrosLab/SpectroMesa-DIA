process prepare_dashboard {
    container params.docker_image_dashboard_python
    containerOptions params.dashboard_script_mount_options

    input:
        path 'input-acquisitions.csv'
        path parameterSnapshot
        path parentTrace
        path peptides
        path quantDir
        path qcDir
        path stageDirs
        val vaultName

    output:
        path 'dashboard-data.json', emit: data

    script:
        def metadata = groovy.json.JsonOutput.toJson([
            dataset: params.dataset_id,
            version: workflow.manifest.version,
            quantitation: params.quantitate_ProteomicDIA.quantitation_method,
            peptide_psm_qvalue: params.validate_ProteomicPSM.easypqp_psm_qvalue,
            grouping: params.validate_ProteomicPSM.run_protloom ? 'ProtLoom' :
                params.validate_ProteomicPSM.protein_inference_algorithm,
            vault: vaultName
        ])
        def stages = stageDirs.collect { "'${it}'" }.join(' ')
        """
        set -euo pipefail
        cat > run-metadata.json <<'DASHBOARD_METADATA'
        ${metadata}
        DASHBOARD_METADATA
        python '${projectDir}/src/dashboard/PrepareDashboard.py' \\
            --metadata run-metadata.json \\
            --acquisitions input-acquisitions.csv \\
            --parameters '${parameterSnapshot}' \\
            --parent-trace '${parentTrace}' \\
            --peptides '${peptides}' \\
            --quantitation '${quantDir}' \\
            --qc '${qcDir}' \\
            --stages ${stages}
        """
}
