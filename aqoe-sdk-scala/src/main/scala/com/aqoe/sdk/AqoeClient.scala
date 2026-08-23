package com.aqoe.sdk

import java.net.{HttpURLConnection, URL}
import scala.util.Try
import scala.util.matching.Regex

case class AqoeException(status: Int) extends Exception(s"aqoe: HTTP $status")

case class ComputeResult(probability: Double, engine: String, computationMs: Double)

/**
 * 2026-08-22 fix: hits used to be a bare Int via `getInt(resp, "hits")` --
 * the real API's "hits" field is a JSON array of compound objects, not a
 * count, so the digit-only regex never matched and every real call
 * silently returned hits=0. This SDK deliberately has no JSON library
 * dependency, so rather than hand-roll a fragile per-field object parser,
 * hitCount is computed correctly (top-level object count, not confused by
 * nested fields like pains_alert) and the raw JSON array text is exposed
 * for callers who want individual fields.
 */
case class ScreenResult(hitCount: Int, hitsJson: String)
case class CreditsResult(balance: Double)
case class BenchmarkResult(throughputOpsSec: Double)
case class DevKeyResult(keyId: String, key: String)
case class CiteResult(apa: String, bibtex: String)
case class ComplianceResult(rawJson: String)

object AqoeClient {
  val Version     = "1.0.0"
  val ApiEndpoint = "/api/v1"

  type HttpFunc = (String, String, Map[String, String], String) => (Int, String)

  val defaultHttp: HttpFunc = (method, url, headers, body) =>
    Try {
      val conn = new URL(url).openConnection().asInstanceOf[HttpURLConnection]
      conn.setRequestMethod(method)
      headers.foreach { case (k, v) => conn.setRequestProperty(k, v) }
      if (body.nonEmpty) {
        conn.setDoOutput(true)
        conn.getOutputStream.write(body.getBytes("UTF-8"))
      }
      val code = conn.getResponseCode
      val text = Try(
        scala.io.Source.fromInputStream(conn.getInputStream).mkString
      ).getOrElse(
        Try(scala.io.Source.fromInputStream(conn.getErrorStream).mkString).getOrElse("")
      )
      (code, text)
    }.getOrElse((0, ""))
}

class AqoeClient(
  val baseUrl: String  = "http://localhost:8000",
  val apiKey:  String  = "",
  val http:    AqoeClient.HttpFunc = AqoeClient.defaultHttp
) {
  import AqoeClient._

  private def authHeaders: Map[String, String] = {
    val base = Map("Content-Type" -> "application/json")
    if (apiKey.startsWith("aqoe_")) base + ("Authorization" -> s"Bearer $apiKey")
    else base + ("X-License-Key" -> apiKey)
  }

  private def request(method: String, path: String, body: String = ""): (Int, String) =
    Try(http(method, baseUrl + ApiEndpoint + path, authHeaders, body)).getOrElse((0, ""))

  private def getNum(json: String, key: String): Double =
    new Regex(s""""${Regex.quote(key)}":\\s*([0-9.eE+\\-]+)""")
      .findFirstMatchIn(json).map(_.group(1).toDouble).getOrElse(0.0)

  // 2026-08-22 fix: found while verifying the screen/admet fixes below via
  // a real sbt build -- the raw-string regex had a stray extra `"` right
  // before the closing `)`, an invalid regex that threw
  // PatternSyntaxException on every call (compute(), developerCreateKey(),
  // certify() all use getStr() for "engine"/"key_id"/"key"/"status" --
  // every one of those calls crashed, not just returned wrong data).
  private def getStr(json: String, key: String): String =
    new Regex("\"" + Regex.quote(key) + "\":\\s*\"([^\"]*)\"")
      .findFirstMatchIn(json).map(_.group(1)).getOrElse("")

  private def getInt(json: String, key: String): Int =
    new Regex(s""""${Regex.quote(key)}":\\s*(\\d+)""")
      .findFirstMatchIn(json).map(_.group(1).toInt).getOrElse(0)

  /** Extracts the raw JSON array text for a "key":[...] field, correctly
   *  bracket-matched (handles nested objects/arrays inside each element,
   *  e.g. a hit's own pains_alert sub-object) -- unlike a naive regex,
   *  which cannot safely bound a nested structure. */
  private def getArrayRaw(json: String, key: String): String = {
    val needle = s""""$key":["""
    val start = json.indexOf(needle)
    if (start == -1) return "[]"
    val arrStart = start + needle.length - 1
    var depth = 0
    var i = arrStart
    while (i < json.length) {
      json.charAt(i) match {
        case '[' | '{' => depth += 1
        case ']' | '}' =>
          depth -= 1
          if (depth == 0) return json.substring(arrStart, i + 1)
        case _ =>
      }
      i += 1
    }
    "[]"
  }

  /** Counts top-level objects directly inside a JSON array (depth 1),
   *  ignoring nested objects deeper than that. */
  private def countTopLevelObjects(arrayText: String): Int = {
    var depth = 0
    var count = 0
    for (c <- arrayText) {
      c match {
        case '{' => if (depth == 1) count += 1; depth += 1
        case '[' => depth += 1
        case ']' | '}' => depth -= 1
        case _ =>
      }
    }
    count
  }

  def compute(qubits: Int, target: Double = 1.0): ComputeResult = {
    val body = s"""{"qubits":$qubits,"target":$target}"""
    val (status, resp) = request("POST", "/optimize", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComputeResult(getNum(resp, "probability"), getStr(resp, "engine"), getNum(resp, "computation_ms"))
  }

  def screen(compounds: List[String], targetProtein: String, topHits: Int = 10): ScreenResult = {
    require(compounds.nonEmpty, "compounds must not be empty")
    val list = compounds.map(c => s""""$c"""").mkString(",")
    // 2026-08-22 fix: this called POST /pharma/screen (through ApiEndpoint
    // -> /api/v1/pharma/screen), which requires full Compound objects
    // (id/smiles/molecular_weight/logp/hbd/hba, with molecular_weight
    // having no default) -- sending plain SMILES strings there always
    // failed with HTTP 422 ("Input should be a valid dictionary or
    // object"), confirmed live. The SMILES-native endpoint is
    // /pharma/screen-smiles (api/routes/pharma.py) -- every real call
    // through this SDK failed before this fix, not just returned wrong data.
    val body = s"""{"compounds":[$list],"target_protein":"$targetProtein","top_hits":$topHits}"""
    val (status, resp) = request("POST", "/pharma/screen-smiles", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    val hitsJson = getArrayRaw(resp, "hits")
    ScreenResult(countTopLevelObjects(hitsJson), hitsJson)
  }

  def admet(smiles: String): Map[String, Any] = {
    require(smiles.nonEmpty, "smiles must not be empty")
    // 2026-08-22 fix: same class of bug as screen() above -- this called
    // POST /pharma/admet (requires a `compounds` list of full Compound
    // objects, confirmed live: HTTP 422 "Field required: compounds") with
    // a `{"smiles": ...}` body that endpoint doesn't accept at all. The
    // SMILES-native endpoint is /pharma/admet-smiles.
    val (status, _) = request("POST", "/pharma/admet-smiles", s"""{"smiles":"$smiles"}""")
    if (status == 0 || status >= 400) throw AqoeException(status)
    Map.empty
  }

  def optimize(problemJson: String, module: String = "logistics"): Map[String, Any] = {
    val body = s"""{"problem":$problemJson,"module":"$module"}"""
    val (status, _) = request("POST", "/optimize", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    Map.empty
  }

  def health(): Unit = {
    val (status, _) = Try(http("GET", s"$baseUrl/health", authHeaders, "")).getOrElse((0, ""))
    if (status == 0 || status >= 400) throw AqoeException(status)
  }

  def credits(): CreditsResult = {
    val (status, resp) = request("GET", "/credits")
    if (status == 0 || status >= 400) throw AqoeException(status)
    CreditsResult(getNum(resp, "balance"))
  }

  def benchmark(): BenchmarkResult = {
    val (status, resp) = request("GET", "/benchmark")
    if (status == 0 || status >= 400) throw AqoeException(status)
    BenchmarkResult(getNum(resp, "throughput_ops_sec"))
  }

  def developerCreateKey(name: String, tier: String = "starter", environment: String = "live"): DevKeyResult = {
    val body = s"""{"name":"$name","tier":"$tier","environment":"$environment"}"""
    val (status, resp) = request("POST", "/developer/keys", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    DevKeyResult(getStr(resp, "key_id"), getStr(resp, "key"))
  }

  def developerListKeys(): Map[String, Any] = {
    val (status, _) = request("GET", "/developer/keys")
    if (status == 0 || status >= 400) throw AqoeException(status)
    Map.empty
  }

  def developerRevokeKey(keyId: String): Unit = {
    val (status, _) = Try(http("DELETE", s"$baseUrl$ApiEndpoint/developer/keys/$keyId", authHeaders, "")).getOrElse((0, ""))
    if (status == 0 || status >= 400) throw AqoeException(status)
  }

  def developerKeyUsage(keyId: String): Map[String, Any] = {
    val (status, _) = request("GET", s"/developer/keys/$keyId/usage")
    if (status == 0 || status >= 400) throw AqoeException(status)
    Map.empty
  }

  def developerTiers(): Map[String, Any] = {
    val (status, _) = request("GET", "/developer/tiers")
    if (status == 0 || status >= 400) throw AqoeException(status)
    Map.empty
  }

  def developerWebhookStats(): Map[String, Any] = {
    val (status, _) = request("GET", "/developer/webhooks/stats")
    if (status == 0 || status >= 400) throw AqoeException(status)
    Map.empty
  }

  def developerWebhookEvents(limit: Int = 50): Map[String, Any] = {
    val (status, _) = request("GET", s"/developer/webhooks/events?limit=$limit")
    if (status == 0 || status >= 400) throw AqoeException(status)
    Map.empty
  }

  def certify(paramBudget: Int, taskType: String = "nlp", target: String = "balanced"): Map[String, Any] = {
    require(paramBudget >= 1000, "param_budget must be >= 1000")
    val body = s"""{"param_budget":$paramBudget,"task_type":"$taskType","target":"$target","eu_ai_act_compliance":true}"""
    val (status, resp) = request("POST", "/synergy/certified-nas", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    Map("status" -> getStr(resp, "status"), "pipeline_time_ms" -> getNum(resp, "pipeline_time_ms"),
        "engine" -> getStr(resp, "engine"))
  }

  // ── Compliance: EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit ──────
  // Mirrors api/routes/compliance.py 1:1 (added 2026-08-23 -- see
  // audit/findings/K.md K-87/K-88). Free-text fields are escaped via
  // jsonStr() below rather than the naive s"...$x..." interpolation used
  // elsewhere in this file for simple SMILES/name values -- this file's
  // own history (getStr()'s 2026-08-22 raw-string regex bug) is a
  // caution about string-quoting subtleties in this exact codebase.
  // Responses are returned as ComplianceResult(rawJson) -- same "expose
  // raw text, don't hand-roll a fragile per-field parser" philosophy as
  // ScreenResult.hitsJson above.

  private def jsonStr(s: String): String = {
    val sb = new StringBuilder("\"")
    for (c <- s) c match {
      case '\\' => sb.append("\\\\")
      case '"'  => sb.append("\\\"")
      case '\n' => sb.append("\\n")
      case '\r' => sb.append("\\r")
      case '\t' => sb.append("\\t")
      case _    => sb.append(c)
    }
    sb.append('"')
    sb.toString
  }

  private def jsonBool(b: Boolean): String = if (b) "true" else "false"

  private def extractInner(extraFieldsJson: Option[String]): String = extraFieldsJson match {
    case None => ""
    case Some(s) if s.isEmpty => ""
    case Some(s) =>
      val open = s.indexOf('{')
      val close = s.lastIndexOf('}')
      if (open < 0 || close < 0 || close <= open + 1) "" else s.substring(open + 1, close)
  }

  def complianceAssess(
    systemId: String, domain: String, qubits: Int = 1023,
    hasLogging: Boolean = true, hasHumanOversight: Boolean = true,
    energyKwh: Double = 0.0001, description: Option[String] = None
  ): ComplianceResult = {
    val sb = new StringBuilder("{")
    sb.append("\"system_id\":").append(jsonStr(systemId)).append(',')
    sb.append("\"domain\":").append(jsonStr(domain)).append(',')
    sb.append("\"qubits\":").append(qubits).append(',')
    sb.append("\"has_logging\":").append(jsonBool(hasLogging)).append(',')
    sb.append("\"has_human_oversight\":").append(jsonBool(hasHumanOversight)).append(',')
    sb.append("\"energy_kwh\":").append(energyKwh)
    description.foreach(d => sb.append(",\"description\":").append(jsonStr(d)))
    sb.append('}')
    val (status, resp) = request("POST", "/compliance/article9/assess", sb.toString)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceReport(assessmentId: String): ComplianceResult = {
    val (status, resp) = request("GET", s"/compliance/article9/report/$assessmentId")
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceGapAnalysis(assessmentId: String): ComplianceResult = {
    val (status, resp) = request("GET", s"/compliance/article9/gap-analysis/$assessmentId")
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceCertify(
    systemId: String, assessmentId: String,
    includeEvidencePackage: Boolean = false, includeAiComponents: Boolean = false,
    includeDeclarationTemplate: Boolean = false
  ): ComplianceResult = {
    val body = "{\"system_id\":" + jsonStr(systemId) + ",\"assessment_id\":" + jsonStr(assessmentId) +
      ",\"include_evidence_package\":" + jsonBool(includeEvidencePackage) +
      ",\"include_ai_components\":" + jsonBool(includeAiComponents) +
      ",\"include_declaration_template\":" + jsonBool(includeDeclarationTemplate) + "}"
    val (status, resp) = request("POST", "/compliance/article9/certify", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceFullPackage(
    systemId: String, domain: String, qubits: Int = 1023,
    hasLogging: Boolean = true, hasHumanOversight: Boolean = true,
    energyKwh: Double = 0.0001, description: Option[String] = None,
    includeAiComponents: Boolean = false
  ): ComplianceResult = {
    val sb = new StringBuilder("{")
    sb.append("\"system_id\":").append(jsonStr(systemId)).append(',')
    sb.append("\"domain\":").append(jsonStr(domain)).append(',')
    sb.append("\"qubits\":").append(qubits).append(',')
    sb.append("\"has_logging\":").append(jsonBool(hasLogging)).append(',')
    sb.append("\"has_human_oversight\":").append(jsonBool(hasHumanOversight)).append(',')
    sb.append("\"energy_kwh\":").append(energyKwh).append(',')
    sb.append("\"include_ai_components\":").append(jsonBool(includeAiComponents))
    description.foreach(d => sb.append(",\"description\":").append(jsonStr(d)))
    sb.append('}')
    val (status, resp) = request("POST", "/compliance/article9/full-package", sb.toString)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceStandards(): ComplianceResult = {
    val (status, resp) = request("GET", "/compliance/standards")
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceDomains(): ComplianceResult = {
    val (status, resp) = request("GET", "/compliance/domains")
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def compliancePipelineDriftScan(sourceCode: String, filename: String = "client_pipeline"): ComplianceResult = {
    val body = "{\"source_code\":" + jsonStr(sourceCode) + ",\"filename\":" + jsonStr(filename) + "}"
    val (status, resp) = request("POST", "/compliance/pipeline-drift/scan", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  /** extraFieldsJson: optional raw JSON object fragment/full object, e.g.
   *  `{"design_choices":"...","quality_attestation":true}`, merged into
   *  the body -- same "raw JSON passthrough" idiom this file already
   *  uses for optimize()'s problemJson parameter. */
  def complianceDataProvenanceCheck(
    datasetId: String, domain: String, extraFieldsJson: Option[String] = None
  ): ComplianceResult = {
    val sb = new StringBuilder("{\"dataset_id\":").append(jsonStr(datasetId))
      .append(",\"domain\":").append(jsonStr(domain))
    val inner = extractInner(extraFieldsJson)
    if (inner.nonEmpty) sb.append(',').append(inner)
    sb.append('}')
    val (status, resp) = request("POST", "/compliance/data-provenance/check", sb.toString)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceHumanOversightCheck(
    systemId: String, domain: String,
    involvesBiometricIdentification: Boolean = false, extraFieldsJson: Option[String] = None
  ): ComplianceResult = {
    val sb = new StringBuilder("{\"system_id\":").append(jsonStr(systemId))
      .append(",\"domain\":").append(jsonStr(domain))
      .append(",\"involves_biometric_identification\":").append(jsonBool(involvesBiometricIdentification))
    val inner = extractInner(extraFieldsJson)
    if (inner.nonEmpty) sb.append(',').append(inner)
    sb.append('}')
    val (status, resp) = request("POST", "/compliance/human-oversight/check", sb.toString)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceDataBiasCheck(datasetId: String, smiles: List[String]): ComplianceResult = {
    val arr = smiles.map(jsonStr).mkString(",")
    val body = "{\"dataset_id\":" + jsonStr(datasetId) + ",\"smiles\":[" + arr + "]}"
    val (status, resp) = request("POST", "/compliance/data-bias/check", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceUncertaintyQuantificationCheck(smiles: String, model: String): ComplianceResult = {
    val body = "{\"smiles\":" + jsonStr(smiles) + ",\"model\":" + jsonStr(model) + "}"
    val (status, resp) = request("POST", "/compliance/uncertainty-quantification/check", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  /** sampleRecordsJson: raw JSON array string, e.g.
   *  `[{"timestamp":"...","user_id":"u1"}]`. */
  def complianceAuditTrailCheck(sampleRecordsJson: String): ComplianceResult = {
    val body = "{\"sample_records\":" + sampleRecordsJson + "}"
    val (status, resp) = request("POST", "/compliance/audit-trail/check", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceGenomicSanitizerCheck(text: String): ComplianceResult = {
    val body = "{\"text\":" + jsonStr(text) + "}"
    val (status, resp) = request("POST", "/compliance/genomic-sanitizer/check", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceRepresentationRobustnessCheck(
    smiles: String, model: String, nVariants: Int = 10
  ): ComplianceResult = {
    val body = "{\"smiles\":" + jsonStr(smiles) + ",\"model\":" + jsonStr(model) + ",\"n_variants\":" + nVariants + "}"
    val (status, resp) = request("POST", "/compliance/representation-robustness/check", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceFeatureAttributionCheck(
    smiles: String, model: String, topK: Int = 10
  ): ComplianceResult = {
    val body = "{\"smiles\":" + jsonStr(smiles) + ",\"model\":" + jsonStr(model) + ",\"top_k\":" + topK + "}"
    val (status, resp) = request("POST", "/compliance/feature-attribution/check", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def complianceEngineConsensusCheck(nQubits: Int): ComplianceResult = {
    val body = "{\"n_qubits\":" + nQubits + "}"
    val (status, resp) = request("POST", "/compliance/engine-consensus/check", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComplianceResult(resp)
  }

  def cite(): CiteResult = {
    val apa    = "Mironov, M. V. (2026). A.B.S.O.L.U.T.E.: Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution. RealityForge."
    val bibtex = "@software{mironov2026absolute,\n  author={Mironov, Mykhailo Viktorovych},\n  title={{A.B.S.O.L.U.T.E.}},\n  year={2026}\n}"
    CiteResult(apa, bibtex)
  }
}
