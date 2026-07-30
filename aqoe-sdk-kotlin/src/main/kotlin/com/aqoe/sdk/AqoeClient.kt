package com.aqoe.sdk

fun interface HttpFunc {
    fun invoke(method: String, url: String, headers: Map<String, String>, body: String): Pair<Int, String>
}

class AqoeException(val status: Int) : Exception("aqoe: HTTP $status")

data class ComputeResult(val probability: Double, val engine: String, val computationMs: Double)
data class ScreenResult(val hits: Int)
data class CreditsResult(val balance: Double)
data class BenchmarkResult(val throughputOpsSec: Double)
data class DevKeyResult(val keyId: String, val key: String)
data class CiteResult(val apa: String, val bibtex: String)

class AqoeClient(
    private val baseUrl: String = "http://localhost:8000",
    private val apiKey:  String = "",
    private val http:    HttpFunc = defaultHttp()
) {
    companion object {
        const val VERSION      = "1.0.0"
        const val API_ENDPOINT = "/api/v1"

        fun defaultHttp(): HttpFunc = HttpFunc { method, url, headers, body ->
            try {
                val conn = java.net.URL(url).openConnection() as java.net.HttpURLConnection
                conn.requestMethod = method
                headers.forEach { (k, v) -> conn.setRequestProperty(k, v) }
                if (body.isNotEmpty()) {
                    conn.doOutput = true
                    conn.outputStream.use { it.write(body.toByteArray()) }
                }
                val code = conn.responseCode
                val text = try {
                    conn.inputStream.bufferedReader().readText()
                } catch (_: Exception) {
                    conn.errorStream?.bufferedReader()?.readText() ?: ""
                }
                Pair(code, text)
            } catch (_: Exception) {
                Pair(0, "")
            }
        }
    }

    private fun authHeaders(): Map<String, String> = buildMap {
        put("Content-Type", "application/json")
        if (apiKey.startsWith("aqoe_")) put("Authorization", "Bearer $apiKey")
        else put("X-License-Key", apiKey)
    }

    private fun request(method: String, path: String, body: String = ""): Pair<Int, String> =
        runCatching { http.invoke(method, baseUrl + API_ENDPOINT + path, authHeaders(), body) }
            .getOrDefault(Pair(0, ""))

    private fun getNum(json: String, key: String): Double =
        Regex(""""${Regex.escape(key)}":\s*([0-9.eE+\-]+)""")
            .find(json)?.groupValues?.get(1)?.toDoubleOrNull() ?: 0.0

    private fun getStr(json: String, key: String): String =
        Regex(""""${Regex.escape(key)}":\s*"([^"]*)")""")
            .find(json)?.groupValues?.get(1) ?: ""

    private fun getInt(json: String, key: String): Int =
        Regex(""""${Regex.escape(key)}":\s*(\d+)""")
            .find(json)?.groupValues?.get(1)?.toIntOrNull() ?: 0

    fun compute(qubits: Int, target: Double = 1.0): ComputeResult {
        val body = """{"qubits":$qubits,"target":$target}"""
        val (status, resp) = request("POST", "/optimize", body)
        if (status == 0 || status >= 400) throw AqoeException(status)
        return ComputeResult(getNum(resp, "probability"), getStr(resp, "engine"), getNum(resp, "computation_ms"))
    }

    fun screen(compounds: List<String>, targetProtein: String, topHits: Int = 10): ScreenResult {
        require(compounds.isNotEmpty()) { "compounds must not be empty" }
        val list = compounds.joinToString(",") { "\"$it\"" }
        val body = """{"compounds":[$list],"target_protein":"$targetProtein","top_hits":$topHits}"""
        val (status, resp) = request("POST", "/pharma/screen", body)
        if (status == 0 || status >= 400) throw AqoeException(status)
        return ScreenResult(getInt(resp, "hits"))
    }

    fun admet(smiles: String): Map<String, Any> {
        require(smiles.isNotEmpty()) { "smiles must not be empty" }
        val (status, _) = request("POST", "/pharma/admet", """{"smiles":"$smiles"}""")
        if (status == 0 || status >= 400) throw AqoeException(status)
        return emptyMap()
    }

    fun optimize(problemJson: String, module: String = "logistics"): Map<String, Any> {
        val body = """{"problem":$problemJson,"module":"$module"}"""
        val (status, _) = request("POST", "/optimize", body)
        if (status == 0 || status >= 400) throw AqoeException(status)
        return emptyMap()
    }

    fun health() {
        val (status, _) = runCatching {
            http.invoke("GET", "$baseUrl/health", authHeaders(), "")
        }.getOrDefault(Pair(0, ""))
        if (status == 0 || status >= 400) throw AqoeException(status)
    }

    fun credits(): CreditsResult {
        val (status, resp) = request("GET", "/credits")
        if (status == 0 || status >= 400) throw AqoeException(status)
        return CreditsResult(getNum(resp, "balance"))
    }

    fun benchmark(): BenchmarkResult {
        val (status, resp) = request("GET", "/benchmark")
        if (status == 0 || status >= 400) throw AqoeException(status)
        return BenchmarkResult(getNum(resp, "throughput_ops_sec"))
    }

    fun developerCreateKey(name: String, tier: String = "starter", environment: String = "live"): DevKeyResult {
        val body = """{"name":"$name","tier":"$tier","environment":"$environment"}"""
        val (status, resp) = request("POST", "/developer/keys", body)
        if (status == 0 || status >= 400) throw AqoeException(status)
        return DevKeyResult(getStr(resp, "key_id"), getStr(resp, "key"))
    }

    fun developerListKeys(): Map<String, Any> {
        val (status, _) = request("GET", "/developer/keys")
        if (status == 0 || status >= 400) throw AqoeException(status)
        return emptyMap()
    }

    fun developerRevokeKey(keyId: String) {
        val (status, _) = runCatching {
            http.invoke("DELETE", "$baseUrl$API_ENDPOINT/developer/keys/$keyId", authHeaders(), "")
        }.getOrDefault(Pair(0, ""))
        if (status == 0 || status >= 400) throw AqoeException(status)
    }

    fun developerKeyUsage(keyId: String): Map<String, Any> {
        val (status, _) = request("GET", "/developer/keys/$keyId/usage")
        if (status == 0 || status >= 400) throw AqoeException(status)
        return emptyMap()
    }

    fun developerTiers(): Map<String, Any> {
        val (status, _) = request("GET", "/developer/tiers")
        if (status == 0 || status >= 400) throw AqoeException(status)
        return emptyMap()
    }

    fun developerWebhookStats(): Map<String, Any> {
        val (status, _) = request("GET", "/developer/webhooks/stats")
        if (status == 0 || status >= 400) throw AqoeException(status)
        return emptyMap()
    }

    fun developerWebhookEvents(limit: Int = 50): Map<String, Any> {
        val (status, _) = request("GET", "/developer/webhooks/events?limit=$limit")
        if (status == 0 || status >= 400) throw AqoeException(status)
        return emptyMap()
    }

    fun certify(paramBudget: Int, taskType: String = "nlp", target: String = "balanced"): Map<String, Any> {
        require(paramBudget >= 1000) { "param_budget must be >= 1000" }
        val body = """{"param_budget":$paramBudget,"task_type":"$taskType","target":"$target","eu_ai_act_compliance":true}"""
        val (status, resp) = request("POST", "/synergy/certified-nas", body)
        if (status == 0 || status >= 400) throw AqoeException(status)
        return mapOf("status" to getStr(resp, "status"), "pipeline_time_ms" to getNum(resp, "pipeline_time_ms"),
                     "engine" to getStr(resp, "engine"))
    }

    fun cite(): CiteResult {
        val apa    = "Mironov, M. V. (2026). A.B.S.O.L.U.T.E.: Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution. RealityForge."
        val bibtex = "@software{mironov2026absolute,\n  author={Mironov, Mykhailo Viktorovych},\n  title={{A.B.S.O.L.U.T.E.}},\n  year={2026}\n}"
        return CiteResult(apa, bibtex)
    }
}
