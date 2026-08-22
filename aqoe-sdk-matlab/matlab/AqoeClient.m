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
