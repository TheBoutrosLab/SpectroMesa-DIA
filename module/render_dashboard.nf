process render_dashboard {
    container params.docker_image_dashboard_quarto
    containerOptions params.dashboard_script_mount_options
    publishDir "${params.output_dir_base}", mode: 'copy'

    input:
        path reportData

    output:
        path 'index.html'

    script:
        """
        set -euo pipefail
        cp '${projectDir}/src/dashboard/'{dashboard.qmd,theme.scss,header.html,dashboard.js,plotly-cartesian.min.js} .
        cp -R '${projectDir}/src/dashboard/web' .

        # Use the esbuild binary supplied with Quarto to keep the report self-contained.
        quarto_bin="\$(quarto --paths | sed -n '1p')"
        architecture="\$(uname -m)"
        if [[ "\$architecture" == arm64 ]]; then architecture=aarch64; fi
        esbuild="\$quarto_bin/tools/\$architecture/esbuild"
        if [[ ! -x "\$esbuild" ]]; then
            printf 'Quarto esbuild executable not found at %s\\n' "\$esbuild" >&2
            exit 1
        fi
        "\$esbuild" dashboard.js --bundle --platform=browser --format=iife --outfile=dashboard-bundle.js

        {
            printf '%s\\n' '<script id="dashboard-data" type="application/json">'
            cat '${reportData}'
            printf '%s\\n' '</script>'
        } > dashboard-data.html
        XDG_CACHE_HOME="\$PWD/.quarto-cache" quarto render dashboard.qmd --output index.html
        """
}
