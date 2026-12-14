process create_search_csv {
    publishDir "${params.final_output_dir}/manifests", mode: 'copy', pattern: 'search.csv'
    input:
        tuple val(backend), val(records)
    output:
        tuple val(backend), path('search.csv'), val(records), emit: input
    exec:
        def csv = file("${task.workDir}/search.csv")
        def ddaSearch = backend == 'search-ProteomicMSMS'
        csv.text = ddaSearch ? 'sample_name,path\n' : 'sample_name,fraction,mzML\n'
        records.each { sample, fraction, mzml, annotation, scan ->
            csv.append(ddaSearch ? "${sample},${mzml}\n" : "${sample},${fraction},${mzml}\n")
        }
}
