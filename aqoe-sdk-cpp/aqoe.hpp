// aqoe.hpp — AQOE C++ SDK v1.0
// Header-only, C++17, zero dependencies beyond the STL.
// SPDX-License-Identifier: MIT
// Author: Mironov Mykhailo Viktorovych
#pragma once
#include <string>
#include <vector>
#include <functional>
#include <stdexcept>
#include <memory>
#include <cstdio>

namespace aqoe {

// ── Error types ───────────────────────────────────────────────────────────

struct AqoeError      : std::runtime_error { using std::runtime_error::runtime_error; };
struct AuthError      : AqoeError          { using AqoeError::AqoeError; };
struct QuotaError     : AqoeError          { using AqoeError::AqoeError; };
struct ConnectionError: AqoeError          { using AqoeError::AqoeError; };
struct InputError     : AqoeError          { using AqoeError::AqoeError; };

struct RateLimitError : AqoeError {
    int retry_after;
    RateLimitError(const std::string& m, int ra) : AqoeError(m), retry_after(ra) {}
};
struct ApiError : AqoeError {
    int status;
    ApiError(const std::string& m, int s) : AqoeError(m), status(s) {}
};

// ── HTTP primitives ───────────────────────────────────────────────────────

struct HttpRequest {
    std::string method;
    std::string url;
    std::vector<std::pair<std::string, std::string>> headers;
    std::string body;
};

struct HttpResponse {
    int         status      = 0;
    int         retry_after = 0;
    std::string body;
};

using HttpFn = std::function<HttpResponse(const HttpRequest&)>;

// ── JSON / string helpers (internal) ─────────────────────────────────────

namespace detail {

inline double parse_double(const std::string& j, const char* key) {
    std::string pat = std::string("\"") + key + "\":";
    auto p = j.find(pat);
    if (p == std::string::npos) return 0.0;
    p += pat.size();
    while (p < j.size() && j[p] == ' ') ++p;
    double v = 0.0;
    std::sscanf(j.c_str() + p, "%lf", &v);
    return v;
}

inline std::string parse_string(const std::string& j, const char* key) {
    std::string pat = std::string("\"") + key + "\":\"";
    auto p = j.find(pat);
    if (p == std::string::npos) return {};
    p += pat.size();
    auto e = j.find('"', p);
    if (e == std::string::npos) return {};
    return j.substr(p, e - p);
}

inline long parse_long(const std::string& j, const char* key) {
    std::string pat = std::string("\"") + key + "\":";
    auto p = j.find(pat);
    if (p == std::string::npos) return 0;
    p += pat.size();
    while (p < j.size() && j[p] == ' ') ++p;
    long v = 0;
    std::sscanf(j.c_str() + p, "%ld", &v);
    return v;
}

inline std::string parse_error(const std::string& j) {
    auto d = parse_string(j, "detail");
    if (!d.empty()) return d;
    auto m = parse_string(j, "message");
    if (!m.empty()) return m;
    return j.size() > 256 ? j.substr(0, 256) : j;
}

inline std::string json_str(const std::string& s) {
    std::string out = "\"";
    for (char c : s) {
        switch (c) {
        case '\\': out += "\\\\"; break;
        case '"':  out += "\\\""; break;
        case '\n': out += "\\n";  break;
        case '\r': out += "\\r";  break;
        case '\t': out += "\\t";  break;
        default:   out += c;      break;
        }
    }
    out += '"';
    return out;
}

inline std::string json_bool(bool b) { return b ? "true" : "false"; }

inline std::string trim(const std::string& s) {
    auto b = s.find_first_not_of(" \t\r\n");
    if (b == std::string::npos) return {};
    auto e = s.find_last_not_of(" \t\r\n");
    return s.substr(b, e - b + 1);
}

} // namespace detail

// ── AqoeResult  (must be defined BEFORE Transport so Transport can return it) ──

class AqoeResult {
    std::string raw_;
    std::string endpoint_;
    double      probability_;
    std::string engine_;
    long        computation_ms_;
public:
    AqoeResult(std::string raw, std::string ep)
        : raw_(std::move(raw))
        , endpoint_(std::move(ep))
        , probability_(detail::parse_double(raw_, "probability"))
        , engine_(detail::parse_string(raw_, "engine"))
        , computation_ms_(detail::parse_long(raw_, "computation_ms"))
    {
        if (probability_ == 0.0)
            probability_ = detail::parse_double(raw_, "amplitude");
    }

    double             probability()    const noexcept { return probability_; }
    const std::string& engine()         const noexcept { return engine_; }
    long               computation_ms() const noexcept { return computation_ms_; }
    const std::string& raw()            const noexcept { return raw_; }
    const std::string& endpoint()       const noexcept { return endpoint_; }

    std::string cite() const {
        return "A.B.S.O.L.U.T.E. AQOE Platform \xe2\x80\x94 O(1) Analytical Amplitude Amplification. "
               "Mironov M.V. (2026). AQOE Developer API, endpoint: "
               + endpoint_ + ". https://api.realityforge.io";
    }

    std::string to_string() const {
        char buf[256];
        std::snprintf(buf, sizeof(buf), "AqoeResult(endpoint=%s, P=%.6f, engine=%s)",
            endpoint_.c_str(), probability_, engine_.c_str());
        return buf;
    }
};

// ── Transport (internal, shared between AqoeClient and DeveloperKeysModule) ──

namespace detail {

struct Transport {
    std::string api_key;
    std::string base_url;
    HttpFn      http_fn;

    AqoeResult do_request(const std::string& method, const std::string& path,
                          const std::string& body_json, const std::string& endpoint,
                          bool use_api_prefix) const
    {
        if (!http_fn) throw ConnectionError("No HTTP function provided");

        std::string base = base_url;
        while (!base.empty() && base.back() == '/') base.pop_back();
        std::string url = use_api_prefix ? (base + "/api/v1" + path) : (base + path);

        HttpRequest req;
        req.method = method;
        req.url    = url;
        req.body   = body_json;
        req.headers.push_back({"Content-Type", "application/json"});
        req.headers.push_back({"Accept",       "application/json"});
        req.headers.push_back({"User-Agent",   "aqoe-sdk-cpp/1.0.0"});

        if (!api_key.empty()) {
            if (api_key.rfind("aqoe_", 0) == 0)
                req.headers.push_back({"Authorization", "Bearer " + api_key});
            else
                req.headers.push_back({"X-License-Key", api_key});
        }

        auto resp = http_fn(req);

        if (resp.status == 0)
            throw ConnectionError(resp.body.empty() ? "Connection failed" : resp.body);

        if (resp.status >= 200 && resp.status < 300)
            return AqoeResult(resp.body, endpoint);

        auto msg = parse_error(resp.body);
        switch (resp.status) {
        case 401: throw AuthError(msg);
        case 429: throw RateLimitError(msg, resp.retry_after > 0 ? resp.retry_after : 60);
        case 402: throw QuotaError(msg);
        default:  throw ApiError(msg, resp.status);
        }
    }
};

} // namespace detail

// ── DeveloperKeysModule ───────────────────────────────────────────────────

class DeveloperKeysModule {
    std::shared_ptr<detail::Transport> t_;

    static bool valid_tier(const std::string& v) {
        static const char* T[] = {"free","developer","startup","scale","enterprise",nullptr};
        for (int i = 0; T[i]; ++i) if (v == T[i]) return true;
        return false;
    }

public:
    explicit DeveloperKeysModule(std::shared_ptr<detail::Transport> t) : t_(std::move(t)) {}

    AqoeResult create_key(const std::string& name,
                          const std::string& tier = "free",
                          const std::string& env  = "test") {
        if (!valid_tier(tier))
            throw InputError("tier must be one of: free, developer, startup, scale, enterprise");
        if (env != "test" && env != "live")
            throw InputError("environment must be one of: test, live");
        std::string body = "{\"name\":\"" + name + "\",\"tier\":\"" + tier
                         + "\",\"environment\":\"" + env + "\"}";
        return t_->do_request("POST", "/developer/keys", body, "developer/keys", true);
    }

    AqoeResult list_keys() {
        return t_->do_request("GET", "/developer/keys", "", "developer/keys", true);
    }

    AqoeResult revoke_key(const std::string& key_id) {
        return t_->do_request("DELETE", "/developer/keys/" + key_id, "",
                              "developer/keys/revoke", true);
    }

    AqoeResult key_usage(const std::string& key_id) {
        return t_->do_request("GET", "/developer/keys/" + key_id + "/usage",
                              "", "developer/key_usage", true);
    }

    AqoeResult tiers() {
        return t_->do_request("GET", "/developer/tiers", "", "developer/tiers", true);
    }

    AqoeResult webhook_stats() {
        return t_->do_request("GET", "/developer/webhooks/stats", "",
                              "developer/webhooks/stats", true);
    }

    AqoeResult webhook_events(int limit = 50) {
        return t_->do_request("GET",
            "/developer/webhooks/events?limit=" + std::to_string(limit),
            "", "developer/webhooks/events", true);
    }
};

// ── ComplianceModule ──────────────────────────────────────────────────────
//
// EU AI Act Article 9 assessment/certification (Etap 1-3) plus the
// Pre-Compliance Dry Run Toolkit (Etap 6). Mirrors api/routes/compliance.py
// 1:1 (added 2026-08-23 -- see audit/findings/K.md K-87/K-88). Free-text
// fields are escaped via detail::json_str() rather than the naive
// string-concat interpolation used elsewhere in this file for simple
// SMILES/name values, since these fields are far more likely to contain
// quotes.

// Hoisted to namespace scope (not nested in ComplianceModule): a default
// argument referencing a nested class's own default member initializers
// is ill-formed until the enclosing class is complete, so these must live
// outside ComplianceModule for assess()/full_package() to use them as
// defaults below.
struct ComplianceAssessOptions {
    long        qubits               = 1023;
    bool        has_logging          = true;
    bool        has_human_oversight  = true;
    double      energy_kwh           = 0.0001;
    std::string description;   // empty = omit
};

struct ComplianceFullPackageOptions {
    long        qubits               = 1023;
    bool        has_logging          = true;
    bool        has_human_oversight  = true;
    double      energy_kwh           = 0.0001;
    std::string description;
    bool        include_ai_components = false;
};

class ComplianceModule {
    std::shared_ptr<detail::Transport> t_;

public:
    explicit ComplianceModule(std::shared_ptr<detail::Transport> t) : t_(std::move(t)) {}

    using AssessOptions = ComplianceAssessOptions;
    using FullPackageOptions = ComplianceFullPackageOptions;

    AqoeResult assess(const std::string& system_id, const std::string& domain,
                      const AssessOptions& opt = AssessOptions()) {
        std::string body = "{\"system_id\":" + detail::json_str(system_id) +
            ",\"domain\":" + detail::json_str(domain) +
            ",\"qubits\":" + std::to_string(opt.qubits) +
            ",\"has_logging\":" + detail::json_bool(opt.has_logging) +
            ",\"has_human_oversight\":" + detail::json_bool(opt.has_human_oversight) +
            ",\"energy_kwh\":" + std::to_string(opt.energy_kwh);
        if (!opt.description.empty())
            body += ",\"description\":" + detail::json_str(opt.description);
        body += "}";
        return t_->do_request("POST", "/compliance/article9/assess", body, "compliance/assess", true);
    }

    AqoeResult report(const std::string& assessment_id) {
        return t_->do_request("GET", "/compliance/article9/report/" + assessment_id,
                              "", "compliance/report", true);
    }

    AqoeResult gap_analysis(const std::string& assessment_id) {
        return t_->do_request("GET", "/compliance/article9/gap-analysis/" + assessment_id,
                              "", "compliance/gap-analysis", true);
    }

    AqoeResult certify(const std::string& system_id, const std::string& assessment_id,
                       bool include_evidence_package = false,
                       bool include_ai_components = false,
                       bool include_declaration_template = false) {
        std::string body = "{\"system_id\":" + detail::json_str(system_id) +
            ",\"assessment_id\":" + detail::json_str(assessment_id) +
            ",\"include_evidence_package\":" + detail::json_bool(include_evidence_package) +
            ",\"include_ai_components\":" + detail::json_bool(include_ai_components) +
            ",\"include_declaration_template\":" + detail::json_bool(include_declaration_template) + "}";
        return t_->do_request("POST", "/compliance/article9/certify", body, "compliance/certify", true);
    }

    AqoeResult full_package(const std::string& system_id, const std::string& domain,
                            const FullPackageOptions& opt = FullPackageOptions()) {
        std::string body = "{\"system_id\":" + detail::json_str(system_id) +
            ",\"domain\":" + detail::json_str(domain) +
            ",\"qubits\":" + std::to_string(opt.qubits) +
            ",\"has_logging\":" + detail::json_bool(opt.has_logging) +
            ",\"has_human_oversight\":" + detail::json_bool(opt.has_human_oversight) +
            ",\"energy_kwh\":" + std::to_string(opt.energy_kwh) +
            ",\"include_ai_components\":" + detail::json_bool(opt.include_ai_components);
        if (!opt.description.empty())
            body += ",\"description\":" + detail::json_str(opt.description);
        body += "}";
        return t_->do_request("POST", "/compliance/article9/full-package", body,
                              "compliance/full-package", true);
    }

    AqoeResult standards() {
        return t_->do_request("GET", "/compliance/standards", "", "compliance/standards", true);
    }

    AqoeResult domains() {
        return t_->do_request("GET", "/compliance/domains", "", "compliance/domains", true);
    }

    AqoeResult pipeline_drift_scan(const std::string& source_code,
                                   const std::string& filename = "client_pipeline") {
        std::string body = "{\"source_code\":" + detail::json_str(source_code) +
            ",\"filename\":" + detail::json_str(filename) + "}";
        return t_->do_request("POST", "/compliance/pipeline-drift/scan", body,
                              "compliance/pipeline-drift", true);
    }

    // extra_fields_json: optional raw JSON object fragment/full object, e.g.
    //   R"({"design_choices":"...","quality_attestation":true})"
    // merged into the body -- same "raw JSON passthrough" idiom this file
    // already uses for optimize()'s problem_json.
    AqoeResult data_provenance_check(const std::string& dataset_id, const std::string& domain,
                                     const std::string& extra_fields_json = "") {
        std::string body = "{\"dataset_id\":" + detail::json_str(dataset_id) +
            ",\"domain\":" + detail::json_str(domain);
        auto inner = extract_inner(extra_fields_json);
        if (!inner.empty()) body += "," + inner;
        body += "}";
        return t_->do_request("POST", "/compliance/data-provenance/check", body,
                              "compliance/data-provenance", true);
    }

    AqoeResult human_oversight_check(const std::string& system_id, const std::string& domain,
                                     bool involves_biometric_identification = false,
                                     const std::string& extra_fields_json = "") {
        std::string body = "{\"system_id\":" + detail::json_str(system_id) +
            ",\"domain\":" + detail::json_str(domain) +
            ",\"involves_biometric_identification\":" +
            detail::json_bool(involves_biometric_identification);
        auto inner = extract_inner(extra_fields_json);
        if (!inner.empty()) body += "," + inner;
        body += "}";
        return t_->do_request("POST", "/compliance/human-oversight/check", body,
                              "compliance/human-oversight", true);
    }

    AqoeResult data_bias_check(const std::string& dataset_id,
                               const std::vector<std::string>& smiles) {
        std::string body = "{\"dataset_id\":" + detail::json_str(dataset_id) + ",\"smiles\":[";
        for (std::size_t i = 0; i < smiles.size(); ++i) {
            if (i) body += ',';
            body += detail::json_str(smiles[i]);
        }
        body += "]}";
        return t_->do_request("POST", "/compliance/data-bias/check", body,
                              "compliance/data-bias", true);
    }

    AqoeResult uncertainty_quantification_check(const std::string& smiles, const std::string& model) {
        std::string body = "{\"smiles\":" + detail::json_str(smiles) +
            ",\"model\":" + detail::json_str(model) + "}";
        return t_->do_request("POST", "/compliance/uncertainty-quantification/check", body,
                              "compliance/uncertainty-quantification", true);
    }

    // sample_records_json: raw JSON array string, e.g.
    //   R"([{"timestamp":"...","user_id":"u1"}])"
    AqoeResult audit_trail_check(const std::string& sample_records_json) {
        std::string body = "{\"sample_records\":" + sample_records_json + "}";
        return t_->do_request("POST", "/compliance/audit-trail/check", body,
                              "compliance/audit-trail", true);
    }

    AqoeResult genomic_sanitizer_check(const std::string& text) {
        std::string body = "{\"text\":" + detail::json_str(text) + "}";
        return t_->do_request("POST", "/compliance/genomic-sanitizer/check", body,
                              "compliance/genomic-sanitizer", true);
    }

    AqoeResult representation_robustness_check(const std::string& smiles, const std::string& model,
                                               int n_variants = 10) {
        std::string body = "{\"smiles\":" + detail::json_str(smiles) +
            ",\"model\":" + detail::json_str(model) +
            ",\"n_variants\":" + std::to_string(n_variants > 0 ? n_variants : 10) + "}";
        return t_->do_request("POST", "/compliance/representation-robustness/check", body,
                              "compliance/representation-robustness", true);
    }

    AqoeResult feature_attribution_check(const std::string& smiles, const std::string& model,
                                         int top_k = 10) {
        std::string body = "{\"smiles\":" + detail::json_str(smiles) +
            ",\"model\":" + detail::json_str(model) +
            ",\"top_k\":" + std::to_string(top_k > 0 ? top_k : 10) + "}";
        return t_->do_request("POST", "/compliance/feature-attribution/check", body,
                              "compliance/feature-attribution", true);
    }

    AqoeResult engine_consensus_check(long n_qubits) {
        std::string body = "{\"n_qubits\":" + std::to_string(n_qubits) + "}";
        return t_->do_request("POST", "/compliance/engine-consensus/check", body,
                              "compliance/engine-consensus", true);
    }

private:
    // Strips the outer {...} from a caller-supplied JSON object fragment,
    // returning the inner key:value pairs (empty string if none/absent).
    static std::string extract_inner(const std::string& extra_fields_json) {
        if (extra_fields_json.empty()) return "";
        auto open = extra_fields_json.find('{');
        auto close = extra_fields_json.rfind('}');
        if (open == std::string::npos || close == std::string::npos || close <= open + 1)
            return "";
        return extra_fields_json.substr(open + 1, close - open - 1);
    }
};

// ── AqoeClient ────────────────────────────────────────────────────────────

class AqoeClient {
    std::shared_ptr<detail::Transport> t_;

public:
    struct Options {
        std::string api_key;
        std::string base_url;   // default: https://api.realityforge.io
        HttpFn      http_fn;
    };

    DeveloperKeysModule developer;
    ComplianceModule    compliance;

    explicit AqoeClient(Options opts)
        : t_(std::make_shared<detail::Transport>(detail::Transport{
              std::move(opts.api_key),
              opts.base_url.empty() ? "https://api.realityforge.io"
                                    : std::move(opts.base_url),
              std::move(opts.http_fn)
          }))
        , developer(t_)
        , compliance(t_)
    {}

    AqoeResult compute(long qubits, double target = 0.5) const {
        char body[128];
        std::snprintf(body, sizeof(body), "{\"qubits\":%ld,\"target\":%.6f}",
            qubits, target != 0.0 ? target : 0.5);
        return t_->do_request("POST", "/optimize", body, "optimize", true);
    }

    AqoeResult screen(const std::vector<std::string>& compounds,
                      const std::string& protein = "", int top_hits = 50) const {
        if (compounds.empty())
            throw InputError("compounds must be a non-empty array");
        std::string body = "{\"compounds\":[";
        for (std::size_t i = 0; i < compounds.size(); ++i) {
            if (i) body += ',';
            body += '"'; body += compounds[i]; body += '"';
        }
        body += "],\"target_protein\":\"";
        body += (protein.empty() ? "unknown" : protein);
        body += "\",\"top_hits\":" + std::to_string(top_hits > 0 ? top_hits : 50);
        body += ",\"apply_lipinski_filter\":true}";
        return t_->do_request("POST", "/pharma/screen-smiles", body, "pharma/screen", true);
    }

    AqoeResult admet(const std::string& smiles) const {
        auto s = detail::trim(smiles);
        if (s.empty()) throw InputError("smiles must be a non-empty string");
        std::string body = "{\"smiles\":\"" + s + "\",\"name\":\"compound\"}";
        return t_->do_request("POST", "/pharma/admet-smiles", body, "pharma/admet", true);
    }

    AqoeResult optimize(const std::string& problem_json,
                        const std::string& module_name = "") const {
        std::string m = module_name.empty() ? "logistics" : module_name;
        std::string path;
        if      (m == "logistics")  path = "/logistics/route";
        else if (m == "finance")    path = "/finance/portfolio";
        else if (m == "government") path = "/government/budget";
        else if (m == "energy")     path = "/energy/optimize";
        else throw InputError("Unknown module: " + m);
        return t_->do_request("POST", path, problem_json, m + "/optimize", true);
    }

    AqoeResult certify(long paramBudget, const std::string& taskType = "nlp",
                       const std::string& target = "balanced") const {
        if (paramBudget < 1000) throw InputError("param_budget must be >= 1000");
        std::string body = "{\"param_budget\":" + std::to_string(paramBudget) +
                           ",\"task_type\":\"" + taskType +
                           "\",\"target\":\"" + target +
                           "\",\"eu_ai_act_compliance\":true}";
        return t_->do_request("POST", "/synergy/certified-nas", body, "synergy/certify", true);
    }

    AqoeResult health() const {
        return t_->do_request("GET", "/health", "", "health", false);
    }

    AqoeResult credits() const {
        return t_->do_request("GET", "/billing/credits/balance", "", "credits", true);
    }

    AqoeResult benchmark() const {
        return t_->do_request("GET", "/benchmark/quick", "", "benchmark", true);
    }
};

} // namespace aqoe
