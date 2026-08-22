package com.aqoe.sdk;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Collections;
import java.util.Deque;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

/**
 * AQOE Java SDK — Test Suite (JUnit 5)
 * 20 tests / 39 assertions
 * Run: mvn test
 */
class AqoeClientTest {

    // ── Mock infrastructure ───────────────────────────────────────────────────

    private static class MockTransport implements AqoeClient.HttpTransport {
        final Deque<AqoeClient.HttpResponse> queue = new ArrayDeque<>();
        String lastMethod, lastUrl, lastAuth, lastBody;

        void push(int status, String body) {
            queue.add(new AqoeClient.HttpResponse(status, body));
        }

        @Override
        public AqoeClient.HttpResponse execute(
                String method, String url, Map<String, String> headers, String body) {
            lastMethod = method;
            lastUrl    = url;
            lastAuth   = headers.getOrDefault("Authorization",
                         headers.getOrDefault("X-License-Key", ""));
            lastBody   = body;
            return queue.isEmpty()
                ? new AqoeClient.HttpResponse(200, "{}")
                : queue.poll();
        }
    }

    private MockTransport mock;
    private AqoeClient    client;

    @BeforeEach
    void setUp() {
        mock   = new MockTransport();
        client = new AqoeClient("http://localhost:8000", "aqoe_test_key", mock);
    }

    // ── Tests ─────────────────────────────────────────────────────────────────

    @Test void computeHappyPath() throws Exception {
        mock.push(200, "{\"probability\":0.9375,\"engine\":\"rust_native\",\"computation_ms\":0.05}");
        var r = client.compute(100, 1.0);
        assertEquals("rust_native", r.engine);
        assertEquals("POST", mock.lastMethod);
        assertTrue(mock.lastUrl.contains("/api/v1/optimize"));
        assertTrue(mock.lastAuth.contains("Bearer"));
    }

    @Test void computeUnauthorized() {
        mock.push(401, "{\"detail\":\"unauthorized\"}");
        var ex = assertThrows(AqoeClient.AqoeException.class, () -> client.compute(100, 1.0));
        assertEquals(401, ex.status);
    }

    @Test void licenseKeyAuth() throws Exception {
        var lc = new AqoeClient("http://localhost:8000", "STARTER-TEST-KEY", mock);
        mock.push(200, "{\"probability\":0.9,\"engine\":\"wasm\",\"computation_ms\":1.0}");
        lc.compute(10, 1.0);
        assertEquals("STARTER-TEST-KEY", mock.lastAuth);
    }

    @Test void screenHappyPath() throws Exception {
        // 2026-08-22 fix: this mock used to fake "hits" as a bare integer
        // (`{"hits":5}`), matching the SDK's old, wrong `int hits` field --
        // the real /pharma/screen-smiles response's "hits" is an array of
        // compound objects, including nested sub-objects (pains_alert),
        // which the old mock never exercised at all.
        mock.push(200, "{\"hits\":[" +
            "{\"id\":\"c0\",\"smiles\":\"CC(=O)O\",\"candidate_score\":0.58," +
            "\"pains_alert\":{\"type\":\"NONE\",\"count\":0}}," +
            "{\"id\":\"c1\",\"smiles\":\"c1ccccc1\",\"candidate_score\":0.31," +
            "\"pains_alert\":{\"type\":\"NONE\",\"count\":0}}" +
            "]}");
        var r = client.screen(Arrays.asList("CC(=O)O", "c1ccccc1"), "ACE2", 5);
        assertEquals(2, r.hitCount);
        assertTrue(r.hitsJson.contains("\"candidate_score\":0.58"));
        assertEquals("POST", mock.lastMethod);
        assertTrue(mock.lastUrl.contains("/pharma/screen-smiles"));
        assertTrue(mock.lastBody.contains("ACE2"));
    }

    @Test void admetHappyPath() throws Exception {
        mock.push(200, "{\"admet\":{}}");
        client.admet("CC(=O)O");
        assertTrue(mock.lastBody.contains("CC(=O)O"));
    }

    @Test void healthDirectUrl() throws Exception {
        mock.push(200, "{\"status\":\"ok\"}");
        client.health();
        assertEquals("http://localhost:8000/health", mock.lastUrl);
    }

    @Test void creditsHappyPath() throws Exception {
        mock.push(200, "{\"balance\":100.0}");
        var r = client.credits();
        assertEquals(100.0, r.balance, 1e-9);
        assertTrue(mock.lastUrl.contains("/developer/credits"));
    }

    @Test void benchmarkHappyPath() throws Exception {
        mock.push(200, "{\"throughput_ops_sec\":197000000}");
        client.benchmark();
        assertTrue(mock.lastUrl.contains("/benchmark/quick"));
    }

    @Test void developerCreateKey() throws Exception {
        mock.push(201, "{\"key_id\":\"k1\",\"key\":\"aqoe_live_xxx\"}");
        var r = client.developerCreateKey("MyKey", "starter", "live");
        assertEquals("k1", r.keyId);
        assertEquals("POST", mock.lastMethod);
        assertTrue(mock.lastUrl.contains("/developer/keys"));
    }

    @Test void developerListKeys() throws Exception {
        mock.push(200, "{\"keys\":[]}");
        client.developerListKeys();
        assertEquals("GET", mock.lastMethod);
    }

    @Test void developerRevokeKey() throws Exception {
        mock.push(200, "{\"status\":\"revoked\"}");
        client.developerRevokeKey("k1");
        assertEquals("DELETE", mock.lastMethod);
        assertTrue(mock.lastUrl.contains("/developer/keys/k1"));
    }

    @Test void developerKeyUsage() throws Exception {
        mock.push(200, "{\"calls\":42}");
        client.developerKeyUsage("k1");
        assertTrue(mock.lastUrl.contains("/developer/keys/k1/usage"));
    }

    @Test void developerTiers() throws Exception {
        mock.push(200, "{\"tiers\":[]}");
        client.developerTiers();
        assertTrue(mock.lastUrl.contains("/developer/tiers"));
    }

    @Test void developerWebhookStats() throws Exception {
        mock.push(200, "{\"total\":10}");
        client.developerWebhookStats();
        assertTrue(mock.lastUrl.contains("/developer/webhooks/stats"));
    }

    @Test void developerWebhookEvents() throws Exception {
        mock.push(200, "{\"events\":[]}");
        client.developerWebhookEvents(5);
        assertTrue(mock.lastUrl.contains("/developer/webhooks/events"));
    }

    @Test void optimizeLogistics() throws Exception {
        mock.push(200, "{\"result\":\"ok\"}");
        client.optimize("{\"items\":1}", "logistics");
        assertTrue(mock.lastUrl.contains("/logistics/optimize"));
    }

    @Test void rateLimit429() {
        mock.push(429, "{\"detail\":\"rate limit\"}");
        var ex = assertThrows(AqoeClient.AqoeException.class, () -> client.compute(10, 1.0));
        assertEquals(429, ex.status);
    }

    @Test void citeReturnsAPA() {
        var r = client.cite();
        assertTrue(r.apa.contains("Mironov"));
        assertTrue(r.apa.contains("2026"));
        assertTrue(r.bibtex.contains("mironov2026absolute"));
    }

    @Test void versionConstant() {
        assertTrue(AqoeClient.VERSION.startsWith("1."));
    }

    @Test void screenEmptyCompoundsThrows() {
        assertThrows(IllegalArgumentException.class,
            () -> client.screen(Collections.emptyList(), "ACE2", 5));
    }
}
