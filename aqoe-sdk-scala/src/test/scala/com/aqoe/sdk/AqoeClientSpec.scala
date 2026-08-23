package com.aqoe.sdk

import org.scalatest.funsuite.AnyFunSuite
import org.scalatest.BeforeAndAfterEach
import scala.collection.mutable

class AqoeClientSpec extends AnyFunSuite with BeforeAndAfterEach {

  private val mockQueue = mutable.Queue[(Int, String)]()
  private var lastMethod = ""
  private var lastUrl    = ""
  private var lastAuth   = ""
  private var lastBody   = ""

  private def mockHttp(method: String, url: String,
                        headers: Map[String, String], body: String): (Int, String) = {
    lastMethod = method; lastUrl = url
    lastAuth   = headers.getOrElse("Authorization", headers.getOrElse("X-License-Key", ""))
    lastBody   = body
    if (mockQueue.isEmpty) (200, "{}") else mockQueue.dequeue()
  }

  override def beforeEach(): Unit = {
    mockQueue.clear()
    lastMethod = ""; lastUrl = ""; lastAuth = ""; lastBody = ""
  }

  private def push(status: Int, body: String): Unit = mockQueue.enqueue((status, body))

  private def client(key: String = "aqoe_test_key") =
    new AqoeClient("http://localhost:8000", key, mockHttp)

  test("version constant") {
    assert(AqoeClient.Version == "1.0.0")
  }

  test("auth bearer") {
    push(200, """{"probability":0.9375,"engine":"rust_native","computation_ms":1.2}""")
    client().compute(1000)
    assert(lastAuth == "Bearer aqoe_test_key")
  }

  test("auth x-license-key") {
    push(200, """{"probability":0.5,"engine":"wasm","computation_ms":2.0}""")
    client("legacy_key").compute(100)
    assert(lastAuth == "legacy_key")
  }

  test("compute result") {
    push(200, """{"probability":0.9375,"engine":"rust_native","computation_ms":1.5}""")
    val r = client().compute(1000)
    assert(math.abs(r.probability - 0.9375) < 1e-5)
    assert(r.engine == "rust_native")
    assert(math.abs(r.computationMs - 1.5) < 1e-5)
  }

  test("compute error") {
    push(402, "")
    val ex = intercept[AqoeException] { client().compute(100) }
    assert(ex.status == 402)
  }

  test("compute url") {
    push(200, """{"probability":0.5,"engine":"wasm","computation_ms":0.8}""")
    client().compute(500)
    assert(lastUrl.contains("/api/v1/optimize"))
    assert(lastMethod == "POST")
  }

  test("screen result") {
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
    val r = client().screen(List("CC", "CCO"), "EGFR")
    assert(r.hitCount == 2)
    assert(r.hitsJson.contains("\"candidate_score\":0.58"))
    assert(lastMethod == "POST")
    assert(lastUrl.contains("/pharma/screen-smiles"))
  }

  test("screen empty error") {
    intercept[IllegalArgumentException] { client().screen(List.empty, "EGFR") }
  }

  test("admet success") {
    push(200, "{}")
    client().admet("CC(=O)O")
    // 2026-08-22 fix regression: admet() used to call /pharma/admet (needs
    // a `compounds` list, always 422s, confirmed live) instead of
    // /pharma/admet-smiles.
    assert(lastUrl.contains("/pharma/admet-smiles"))
  }

  test("admet empty error") {
    intercept[IllegalArgumentException] { client().admet("") }
  }

  test("health direct url") {
    push(200, "{}")
    client().health()
    assert(lastUrl == "http://localhost:8000/health")
  }

  test("health error") {
    push(503, "")
    val ex = intercept[AqoeException] { client().health() }
    assert(ex.status == 503)
  }

  test("credits balance") {
    push(200, """{"balance":42.5}""")
    val r = client().credits()
    assert(math.abs(r.balance - 42.5) < 1e-5)
    assert(lastMethod == "GET")
  }

  test("benchmark throughput") {
    push(200, """{"throughput_ops_sec":1234567.0}""")
    val r = client().benchmark()
    assert(math.abs(r.throughputOpsSec - 1234567.0) < 1.0)
  }

  test("developer create key") {
    push(201, """{"key_id":"kid1","key":"aqoe_live_xyz"}""")
    val r = client().developerCreateKey("my-app")
    assert(r.keyId == "kid1")
    assert(r.key   == "aqoe_live_xyz")
    assert(lastMethod == "POST")
  }

  test("developer list keys") {
    push(200, "{}")
    client().developerListKeys()
  }

  test("developer revoke key") {
    push(204, "")
    client().developerRevokeKey("kid1")
    assert(lastMethod == "DELETE")
    assert(lastUrl.contains("kid1"))
  }

  test("developer webhook events") {
    push(200, "{}")
    client().developerWebhookEvents(15)
    assert(lastUrl.contains("limit=15"))
  }

  test("cite strings") {
    val r = client().cite()
    assert(r.apa.contains("Mironov"))
    assert(r.bibtex.contains("mironov2026absolute"))
  }

  test("connection error") {
    val bad = new AqoeClient("http://localhost:8000", "aqoe_key",
                              (_, _, _, _) => (0, ""))
    intercept[AqoeException] { bad.compute(100) }
  }

  test("compliance assess sends system_id and domain") {
    push(200, """{"assessment_id":"a-1"}""")
    val r = client().complianceAssess("sys-1", "pharma")
    assert(lastUrl.contains("/compliance/article9/assess"))
    assert(lastBody.contains("\"system_id\":\"sys-1\""))
    assert(lastBody.contains("\"domain\":\"pharma\""))
    assert(!lastBody.contains("description"))
    assert(r.rawJson.contains("a-1"))
  }

  test("compliance report and gap analysis use assessment id") {
    push(200, """{"status":"ok"}""")
    client().complianceReport("assess-1")
    assert(lastUrl.contains("/compliance/article9/report/assess-1"))
    push(200, """{"status":"ok"}""")
    client().complianceGapAnalysis("assess-1")
    assert(lastUrl.contains("/compliance/article9/gap-analysis/assess-1"))
  }

  test("compliance data provenance check requires domain") {
    push(200, """{"status":"ok"}""")
    client().complianceDataProvenanceCheck("ds-1", "pharma",
      Some("""{"design_choices":"a real, sufficiently long design rationale","quality_attestation":true}"""))
    assert(lastBody.contains("\"dataset_id\":\"ds-1\""))
    assert(lastBody.contains("\"domain\":\"pharma\""))
    assert(lastBody.contains("\"quality_attestation\":true"))
    assert(!lastBody.contains("collection_origin_and_purpose"))
  }

  test("compliance human oversight check defaults biometric false") {
    push(200, """{"status":"ok"}""")
    client().complianceHumanOversightCheck("sys-1", "pharma", false,
      Some("""{"monitoring_and_anomaly_detection":"real-time drift monitor"}"""))
    assert(lastBody.contains("\"involves_biometric_identification\":false"))
    assert(lastBody.contains("\"monitoring_and_anomaly_detection\":\"real-time drift monitor\""))
  }

  test("compliance engine consensus check sends n_qubits") {
    push(200, """{"consensus":true}""")
    client().complianceEngineConsensusCheck(53)
    assert(lastUrl.contains("/compliance/engine-consensus/check"))
    assert(lastBody.contains("\"n_qubits\":53"))
  }
}
