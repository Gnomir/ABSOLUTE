package com.aqoe.sdk;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * AQOE Java SDK v1.0
 * Author: Mironov Mykhailo Viktorovych
 * RealityForge Ω-7 MAXIMA | ULTRA-SECRET
 *
 * No external dependencies — uses only the Java standard library (Java 11+).
 * Injectable {@link HttpTransport} for testing and custom environments.
 */
public class AqoeClient {

    public static final String VERSION      = "1.0.0";
    private static final String API_ENDPOINT = "/api/v1";

    // ── Injectable transport ─────────────────────────────────────────────────

    /** Injectable HTTP transport; implement to replace the default java.net transport. */
    @FunctionalInterface
    public interface HttpTransport {
        HttpResponse execute(String method, String url, Map<String, String> headers, String body);
    }

    /** Raw HTTP response returned by {@link HttpTransport}. */
    public static final class HttpResponse {
        public final int    status;
        public final String body;

        public HttpResponse(int status, String body) {
            this.status = status;
            this.body   = body != null ? body : "";
        }
    }

    // ── Result types ─────────────────────────────────────────────────────────

    public static final class ComputeResult {
        public final double probability;
        public final String engine;
        public final double computationMs;

        public ComputeResult(double probability, String engine, double computationMs) {
            this.probability   = probability;
            this.engine        = engine;
            this.computationMs = computationMs;
        }
    }

    /**
     * 2026-08-22 fix: hits used to be parsed as a bare {@code int} via
     * {@code extractInt(r.body, "hits")} -- the real API's "hits" field is a
     * JSON array of compound objects (binding energy, pIC50, candidate
     * score, etc.), not a count, so the regex ({@code "hits":([0-9]+)})
     * never matched and every real call silently returned hits=0. This SDK
     * deliberately has no JSON library dependency (see class docstring), so
     * rather than hand-roll a fragile per-field object parser in regex,
     * hitCount is now computed correctly (top-level object count within the
     * array, nested fields like pains_alert don't confuse it) and the raw
     * JSON array text is exposed for callers who want individual fields.
     */
    public static final class ScreenResult {
        public final int hitCount;
        public final String hitsJson;
        public ScreenResult(int hitCount, String hitsJson) {
            this.hitCount = hitCount;
            this.hitsJson = hitsJson;
        }
    }

    public static final class CreditsResult {
        public final double balance;
        public CreditsResult(double balance) { this.balance = balance; }
    }

    public static final class BenchmarkResult {
        public final double throughputOpsSec;
        public BenchmarkResult(double throughputOpsSec) { this.throughputOpsSec = throughputOpsSec; }
    }

    public static final class DevKeyResult {
        public final String keyId;
        public final String key;
        public DevKeyResult(String keyId, String key) { this.keyId = keyId; this.key = key; }
    }

    public static final class CiteResult {
        public final String apa;
        public final String bibtex;
        public CiteResult(String apa, String bibtex) { this.apa = apa; this.bibtex = bibtex; }
    }

    public static final class CertifyResult {
        public final String status;
        public final double pipelineTimeMs;
        public final String engine;
        public CertifyResult(String status, double pipelineTimeMs, String engine) {
            this.status = status; this.pipelineTimeMs = pipelineTimeMs; this.engine = engine;
        }
    }

    // ── AqoeException ────────────────────────────────────────────────────────

    /** Thrown when the API returns a non-success HTTP status. */
    public static final class AqoeException extends Exception {
        public final int status;
        public AqoeException(int status) {
            super("aqoe: HTTP " + status);
            this.status = status;
        }
    }

    // ── Client fields ────────────────────────────────────────────────────────

    private final String        baseUrl;
    private final String        apiKey;
    private final HttpTransport transport;

    public AqoeClient(String baseUrl, String apiKey, HttpTransport transport) {
        this.baseUrl   = baseUrl;
        this.apiKey    = apiKey;
        this.transport = transport;
    }

    /** Creates a client backed by the default java.net HTTP transport. */
    public static AqoeClient create(String baseUrl, String apiKey) {
        return new AqoeClient(baseUrl, apiKey, defaultTransport());
    }

    // ── Default java.net transport ───────────────────────────────────────────

    private static HttpTransport defaultTransport() {
        return (method, url, headers, body) -> {
            try {
                HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
                conn.setRequestMethod(method);
                for (Map.Entry<String, String> e : headers.entrySet()) {
                    conn.setRequestProperty(e.getKey(), e.getValue());
                }
                if (body != null && !body.isEmpty()) {
                    conn.setDoOutput(true);
                    try (OutputStream os = conn.getOutputStream()) {
                        os.write(body.getBytes(StandardCharsets.UTF_8));
                    }
                }
                int status = conn.getResponseCode();
                BufferedReader br = new BufferedReader(new InputStreamReader(
                    status >= 400 ? conn.getErrorStream() : conn.getInputStream(),
                    StandardCharsets.UTF_8));
                StringBuilder sb = new StringBuilder();
                String line;
                while ((line = br.readLine()) != null) sb.append(line);
                br.close();
                return new HttpResponse(status, sb.toString());
            } catch (Exception e) {
                return new HttpResponse(0, "");
            }
        };
    }

    // ── Auth + request helpers ────────────────────────────────────────────────

    private Map<String, String> authHeaders() {
        Map<String, String> h = new HashMap<>();
        h.put("Content-Type", "application/json");
        if (apiKey.startsWith("aqoe_")) {
            h.put("Authorization", "Bearer " + apiKey);
        } else {
            h.put("X-License-Key", apiKey);
        }
        return h;
    }

    private HttpResponse doRequest(String method, String path, String body) {
        try {
            return transport.execute(method, baseUrl + API_ENDPOINT + path, authHeaders(), body);
        } catch (Exception e) {
            return new HttpResponse(0, "");
        }
    }

    // ── JSON helpers (no external dependency) ────────────────────────────────

    private static double extractDouble(String json, String key) {
        Matcher m = Pattern.compile("\"" + key + "\":([0-9.eE+\\-]+)").matcher(json);
        return m.find() ? Double.parseDouble(m.group(1)) : 0.0;
    }

    private static int extractInt(String json, String key) {
        Matcher m = Pattern.compile("\"" + key + "\":([0-9]+)").matcher(json);
        return m.find() ? Integer.parseInt(m.group(1)) : 0;
    }

    private static String extractString(String json, String key) {
        Matcher m = Pattern.compile("\"" + key + "\":\"([^\"]+)\"").matcher(json);
        return m.find() ? m.group(1) : "";
    }

    /** Extracts the raw JSON array text for a "key":[...] field, correctly
     *  bracket-matched (handles nested objects/arrays inside each element,
     *  e.g. a hit's own pains_alert sub-object) -- unlike a naive regex,
     *  which cannot safely bound a nested structure. Returns "[]" if the
     *  key isn't found or the array is malformed. */
    private static String extractArrayRaw(String json, String key) {
        String needle = "\"" + key + "\":[";
        int start = json.indexOf(needle);
        if (start == -1) return "[]";
        int arrStart = start + needle.length() - 1; // index of the '['
        int depth = 0;
        for (int i = arrStart; i < json.length(); i++) {
            char c = json.charAt(i);
            if (c == '[' || c == '{') depth++;
            else if (c == ']' || c == '}') {
                depth--;
                if (depth == 0) return json.substring(arrStart, i + 1);
            }
        }
        return "[]";
    }

    /** Counts top-level objects directly inside a JSON array (depth 1),
     *  ignoring nested objects deeper than that (e.g. pains_alert inside a
     *  hit). arrayText must start with '[' and end with ']'. */
    private static int countTopLevelObjects(String arrayText) {
        int depth = 0, count = 0;
        for (int i = 0; i < arrayText.length(); i++) {
            char c = arrayText.charAt(i);
            if (c == '{') {
                if (depth == 1) count++;
                depth++;
            } else if (c == '[') {
                depth++;
            } else if (c == ']' || c == '}') {
                depth--;
            }
        }
        return count;
    }

    // ── Core API ─────────────────────────────────────────────────────────────

    /** POST /api/v1/optimize */
    public ComputeResult compute(int qubits, double target) throws AqoeException {
        String body = String.format("{\"qubits\":%d,\"target\":%s}", qubits, target);
        HttpResponse r = doRequest("POST", "/optimize", body);
        if (r.status != 200) throw new AqoeException(r.status);
        return new ComputeResult(
            extractDouble(r.body, "probability"),
            extractString(r.body, "engine"),
            extractDouble(r.body, "computation_ms")
        );
    }

    /** POST /api/v1/pharma/screen-smiles */
    public ScreenResult screen(List<String> compounds, String targetProtein, int topHits)
            throws AqoeException {
        if (compounds == null || compounds.isEmpty()) {
            throw new IllegalArgumentException("compounds must be non-empty");
        }
        StringBuilder arr = new StringBuilder();
        for (int i = 0; i < compounds.size(); i++) {
            if (i > 0) arr.append(',');
            arr.append('"').append(compounds.get(i)).append('"');
        }
        String body = String.format("{\"compounds\":[%s],\"target_protein\":\"%s\",\"top_hits\":%d}",
            arr, targetProtein, topHits);
        HttpResponse r = doRequest("POST", "/pharma/screen-smiles", body);
        if (r.status != 200) throw new AqoeException(r.status);
        String hitsJson = extractArrayRaw(r.body, "hits");
        return new ScreenResult(countTopLevelObjects(hitsJson), hitsJson);
    }

    /** POST /api/v1/pharma/admet-smiles */
    public void admet(String smiles) throws AqoeException {
        if (smiles == null || smiles.isEmpty()) throw new IllegalArgumentException("smiles required");
        String body = String.format("{\"smiles\":\"%s\"}", smiles);
        HttpResponse r = doRequest("POST", "/pharma/admet-smiles", body);
        if (r.status != 200) throw new AqoeException(r.status);
    }

    /** POST /api/v1/{module}/optimize */
    public void optimize(String problemJson, String module) throws AqoeException {
        if (module == null || module.isEmpty()) module = "logistics";
        String body = String.format("{\"problem\":%s,\"module\":\"%s\"}", problemJson, module);
        HttpResponse r = doRequest("POST", "/" + module + "/optimize", body);
        if (r.status != 200) throw new AqoeException(r.status);
    }

    /** POST /api/v1/synergy/certified-nas */
    public CertifyResult certify(int paramBudget, String taskType) throws AqoeException {
        if (paramBudget < 1000) throw new IllegalArgumentException("param_budget must be >= 1000");
        if (taskType == null || taskType.isEmpty()) taskType = "nlp";
        String body = String.format(
            "{\"param_budget\":%d,\"task_type\":\"%s\",\"target\":\"balanced\",\"eu_ai_act_compliance\":true}",
            paramBudget, taskType);
        HttpResponse r = doRequest("POST", "/synergy/certified-nas", body);
        if (r.status != 200) throw new AqoeException(r.status);
        return new CertifyResult(
            extractString(r.body, "status"),
            extractDouble(r.body, "pipeline_time_ms"),
            extractString(r.body, "engine")
        );
    }

    /** GET /health  (no /api/v1 prefix) */
    public void health() throws AqoeException {
        HttpResponse r = transport.execute("GET", baseUrl + "/health", authHeaders(), "");
        if (r.status != 200) throw new AqoeException(r.status);
    }

    /** GET /api/v1/developer/credits */
    public CreditsResult credits() throws AqoeException {
        HttpResponse r = doRequest("GET", "/developer/credits", "");
        if (r.status != 200) throw new AqoeException(r.status);
        return new CreditsResult(extractDouble(r.body, "balance"));
    }

    /** GET /api/v1/benchmark/quick */
    public BenchmarkResult benchmark() throws AqoeException {
        HttpResponse r = doRequest("GET", "/benchmark/quick", "");
        if (r.status != 200) throw new AqoeException(r.status);
        return new BenchmarkResult(extractDouble(r.body, "throughput_ops_sec"));
    }

    // ── Developer API ─────────────────────────────────────────────────────────

    /** POST /api/v1/developer/keys */
    public DevKeyResult developerCreateKey(String name, String tier, String environment)
            throws AqoeException {
        String body = String.format(
            "{\"name\":\"%s\",\"tier\":\"%s\",\"environment\":\"%s\"}", name, tier, environment);
        HttpResponse r = doRequest("POST", "/developer/keys", body);
        if (r.status != 200 && r.status != 201) throw new AqoeException(r.status);
        return new DevKeyResult(extractString(r.body, "key_id"), extractString(r.body, "key"));
    }

    /** GET /api/v1/developer/keys */
    public void developerListKeys() throws AqoeException {
        HttpResponse r = doRequest("GET", "/developer/keys", "");
        if (r.status != 200) throw new AqoeException(r.status);
    }

    /** DELETE /api/v1/developer/keys/{keyId} */
    public void developerRevokeKey(String keyId) throws AqoeException {
        HttpResponse r = doRequest("DELETE", "/developer/keys/" + keyId, "");
        if (r.status != 200 && r.status != 204) throw new AqoeException(r.status);
    }

    /** GET /api/v1/developer/keys/{keyId}/usage */
    public void developerKeyUsage(String keyId) throws AqoeException {
        HttpResponse r = doRequest("GET", "/developer/keys/" + keyId + "/usage", "");
        if (r.status != 200) throw new AqoeException(r.status);
    }

    /** GET /api/v1/developer/tiers */
    public void developerTiers() throws AqoeException {
        HttpResponse r = doRequest("GET", "/developer/tiers", "");
        if (r.status != 200) throw new AqoeException(r.status);
    }

    /** GET /api/v1/developer/webhooks/stats */
    public void developerWebhookStats() throws AqoeException {
        HttpResponse r = doRequest("GET", "/developer/webhooks/stats", "");
        if (r.status != 200) throw new AqoeException(r.status);
    }

    /** GET /api/v1/developer/webhooks/events?limit=N */
    public void developerWebhookEvents(int limit) throws AqoeException {
        HttpResponse r = doRequest("GET", "/developer/webhooks/events?limit=" + limit, "");
        if (r.status != 200) throw new AqoeException(r.status);
    }

    // ── Citation ─────────────────────────────────────────────────────────────

    /** Returns APA and BibTeX citation strings for the AQOE engine. */
    public CiteResult cite() {
        return new CiteResult(
            String.format(
                "Mironov, M. V. (2026). A.B.S.O.L.U.T.E. O(1) Analytical Amplitude Amplification Engine [AQOE]. %s/api/v1",
                baseUrl),
            "@misc{mironov2026absolute,\n  author = {Mironov, Mykhailo Viktorovych},\n" +
            "  title  = {A.B.S.O.L.U.T.E. AQOE -- O(1) Amplitude Amplification Engine},\n" +
            "  year   = {2026}\n}"
        );
    }
}
