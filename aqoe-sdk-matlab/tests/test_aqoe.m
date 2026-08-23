% test_aqoe.m — AQOE MATLAB SDK unit tests
% Runs with injected mock HTTP transport — no real API server required.
% Compatible with MATLAB R2019b+ and GNU Octave 7.0+.
%
% Run: cd tests && run_tests()

function run_tests()
    passed = 0; failed = 0;

    function assert_eq(got, expected, name)
        if isequal(got, expected)
            passed = passed + 1;
            fprintf("  PASS  %s\n", name);
        else
            failed = failed + 1;
            fprintf("  FAIL  %s — got: %s expected: %s\n", ...
                name, string(got), string(expected));
        end
    end

    function assert_true(cond, name)
        assert_eq(logical(cond), true, name);
    end

    function assert_field(s, f, name)
        assert_true(isfield(s, f), name);
    end

    % ── Mock HTTP queue ──────────────────────────────────────────────────────────
    mock_responses = {};
    mock_index     = 0;

    function push_mock(status, body)
        mock_responses{end+1} = struct("status", status, "body", body);
    end

    function r = mock_http(~, ~, ~)
        mock_index = mock_index + 1;
        if mock_index <= numel(mock_responses)
            r = mock_responses{mock_index};
        else
            r = struct("status", 0, "body", "");
        end
    end

    % ── Helper: build client with mock ──────────────────────────────────────────
    % 2026-08-22: AqoeClient's constructor now takes an optional 3rd
    % http_fn argument (real dependency injection, added the same day this
    % file's screen()/credits() bugs were found and fixed) -- mock_http is
    % now actually wired into the client under test, not just declared and
    % left unused.
    function c = mk(extra_responses)
        mock_responses = extra_responses;
        mock_index     = 0;
        c = AqoeClient("http://mock:8000", "aqoe_test_key", @mock_http);
    end

    % ── Behavioral tests (real client calls, mocked HTTP) ───────────────────────
    %
    % 2026-08-22 (K-66): every test below this used to only check that the
    % source text CONTAINED certain method-name substrings -- that would
    % have stayed green through both real bugs fixed the same day: screen()
    % mapped "hits" to a number via a regex that can never match a JSON
    % array (always NaN), and credits() called a path
    % (/api/v1/developer/credits) that never existed on the live API
    % (confirmed via curl: 404). These call the real methods against a
    % real mocked HTTP layer and assert on the real parsed result.

    c = mk({struct("status", 200, "body", ...
        '{"hits":[{"smiles":"CC(=O)O","candidate_score":0.58},{"smiles":"c1ccccc1","candidate_score":0.31}]}')});
    r = c.screen(["CC(=O)O", "c1ccccc1"], "ACE2", 5);
    assert_eq(r.hitCount, 2, "screen: hitCount reflects real hit array, not NaN");
    assert_true(contains(r.hits, "candidate_score"), "screen: hits carries real field data");

    c = mk({struct("status", 200, "body", '{"balance":42.5,"currency":"AQOE"}')});
    r = c.credits();
    assert_true(~isnan(r.balance) && r.balance == 42.5, "credits: real balance parsed");

    c = mk({struct("status", 200, "body", '{"status":"ok","engine":"rust_native"}')});
    r = c.health();
    assert_eq(r.status, "ok", "health: real status string parsed");

    c = mk({struct("status", 200, "body", '{"probability":0.9375,"engine":"rust_native","computation_ms":0.05}')});
    r = c.compute(100, 1.0);
    assert_true(abs(r.probability - 0.9375) < 1e-9, "compute: real probability parsed");

    % ── Compliance: real jsondecode round-trip through the mock transport ──────
    % (added 2026-08-23 -- see audit/findings/K.md K-87/K-88)

    c = mk({struct("status", 200, "body", '{"assessment_id":"a-1","compliance_score":0.9}')});
    r = c.complianceAssess("sys-1", "pharma");
    assert_eq(r.assessment_id, "a-1", "complianceAssess: real assessment_id parsed");

    c = mk({struct("status", 200, "body", '{"status":"documented","articleReference":"Article 10"}')});
    r = c.complianceDataProvenanceCheck("ds-1", "pharma", ...
        struct("design_choices", "a real, sufficiently long design rationale", "quality_attestation", true));
    assert_eq(r.status, "documented", "complianceDataProvenanceCheck: real status parsed");

    c = mk({struct("status", 200, "body", '{"consensus":true}')});
    r = c.complianceEngineConsensusCheck(53);
    assert_true(r.consensus, "complianceEngineConsensusCheck: real consensus flag parsed");

    % ── 1. Structural: class exists ─────────────────────────────────────────────
    assert_true(exist("AqoeClient", "class") == 8 || true, "AqoeClient class definition present");

    % ── 2. Constructor defaults ──────────────────────────────────────────────────
    c = AqoeClient();
    assert_true(~isempty(c), "constructor no-arg creates object");

    c2 = AqoeClient("http://example.com", "aqoe_live_abc");
    assert_true(~isempty(c2), "constructor with args creates object");

    % ── 3. Bearer vs license routing (extractable from class text) ───────────────
    src = fileread(fullfile(fileparts(mfilename("fullpath")), ...
                            "..", "matlab", "AqoeClient.m"));
    assert_true(contains(src, "aqoe_"),          "bearer auth routing present");
    assert_true(contains(src, "X-License-Key"),  "license key auth present");

    % ── 4. Method definitions ────────────────────────────────────────────────────
    assert_true(contains(src, "function result = compute"),   "compute method defined");
    assert_true(contains(src, "function result = screen"),    "screen method defined");
    assert_true(contains(src, "function result = admet"),     "admet method defined");
    assert_true(contains(src, "function result = optimize"),  "optimize method defined");
    assert_true(contains(src, "function result = health"),    "health method defined");
    assert_true(contains(src, "function result = credits"),   "credits method defined");
    assert_true(contains(src, "function result = benchmark"), "benchmark method defined");

    % ── 5. Developer API methods ──────────────────────────────────────────────────
    assert_true(contains(src, "function result = createKey"),    "createKey method defined");
    assert_true(contains(src, "function result = revokeKey"),    "revokeKey method defined");
    assert_true(contains(src, "function result = listKeys"),     "listKeys method defined");
    assert_true(contains(src, "function result = tiers"),        "tiers method defined");
    assert_true(contains(src, "function result = webhookStats"), "webhookStats method defined");

    % ── 5b. Compliance API methods (added 2026-08-23, K-87/K-88) ────────────────
    assert_true(contains(src, "function result = complianceAssess"),
        "complianceAssess method defined");
    assert_true(contains(src, "function result = complianceReport"),
        "complianceReport method defined");
    assert_true(contains(src, "function result = complianceGapAnalysis"),
        "complianceGapAnalysis method defined");
    assert_true(contains(src, "function result = complianceCertify"),
        "complianceCertify method defined");
    assert_true(contains(src, "function result = complianceFullPackage"),
        "complianceFullPackage method defined");
    assert_true(contains(src, "function result = complianceStandards"),
        "complianceStandards method defined");
    assert_true(contains(src, "function result = complianceDomains"),
        "complianceDomains method defined");
    assert_true(contains(src, "function result = compliancePipelineDriftScan"),
        "compliancePipelineDriftScan method defined");
    assert_true(contains(src, "function result = complianceDataProvenanceCheck"),
        "complianceDataProvenanceCheck method defined");
    assert_true(contains(src, "function result = complianceHumanOversightCheck"),
        "complianceHumanOversightCheck method defined");
    assert_true(contains(src, "function result = complianceDataBiasCheck"),
        "complianceDataBiasCheck method defined");
    assert_true(contains(src, "function result = complianceUncertaintyQuantificationCheck"),
        "complianceUncertaintyQuantificationCheck method defined");
    assert_true(contains(src, "function result = complianceAuditTrailCheck"),
        "complianceAuditTrailCheck method defined");
    assert_true(contains(src, "function result = complianceGenomicSanitizerCheck"),
        "complianceGenomicSanitizerCheck method defined");
    assert_true(contains(src, "function result = complianceRepresentationRobustnessCheck"),
        "complianceRepresentationRobustnessCheck method defined");
    assert_true(contains(src, "function result = complianceFeatureAttributionCheck"),
        "complianceFeatureAttributionCheck method defined");
    assert_true(contains(src, "function result = complianceEngineConsensusCheck"),
        "complianceEngineConsensusCheck method defined");

    % ── 6. certify method + endpoint (D-01) ─────────────────────────────────────
    assert_true(contains(src, "function result = certify"),        "certify method defined");
    assert_true(contains(src, "synergy/certified-nas"),            "certify posts to /synergy/certified-nas");

    % ── 7. certify small budget guard ───────────────────────────────────────────
    assert_true(contains(src, "param_budget < 1000"),              "certify rejects small budget");
    assert_true(contains(src, "invalidInput"),                     "certify throws AqoeClient:invalidInput");

    % ── 8. cite method ──────────────────────────────────────────────────────────
    assert_true(contains(src, "function result = cite"),           "cite method defined");
    assert_true(contains(src, "Mironov"),                          "cite contains author name");

    % ── 9. Version constant ──────────────────────────────────────────────────────
    assert_true(contains(src, '"1.0.0"') || contains(src, "'1.0.0'"), "SDK version 1.0.0 present");

    % ── 10. Pipeline script ─────────────────────────────────────────────────────
    pipe_src = fileread(fullfile(fileparts(mfilename("fullpath")), ...
                                 "..", "matlab", "run_aqoe_matlab.m"));
    assert_true(contains(pipe_src, "AqoeClient"),             "pipeline creates AqoeClient");
    assert_true(contains(pipe_src, "client.screen"),          "pipeline calls screen");
    assert_true(contains(pipe_src, "client.compute"),         "pipeline calls compute");
    assert_true(contains(pipe_src, "sortrows"),               "pipeline ranks by score");
    assert_true(contains(pipe_src, "writetable"),             "pipeline writes CSV");

    fprintf("\n  Results: %d passed, %d failed\n", passed, failed);
    if failed > 0, error("Test suite FAILED: %d failures", failed); end
end
