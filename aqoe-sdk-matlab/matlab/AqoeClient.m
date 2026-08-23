% AqoeClient.m — AQOE MATLAB SDK v1.0
% Author: Mironov Mykhailo Viktorovych
% RealityForge Ω-7 MAXIMA | ULTRA-SECRET
%
% Pure MATLAB (R2019b+); no extra Toolboxes required.
% Compatible with GNU Octave 7.0+ (use webread/webwrite stub if missing).
%
% API surface:
%   Core  : compute, screen, admet, optimize, health, credits, benchmark
%   DevAPI: createKey, listKeys, revokeKey, keyUsage, tiers,
%           webhookStats, webhookEvents
%   Cert  : certify
%   Util  : cite

classdef AqoeClient < handle

    properties (Access = private)
        BaseUrl   (1,1) string = "http://localhost:8000"
        ApiKey    (1,1) string = ""
        Endpoint  (1,1) string = "/api/v1"
        Version   (1,1) string = "1.0.0"
        % Optional injected transport for tests: @(method,url,body) ->
        % struct("status",.,"body",.). Empty means "use real webread/
        % webwrite". 2026-08-22: added because the previous test suite
        % had no way to inject a mock HTTP layer at all and only checked
        % source text for method names -- exactly why the screen()/
        % credits() bugs fixed the same day went undetected.
        HttpFn = []
    end

    methods

        % ── Constructor ─────────────────────────────────────────────────────────

        function obj = AqoeClient(base_url, api_key, http_fn)
            %AQOECLIENT  Create a new AQOE client.
            %   c = AqoeClient("http://localhost:8000", "aqoe_live_...")
            %   c = AqoeClient("http://mock:8000", "k", @my_mock_http_fn)  % tests
            if nargin >= 1, obj.BaseUrl = string(base_url); end
            if nargin >= 2, obj.ApiKey  = string(api_key);  end
            if nargin >= 3, obj.HttpFn  = http_fn;          end
        end

        % ── Core API ─────────────────────────────────────────────────────────────

        function result = compute(obj, qubits, target)
            %COMPUTE  POST /api/v1/optimize — O(1) amplitude.
            if nargin < 3, target = 1.0; end
            body = sprintf('{"qubits":%d,"target":%.6f}', int32(qubits), target);
            r = obj.request("POST", "/optimize", body);
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            result = struct( ...
                "probability",    obj.extractNum(r.body, "probability"), ...
                "engine",         obj.extractStr(r.body, "engine"), ...
                "computation_ms", obj.extractNum(r.body, "computation_ms"));
        end

        function result = screen(obj, compounds, target_protein, top_hits)
            %SCREEN  POST /api/v1/pharma/screen-smiles
            if nargin < 4, top_hits = 10; end
            if isempty(compounds)
                result = struct("error", "compounds must be non-empty");
                return
            end
            quoted = strjoin("""" + string(compounds) + """", ",");
            body   = sprintf('{"compounds":[%s],"target_protein":"%s","top_hits":%d}', ...
                             quoted, target_protein, int32(top_hits));
            r = obj.request("POST", "/pharma/screen-smiles", body);
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            % 2026-08-22 fix: "hits" is a real API array of compound
            % objects, not a number -- extractNum's regex ([0-9.+\-e]+)
            % can never match a "[" and always silently returned NaN.
            % Unlike the regex-only SDKs fixed in K-61 (Lua/R/Julia etc.,
            % no built-in JSON parser), MATLAB has jsondecode() natively
            % (already used elsewhere in this file, see rawRequest) --
            % use it directly instead of reimplementing bracket-depth
            % counting by hand.
            parsed = jsondecode(r.body);
            if isfield(parsed, "hits")
                hits = parsed.hits;
            else
                hits = [];
            end
            result = struct("hitCount", numel(hits), "hits", hits);
        end

        function result = admet(obj, smiles)
            %ADMET  POST /api/v1/pharma/admet-smiles
            if strlength(smiles) == 0
                result = struct("error", "smiles required");
                return
            end
            body = sprintf('{"smiles":"%s"}', smiles);
            r    = obj.request("POST", "/pharma/admet-smiles", body);
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            result = struct("ok", true);
        end

        function result = optimize(obj, problem_json, module)
            %OPTIMIZE  POST /api/v1/{module}/optimize
            if nargin < 3, module = "logistics"; end
            body = sprintf('{"problem":%s,"module":"%s"}', problem_json, module);
            r    = obj.request("POST", "/" + module + "/optimize", body);
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            result = struct("ok", true);
        end

        function result = health(obj)
            %HEALTH  GET /health (no /api/v1 prefix)
            url = obj.BaseUrl + "/health";
            r   = obj.rawRequest("GET", url, "");
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            s = obj.extractStr(r.body, "status");
            if strlength(s) == 0, s = "ok"; end
            result = struct("status", s);
        end

        function result = credits(obj)
            %CREDITS  GET /api/v1/billing/credits/balance
            % 2026-08-22 fix: /api/v1/developer/credits never existed on
            % the real API (confirmed live: 404). Real path is
            % /api/v1/billing/credits/balance (confirmed live: reachable,
            % auth-gated).
            r = obj.request("GET", "/billing/credits/balance", "");
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            result = struct("balance", obj.extractNum(r.body, "balance"));
        end

        function result = benchmark(obj)
            %BENCHMARK  GET /api/v1/benchmark/quick
            r = obj.request("GET", "/benchmark/quick", "");
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            result = struct("throughput_ops_sec", obj.extractNum(r.body, "throughput_ops_sec"));
        end

        % ── Developer API ────────────────────────────────────────────────────────

        function result = createKey(obj, name, tier, environment)
            %CREATEKEY  POST /api/v1/developer/keys
            if nargin < 3, tier = "starter"; end
            if nargin < 4, environment = "test"; end
            body = sprintf('{"name":"%s","tier":"%s","environment":"%s"}', ...
                           name, tier, environment);
            r = obj.request("POST", "/developer/keys", body);
            if r.status ~= 200 && r.status ~= 201
                result = struct("error", r.status);
                return
            end
            result = struct( ...
                "key_id", obj.extractStr(r.body, "key_id"), ...
                "key",    obj.extractStr(r.body, "key"));
        end

        function result = listKeys(obj)
            %LISTKEYS  GET /api/v1/developer/keys
            r = obj.request("GET", "/developer/keys", "");
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            result = struct("ok", true);
        end

        function result = revokeKey(obj, key_id)
            %REVOKEKEY  DELETE /api/v1/developer/keys/{key_id}
            r = obj.request("DELETE", "/developer/keys/" + key_id, "");
            if r.status ~= 200 && r.status ~= 204
                result = struct("error", r.status);
                return
            end
            result = struct("ok", true);
        end

        function result = keyUsage(obj, key_id)
            %KEYUSAGE  GET /api/v1/developer/keys/{key_id}/usage
            r = obj.request("GET", "/developer/keys/" + key_id + "/usage", "");
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            result = struct("ok", true);
        end

        function result = tiers(obj)
            %TIERS  GET /api/v1/developer/tiers
            r = obj.request("GET", "/developer/tiers", "");
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            result = struct("ok", true);
        end

        function result = webhookStats(obj)
            %WEBHOOKSTATS  GET /api/v1/developer/webhooks/stats
            r = obj.request("GET", "/developer/webhooks/stats", "");
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            result = struct("ok", true);
        end

        function result = webhookEvents(obj, limit)
            %WEBHOOKEVENTS  GET /api/v1/developer/webhooks/events?limit=N
            if nargin < 2, limit = 20; end
            path = "/developer/webhooks/events?limit=" + int32(limit);
            r    = obj.request("GET", path, "");
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            result = struct("ok", true);
        end

        % ── EU AI Act certification ───────────────────────────────────────────────

        function result = certify(obj, param_budget, task_type, target)
            %CERTIFY  POST /api/v1/synergy/certified-nas
            %   Throws error if param_budget < 1000.
            if nargin < 3, task_type = "nlp"; end
            if nargin < 4, target    = "balanced"; end
            if param_budget < 1000
                error("AqoeClient:invalidInput", ...
                      "param_budget must be >= 1000 (got %d)", param_budget);
            end
            body = sprintf( ...
                '{"param_budget":%d,"task_type":"%s","target":"%s","eu_ai_act_compliance":true}', ...
                int32(param_budget), task_type, target);
            r = obj.request("POST", "/synergy/certified-nas", body);
            if r.status ~= 200
                result = struct("error", r.status);
                return
            end
            result = struct( ...
                "status",           obj.extractStr(r.body, "status"), ...
                "pipeline_time_ms", obj.extractNum(r.body, "pipeline_time_ms"), ...
                "engine",           obj.extractStr(r.body, "engine"));
        end

        % ── Compliance: EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit ──────
        % Mirrors api/routes/compliance.py 1:1 (added 2026-08-23 -- see
        % audit/findings/K.md K-87/K-88). Bodies are built via jsonencode()
        % (already used in screen()/rawRequest() above, real native JSON --
        % not the regex/manual-string approach the rest of this file uses
        % for simple SMILES/name values) so free-text fields never need
        % manual escaping. Responses are decoded via jsondecode() into a
        % MATLAB struct directly.

        function result = complianceAssess(obj, system_id, domain, qubits, ...
                has_logging, has_human_oversight, energy_kwh, description)
            %COMPLIANCEASSESS  POST /api/v1/compliance/article9/assess
            if nargin < 4 || isempty(qubits), qubits = 1023; end
            if nargin < 5 || isempty(has_logging), has_logging = true; end
            if nargin < 6 || isempty(has_human_oversight), has_human_oversight = true; end
            if nargin < 7 || isempty(energy_kwh), energy_kwh = 0.0001; end
            payload = struct( ...
                "system_id", string(system_id), "domain", string(domain), ...
                "qubits", int32(qubits), "has_logging", logical(has_logging), ...
                "has_human_oversight", logical(has_human_oversight), ...
                "energy_kwh", energy_kwh);
            if nargin >= 8 && strlength(string(description)) > 0
                payload.description = string(description);
            end
            r = obj.request("POST", "/compliance/article9/assess", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceReport(obj, assessment_id)
            %COMPLIANCEREPORT  GET /api/v1/compliance/article9/report/{assessment_id}
            r = obj.request("GET", "/compliance/article9/report/" + assessment_id, "");
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceGapAnalysis(obj, assessment_id)
            %COMPLIANCEGAPANALYSIS  GET /api/v1/compliance/article9/gap-analysis/{assessment_id}
            r = obj.request("GET", "/compliance/article9/gap-analysis/" + assessment_id, "");
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceCertify(obj, system_id, assessment_id, ...
                include_evidence_package, include_ai_components, include_declaration_template)
            %COMPLIANCECERTIFY  POST /api/v1/compliance/article9/certify
            if nargin < 4 || isempty(include_evidence_package), include_evidence_package = false; end
            if nargin < 5 || isempty(include_ai_components), include_ai_components = false; end
            if nargin < 6 || isempty(include_declaration_template), include_declaration_template = false; end
            payload = struct( ...
                "system_id", string(system_id), "assessment_id", string(assessment_id), ...
                "include_evidence_package", logical(include_evidence_package), ...
                "include_ai_components", logical(include_ai_components), ...
                "include_declaration_template", logical(include_declaration_template));
            r = obj.request("POST", "/compliance/article9/certify", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceFullPackage(obj, system_id, domain, qubits, ...
                has_logging, has_human_oversight, energy_kwh, description, include_ai_components)
            %COMPLIANCEFULLPACKAGE  POST /api/v1/compliance/article9/full-package
            if nargin < 4 || isempty(qubits), qubits = 1023; end
            if nargin < 5 || isempty(has_logging), has_logging = true; end
            if nargin < 6 || isempty(has_human_oversight), has_human_oversight = true; end
            if nargin < 7 || isempty(energy_kwh), energy_kwh = 0.0001; end
            if nargin < 9 || isempty(include_ai_components), include_ai_components = false; end
            payload = struct( ...
                "system_id", string(system_id), "domain", string(domain), ...
                "qubits", int32(qubits), "has_logging", logical(has_logging), ...
                "has_human_oversight", logical(has_human_oversight), ...
                "energy_kwh", energy_kwh, ...
                "include_ai_components", logical(include_ai_components));
            if nargin >= 8 && strlength(string(description)) > 0
                payload.description = string(description);
            end
            r = obj.request("POST", "/compliance/article9/full-package", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceStandards(obj)
            %COMPLIANCESTANDARDS  GET /api/v1/compliance/standards
            r = obj.request("GET", "/compliance/standards", "");
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceDomains(obj)
            %COMPLIANCEDOMAINS  GET /api/v1/compliance/domains
            r = obj.request("GET", "/compliance/domains", "");
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = compliancePipelineDriftScan(obj, source_code, filename)
            %COMPLIANCEPIPELINEDRIFTSCAN  POST /api/v1/compliance/pipeline-drift/scan
            if nargin < 3 || isempty(filename), filename = "client_pipeline"; end
            payload = struct("source_code", string(source_code), "filename", string(filename));
            r = obj.request("POST", "/compliance/pipeline-drift/scan", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceDataProvenanceCheck(obj, dataset_id, domain, extra_fields)
            %COMPLIANCEDATAPROVENANCECHECK  POST /api/v1/compliance/data-provenance/check
            %   extra_fields (optional struct): e.g.
            %   struct("design_choices","...","quality_attestation",true)
            payload = struct("dataset_id", string(dataset_id), "domain", string(domain));
            if nargin >= 4 && ~isempty(extra_fields)
                fn = fieldnames(extra_fields);
                for i = 1:numel(fn)
                    payload.(fn{i}) = extra_fields.(fn{i});
                end
            end
            r = obj.request("POST", "/compliance/data-provenance/check", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceHumanOversightCheck(obj, system_id, domain, ...
                involves_biometric_identification, extra_fields)
            %COMPLIANCEHUMANOVERSIGHTCHECK  POST /api/v1/compliance/human-oversight/check
            %   extra_fields (optional struct): e.g.
            %   struct("monitoring_and_anomaly_detection","...")
            if nargin < 4 || isempty(involves_biometric_identification)
                involves_biometric_identification = false;
            end
            payload = struct( ...
                "system_id", string(system_id), "domain", string(domain), ...
                "involves_biometric_identification", logical(involves_biometric_identification));
            if nargin >= 5 && ~isempty(extra_fields)
                fn = fieldnames(extra_fields);
                for i = 1:numel(fn)
                    payload.(fn{i}) = extra_fields.(fn{i});
                end
            end
            r = obj.request("POST", "/compliance/human-oversight/check", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceDataBiasCheck(obj, dataset_id, smiles)
            %COMPLIANCEDATABIASCHECK  POST /api/v1/compliance/data-bias/check
            payload = struct("dataset_id", string(dataset_id), "smiles", string(smiles(:)'));
            r = obj.request("POST", "/compliance/data-bias/check", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceUncertaintyQuantificationCheck(obj, smiles, model)
            %COMPLIANCEUNCERTAINTYQUANTIFICATIONCHECK  POST /api/v1/compliance/uncertainty-quantification/check
            payload = struct("smiles", string(smiles), "model", string(model));
            r = obj.request("POST", "/compliance/uncertainty-quantification/check", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceAuditTrailCheck(obj, sample_records)
            %COMPLIANCEAUDITTRAILCHECK  POST /api/v1/compliance/audit-trail/check
            %   sample_records: struct array, e.g.
            %   struct("timestamp","...","user_id","u1")
            payload = struct("sample_records", sample_records);
            r = obj.request("POST", "/compliance/audit-trail/check", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceGenomicSanitizerCheck(obj, text)
            %COMPLIANCEGENOMICSANITIZERCHECK  POST /api/v1/compliance/genomic-sanitizer/check
            payload = struct("text", string(text));
            r = obj.request("POST", "/compliance/genomic-sanitizer/check", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceRepresentationRobustnessCheck(obj, smiles, model, n_variants)
            %COMPLIANCEREPRESENTATIONROBUSTNESSCHECK  POST /api/v1/compliance/representation-robustness/check
            if nargin < 4 || isempty(n_variants), n_variants = 10; end
            payload = struct("smiles", string(smiles), "model", string(model), ...
                              "n_variants", int32(n_variants));
            r = obj.request("POST", "/compliance/representation-robustness/check", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceFeatureAttributionCheck(obj, smiles, model, top_k)
            %COMPLIANCEFEATUREATTRIBUTIONCHECK  POST /api/v1/compliance/feature-attribution/check
            if nargin < 4 || isempty(top_k), top_k = 10; end
            payload = struct("smiles", string(smiles), "model", string(model), ...
                              "top_k", int32(top_k));
            r = obj.request("POST", "/compliance/feature-attribution/check", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        function result = complianceEngineConsensusCheck(obj, n_qubits)
            %COMPLIANCEENGINECONSENSUSCHECK  POST /api/v1/compliance/engine-consensus/check
            payload = struct("n_qubits", int32(n_qubits));
            r = obj.request("POST", "/compliance/engine-consensus/check", jsonencode(payload));
            if r.status ~= 200, result = struct("error", r.status); return; end
            result = jsondecode(r.body);
        end

        % ── Citation ─────────────────────────────────────────────────────────────

        function result = cite(obj)
            %CITE  Return APA + BibTeX citation for this SDK.
            result = struct( ...
                "apa", sprintf( ...
                    "Mironov, M. V. (2026). A.B.S.O.L.U.T.E. O(1) Analytical Amplitude Amplification Engine [AQOE]. %s/api/v1", ...
                    obj.BaseUrl), ...
                "bibtex", sprintf( ...
                    "@misc{mironov2026absolute,\n  author = {Mironov, Mykhailo Viktorovych},\n  title  = {A.B.S.O.L.U.T.E. AQOE -- O(1) Amplitude Amplification Engine},\n  year   = {2026}\n}"));
        end

    end % methods (public)

    % ── Private helpers ───────────────────────────────────────────────────────────

    methods (Access = private)

        function r = request(obj, method, path, body)
            url = obj.BaseUrl + obj.Endpoint + path;
            r   = obj.rawRequest(method, url, body);
        end

        function r = rawRequest(obj, method, url, body)
            if ~isempty(obj.HttpFn)
                r = obj.HttpFn(method, url, body);
                return
            end
            headers = obj.buildHeaders();
            try
                if strcmp(method, "GET")
                    opts = weboptions( ...
                        "HeaderFields", headers, ...
                        "ContentType",  "json");
                    raw  = webread(char(url), opts);
                    rb   = jsonencode(raw);
                    r    = struct("status", 200, "body", rb);
                else
                    opts = weboptions( ...
                        "HeaderFields", headers, ...
                        "MediaType",    "application/json", ...
                        "ContentType",  "json", ...
                        "RequestMethod", lower(char(method)));
                    if strlength(body) > 0
                        raw = webwrite(char(url), jsondecode(char(body)), opts);
                    else
                        raw = webwrite(char(url), struct(), opts);
                    end
                    rb = jsonencode(raw);
                    r  = struct("status", 200, "body", rb);
                end
            catch e
                r = struct("status", 0, "body", "");
            end
        end

        function h = buildHeaders(obj)
            if startsWith(obj.ApiKey, "aqoe_")
                h = ["Authorization", "Bearer " + obj.ApiKey; ...
                     "Content-Type",  "application/json"];
            else
                h = ["X-License-Key", obj.ApiKey; ...
                     "Content-Type",  "application/json"];
            end
        end

        function val = extractNum(~, body, key)
            pat = ['"' key '":([0-9.+\-e]+)'];
            tok = regexp(body, pat, "tokens");
            if isempty(tok), val = NaN; return; end
            val = str2double(tok{1}{1});
        end

        function val = extractStr(~, body, key)
            pat = ['"' key '":"([^"]+)"'];
            tok = regexp(body, pat, "tokens");
            if isempty(tok), val = ""; return; end
            val = string(tok{1}{1});
        end

    end % methods (private)

end % classdef
