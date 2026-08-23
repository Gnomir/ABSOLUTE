// AQOE Swift SDK v1.0 — A.B.S.O.L.U.T.E. Quantum Optimization Engine client.
// Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA
//
// No external dependencies — uses only Foundation (URLSession, NSRegularExpression).
// Injectable HttpFunc closure for testing and custom HTTP backends.

import Foundation
#if canImport(FoundationNetworking)
// 2026-08-22 fix (found live-verifying the hits fix below via a real
// `swift test` in a Linux container -- swift-corelibs-foundation splits
// URLSession/URLRequest/HTTPURLResponse into a separate module on Linux;
// `import Foundation` alone, sufficient on Apple platforms, left this
// package unable to compile there at all: "cannot find 'URLRequest' in
// scope". Standard, minimal fix for cross-platform Foundation networking.
import FoundationNetworking
#endif

public final class AqoeClient {
    public static let version   = "1.0.0"
    private static let endpoint = "/api/v1"

    // ── Types ─────────────────────────────────────────────────────────────────

    /// Signature for an injectable HTTP transport.
    /// Returns (statusCode, responseBody). On connection error return (0, "").
    public typealias HttpFunc =
        (_ method: String, _ url: String,
         _ headers: [String: String], _ body: String) -> (Int, String)

    public struct AqoeError: Error {
        public let status: Int
        public init(_ status: Int) { self.status = status }
    }

    public struct ComputeResult {
        public let probability: Double
        public let engine: String
        public let computationMs: Double
    }

    /// 2026-08-22 fix: hits used to be a bare Int via getInt(r, "hits") --
    /// the real API's "hits" field is a JSON array of compound objects,
    /// not a count, so the digit-only regex never matched and every real
    /// call silently returned hits=0. This SDK deliberately has no JSON
    /// library dependency for response parsing, so rather than hand-roll a
    /// fragile per-field object parser, hitCount is computed correctly
    /// (top-level object count, not confused by nested fields like
    /// pains_alert) and the raw JSON array text is exposed for callers who
    /// want individual fields.
    public struct ScreenResult { public let hitCount: Int; public let hitsJson: String }
    public struct CreditsResult   { public let balance: Double }
    public struct BenchmarkResult { public let throughputOpsSec: Double }
    public struct DevKeyResult    { public let keyId: String; public let key: String }
    public struct CiteResult      { public let apa: String;   public let bibtex: String }
    public struct ComplianceResult { public let rawJson: String }

    // ── Fields ────────────────────────────────────────────────────────────────

    private let baseUrl: String
    private let apiKey:  String
    private let httpFn:  HttpFunc

    // ── Constructor ───────────────────────────────────────────────────────────

    public init(baseUrl: String  = "http://localhost:8000",
                apiKey:  String  = "",
                http:    HttpFunc? = nil) {
        self.baseUrl = baseUrl
        self.apiKey  = apiKey
        self.httpFn  = http ?? AqoeClient.defaultHttp
    }

    // ── Default HTTP transport ────────────────────────────────────────────────

    private static func defaultHttp(_ method: String, _ url: String,
                                     _ headers: [String: String],
                                     _ body: String) -> (Int, String) {
        guard let reqUrl = URL(string: url) else { return (0, "") }
        var req        = URLRequest(url: reqUrl)
        req.httpMethod = method
        headers.forEach { req.setValue($1, forHTTPHeaderField: $0) }
        if !body.isEmpty { req.httpBody = Data(body.utf8) }
        let sem    = DispatchSemaphore(value: 0)
        var result = (0, "")
        URLSession.shared.dataTask(with: req) { data, response, _ in
            if let r = response as? HTTPURLResponse {
                result = (r.statusCode,
                          data.flatMap { String(data: $0, encoding: .utf8) } ?? "")
            }
            sem.signal()
        }.resume()
        sem.wait()
        return result
    }

    // ── Internal helpers ──────────────────────────────────────────────────────

    private func authHeaders() -> [String: String] {
        var h = ["Content-Type": "application/json"]
        if apiKey.hasPrefix("aqoe_") {
            h["Authorization"] = "Bearer \(apiKey)"
        } else {
            h["X-License-Key"] = apiKey
        }
        return h
    }

    private func doRequest(_ method: String, _ path: String,
                            _ body: String = "") -> (Int, String) {
        httpFn(method, baseUrl + AqoeClient.endpoint + path, authHeaders(), body)
    }

    // 2026-08-22 fix: found live-verifying the hits fix above via a real
    // `swift test` run -- all three of these used "\\(" (a literal escaped
    // backslash followed by a literal "(") instead of Swift's actual
    // string-interpolation syntax "\(", so NSRegularExpression.
    // escapedPattern(for: key) was never evaluated at all; the compiled
    // pattern was the literal, unmatchable text "\(NSRegularExpression...".
    // Every real call to compute()/credits()/developerCreateKey()/
    // benchmark()/certify() silently returned 0.0/"" for every field --
    // confirmed via 7 real test failures once getStr/getNum's callers were
    // actually exercised (getInt's own former call site, "hits", was
    // replaced above by different logic that doesn't use this pattern at
    // all, which is why this had gone unnoticed).
    private func getNum(_ json: String, _ key: String) -> Double {
        let pattern = "\"\(NSRegularExpression.escapedPattern(for: key))\":([0-9.eE+\\-]+)"
        guard let re = try? NSRegularExpression(pattern: pattern),
              let m  = re.firstMatch(in: json, range: NSRange(json.startIndex..., in: json)),
              let gr = Range(m.range(at: 1), in: json) else { return 0.0 }
        return Double(json[gr]) ?? 0.0
    }

    private func getStr(_ json: String, _ key: String) -> String {
        let pattern = "\"\(NSRegularExpression.escapedPattern(for: key))\":\"([^\"]+)\""
        guard let re = try? NSRegularExpression(pattern: pattern),
              let m  = re.firstMatch(in: json, range: NSRange(json.startIndex..., in: json)),
              let gr = Range(m.range(at: 1), in: json) else { return "" }
        return String(json[gr])
    }

    private func getInt(_ json: String, _ key: String) -> Int {
        let pattern = "\"\(NSRegularExpression.escapedPattern(for: key))\":([0-9]+)"
        guard let re = try? NSRegularExpression(pattern: pattern),
              let m  = re.firstMatch(in: json, range: NSRange(json.startIndex..., in: json)),
              let gr = Range(m.range(at: 1), in: json) else { return 0 }
        return Int(json[gr]) ?? 0
    }

    /// Extracts the raw JSON array text for a "key":[...] field, correctly
    /// bracket-matched (handles nested objects/arrays inside each element,
    /// e.g. a hit's own pains_alert sub-object) -- unlike a naive regex,
    /// which cannot safely bound a nested structure.
    private func getArrayRaw(_ json: String, _ key: String) -> String {
        let needle = "\"\(key)\":["
        guard let needleRange = json.range(of: needle) else { return "[]" }
        let arrStart = json.index(before: needleRange.upperBound)
        var depth = 0
        var i = arrStart
        while i < json.endIndex {
            let c = json[i]
            if c == "[" || c == "{" {
                depth += 1
            } else if c == "]" || c == "}" {
                depth -= 1
                if depth == 0 {
                    return String(json[arrStart...i])
                }
            }
            i = json.index(after: i)
        }
        return "[]"
    }

    /// Counts top-level objects directly inside a JSON array (depth 1),
    /// ignoring nested objects deeper than that.
    private func countTopLevelObjects(_ arrayText: String) -> Int {
        var depth = 0
        var count = 0
        for c in arrayText {
            if c == "{" {
                if depth == 1 { count += 1 }
                depth += 1
            } else if c == "[" {
                depth += 1
            } else if c == "]" || c == "}" {
                depth -= 1
            }
        }
        return count
    }

    // ── Core API ──────────────────────────────────────────────────────────────

    /// POST /api/v1/optimize
    public func compute(qubits: Int, target: Double = 1.0) throws -> ComputeResult {
        let body = "{\"qubits\":\(qubits),\"target\":\(target)}"
        let (status, r) = doRequest("POST", "/optimize", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComputeResult(probability:   getNum(r, "probability"),
                              engine:        getStr(r, "engine"),
                              computationMs: getNum(r, "computation_ms"))
    }

    /// POST /api/v1/pharma/screen-smiles
    public func screen(compounds: [String], targetProtein: String,
                        topHits: Int = 10) throws -> ScreenResult {
        guard !compounds.isEmpty else {
            throw AqoeError(400)
        }
        let arr  = compounds.map { "\"\($0)\"" }.joined(separator: ",")
        let body = "{\"compounds\":[\(arr)],\"target_protein\":\"\(targetProtein)\"," +
                   "\"top_hits\":\(topHits)}"
        let (status, r) = doRequest("POST", "/pharma/screen-smiles", body)
        guard status == 200 else { throw AqoeError(status) }
        let hitsJson = getArrayRaw(r, "hits")
        return ScreenResult(hitCount: countTopLevelObjects(hitsJson), hitsJson: hitsJson)
    }

    /// POST /api/v1/pharma/admet-smiles
    public func admet(smiles: String) throws {
        guard !smiles.isEmpty else { throw AqoeError(400) }
        let body = "{\"smiles\":\"\(smiles)\"}"
        let (status, _) = doRequest("POST", "/pharma/admet-smiles", body)
        guard status == 200 else { throw AqoeError(status) }
    }

    /// POST /api/v1/{module}/optimize
    public func optimize(problemJson: String, module: String = "logistics") throws {
        let body = "{\"problem\":\(problemJson),\"module\":\"\(module)\"}"
        let (status, _) = doRequest("POST", "/\(module)/optimize", body)
        guard status == 200 else { throw AqoeError(status) }
    }

    /// GET /health  (no /api/v1 prefix)
    public func health() throws {
        let (status, _) = httpFn("GET", baseUrl + "/health", authHeaders(), "")
        guard status == 200 else { throw AqoeError(status) }
    }

    /// GET /api/v1/developer/credits
    public func credits() throws -> CreditsResult {
        let (status, r) = doRequest("GET", "/developer/credits")
        guard status == 200 else { throw AqoeError(status) }
        return CreditsResult(balance: getNum(r, "balance"))
    }

    /// GET /api/v1/benchmark/quick
    public func benchmark() throws -> BenchmarkResult {
        let (status, r) = doRequest("GET", "/benchmark/quick")
        guard status == 200 else { throw AqoeError(status) }
        return BenchmarkResult(throughputOpsSec: getNum(r, "throughput_ops_sec"))
    }

    // ── Developer API ─────────────────────────────────────────────────────────

    /// POST /api/v1/developer/keys
    public func developerCreateKey(name: String, tier: String = "starter",
                                    environment: String = "test") throws -> DevKeyResult {
        let body = "{\"name\":\"\(name)\",\"tier\":\"\(tier)\"," +
                   "\"environment\":\"\(environment)\"}"
        let (status, r) = doRequest("POST", "/developer/keys", body)
        guard status == 200 || status == 201 else { throw AqoeError(status) }
        return DevKeyResult(keyId: getStr(r, "key_id"), key: getStr(r, "key"))
    }

    /// GET /api/v1/developer/keys
    public func developerListKeys() throws {
        let (status, _) = doRequest("GET", "/developer/keys")
        guard status == 200 else { throw AqoeError(status) }
    }

    /// DELETE /api/v1/developer/keys/{keyId}
    public func developerRevokeKey(keyId: String) throws {
        let (status, _) = doRequest("DELETE", "/developer/keys/\(keyId)")
        guard status == 200 || status == 204 else { throw AqoeError(status) }
    }

    /// GET /api/v1/developer/keys/{keyId}/usage
    public func developerKeyUsage(keyId: String) throws {
        let (status, _) = doRequest("GET", "/developer/keys/\(keyId)/usage")
        guard status == 200 else { throw AqoeError(status) }
    }

    /// GET /api/v1/developer/tiers
    public func developerTiers() throws {
        let (status, _) = doRequest("GET", "/developer/tiers")
        guard status == 200 else { throw AqoeError(status) }
    }

    /// GET /api/v1/developer/webhooks/stats
    public func developerWebhookStats() throws {
        let (status, _) = doRequest("GET", "/developer/webhooks/stats")
        guard status == 200 else { throw AqoeError(status) }
    }

    /// GET /api/v1/developer/webhooks/events?limit=N
    public func developerWebhookEvents(limit: Int = 20) throws {
        let (status, _) = doRequest("GET", "/developer/webhooks/events?limit=\(limit)")
        guard status == 200 else { throw AqoeError(status) }
    }

    // ── EU AI Act certification ───────────────────────────────────────────────

    /// POST /api/v1/synergy/certified-nas
    public func certify(paramBudget: Int, taskType: String = "nlp", target: String = "balanced") throws -> [String: Any] {
        guard paramBudget >= 1000 else { throw AqoeError(400) }
        let body = "{\"param_budget\":\(paramBudget),\"task_type\":\"\(taskType)\",\"target\":\"\(target)\",\"eu_ai_act_compliance\":true}"
        let (status, resp) = doRequest("POST", "/synergy/certified-nas", body)
        guard status == 200 else { throw AqoeError(status) }
        return ["status": getStr(resp, "status"),
                "pipeline_time_ms": getNum(resp, "pipeline_time_ms"),
                "engine": getStr(resp, "engine")]
    }

    // ── Compliance: EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit ──────
    // Mirrors api/routes/compliance.py 1:1 (added 2026-08-23 -- see
    // audit/findings/K.md K-87/K-88). Free-text fields are escaped via
    // jsonStr() below rather than the naive "\(x)" interpolation used
    // elsewhere in this file for simple SMILES/name values -- this
    // file's own history (getStr/getNum's 2026-08-22 "\\(" vs "\(" bug)
    // is a direct caution about string-interpolation-escaping mistakes
    // in this exact codebase. Responses are returned as
    // ComplianceResult(rawJson) -- same "expose raw text, don't
    // hand-roll a fragile per-field parser" philosophy as
    // ScreenResult.hitsJson above.

    private func jsonStr(_ s: String) -> String {
        var out = "\""
        for c in s {
            switch c {
            case "\\": out += "\\\\"
            case "\"": out += "\\\""
            case "\n": out += "\\n"
            case "\r": out += "\\r"
            case "\t": out += "\\t"
            default:   out.append(c)
            }
        }
        out += "\""
        return out
    }

    private func jsonBool(_ b: Bool) -> String { b ? "true" : "false" }

    private func extractInner(_ extraFieldsJson: String?) -> String {
        guard let s = extraFieldsJson, !s.isEmpty,
              let openIdx = s.firstIndex(of: "{"),
              let closeIdx = s.lastIndex(of: "}"),
              openIdx < closeIdx else { return "" }
        let innerStart = s.index(after: openIdx)
        return innerStart < closeIdx ? String(s[innerStart..<closeIdx]) : ""
    }

    /// POST /api/v1/compliance/article9/assess
    public func complianceAssess(systemId: String, domain: String, qubits: Int = 1023,
                                  hasLogging: Bool = true, hasHumanOversight: Bool = true,
                                  energyKwh: Double = 0.0001,
                                  description: String? = nil) throws -> ComplianceResult {
        var body = "{\"system_id\":\(jsonStr(systemId)),\"domain\":\(jsonStr(domain))," +
            "\"qubits\":\(qubits),\"has_logging\":\(jsonBool(hasLogging))," +
            "\"has_human_oversight\":\(jsonBool(hasHumanOversight))," +
            "\"energy_kwh\":\(energyKwh)"
        if let d = description { body += ",\"description\":\(jsonStr(d))" }
        body += "}"
        let (status, r) = doRequest("POST", "/compliance/article9/assess", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// GET /api/v1/compliance/article9/report/{assessmentId}
    public func complianceReport(assessmentId: String) throws -> ComplianceResult {
        let (status, r) = doRequest("GET", "/compliance/article9/report/\(assessmentId)")
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// GET /api/v1/compliance/article9/gap-analysis/{assessmentId}
    public func complianceGapAnalysis(assessmentId: String) throws -> ComplianceResult {
        let (status, r) = doRequest("GET", "/compliance/article9/gap-analysis/\(assessmentId)")
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/article9/certify
    public func complianceCertify(systemId: String, assessmentId: String,
                                   includeEvidencePackage: Bool = false,
                                   includeAiComponents: Bool = false,
                                   includeDeclarationTemplate: Bool = false) throws -> ComplianceResult {
        let body = "{\"system_id\":\(jsonStr(systemId)),\"assessment_id\":\(jsonStr(assessmentId))," +
            "\"include_evidence_package\":\(jsonBool(includeEvidencePackage))," +
            "\"include_ai_components\":\(jsonBool(includeAiComponents))," +
            "\"include_declaration_template\":\(jsonBool(includeDeclarationTemplate))}"
        let (status, r) = doRequest("POST", "/compliance/article9/certify", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/article9/full-package
    public func complianceFullPackage(systemId: String, domain: String, qubits: Int = 1023,
                                       hasLogging: Bool = true, hasHumanOversight: Bool = true,
                                       energyKwh: Double = 0.0001, description: String? = nil,
                                       includeAiComponents: Bool = false) throws -> ComplianceResult {
        var body = "{\"system_id\":\(jsonStr(systemId)),\"domain\":\(jsonStr(domain))," +
            "\"qubits\":\(qubits),\"has_logging\":\(jsonBool(hasLogging))," +
            "\"has_human_oversight\":\(jsonBool(hasHumanOversight))," +
            "\"energy_kwh\":\(energyKwh)," +
            "\"include_ai_components\":\(jsonBool(includeAiComponents))"
        if let d = description { body += ",\"description\":\(jsonStr(d))" }
        body += "}"
        let (status, r) = doRequest("POST", "/compliance/article9/full-package", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// GET /api/v1/compliance/standards
    public func complianceStandards() throws -> ComplianceResult {
        let (status, r) = doRequest("GET", "/compliance/standards")
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// GET /api/v1/compliance/domains
    public func complianceDomains() throws -> ComplianceResult {
        let (status, r) = doRequest("GET", "/compliance/domains")
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/pipeline-drift/scan
    public func compliancePipelineDriftScan(sourceCode: String,
                                             filename: String = "client_pipeline") throws -> ComplianceResult {
        let body = "{\"source_code\":\(jsonStr(sourceCode)),\"filename\":\(jsonStr(filename))}"
        let (status, r) = doRequest("POST", "/compliance/pipeline-drift/scan", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/data-provenance/check. extraFieldsJson: optional
    /// raw JSON object fragment/full object, e.g.
    /// `{"design_choices":"...","quality_attestation":true}`, merged into the
    /// body -- same "raw JSON passthrough" idiom this file already uses for
    /// optimize()'s problemJson parameter.
    public func complianceDataProvenanceCheck(datasetId: String, domain: String,
                                               extraFieldsJson: String? = nil) throws -> ComplianceResult {
        var body = "{\"dataset_id\":\(jsonStr(datasetId)),\"domain\":\(jsonStr(domain))"
        let inner = extractInner(extraFieldsJson)
        if !inner.isEmpty { body += ",\(inner)" }
        body += "}"
        let (status, r) = doRequest("POST", "/compliance/data-provenance/check", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/human-oversight/check. extraFieldsJson: optional
    /// raw JSON object fragment/full object, e.g.
    /// `{"monitoring_and_anomaly_detection":"..."}`.
    public func complianceHumanOversightCheck(systemId: String, domain: String,
                                               involvesBiometricIdentification: Bool = false,
                                               extraFieldsJson: String? = nil) throws -> ComplianceResult {
        var body = "{\"system_id\":\(jsonStr(systemId)),\"domain\":\(jsonStr(domain))," +
            "\"involves_biometric_identification\":\(jsonBool(involvesBiometricIdentification))"
        let inner = extractInner(extraFieldsJson)
        if !inner.isEmpty { body += ",\(inner)" }
        body += "}"
        let (status, r) = doRequest("POST", "/compliance/human-oversight/check", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/data-bias/check
    public func complianceDataBiasCheck(datasetId: String, smiles: [String]) throws -> ComplianceResult {
        let arr = smiles.map { jsonStr($0) }.joined(separator: ",")
        let body = "{\"dataset_id\":\(jsonStr(datasetId)),\"smiles\":[\(arr)]}"
        let (status, r) = doRequest("POST", "/compliance/data-bias/check", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/uncertainty-quantification/check
    public func complianceUncertaintyQuantificationCheck(smiles: String, model: String) throws -> ComplianceResult {
        let body = "{\"smiles\":\(jsonStr(smiles)),\"model\":\(jsonStr(model))}"
        let (status, r) = doRequest("POST", "/compliance/uncertainty-quantification/check", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/audit-trail/check. sampleRecordsJson: raw JSON
    /// array string, e.g. `[{"timestamp":"...","user_id":"u1"}]`.
    public func complianceAuditTrailCheck(sampleRecordsJson: String) throws -> ComplianceResult {
        let body = "{\"sample_records\":\(sampleRecordsJson)}"
        let (status, r) = doRequest("POST", "/compliance/audit-trail/check", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/genomic-sanitizer/check
    public func complianceGenomicSanitizerCheck(text: String) throws -> ComplianceResult {
        let body = "{\"text\":\(jsonStr(text))}"
        let (status, r) = doRequest("POST", "/compliance/genomic-sanitizer/check", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/representation-robustness/check
    public func complianceRepresentationRobustnessCheck(smiles: String, model: String,
                                                         nVariants: Int = 10) throws -> ComplianceResult {
        let body = "{\"smiles\":\(jsonStr(smiles)),\"model\":\(jsonStr(model))," +
            "\"n_variants\":\(nVariants)}"
        let (status, r) = doRequest("POST", "/compliance/representation-robustness/check", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/feature-attribution/check
    public func complianceFeatureAttributionCheck(smiles: String, model: String,
                                                   topK: Int = 10) throws -> ComplianceResult {
        let body = "{\"smiles\":\(jsonStr(smiles)),\"model\":\(jsonStr(model))," +
            "\"top_k\":\(topK)}"
        let (status, r) = doRequest("POST", "/compliance/feature-attribution/check", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    /// POST /api/v1/compliance/engine-consensus/check
    public func complianceEngineConsensusCheck(nQubits: Int) throws -> ComplianceResult {
        let body = "{\"n_qubits\":\(nQubits)}"
        let (status, r) = doRequest("POST", "/compliance/engine-consensus/check", body)
        guard status == 200 else { throw AqoeError(status) }
        return ComplianceResult(rawJson: r)
    }

    // ── Utility ───────────────────────────────────────────────────────────────

    /// Return APA and BibTeX citation for the AQOE engine.
    public func cite() -> CiteResult {
        let apa    = "Mironov, M. V. (2026). A.B.S.O.L.U.T.E. O(1) Analytical Amplitude " +
                     "Amplification Engine [AQOE]. \(baseUrl)/api/v1"
        let bibtex = "@misc{mironov2026absolute,\n  author = {Mironov, Mykhailo Viktorovych},\n" +
                     "  title  = {A.B.S.O.L.U.T.E. AQOE -- O(1) Amplitude Amplification Engine},\n" +
                     "  year   = {2026}\n}"
        return CiteResult(apa: apa, bibtex: bibtex)
    }
}
