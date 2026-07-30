package com.aqoe.sdk

import java.net.{HttpURLConnection, URL}
import scala.util.Try
import scala.util.matching.Regex

case class AqoeException(status: Int) extends Exception(s"aqoe: HTTP $status")

case class ComputeResult(probability: Double, engine: String, computationMs: Double)
case class ScreenResult(hits: Int)
case class CreditsResult(balance: Double)
case class BenchmarkResult(throughputOpsSec: Double)
case class DevKeyResult(keyId: String, key: String)
case class CiteResult(apa: String, bibtex: String)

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

  private def getStr(json: String, key: String): String =
    new Regex(s""""${Regex.quote(key)}":\\s*"([^"]*)"")
      .findFirstMatchIn(json).map(_.group(1)).getOrElse("")

  private def getInt(json: String, key: String): Int =
    new Regex(s""""${Regex.quote(key)}":\\s*(\\d+)""")
      .findFirstMatchIn(json).map(_.group(1).toInt).getOrElse(0)

  def compute(qubits: Int, target: Double = 1.0): ComputeResult = {
    val body = s"""{"qubits":$qubits,"target":$target}"""
    val (status, resp) = request("POST", "/optimize", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ComputeResult(getNum(resp, "probability"), getStr(resp, "engine"), getNum(resp, "computation_ms"))
  }

  def screen(compounds: List[String], targetProtein: String, topHits: Int = 10): ScreenResult = {
    require(compounds.nonEmpty, "compounds must not be empty")
    val list = compounds.map(c => s""""$c"""").mkString(",")
    val body = s"""{"compounds":[$list],"target_protein":"$targetProtein","top_hits":$topHits}"""
    val (status, resp) = request("POST", "/pharma/screen", body)
    if (status == 0 || status >= 400) throw AqoeException(status)
    ScreenResult(getInt(resp, "hits"))
  }

  def admet(smiles: String): Map[String, Any] = {
    require(smiles.nonEmpty, "smiles must not be empty")
    val (status, _) = request("POST", "/pharma/admet", s"""{"smiles":"$smiles"}""")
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

  def cite(): CiteResult = {
    val apa    = "Mironov, M. V. (2026). A.B.S.O.L.U.T.E.: Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution. RealityForge."
    val bibtex = "@software{mironov2026absolute,\n  author={Mironov, Mykhailo Viktorovych},\n  title={{A.B.S.O.L.U.T.E.}},\n  year={2026}\n}"
    CiteResult(apa, bibtex)
  }
}
