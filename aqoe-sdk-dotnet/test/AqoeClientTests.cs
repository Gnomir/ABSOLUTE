using System;
using System.Collections.Generic;
using Xunit;
using Aqoe.Sdk;

public class AqoeClientTests
{
    // ── Mock infrastructure ───────────────────────────────────────────────────

    private readonly Queue<AqoeClient.HttpResponse> _queue = new();
    private string _lastMethod = "";
    private string _lastUrl    = "";
    private string _lastAuth   = "";
    private string _lastBody   = "";

    private void Push(int status, string body)
        => _queue.Enqueue(new AqoeClient.HttpResponse(status, body));

    private AqoeClient.HttpResponse MockHttp(
        string method, string url,
        Dictionary<string, string> headers, string body)
    {
        _lastMethod = method;
        _lastUrl    = url;
        _lastAuth   = headers.TryGetValue("Authorization",  out var a) ? a
                    : headers.TryGetValue("X-License-Key",  out var x) ? x : "";
        _lastBody   = body;
        return _queue.Count > 0 ? _queue.Dequeue() : new(200, "{}");
    }

    private AqoeClient Client(string key = "aqoe_test_key")
        => new("http://localhost:8000", key, MockHttp);

    // ── Tests ─────────────────────────────────────────────────────────────────

    [Fact]
    public void Version_Is_1_0_0()
        => Assert.Equal("1.0.0", AqoeClient.Version);

    [Fact]
    public void Auth_Bearer()
    {
        Push(200, "{\"probability\":0.9375,\"engine\":\"rust_native\",\"computation_ms\":1.2}");
        Client().Compute(1000);
        Assert.Equal("Bearer aqoe_test_key", _lastAuth);
    }

    [Fact]
    public void Auth_XLicenseKey()
    {
        Push(200, "{\"probability\":0.5,\"engine\":\"wasm\",\"computation_ms\":2.0}");
        Client("legacy_key").Compute(100);
        Assert.Equal("legacy_key", _lastAuth);
    }

    [Fact]
    public void Compute_Returns_Fields()
    {
        Push(200, "{\"probability\":0.9375,\"engine\":\"rust_native\",\"computation_ms\":1.5}");
        var r = Client().Compute(1000);
        Assert.Equal(0.9375,        r.Probability,    5);
        Assert.Equal("rust_native", r.Engine);
        Assert.Equal(1.5,           r.ComputationMs,  5);
    }

    [Fact]
    public void Compute_Error_Throws()
    {
        Push(402, "");
        Assert.Throws<AqoeClient.AqoeException>(() => Client().Compute(100));
    }

    [Fact]
    public void Compute_Uses_Correct_Url()
    {
        Push(200, "{\"probability\":0.5,\"engine\":\"wasm\",\"computation_ms\":0.8}");
        Client().Compute(500);
        Assert.Contains("/api/v1/optimize", _lastUrl);
        Assert.Equal("POST", _lastMethod);
    }

    [Fact]
    public void Screen_Returns_Hits()
    {
        // 2026-08-22 fix: this mock used to fake "hits" as a bare integer
        // ("{\"hits\":5}"), matching the SDK's old, wrong `int Hits` field
        // -- the real /pharma/screen-smiles response's "hits" is an array
        // of compound objects, including nested sub-objects (pains_alert),
        // which the old mock never exercised at all.
        Push(200, "{\"hits\":[" +
            "{\"id\":\"c0\",\"smiles\":\"CC\",\"candidate_score\":0.58," +
            "\"pains_alert\":{\"type\":\"NONE\",\"count\":0}}," +
            "{\"id\":\"c1\",\"smiles\":\"CCO\",\"candidate_score\":0.31," +
            "\"pains_alert\":{\"type\":\"NONE\",\"count\":0}}" +
            "]}");
        var r = Client().Screen(new[] { "CC", "CCO" }, "EGFR");
        Assert.Equal(2, r.HitCount);
        Assert.Contains("\"candidate_score\":0.58", r.HitsJson);
        Assert.Equal("POST", _lastMethod);
    }

    [Fact]
    public void Screen_Empty_Throws()
        => Assert.Throws<ArgumentException>(() =>
            Client().Screen(Array.Empty<string>(), "EGFR"));

    [Fact]
    public void Admet_Success()
    {
        Push(200, "{}");
        Client().Admet("CC(=O)O");
        Assert.Equal("POST", _lastMethod);
    }

    [Fact]
    public void Admet_Empty_Throws()
        => Assert.Throws<ArgumentException>(() => Client().Admet(""));

    [Fact]
    public void Health_Direct_Url()
    {
        Push(200, "{}");
        Client().Health();
        Assert.EndsWith("/health", _lastUrl);
        Assert.DoesNotContain("/api/v1", _lastUrl);
    }

    [Fact]
    public void Health_Error_Throws()
    {
        Push(503, "");
        Assert.Throws<AqoeClient.AqoeException>(() => Client().Health());
    }

    [Fact]
    public void Credits_Balance()
    {
        Push(200, "{\"balance\":42.5}");
        var r = Client().Credits();
        Assert.Equal(42.5,  r.Balance, 5);
        Assert.Equal("GET", _lastMethod);
    }

    [Fact]
    public void Benchmark_Throughput()
    {
        Push(200, "{\"throughput_ops_sec\":1234567.0}");
        var r = Client().Benchmark();
        Assert.Equal(1234567.0, r.ThroughputOpsSec, 0);
    }

    [Fact]
    public void DeveloperCreateKey_Returns_Fields()
    {
        Push(201, "{\"key_id\":\"kid1\",\"key\":\"aqoe_live_xyz\"}");
        var r = Client().DeveloperCreateKey("my-app");
        Assert.Equal("kid1",          r.KeyId);
        Assert.Equal("aqoe_live_xyz", r.Key);
        Assert.Equal("POST",          _lastMethod);
    }

    [Fact]
    public void DeveloperListKeys_Get()
    {
        Push(200, "{}");
        Client().DeveloperListKeys();
        Assert.Equal("GET", _lastMethod);
    }

    [Fact]
    public void DeveloperRevokeKey_Delete()
    {
        Push(204, "");
        Client().DeveloperRevokeKey("kid1");
        Assert.Equal("DELETE",       _lastMethod);
        Assert.Contains("kid1",      _lastUrl);
    }

    [Fact]
    public void DeveloperWebhookEvents_Limit()
    {
        Push(200, "{}");
        Client().DeveloperWebhookEvents(15);
        Assert.Contains("limit=15", _lastUrl);
    }

    [Fact]
    public void Cite_Returns_Strings()
    {
        var r = Client().Cite();
        Assert.Contains("Mironov",            r.Apa);
        Assert.Contains("mironov2026absolute", r.Bibtex);
    }

    [Fact]
    public void ConnectionError_Throws()
    {
        var bad = new AqoeClient("http://localhost:8000", "aqoe_key",
            (m, u, h, b) => new AqoeClient.HttpResponse(0, ""));
        Assert.Throws<AqoeClient.AqoeException>(() => bad.Compute(100));
    }

    // ── Compliance ───────────────────────────────────────────────────────────

    [Fact]
    public void ComplianceAssess_Sends_SystemId_And_Domain()
    {
        Push(200, "{\"assessment_id\":\"a-1\"}");
        var r = Client().ComplianceAssess("sys-1", "pharma");
        Assert.Contains("/compliance/article9/assess", _lastUrl);
        Assert.Contains("\"system_id\":\"sys-1\"", _lastBody);
        Assert.Contains("\"domain\":\"pharma\"", _lastBody);
        Assert.DoesNotContain("description", _lastBody);
        Assert.Contains("a-1", r.RawJson);
    }

    [Fact]
    public void ComplianceReport_And_GapAnalysis_Use_AssessmentId()
    {
        Push(200, "{\"status\":\"ok\"}");
        Client().ComplianceReport("assess-1");
        Assert.Contains("/compliance/article9/report/assess-1", _lastUrl);
        Push(200, "{\"status\":\"ok\"}");
        Client().ComplianceGapAnalysis("assess-1");
        Assert.Contains("/compliance/article9/gap-analysis/assess-1", _lastUrl);
    }

    [Fact]
    public void ComplianceDataProvenanceCheck_Requires_Domain()
    {
        Push(200, "{\"status\":\"ok\"}");
        Client().ComplianceDataProvenanceCheck("ds-1", "pharma",
            "{\"design_choices\":\"a real, sufficiently long design rationale\",\"quality_attestation\":true}");
        Assert.Contains("\"dataset_id\":\"ds-1\"", _lastBody);
        Assert.Contains("\"domain\":\"pharma\"", _lastBody);
        Assert.Contains("\"quality_attestation\":true", _lastBody);
        Assert.DoesNotContain("collection_origin_and_purpose", _lastBody);
    }

    [Fact]
    public void ComplianceHumanOversightCheck_Defaults_Biometric_False()
    {
        Push(200, "{\"status\":\"ok\"}");
        Client().ComplianceHumanOversightCheck("sys-1", "pharma", false,
            "{\"monitoring_and_anomaly_detection\":\"real-time drift monitor\"}");
        Assert.Contains("\"involves_biometric_identification\":false", _lastBody);
        Assert.Contains("\"monitoring_and_anomaly_detection\":\"real-time drift monitor\"", _lastBody);
    }

    [Fact]
    public void ComplianceEngineConsensusCheck_Sends_NQubits()
    {
        Push(200, "{\"consensus\":true}");
        Client().ComplianceEngineConsensusCheck(53);
        Assert.Contains("/compliance/engine-consensus/check", _lastUrl);
        Assert.Contains("\"n_qubits\":53", _lastBody);
    }
}
