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
    /// <summary>
    /// 2026-08-22 fix: Hits used to be a bare int via GetInt(resp.Body,
    /// "hits") -- the real API's "hits" field is a JSON array of compound
    /// objects, not a count, so the digit-only regex never matched and
    /// every real call silently returned Hits=0. This SDK deliberately has
    /// no JSON library dependency (System.Text.Json exists but isn't used
    /// here, for consistency with the rest of this SDK family), so rather
    /// than hand-roll a fragile per-field object parser, HitCount is
    /// computed correctly (top-level object count, not confused by nested
    /// fields like pains_alert) and the raw JSON array text is exposed for
    /// callers who want individual fields.
    /// </summary>
    public record ScreenResult(int HitCount, string HitsJson);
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

    /// <summary>Extracts the raw JSON array text for a "key":[...] field,
    /// correctly bracket-matched (handles nested objects/arrays inside each
    /// element, e.g. a hit's own pains_alert sub-object) -- unlike a naive
    /// regex, which cannot safely bound a nested structure.</summary>
    private static string GetArrayRaw(string json, string key)
    {
        var needle = "\"" + key + "\":[";
        var start = json.IndexOf(needle, StringComparison.Ordinal);
        if (start == -1) return "[]";
        var arrStart = start + needle.Length - 1;
        var depth = 0;
        for (var i = arrStart; i < json.Length; i++)
        {
            var c = json[i];
            if (c == '[' || c == '{') depth++;
            else if (c == ']' || c == '}')
            {
                depth--;
                if (depth == 0) return json.Substring(arrStart, i - arrStart + 1);
            }
        }
        return "[]";
    }

    /// <summary>Counts top-level objects directly inside a JSON array
    /// (depth 1), ignoring nested objects deeper than that.</summary>
    private static int CountTopLevelObjects(string arrayText)
    {
        var depth = 0;
        var count = 0;
        foreach (var c in arrayText)
        {
            if (c == '{') { if (depth == 1) count++; depth++; }
            else if (c == '[') depth++;
            else if (c == ']' || c == '}') depth--;
        }
        return count;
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
        var hitsJson = GetArrayRaw(resp.Body, "hits");
        return new ScreenResult(CountTopLevelObjects(hitsJson), hitsJson);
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

    // ── Compliance: EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit ──────
    // Mirrors api/routes/compliance.py 1:1 (added 2026-08-23 -- see
    // audit/findings/K.md K-87/K-88). Free-text fields are escaped via
    // JsonStr() below rather than the naive "\"" + s + "\"" concatenation
    // used elsewhere in this file for simple SMILES/name values, since
    // these fields are far more likely to contain quotes. Responses are
    // returned as ComplianceResult(RawJson) -- same "expose raw text,
    // don't hand-roll a fragile per-field parser" philosophy as
    // ScreenResult.HitsJson above, and consistent with this file's
    // stated choice not to pull in System.Text.Json.

    public record ComplianceResult(string RawJson);

    private static string JsonStr(string s)
    {
        var sb = new StringBuilder("\"");
        foreach (var c in s)
        {
            switch (c)
            {
                case '\\': sb.Append("\\\\"); break;
                case '"':  sb.Append("\\\""); break;
                case '\n': sb.Append("\\n");  break;
                case '\r': sb.Append("\\r");  break;
                case '\t': sb.Append("\\t");  break;
                default:   sb.Append(c);      break;
            }
        }
        sb.Append('"');
        return sb.ToString();
    }

    private static string JsonBool(bool b) => b ? "true" : "false";

    /// <summary>POST /api/v1/compliance/article9/assess</summary>
    public ComplianceResult ComplianceAssess(
        string systemId, string domain, int qubits = 1023,
        bool hasLogging = true, bool hasHumanOversight = true,
        double energyKwh = 0.0001, string? description = null)
    {
        var sb = new StringBuilder("{");
        sb.Append("\"system_id\":").Append(JsonStr(systemId)).Append(',');
        sb.Append("\"domain\":").Append(JsonStr(domain)).Append(',');
        sb.Append("\"qubits\":").Append(qubits).Append(',');
        sb.Append("\"has_logging\":").Append(JsonBool(hasLogging)).Append(',');
        sb.Append("\"has_human_oversight\":").Append(JsonBool(hasHumanOversight)).Append(',');
        sb.Append("\"energy_kwh\":").Append(energyKwh.ToString(System.Globalization.CultureInfo.InvariantCulture));
        if (description != null) sb.Append(",\"description\":").Append(JsonStr(description));
        sb.Append('}');
        var resp = DoRequest("POST", "/compliance/article9/assess", sb.ToString());
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>GET /api/v1/compliance/article9/report/{assessmentId}</summary>
    public ComplianceResult ComplianceReport(string assessmentId)
    {
        var resp = DoRequest("GET", "/compliance/article9/report/" + assessmentId);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>GET /api/v1/compliance/article9/gap-analysis/{assessmentId}</summary>
    public ComplianceResult ComplianceGapAnalysis(string assessmentId)
    {
        var resp = DoRequest("GET", "/compliance/article9/gap-analysis/" + assessmentId);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>POST /api/v1/compliance/article9/certify</summary>
    public ComplianceResult ComplianceCertify(
        string systemId, string assessmentId,
        bool includeEvidencePackage = false, bool includeAiComponents = false,
        bool includeDeclarationTemplate = false)
    {
        var body = "{\"system_id\":" + JsonStr(systemId) +
                   ",\"assessment_id\":" + JsonStr(assessmentId) +
                   ",\"include_evidence_package\":" + JsonBool(includeEvidencePackage) +
                   ",\"include_ai_components\":" + JsonBool(includeAiComponents) +
                   ",\"include_declaration_template\":" + JsonBool(includeDeclarationTemplate) + "}";
        var resp = DoRequest("POST", "/compliance/article9/certify", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>POST /api/v1/compliance/article9/full-package</summary>
    public ComplianceResult ComplianceFullPackage(
        string systemId, string domain, int qubits = 1023,
        bool hasLogging = true, bool hasHumanOversight = true,
        double energyKwh = 0.0001, string? description = null,
        bool includeAiComponents = false)
    {
        var sb = new StringBuilder("{");
        sb.Append("\"system_id\":").Append(JsonStr(systemId)).Append(',');
        sb.Append("\"domain\":").Append(JsonStr(domain)).Append(',');
        sb.Append("\"qubits\":").Append(qubits).Append(',');
        sb.Append("\"has_logging\":").Append(JsonBool(hasLogging)).Append(',');
        sb.Append("\"has_human_oversight\":").Append(JsonBool(hasHumanOversight)).Append(',');
        sb.Append("\"energy_kwh\":").Append(energyKwh.ToString(System.Globalization.CultureInfo.InvariantCulture)).Append(',');
        sb.Append("\"include_ai_components\":").Append(JsonBool(includeAiComponents));
        if (description != null) sb.Append(",\"description\":").Append(JsonStr(description));
        sb.Append('}');
        var resp = DoRequest("POST", "/compliance/article9/full-package", sb.ToString());
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>GET /api/v1/compliance/standards</summary>
    public ComplianceResult ComplianceStandards()
    {
        var resp = DoRequest("GET", "/compliance/standards");
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>GET /api/v1/compliance/domains</summary>
    public ComplianceResult ComplianceDomains()
    {
        var resp = DoRequest("GET", "/compliance/domains");
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>POST /api/v1/compliance/pipeline-drift/scan</summary>
    public ComplianceResult CompliancePipelineDriftScan(
        string sourceCode, string filename = "client_pipeline")
    {
        var body = "{\"source_code\":" + JsonStr(sourceCode) +
                   ",\"filename\":" + JsonStr(filename) + "}";
        var resp = DoRequest("POST", "/compliance/pipeline-drift/scan", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>POST /api/v1/compliance/data-provenance/check. extraFieldsJson:
    /// optional raw JSON object fragment/full object, e.g.
    /// {"design_choices":"...","quality_attestation":true}, merged into the
    /// body -- same "raw JSON passthrough" idiom this file already uses for
    /// Optimize()'s problemJson parameter.</summary>
    public ComplianceResult ComplianceDataProvenanceCheck(
        string datasetId, string domain, string? extraFieldsJson = null)
    {
        var body = "{\"dataset_id\":" + JsonStr(datasetId) + ",\"domain\":" + JsonStr(domain);
        var inner = ExtractInner(extraFieldsJson);
        if (!string.IsNullOrEmpty(inner)) body += "," + inner;
        body += "}";
        var resp = DoRequest("POST", "/compliance/data-provenance/check", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>POST /api/v1/compliance/human-oversight/check. extraFieldsJson:
    /// optional raw JSON object fragment/full object, e.g.
    /// {"monitoring_and_anomaly_detection":"..."}.</summary>
    public ComplianceResult ComplianceHumanOversightCheck(
        string systemId, string domain,
        bool involvesBiometricIdentification = false, string? extraFieldsJson = null)
    {
        var body = "{\"system_id\":" + JsonStr(systemId) + ",\"domain\":" + JsonStr(domain) +
                   ",\"involves_biometric_identification\":" + JsonBool(involvesBiometricIdentification);
        var inner = ExtractInner(extraFieldsJson);
        if (!string.IsNullOrEmpty(inner)) body += "," + inner;
        body += "}";
        var resp = DoRequest("POST", "/compliance/human-oversight/check", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    private static string ExtractInner(string? extraFieldsJson)
    {
        if (string.IsNullOrEmpty(extraFieldsJson)) return "";
        var open = extraFieldsJson.IndexOf('{');
        var close = extraFieldsJson.LastIndexOf('}');
        if (open < 0 || close < 0 || close <= open + 1) return "";
        return extraFieldsJson.Substring(open + 1, close - open - 1);
    }

    /// <summary>POST /api/v1/compliance/data-bias/check</summary>
    public ComplianceResult ComplianceDataBiasCheck(string datasetId, IEnumerable<string> smiles)
    {
        var arr = string.Join(",", smiles.Select(JsonStr));
        var body = "{\"dataset_id\":" + JsonStr(datasetId) + ",\"smiles\":[" + arr + "]}";
        var resp = DoRequest("POST", "/compliance/data-bias/check", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>POST /api/v1/compliance/uncertainty-quantification/check</summary>
    public ComplianceResult ComplianceUncertaintyQuantificationCheck(string smiles, string model)
    {
        var body = "{\"smiles\":" + JsonStr(smiles) + ",\"model\":" + JsonStr(model) + "}";
        var resp = DoRequest("POST", "/compliance/uncertainty-quantification/check", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>POST /api/v1/compliance/audit-trail/check. sampleRecordsJson:
    /// raw JSON array string, e.g. [{"timestamp":"...","user_id":"u1"}].</summary>
    public ComplianceResult ComplianceAuditTrailCheck(string sampleRecordsJson)
    {
        var body = "{\"sample_records\":" + sampleRecordsJson + "}";
        var resp = DoRequest("POST", "/compliance/audit-trail/check", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>POST /api/v1/compliance/genomic-sanitizer/check</summary>
    public ComplianceResult ComplianceGenomicSanitizerCheck(string text)
    {
        var body = "{\"text\":" + JsonStr(text) + "}";
        var resp = DoRequest("POST", "/compliance/genomic-sanitizer/check", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>POST /api/v1/compliance/representation-robustness/check</summary>
    public ComplianceResult ComplianceRepresentationRobustnessCheck(
        string smiles, string model, int nVariants = 10)
    {
        var body = "{\"smiles\":" + JsonStr(smiles) + ",\"model\":" + JsonStr(model) +
                   ",\"n_variants\":" + nVariants + "}";
        var resp = DoRequest("POST", "/compliance/representation-robustness/check", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>POST /api/v1/compliance/feature-attribution/check</summary>
    public ComplianceResult ComplianceFeatureAttributionCheck(
        string smiles, string model, int topK = 10)
    {
        var body = "{\"smiles\":" + JsonStr(smiles) + ",\"model\":" + JsonStr(model) +
                   ",\"top_k\":" + topK + "}";
        var resp = DoRequest("POST", "/compliance/feature-attribution/check", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
    }

    /// <summary>POST /api/v1/compliance/engine-consensus/check</summary>
    public ComplianceResult ComplianceEngineConsensusCheck(int nQubits)
    {
        var body = "{\"n_qubits\":" + nQubits + "}";
        var resp = DoRequest("POST", "/compliance/engine-consensus/check", body);
        if (resp.Status != 200) throw new AqoeException(resp.Status);
        return new ComplianceResult(resp.Body);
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
