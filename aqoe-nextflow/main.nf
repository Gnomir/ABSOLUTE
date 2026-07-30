#!/usr/bin/env nextflow
// AQOE Virtual Screening + ADMET Profiling Pipeline
// DSL2 — requires Nextflow ≥ 22.10
nextflow.enable.dsl=2

// ── parameters ───────────────────────────────────────────────────────────────
params.input      = "compounds.smi"        // input SMILES file
params.outdir     = "results"
params.target     = "unknown"
params.top_hits   = 500
params.batch_size = 200
params.base_url   = "http://localhost:8000"
params.api_key    = ""
params.run_admet  = true                   // set false to skip ADMET step

// ── processes ─────────────────────────────────────────────────────────────────

process AQOE_SCREEN {
    tag "screen:${input_file.name}"
    publishDir "${params.outdir}/screen", mode: "copy"

    input:
    path input_file

    output:
    path "hits.csv"

    script:
    """
    python3 ${projectDir}/scripts/aqoe_screen.py \\
        --input      ${input_file} \\
        --output     hits.csv \\
        --target     ${params.target} \\
        --top-hits   ${params.top_hits} \\
        --batch-size ${params.batch_size} \\
        --base-url   ${params.base_url} \\
        --api-key    "${params.api_key}"
    """
}

process AQOE_ADMET {
    tag "admet:${hits.name}"
    publishDir "${params.outdir}/admet", mode: "copy"

    input:
    path hits

    output:
    path "admet_profile.csv"

    script:
    """
    python3 ${projectDir}/scripts/aqoe_admet.py \\
        --input    ${hits} \\
        --output   admet_profile.csv \\
        --base-url ${params.base_url} \\
        --api-key  "${params.api_key}"
    """
}

// ── workflow ──────────────────────────────────────────────────────────────────

workflow {
    input_ch = Channel.fromPath(params.input, checkIfExists: true)

    hits_ch = AQOE_SCREEN(input_ch)

    if (params.run_admet) {
        AQOE_ADMET(hits_ch)
    }
}
