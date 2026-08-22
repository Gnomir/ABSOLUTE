package com.aqoe.sdk

fun interface HttpFunc {
    fun invoke(method: String, url: String, headers: Map<String, String>, body: String): Pair<Int, String>
}

class AqoeException(val status: Int) : Exception("aqoe: HTTP $status")

data class ComputeResult(val probability: Double, val engine: String, val computationMs: Double)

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
data class ScreenResult(val hitCount: Int, val hitsJson: String)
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

    // 2026-08-22 fix: found while verifying the screen/admet fixes above via
    // a real Gradle build -- the raw-string regex had a stray ")" right
    // before the closing """ delimiters, an invalid regex that threw
    // PatternSyntaxException on every call (compute(), developerCreateKey(),
    // certify() all use getStr() for "engine"/"key_id"/"key"/"status" --
    // every one of those calls crashed, not just returned wrong data).
    // Rewritten as a normal escaped string to avoid raw-string quote-
    // counting ambiguity entirely.
    private fun getStr(json: String, key: String): String =
        Regex("\"${Regex.escape(key)}\":\\s*\"([^\"]*)\"")
            .find(json)?.groupValues?.get(1) ?: ""

    private fun getInt(json: String, key: String): Int =
        Regex(""""${Regex.escape(key)}":\s*(\d+)""")
            .find(json)?.groupValues?.get(1)?.toIntOrNull() ?: 0

    /** Extracts the raw JSON array text for a "key":[...] field, correctly
     *  bracket-matched (handles nested objects/arrays inside each element,
     *  e.g. a hit's own pains_alert sub-object) -- unlike a naive regex,
     *  which cannot safely bound a nested structure. */
    private fun getArrayRaw(json: String, key: String): String {
        val needle = "\"$key\":["
        val start = json.indexOf(needle)
        if (start == -1) return "[]"
        val arrStart = start + needle.length - 1
        var depth = 0
        for (i in arrStart until json.length) {
            when (json[i]) {
                '[', '{' -> depth++
                ']', '}' -> {
                    depth--
                    if (depth == 0) return json.substring(arrStart, i + 1)
                }
            }
        }
        return "[]"
    }

    /** Counts top-level objects directly inside a JSON array (depth 1),
     *  ignoring nested objects deeper than that. */
    private fun countTopLevelObjects(arrayText: String): Int {
        var depth = 0
        var count = 0
        for (c in arrayText) {
            when (c) {
                '{' -> { if (depth == 1) count++; depth++ }
                '[' -> depth++
                ']', '}' -> depth--
            }
        }
        return count
    }

    fun compute(qubits: Int, target: Double = 1.0): ComputeResult {
        val body = """{"qubits":$qubits,"target":$target}"""
        val (status, resp) = request("POST", "/optimize", body)
        if (status == 0 || status >= 400) throw AqoeException(status)
        return ComputeResult(getNum(resp, "probability"), getStr(resp, "engine"), getNum(resp, "computation_ms"))
    }

    fun screen(compounds: List<String>, targetProtein: String, topHits: Int = 10): ScreenResult {
        require(compounds.isNotEmpty()) { "compounds must not be empty" }
        val list = compounds.joinToString(",") { "\"$it\"" }
        // 2026-08-22 fix: this called POST /pharma/screen (through
        // API_ENDPOINT -> /api/v1/pharma/screen), which requires full
        // Compound objects (id/smiles/molecular_weight/logp/hbd/hba, with
        // molecular_weight having no default) -- sending plain SMILES
        // strings there always failed with HTTP 422 ("Input should be a
        // valid dictionary or object"), confirmed live. The SMILES-native
        // endpoint that accepts a plain compound list is /pharma/screen-
        // smiles (api/routes/pharma.py) -- every real call through this
        // SDK failed before this fix, not just returned wrong data.
        val body = """{"compounds":[$list],"target_protein":"$targetProtein","top_hits":$topHits}"""
        val (status, resp) = request("POST", "/pharma/screen-smiles", body)
        if (status == 0 || status >= 400) throw AqoeException(status)
        val hitsJson = getArrayRaw(resp, "hits")
        return ScreenResult(countTopLevelObjects(hitsJson), hitsJson)
    }

    fun admet(smiles: String): Map<String, Any> {
        require(smiles.isNotEmpty()) { "smiles must not be empty" }
        // 2026-08-22 fix: same class of bug as screen() above -- this
        // called POST /pharma/admet (requires a `compounds` list of full
        // Compound objects, confirmed live: HTTP 422 "Field required:
        // compounds") with a `{"smiles": ...}` body that endpoint doesn't
        // accept at all. The SMILES-native endpoint is /pharma/admet-smiles.
        val (status, _) = request("POST", "/pharma/admet-smiles", """{"smiles":"$smiles"}""")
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
