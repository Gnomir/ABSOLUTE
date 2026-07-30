using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.RegularExpressions;

namespace Aqoe.Sdk;

/// <summary>C# client for the AQOE API — A.B.S.O.L.U.T.E. Quantum Optimization Engine.</summary>
public class AqoeClient
{
    public const string Version = "1.0.0";
    private const string ApiEndpoint = "/api/v1";

    // ── Types ────────────────────────────────────────────────────────────────

    public record HttpResponse(int Status, string Body);

    public delegate HttpResponse HttpFunc(
        string method, string url,
        Dictionary<string, string> headers, string body);

    public class AqoeException : Exception
    {
        public int Status { get; }
        public AqoeException(int status) : base($"aqoe: HTTP {status}")
            => Status = status;
    }

    // Result records
    public record ComputeResult(double Probability, string Engine, double ComputationMs);
    public record ScreenResult(int Hits);
    public record CreditsResult(double Balance);
    public record BenchmarkResult(double ThroughputOpsSec);
    public record DevKeyResult(string KeyId, string Key);
    public record CiteResult(string Apa, string Bibtex);
    public record CertifyResult(string Status, double PipelineTimeMs, string Engine);

    // ── Fields ───────────────────────────────────────────────────────────────

    private readonly string   _baseUrl;
    private readonly string   _apiKey;
    private readonly HttpFunc _http;

    private static readonly HttpClient _httpClient = new();

    // ── Constructor ──────────────────────────────────────────────────────────

    public AqoeClient(string baseUrl = "http://localhost:8000",
                       string apiKey  = "",
                       HttpFunc? http  = null)
    {
        _baseUrl = baseUrl;
        _apiKey  = apiKey;
        _http    = http ?? DefaultHttp;
    }

    // ── Default HTTP transport ───────────────────────────────────────────────

    private static HttpResponse DefaultHttp(string method, string url,
        Dictionary<string, string> headers, string body)
    {
        using var req = new HttpRequestMessage(new HttpMethod(method), url);
        if (!string.IsNullOrEmpty(body))
            req.Content = new StringContent(body, Encoding.UTF8, "application/json");
        foreach (var (k, v) in headers)
            if (k != "Content-Type")
                req.Headers.TryAddWithoutValidation(k, v);
        var resp = _httpClient.Send(req);
        var rb   = resp.Content.ReadAsStringAsync().GetAwaiter().GetResult();
        return new HttpResponse((int)resp.StatusCode, rb);
    }

    // ── Internal helpers ─────────────────────────────────────────────────────

    private Dictionary<string, string> AuthHeaders()
    {
        var h = new Dictionary<string, string> { ["Content-Type"] = "application/json" };
        if (_apiKey.StartsWith("aqoe_", StringComparison.Ordinal))
            h["Authorization"] = "Bearer " + _apiKey;
        else
            h["X-License-Key"] = _apiKey;
        return h;
    }

    private HttpResponse DoRequest(string method, string path, string body = "")
    {
        try { return _http(method, _baseUrl + ApiEndpoint + path, AuthHeaders(), body); }
        catch { return new HttpResponse(0, ""); }
    }

    private static double GetNum(string json, string key)
    {
        var m = Regex.Match(json, "\"" + key + "\":([0-9.eE+\\-]+)");
        return m.Success
            ? double.Parse(m.Groups[1].Value,
                System.Globalization.CultureInfo.InvariantCulture)
            : 0.0;
    }

    private static string GetStr(string json, string key)
    {
        var m = Regex.Match(json, "\"" + key + "\":\"([^\"]+)\"");
        return m.Success ? m.Groups[1].Value : "";
    }

    private static int GetInt(string json, string key)
    {
        var m = Regex.Match(json, "\"" + key + "\":([0-9]+)");
        return m.Success ? int.Parse(m.Groups[1].Value) : 0;
    }

    // ── Core API ─────────────────────────────────────────────────────────────

    /// <summary>POST /api/v1/optimize</summary>
    public ComputeResult Compute(int qubits, double target = 1.0)
    {
        var t    = target.ToString(System.Globalization.CultureInfo.InvariantCulture);
        var body = "{\"qubits\":" + qubits + ",\"target\":" + t + "}";
        var resp = DoRequest("POST", "/optimize", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComputeResult(
            GetNum(resp.Body, "probability"),
            GetStr(resp.Body, "engine"),
            GetNum(resp.Body, "computation_ms"));
    }

    /// <summary>POST /api/v1/pharma/screen-smiles</summary>
    public ScreenResult Screen(IEnumerable<string> compounds,
                                string targetProtein, int topHits = 10)
    {
        var list = compounds.ToList();
        if (list.Count == 0) throw new ArgumentException("compounds must be non-empty");
        var arr  = string.Join(",", list.Select(c => "\"" + c + "\""));
        var body = "{\"compounds\":[" + arr + "],\"target_protein\":\"" +
                   targetProtein + "\",\"top_hits\":" + topHits + "}";
        var resp = DoRequest("POST", "/pharma/screen-smiles", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ScreenResult(GetInt(resp.Body, "hits"));
    }

    /// <summary>POST /api/v1/pharma/admet-smiles</summary>
    public void Admet(string smiles)
    {
        if (string.IsNullOrEmpty(smiles)) throw new ArgumentException("smiles required");
        var body = "{\"smiles\":\"" + smiles + "\"}";
        var resp = DoRequest("POST", "/pharma/admet-smiles", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
    }

    /// <summary>POST /api/v1/{module}/optimize</summary>
    public void Optimize(string problemJson, string module = "logistics")
    {
        var body = "{\"problem\":" + problemJson + ",\"module\":\"" + module + "\"}";
        var resp = DoRequest("POST", "/" + module + "/optimize", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
    }

    /// <summary>POST /api/v1/synergy/certified-nas</summary>
    public CertifyResult Certify(int paramBudget, string taskType = "nlp")
    {
        if (paramBudget < 1000) throw new ArgumentException("param_budget must be >= 1000");
        var body = "{\"param_budget\":" + paramBudget +
                   ",\"task_type\":\"" + taskType +
                   "\",\"target\":\"balanced\",\"eu_ai_act_compliance\":true}";
        var resp = DoRequest("POST", "/synergy/certified-nas", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new CertifyResult(
            GetStr(resp.Body, "status"),
            GetNum(resp.Body, "pipeline_time_ms"),
            GetStr(resp.Body, "engine"));
    }

    /// <summary>GET /health  (no /api/v1 prefix)</summary>
    public void Health()
    {
        HttpResponse resp;
        try { resp = _http("GET", _baseUrl + "/health", AuthHeaders(), ""); }
        catch { resp = new HttpResponse(0, ""); }
        if (resp.Status != 200) throw new AqoeException(resp.Status);
    }

    /// <summary>GET /api/v1/developer/credits</summary>
    public CreditsResult Credits()
    {
        var resp = DoRequest("GET", "/developer/credits");
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new CreditsResult(GetNum(resp.Body, "balance"));
    }

    /// <summary>GET /api/v1/benchmark/quick</summary>
    public BenchmarkResult Benchmark()
    {
        var resp = DoRequest("GET", "/benchmark/quick");
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new BenchmarkResult(GetNum(resp.Body, "throughput_ops_sec"));
    }

    // ── Developer API ────────────────────────────────────────────────────────

    /// <summary>POST /api/v1/developer/keys</summary>
    public DevKeyResult DeveloperCreateKey(string name,
                                            string tier        = "starter",
                                            string environment = "test")
    {
        var body = "{\"name\":\"" + name + "\",\"tier\":\"" + tier +
                   "\",\"environment\":\"" + environment + "\"}";
        var resp = DoRequest("POST", "/developer/keys", body);
        if (resp.Status != 200 && resp.Status != 201) throw new AqoeException(resp.Status);
        return new DevKeyResult(GetStr(resp.Body, "key_id"), GetStr(resp.Body, "key"));
    }

    /// <summary>GET /api/v1/developer/keys</summary>
    public void DeveloperListKeys()
    {
        var resp = DoRequest("GET", "/developer/keys");
        if (resp.Status != 200) throw new AqoeException(resp.Status);
    }

    /// <summary>DELETE /api/v1/developer/keys/{keyId}</summary>
    public void DeveloperRevokeKey(string keyId)
    {
        var resp = DoRequest("DELETE", "/developer/keys/" + keyId);
        if (resp.Status != 200 && resp.Status != 204) throw new AqoeException(resp.Status);
    }

    /// <summary>GET /api/v1/developer/keys/{keyId}/usage</summary>
    public void DeveloperKeyUsage(string keyId)
    {
        var resp = DoRequest("GET", "/developer/keys/" + keyId + "/usage");
        if (resp.Status != 200) throw new AqoeException(resp.Status);
    }

    /// <summary>GET /api/v1/developer/tiers</summary>
    public void DeveloperTiers()
    {
        var resp = DoRequest("GET", "/developer/tiers");
        if (resp.Status != 200) throw new AqoeException(resp.Status);
    }

    /// <summary>GET /api/v1/developer/webhooks/stats</summary>
    public void DeveloperWebhookStats()
    {
        var resp = DoRequest("GET", "/developer/webhooks/stats");
        if (resp.Status != 200) throw new AqoeException(resp.Status);
    }

    /// <summary>GET /api/v1/developer/webhooks/events?limit=N</summary>
    public void DeveloperWebhookEvents(int limit = 20)
    {
        var resp = DoRequest("GET", "/developer/webhooks/events?limit=" + limit);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
    }

    // ── Utility ──────────────────────────────────────────────────────────────

    /// <summary>Return APA and BibTeX citation for the AQOE engine.</summary>
    public CiteResult Cite()
    {
        var apa    = "Mironov, M. V. (2026). A.B.S.O.L.U.T.E. O(1) Analytical Amplitude " +
                     "Amplification Engine [AQOE]. " + _baseUrl + "/api/v1";
        var bibtex = "@misc{mironov2026absolute,\n  author = {Mironov, Mykhailo Viktorovych},\n" +
                     "  title  = {A.B.S.O.L.U.T.E. AQOE -- O(1) Amplitude Amplification Engine},\n" +
                     "  year   = {2026}\n}";
        return new CiteResult(apa, bibtex);
    }
}
