# frozen_string_literal: true

# AQOE Ruby SDK v1.0 — A.B.S.O.L.U.T.E. Quantum Optimization Engine client.
# Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA
#
# No mandatory external dependencies.  The HTTP transport is injectable via
# the +http_fn:+ keyword (default uses Net::HTTP; pass a lambda for testing).
#
#   require_relative "lib/aqoe"
#   client = Aqoe.new_client(base_url: "https://your-instance.com",
#                             api_key:  "aqoe_live_key")
#   r = client.compute(1000)
#   puts "#{r[:probability]}  #{r[:engine]}"

module Aqoe
  VERSION      = "1.0.0"
  API_ENDPOINT = "/api/v1"

  # Raised when the API returns a non-success HTTP status.
  class AqoeError < StandardError
    attr_reader :status

    def initialize(status)
      super("aqoe: HTTP #{status}")
      @status = status
    end
  end

  # Main client class.  Create via Aqoe.new_client.
  class Client
    def initialize(base_url: "http://localhost:8000", api_key: "", http_fn: nil)
      @base_url = base_url
      @api_key  = api_key
      @http_fn  = http_fn || method(:_default_http)
    end

    # ── Core API ──────────────────────────────────────────────────────────────

    # POST /api/v1/optimize
    def compute(qubits, target = 1.0)
      body = "{\"qubits\":#{qubits},\"target\":#{target}}"
      status, r = _request("POST", "/optimize", body)
      raise AqoeError, status unless status == 200
      { probability: _num(r, "probability"), engine: _str(r, "engine"),
        computation_ms: _num(r, "computation_ms") }
    end

    # POST /api/v1/pharma/screen-smiles
    def screen(compounds, target_protein, top_hits = 10)
      raise ArgumentError, "compounds must be non-empty" if compounds.empty?
      arr  = compounds.map { |c| "\"#{c}\"" }.join(",")
      body = "{\"compounds\":[#{arr}],\"target_protein\":\"#{target_protein}\"," \
             "\"top_hits\":#{top_hits}}"
      status, r = _request("POST", "/pharma/screen-smiles", body)
      raise AqoeError, status unless status == 200
      # 2026-08-22 fix: hits used to be a bare int via _int(r, "hits") --
      # the real API's "hits" field is a JSON array of compound objects,
      # not a count, so the digit-only regex never matched and every real
      # call silently returned hits=0. This SDK deliberately has no JSON
      # library dependency, so rather than hand-roll a fragile per-field
      # object parser, hit_count is computed correctly (top-level object
      # count, not confused by nested fields like pains_alert) and the raw
      # JSON array text is exposed for callers who want individual fields.
      hits_json = _array_raw(r, "hits")
      { hit_count: _count_top_level_objects(hits_json), hits_json: hits_json }
    end

    # POST /api/v1/pharma/admet-smiles
    def admet(smiles)
      raise ArgumentError, "smiles required" if smiles.empty?
      body = "{\"smiles\":\"#{smiles}\"}"
      status, _ = _request("POST", "/pharma/admet-smiles", body)
      raise AqoeError, status unless status == 200
      nil
    end

    # POST /api/v1/{module}/optimize
    def optimize(problem_json, mod = "logistics")
      body = "{\"problem\":#{problem_json},\"module\":\"#{mod}\"}"
      status, _ = _request("POST", "/#{mod}/optimize", body)
      raise AqoeError, status unless status == 200
      nil
    end

    # POST /api/v1/synergy/certified-nas
    def certify(param_budget, task_type: "nlp", target: "balanced")
      raise ArgumentError, "param_budget must be >= 1000" if param_budget < 1000
      body = "{\"param_budget\":#{param_budget},\"task_type\":\"#{task_type}\"," \
             "\"target\":\"#{target}\",\"eu_ai_act_compliance\":true}"
      status, r = _request("POST", "/synergy/certified-nas", body)
      raise AqoeError, status unless status == 200
      { status: _str(r, "status"), pipeline_time_ms: _num(r, "pipeline_time_ms"),
        engine: _str(r, "engine") }
    end

    # GET /health  (no /api/v1 prefix)
    def health
      status, _ = begin
        @http_fn.call("GET", "#{@base_url}/health", _auth_headers, "")
      rescue StandardError
        [0, ""]
      end
      raise AqoeError, status unless status == 200
      nil
    end

    # GET /api/v1/developer/credits
    def credits
      status, r = _request("GET", "/developer/credits")
      raise AqoeError, status unless status == 200
      { balance: _num(r, "balance") }
    end

    # GET /api/v1/benchmark/quick
    def benchmark
      status, r = _request("GET", "/benchmark/quick")
      raise AqoeError, status unless status == 200
      { throughput_ops_sec: _num(r, "throughput_ops_sec") }
    end

    # ── Developer API ────────────────────────────────────────────────────────

    # POST /api/v1/developer/keys
    def developer_create_key(name, tier: "starter", environment: "test")
      body = "{\"name\":\"#{name}\",\"tier\":\"#{tier}\"," \
             "\"environment\":\"#{environment}\"}"
      status, r = _request("POST", "/developer/keys", body)
      raise AqoeError, status unless [200, 201].include?(status)
      { key_id: _str(r, "key_id"), key: _str(r, "key") }
    end

    # GET /api/v1/developer/keys
    def developer_list_keys
      status, _ = _request("GET", "/developer/keys")
      raise AqoeError, status unless status == 200
      nil
    end

    # DELETE /api/v1/developer/keys/{key_id}
    def developer_revoke_key(key_id)
      status, _ = _request("DELETE", "/developer/keys/#{key_id}")
      raise AqoeError, status unless [200, 204].include?(status)
      nil
    end

    # GET /api/v1/developer/keys/{key_id}/usage
    def developer_key_usage(key_id)
      status, _ = _request("GET", "/developer/keys/#{key_id}/usage")
      raise AqoeError, status unless status == 200
      nil
    end

    # GET /api/v1/developer/tiers
    def developer_tiers
      status, _ = _request("GET", "/developer/tiers")
      raise AqoeError, status unless status == 200
      nil
    end

    # GET /api/v1/developer/webhooks/stats
    def developer_webhook_stats
      status, _ = _request("GET", "/developer/webhooks/stats")
      raise AqoeError, status unless status == 200
      nil
    end

    # GET /api/v1/developer/webhooks/events?limit=N
    def developer_webhook_events(limit = 20)
      status, _ = _request("GET", "/developer/webhooks/events?limit=#{limit}")
      raise AqoeError, status unless status == 200
      nil
    end

    # ── Utility ───────────────────────────────────────────────────────────────

    # Return APA and BibTeX citation for the AQOE engine.
    def cite
      apa    = "Mironov, M. V. (2026). A.B.S.O.L.U.T.E. O(1) Analytical Amplitude " \
               "Amplification Engine [AQOE]. #{@base_url}/api/v1"
      bibtex = "@misc{mironov2026absolute,\n  author = {Mironov, Mykhailo Viktorovych},\n" \
               "  title  = {A.B.S.O.L.U.T.E. AQOE -- O(1) Amplitude Amplification Engine},\n" \
               "  year   = {2026}\n}"
      { apa: apa, bibtex: bibtex }
    end

    private

    def _default_http(method, url, headers, body)
      require "net/http"
      require "uri"
      uri   = URI.parse(url)
      http  = Net::HTTP.new(uri.host, uri.port)
      klass = { "GET"    => Net::HTTP::Get,
                "POST"   => Net::HTTP::Post,
                "DELETE" => Net::HTTP::Delete }.fetch(method, Net::HTTP::Get)
      req      = klass.new(uri.request_uri, headers)
      req.body = body unless body.empty?
      resp = http.request(req)
      [resp.code.to_i, resp.body.to_s]
    end

    def _auth_headers
      h = { "Content-Type" => "application/json" }
      if @api_key.start_with?("aqoe_")
        h["Authorization"] = "Bearer #{@api_key}"
      else
        h["X-License-Key"] = @api_key
      end
      h
    end

    def _request(method, path, body = "")
      url = @base_url + API_ENDPOINT + path
      begin
        @http_fn.call(method, url, _auth_headers, body)
      rescue StandardError
        [0, ""]
      end
    end

    def _num(json, key)
      m = json.match(/"#{Regexp.escape(key)}":([0-9.eE+\-]+)/)
      m ? m[1].to_f : 0.0
    end

    def _str(json, key)
      m = json.match(/"#{Regexp.escape(key)}":"([^"]+)"/)
      m ? m[1] : ""
    end

    def _int(json, key)
      m = json.match(/"#{Regexp.escape(key)}":([0-9]+)/)
      m ? m[1].to_i : 0
    end

    # Extracts the raw JSON array text for a "key":[...] field, correctly
    # bracket-matched (handles nested objects/arrays inside each element,
    # e.g. a hit's own pains_alert sub-object) -- unlike a naive regex,
    # which cannot safely bound a nested structure.
    def _array_raw(json, key)
      needle = "\"#{key}\":["
      start = json.index(needle)
      return "[]" unless start

      arr_start = start + needle.length - 1
      depth = 0
      (arr_start...json.length).each do |i|
        c = json[i]
        if c == "[" || c == "{"
          depth += 1
        elsif c == "]" || c == "}"
          depth -= 1
          return json[arr_start..i] if depth == 0
        end
      end
      "[]"
    end

    # Counts top-level objects directly inside a JSON array (depth 1),
    # ignoring nested objects deeper than that.
    def _count_top_level_objects(array_text)
      depth = 0
      count = 0
      array_text.each_char do |c|
        case c
        when "{"
          count += 1 if depth == 1
          depth += 1
        when "["
          depth += 1
        when "]", "}"
          depth -= 1
        end
      end
      count
    end
  end

  # Factory — preferred entry point.
  def self.new_client(base_url: "http://localhost:8000", api_key: "", http_fn: nil)
    Client.new(base_url: base_url, api_key: api_key, http_fn: http_fn)
  end
end
