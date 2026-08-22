using Test
include(joinpath(@__DIR__, "..", "src", "Aqoe.jl"))
using .Aqoe

# ── Mock infrastructure ───────────────────────────────────────────────────────

mock_q_status = Int[]
mock_q_body   = String[]
last_call     = Dict{String,String}()

push_mock(s::Int, b::String) = (push!(mock_q_status, s); push!(mock_q_body, b))

function mock_http(method::String, url::String,
                   headers::Dict{String,String}, body::String)
    last_call["method"] = method
    last_call["url"]    = url
    last_call["auth"]   = get(headers, "Authorization",
                               get(headers, "X-License-Key", ""))
    last_call["body"]   = body
    s = isempty(mock_q_status) ? 200 : popfirst!(mock_q_status)
    b = isempty(mock_q_body)   ? "{}" : popfirst!(mock_q_body)
    (s, b)
end

const BASE = "http://localhost:8000"
c()  = Aqoe.new_client(BASE, "aqoe_test_key"; http_fn = mock_http)
c2() = Aqoe.new_client(BASE, "legacy_key";    http_fn = mock_http)

# ── Tests ─────────────────────────────────────────────────────────────────────

@testset "Aqoe Julia SDK" begin

    @testset "version_constant" begin
        @test Aqoe.VERSION == "1.0.0"
    end

    @testset "auth_bearer" begin
        push_mock(200, """{"probability":0.9375,"engine":"rust_native","computation_ms":1.2}""")
        Aqoe.compute(c(), 1000)
        @test last_call["auth"] == "Bearer aqoe_test_key"
    end

    @testset "auth_x_license_key" begin
        push_mock(200, """{"probability":0.5,"engine":"wasm","computation_ms":2.0}""")
        Aqoe.compute(c2(), 100)
        @test last_call["auth"] == "legacy_key"
    end

    @testset "compute_result" begin
        push_mock(200, """{"probability":0.9375,"engine":"rust_native","computation_ms":1.5}""")
        r = Aqoe.compute(c(), 1000)
        @test r[:probability]    ≈ 0.9375
        @test r[:engine]         == "rust_native"
        @test r[:computation_ms] ≈ 1.5
    end

    @testset "compute_error" begin
        push_mock(402, "")
        @test_throws Aqoe.AqoeError Aqoe.compute(c(), 100)
    end

    @testset "compute_url" begin
        push_mock(200, """{"probability":0.5,"engine":"wasm","computation_ms":0.8}""")
        Aqoe.compute(c(), 500)
        @test occursin("/api/v1/optimize", last_call["url"])
        @test last_call["method"] == "POST"
    end

    @testset "screen_result" begin
        # 2026-08-22 fix: this mock used to fake "hits" as a bare integer
        # (`{"hits":5}`), matching the SDK's old, wrong `:hits => Int`
        # entry -- the real /pharma/screen-smiles response's "hits" is an
        # array of compound objects, including nested sub-objects
        # (pains_alert), which the old mock never exercised at all.
        push_mock(200, """{"hits":[
            {"id":"c0","smiles":"CC","candidate_score":0.58,"pains_alert":{"type":"NONE","count":0}},
            {"id":"c1","smiles":"CCO","candidate_score":0.31,"pains_alert":{"type":"NONE","count":0}}
        ]}""")
        r = Aqoe.screen(c(), ["CC", "CCO", "c1ccccc1"], "EGFR")
        @test r[:hit_count] == 2
        @test occursin("\"candidate_score\":0.58", r[:hits_json])
        @test last_call["method"] == "POST"
    end

    @testset "screen_empty_error" begin
        @test_throws ArgumentError Aqoe.screen(c(), String[], "EGFR")
    end

    @testset "admet_success" begin
        push_mock(200, "{}")
        @test Aqoe.admet(c(), "CC(=O)O") === nothing
        @test last_call["method"] == "POST"
    end

    @testset "admet_empty_error" begin
        @test_throws ArgumentError Aqoe.admet(c(), "")
    end

    @testset "health_direct_url" begin
        push_mock(200, "{}")
        Aqoe.health(c())
        @test last_call["url"] == BASE * "/health"
    end

    @testset "health_error" begin
        push_mock(503, "")
        @test_throws Aqoe.AqoeError Aqoe.health(c())
    end

    @testset "credits_balance" begin
        push_mock(200, """{"balance":42.5}""")
        r = Aqoe.credits(c())
        @test r[:balance] ≈ 42.5
        @test last_call["method"] == "GET"
    end

    @testset "benchmark_throughput" begin
        push_mock(200, """{"throughput_ops_sec":1234567.0}""")
        r = Aqoe.benchmark(c())
        @test r[:throughput_ops_sec] ≈ 1234567.0
        @test last_call["method"] == "GET"
    end

    @testset "developer_create_key" begin
        push_mock(201, """{"key_id":"kid1","key":"aqoe_live_xyz"}""")
        r = Aqoe.developer_create_key(c(), "my-app")
        @test r[:key_id] == "kid1"
        @test r[:key]    == "aqoe_live_xyz"
        @test last_call["method"] == "POST"
    end

    @testset "developer_list_keys" begin
        push_mock(200, "{}")
        @test Aqoe.developer_list_keys(c()) === nothing
        @test last_call["method"] == "GET"
    end

    @testset "developer_revoke_key" begin
        push_mock(204, "")
        @test Aqoe.developer_revoke_key(c(), "kid1") === nothing
        @test last_call["method"] == "DELETE"
        @test occursin("kid1", last_call["url"])
    end

    @testset "developer_webhook_events" begin
        push_mock(200, "{}")
        @test Aqoe.developer_webhook_events(c(), 15) === nothing
        @test occursin("limit=15", last_call["url"])
    end

    @testset "cite_strings" begin
        r = Aqoe.cite(c())
        @test occursin("Mironov", r.apa)
        @test occursin("mironov2026absolute", r.bibtex)
    end

    @testset "connection_error" begin
        bad = Aqoe.new_client(BASE, "aqoe_test_key";
                              http_fn = (m, u, h, b) -> (0, ""))
        @test_throws Aqoe.AqoeError Aqoe.compute(bad, 100)
    end

    @testset "compliance_assess" begin
        push_mock(200, """{"assessment_id":"a-1"}""")
        r = Aqoe.compliance_assess(c(), "sys-1", "pharma")
        @test occursin("/compliance/article9/assess", last_call["url"])
        @test occursin("\"system_id\":\"sys-1\"", last_call["body"])
        @test occursin("\"domain\":\"pharma\"", last_call["body"])
        @test !occursin("description", last_call["body"])
        @test occursin("a-1", r[:raw_json])
    end

    @testset "compliance_report_and_gap_analysis" begin
        push_mock(200, """{"status":"ok"}""")
        Aqoe.compliance_report(c(), "assess-1")
        @test occursin("/compliance/article9/report/assess-1", last_call["url"])
        push_mock(200, """{"status":"ok"}""")
        Aqoe.compliance_gap_analysis(c(), "assess-1")
        @test occursin("/compliance/article9/gap-analysis/assess-1", last_call["url"])
    end

    @testset "compliance_data_provenance_check" begin
        push_mock(200, """{"status":"ok"}""")
        Aqoe.compliance_data_provenance_check(c(), "ds-1", "pharma",
            """{"design_choices":"a real, sufficiently long design rationale","quality_attestation":true}""")
        @test occursin("\"dataset_id\":\"ds-1\"", last_call["body"])
        @test occursin("\"domain\":\"pharma\"", last_call["body"])
        @test occursin("\"quality_attestation\":true", last_call["body"])
        @test !occursin("collection_origin_and_purpose", last_call["body"])
    end

    @testset "compliance_human_oversight_check" begin
        push_mock(200, """{"status":"ok"}""")
        Aqoe.compliance_human_oversight_check(c(), "sys-1", "pharma", false,
            """{"monitoring_and_anomaly_detection":"real-time drift monitor"}""")
        @test occursin("\"involves_biometric_identification\":false", last_call["body"])
        @test occursin("\"monitoring_and_anomaly_detection\":\"real-time drift monitor\"", last_call["body"])
    end

    @testset "compliance_engine_consensus_check" begin
        push_mock(200, """{"consensus":true}""")
        Aqoe.compliance_engine_consensus_check(c(), 53)
        @test occursin("/compliance/engine-consensus/check", last_call["url"])
        @test occursin("\"n_qubits\":53", last_call["body"])
    end

end
