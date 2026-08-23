package com.aqoe.sdk

import kotlin.test.*

class AqoeClientTest {

    private val mockQueue = ArrayDeque<Pair<Int, String>>()
    private var lastMethod = ""
    private var lastUrl    = ""
    private var lastAuth   = ""
    private var lastBody   = ""

    private fun mockHttp(method: String, url: String,
                          headers: Map<String, String>, body: String): Pair<Int, String> {
        lastMethod = method; lastUrl = url
        lastAuth   = headers["Authorization"] ?: headers["X-License-Key"] ?: ""
        lastBody   = body
        return if (mockQueue.isEmpty()) Pair(200, "{}") else mockQueue.removeFirst()
    }

    @BeforeTest
    fun setUp() {
        mockQueue.clear()
        lastMethod = ""; lastUrl = ""; lastAuth = ""; lastBody = ""
    }

    private fun push(status: Int, body: String) = mockQueue.addLast(Pair(status, body))

    private fun client(key: String = "aqoe_test_key") =
        AqoeClient("http://localhost:8000", key, HttpFunc(::mockHttp))

    @Test
    fun testVersion() {
        assertEquals("1.0.0", AqoeClient.VERSION)
    }

    @Test
    fun testAuthBearer() {
        push(200, """{"probability":0.9375,"engine":"rust_native","computation_ms":1.2}""")
        client().compute(1000)
        assertEquals("Bearer aqoe_test_key", lastAuth)
    }

    @Test
    fun testAuthXLicenseKey() {
        push(200, """{"probability":0.5,"engine":"wasm","computation_ms":2.0}""")
        client("legacy_key").compute(100)
        assertEquals("legacy_key", lastAuth)
    }

    @Test
    fun testComputeResult() {
        push(200, """{"probability":0.9375,"engine":"rust_native","computation_ms":1.5}""")
        val r = client().compute(1000)
        assertEquals(0.9375, r.probability, absoluteTolerance = 1e-5)
        assertEquals("rust_native", r.engine)
        assertEquals(1.5, r.computationMs, absoluteTolerance = 1e-5)
    }

    @Test
    fun testComputeError() {
        push(402, "")
        val ex = assertFailsWith<AqoeException> { client().compute(100) }
        assertEquals(402, ex.status)
    }

    @Test
    fun testComputeUrl() {
        push(200, """{"probability":0.5,"engine":"wasm","computation_ms":0.8}""")
        client().compute(500)
        assertTrue(lastUrl.contains("/api/v1/optimize"))
        assertEquals("POST", lastMethod)
    }

    @Test
    fun testScreenResult() {
        // 2026-08-22 fix: this mock used to fake "hits" as a bare integer
        // (`{"hits":5}`) and never checked which URL was actually called --
        // both hid real bugs: screen() called /pharma/screen (needs full
        // Compound objects, always 422s on plain SMILES, confirmed live)
        // instead of /pharma/screen-smiles, and "hits" is really an array
        // of compound objects, not a count.
        push(200, """{"hits":[
            {"id":"c0","smiles":"CC","candidate_score":0.58,"pains_alert":{"type":"NONE","count":0}},
            {"id":"c1","smiles":"CCO","candidate_score":0.31,"pains_alert":{"type":"NONE","count":0}}
        ]}""")
        val r = client().screen(listOf("CC", "CCO"), "EGFR")
        assertEquals(2, r.hitCount)
        assertTrue(r.hitsJson.contains("\"candidate_score\":0.58"))
        assertEquals("POST", lastMethod)
        assertTrue(lastUrl.contains("/pharma/screen-smiles"))
    }

    @Test
    fun testScreenEmptyError() {
        assertFailsWith<IllegalArgumentException> {
            client().screen(emptyList(), "EGFR")
        }
    }

    @Test
    fun testAdmetSuccess() {
        push(200, "{}")
        client().admet("CC(=O)O")
        // 2026-08-22 fix regression: admet() used to call /pharma/admet
        // (needs a `compounds` list, always 422s, confirmed live) instead
        // of /pharma/admet-smiles.
        assertTrue(lastUrl.contains("/pharma/admet-smiles"))
    }

    @Test
    fun testAdmetEmptyError() {
        assertFailsWith<IllegalArgumentException> { client().admet("") }
    }

    @Test
    fun testHealthDirectUrl() {
        push(200, "{}")
        client().health()
        assertEquals("http://localhost:8000/health", lastUrl)
    }

    @Test
    fun testHealthError() {
        push(503, "")
        val ex = assertFailsWith<AqoeException> { client().health() }
        assertEquals(503, ex.status)
    }

    @Test
    fun testCreditsBalance() {
        push(200, """{"balance":42.5}""")
        val r = client().credits()
        assertEquals(42.5, r.balance, absoluteTolerance = 1e-5)
        assertEquals("GET", lastMethod)
    }

    @Test
    fun testBenchmarkThroughput() {
        push(200, """{"throughput_ops_sec":1234567.0}""")
        val r = client().benchmark()
        assertEquals(1_234_567.0, r.throughputOpsSec, absoluteTolerance = 1.0)
    }

    @Test
    fun testDeveloperCreateKey() {
        push(201, """{"key_id":"kid1","key":"aqoe_live_xyz"}""")
        val r = client().developerCreateKey("my-app")
        assertEquals("kid1", r.keyId)
        assertEquals("aqoe_live_xyz", r.key)
        assertEquals("POST", lastMethod)
    }

    @Test
    fun testDeveloperListKeys() {
        push(200, "{}")
        client().developerListKeys()
    }

    @Test
    fun testDeveloperRevokeKey() {
        push(204, "")
        client().developerRevokeKey("kid1")
        assertEquals("DELETE", lastMethod)
        assertTrue(lastUrl.contains("kid1"))
    }

    @Test
    fun testDeveloperWebhookEvents() {
        push(200, "{}")
        client().developerWebhookEvents(15)
        assertTrue(lastUrl.contains("limit=15"))
    }

    @Test
    fun testCiteStrings() {
        val r = client().cite()
        assertTrue(r.apa.contains("Mironov"))
        assertTrue(r.bibtex.contains("mironov2026absolute"))
    }

    @Test
    fun testConnectionError() {
        val bad = AqoeClient("http://localhost:8000", "aqoe_key",
                              HttpFunc { _, _, _, _ -> Pair(0, "") })
        assertFailsWith<AqoeException> { bad.compute(100) }
    }

    @Test
    fun testComplianceAssessSendsSystemIdAndDomain() {
        push(200, """{"assessment_id":"a-1"}""")
        val r = client().complianceAssess("sys-1", "pharma")
        assertTrue(lastUrl.contains("/compliance/article9/assess"))
        assertTrue(lastBody.contains("\"system_id\":\"sys-1\""))
        assertTrue(lastBody.contains("\"domain\":\"pharma\""))
        assertFalse(lastBody.contains("description"))
        assertTrue(r.rawJson.contains("a-1"))
    }

    @Test
    fun testComplianceReportAndGapAnalysisUseAssessmentId() {
        push(200, """{"status":"ok"}""")
        client().complianceReport("assess-1")
        assertTrue(lastUrl.contains("/compliance/article9/report/assess-1"))
        push(200, """{"status":"ok"}""")
        client().complianceGapAnalysis("assess-1")
        assertTrue(lastUrl.contains("/compliance/article9/gap-analysis/assess-1"))
    }

    @Test
    fun testComplianceDataProvenanceCheckRequiresDomain() {
        push(200, """{"status":"ok"}""")
        client().complianceDataProvenanceCheck("ds-1", "pharma",
            """{"design_choices":"a real, sufficiently long design rationale","quality_attestation":true}""")
        assertTrue(lastBody.contains("\"dataset_id\":\"ds-1\""))
        assertTrue(lastBody.contains("\"domain\":\"pharma\""))
        assertTrue(lastBody.contains("\"quality_attestation\":true"))
        assertFalse(lastBody.contains("collection_origin_and_purpose"))
    }

    @Test
    fun testComplianceHumanOversightCheckDefaultsBiometricFalse() {
        push(200, """{"status":"ok"}""")
        client().complianceHumanOversightCheck("sys-1", "pharma", false,
            """{"monitoring_and_anomaly_detection":"real-time drift monitor"}""")
        assertTrue(lastBody.contains("\"involves_biometric_identification\":false"))
        assertTrue(lastBody.contains("\"monitoring_and_anomaly_detection\":\"real-time drift monitor\""))
    }

    @Test
    fun testComplianceEngineConsensusCheckSendsNQubits() {
        push(200, """{"consensus":true}""")
        client().complianceEngineConsensusCheck(53)
        assertTrue(lastUrl.contains("/compliance/engine-consensus/check"))
        assertTrue(lastBody.contains("\"n_qubits\":53"))
    }
}
