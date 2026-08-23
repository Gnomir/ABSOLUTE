import XCTest
@testable import Aqoe

final class AqoeClientTests: XCTestCase {

    // ── Mock infrastructure ───────────────────────────────────────────────────

    var mockQueue: [(Int, String)] = []
    var lastMethod = ""
    var lastUrl    = ""
    var lastAuth   = ""
    var lastBody   = ""

    func mockHttp(_ method: String, _ url: String,
                   _ headers: [String: String], _ body: String) -> (Int, String) {
        lastMethod = method; lastUrl = url
        lastAuth   = headers["Authorization"] ?? headers["X-License-Key"] ?? ""
        lastBody   = body
        return mockQueue.isEmpty ? (200, "{}") : mockQueue.removeFirst()
    }

    override func setUp() {
        super.setUp()
        mockQueue  = []
        lastMethod = ""; lastUrl = ""; lastAuth = ""; lastBody = ""
    }

    func push(_ status: Int, _ body: String) { mockQueue.append((status, body)) }

    func client(_ key: String = "aqoe_test_key") -> AqoeClient {
        AqoeClient(baseUrl: "http://localhost:8000", apiKey: key, http: mockHttp)
    }

    // ── Tests ─────────────────────────────────────────────────────────────────

    func testVersion() {
        XCTAssertEqual(AqoeClient.version, "1.0.0")
    }

    func testAuthBearer() throws {
        push(200, "{\"probability\":0.9375,\"engine\":\"rust_native\",\"computation_ms\":1.2}")
        _ = try client().compute(qubits: 1000)
        XCTAssertEqual(lastAuth, "Bearer aqoe_test_key")
    }

    func testAuthXLicenseKey() throws {
        push(200, "{\"probability\":0.5,\"engine\":\"wasm\",\"computation_ms\":2.0}")
        _ = try client("legacy_key").compute(qubits: 100)
        XCTAssertEqual(lastAuth, "legacy_key")
    }

    func testComputeResult() throws {
        push(200, "{\"probability\":0.9375,\"engine\":\"rust_native\",\"computation_ms\":1.5}")
        let r = try client().compute(qubits: 1000)
        XCTAssertEqual(r.probability,    0.9375,        accuracy: 1e-5)
        XCTAssertEqual(r.engine,         "rust_native")
        XCTAssertEqual(r.computationMs,  1.5,           accuracy: 1e-5)
    }

    func testComputeError() {
        push(402, "")
        XCTAssertThrowsError(try client().compute(qubits: 100)) { error in
            XCTAssertEqual((error as? AqoeClient.AqoeError)?.status, 402)
        }
    }

    func testComputeUrl() throws {
        push(200, "{\"probability\":0.5,\"engine\":\"wasm\",\"computation_ms\":0.8}")
        _ = try client().compute(qubits: 500)
        XCTAssertTrue(lastUrl.contains("/api/v1/optimize"))
        XCTAssertEqual(lastMethod, "POST")
    }

    func testScreenResult() throws {
        // 2026-08-22 fix: this mock used to fake "hits" as a bare integer
        // ("{\"hits\":5}"), matching the SDK's old, wrong `hits: Int`
        // field -- the real /pharma/screen-smiles response's "hits" is an
        // array of compound objects, including nested sub-objects
        // (pains_alert), which the old mock never exercised at all.
        push(200, "{\"hits\":[" +
            "{\"id\":\"c0\",\"smiles\":\"CC\",\"candidate_score\":0.58," +
            "\"pains_alert\":{\"type\":\"NONE\",\"count\":0}}," +
            "{\"id\":\"c1\",\"smiles\":\"CCO\",\"candidate_score\":0.31," +
            "\"pains_alert\":{\"type\":\"NONE\",\"count\":0}}" +
            "]}")
        let r = try client().screen(compounds: ["CC", "CCO"], targetProtein: "EGFR")
        XCTAssertEqual(r.hitCount, 2)
        XCTAssertTrue(r.hitsJson.contains("\"candidate_score\":0.58"))
        XCTAssertEqual(lastMethod, "POST")
    }

    func testScreenEmptyError() {
        XCTAssertThrowsError(
            try client().screen(compounds: [], targetProtein: "EGFR"))
    }

    func testAdmetSuccess() {
        push(200, "{}")
        XCTAssertNoThrow(try client().admet(smiles: "CC(=O)O"))
    }

    func testAdmetEmptyError() {
        XCTAssertThrowsError(try client().admet(smiles: ""))
    }

    func testHealthDirectUrl() throws {
        push(200, "{}")
        try client().health()
        XCTAssertEqual(lastUrl, "http://localhost:8000/health")
    }

    func testHealthError() {
        push(503, "")
        XCTAssertThrowsError(try client().health())
    }

    func testCreditsBalance() throws {
        push(200, "{\"balance\":42.5}")
        let r = try client().credits()
        XCTAssertEqual(r.balance, 42.5, accuracy: 1e-5)
        XCTAssertEqual(lastMethod, "GET")
    }

    func testBenchmarkThroughput() throws {
        push(200, "{\"throughput_ops_sec\":1234567.0}")
        let r = try client().benchmark()
        XCTAssertEqual(r.throughputOpsSec, 1_234_567.0, accuracy: 1.0)
    }

    func testDeveloperCreateKey() throws {
        push(201, "{\"key_id\":\"kid1\",\"key\":\"aqoe_live_xyz\"}")
        let r = try client().developerCreateKey(name: "my-app")
        XCTAssertEqual(r.keyId,    "kid1")
        XCTAssertEqual(r.key,      "aqoe_live_xyz")
        XCTAssertEqual(lastMethod, "POST")
    }

    func testDeveloperListKeys() {
        push(200, "{}")
        XCTAssertNoThrow(try client().developerListKeys())
    }

    func testDeveloperRevokeKey() throws {
        push(204, "")
        try client().developerRevokeKey(keyId: "kid1")
        XCTAssertEqual(lastMethod, "DELETE")
        XCTAssertTrue(lastUrl.contains("kid1"))
    }

    func testDeveloperWebhookEvents() throws {
        push(200, "{}")
        try client().developerWebhookEvents(limit: 15)
        XCTAssertTrue(lastUrl.contains("limit=15"))
    }

    func testCiteStrings() {
        let r = client().cite()
        XCTAssertTrue(r.apa.contains("Mironov"))
        XCTAssertTrue(r.bibtex.contains("mironov2026absolute"))
    }

    func testConnectionError() {
        let bad = AqoeClient(baseUrl: "http://localhost:8000",
                              apiKey:  "aqoe_key",
                              http:    { _, _, _, _ in (0, "") })
        XCTAssertThrowsError(try bad.compute(qubits: 100))
    }

    // ── Compliance ────────────────────────────────────────────────────────────

    func testComplianceAssessSendsSystemIdAndDomain() throws {
        push(200, "{\"assessment_id\":\"a-1\"}")
        let r = try client().complianceAssess(systemId: "sys-1", domain: "pharma")
        XCTAssertTrue(lastUrl.contains("/compliance/article9/assess"))
        XCTAssertTrue(lastBody.contains("\"system_id\":\"sys-1\""))
        XCTAssertTrue(lastBody.contains("\"domain\":\"pharma\""))
        XCTAssertFalse(lastBody.contains("description"))
        XCTAssertTrue(r.rawJson.contains("a-1"))
    }

    func testComplianceReportAndGapAnalysisUseAssessmentId() throws {
        push(200, "{\"status\":\"ok\"}")
        _ = try client().complianceReport(assessmentId: "assess-1")
        XCTAssertTrue(lastUrl.contains("/compliance/article9/report/assess-1"))
        push(200, "{\"status\":\"ok\"}")
        _ = try client().complianceGapAnalysis(assessmentId: "assess-1")
        XCTAssertTrue(lastUrl.contains("/compliance/article9/gap-analysis/assess-1"))
    }

    func testComplianceDataProvenanceCheckRequiresDomain() throws {
        push(200, "{\"status\":\"ok\"}")
        _ = try client().complianceDataProvenanceCheck(
            datasetId: "ds-1", domain: "pharma",
            extraFieldsJson: "{\"design_choices\":\"a real, sufficiently long design rationale\",\"quality_attestation\":true}")
        XCTAssertTrue(lastBody.contains("\"dataset_id\":\"ds-1\""))
        XCTAssertTrue(lastBody.contains("\"domain\":\"pharma\""))
        XCTAssertTrue(lastBody.contains("\"quality_attestation\":true"))
        XCTAssertFalse(lastBody.contains("collection_origin_and_purpose"))
    }

    func testComplianceHumanOversightCheckDefaultsBiometricFalse() throws {
        push(200, "{\"status\":\"ok\"}")
        _ = try client().complianceHumanOversightCheck(
            systemId: "sys-1", domain: "pharma",
            extraFieldsJson: "{\"monitoring_and_anomaly_detection\":\"real-time drift monitor\"}")
        XCTAssertTrue(lastBody.contains("\"involves_biometric_identification\":false"))
        XCTAssertTrue(lastBody.contains("\"monitoring_and_anomaly_detection\":\"real-time drift monitor\""))
    }

    func testComplianceEngineConsensusCheckSendsNQubits() throws {
        push(200, "{\"consensus\":true}")
        _ = try client().complianceEngineConsensusCheck(nQubits: 53)
        XCTAssertTrue(lastUrl.contains("/compliance/engine-consensus/check"))
        XCTAssertTrue(lastBody.contains("\"n_qubits\":53"))
    }
}
