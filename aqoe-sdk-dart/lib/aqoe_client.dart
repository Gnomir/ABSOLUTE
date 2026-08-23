import 'dart:convert';
import 'dart:io';

typedef HttpFunc = Future<(int, String)> Function(
    String method, String url, Map<String, String> headers, String body);

class AqoeException implements Exception {
  final int status;
  AqoeException(this.status);
  @override
  String toString() => 'AqoeException: HTTP $status';
}

class ComputeResult {
  final double probability;
  final String engine;
  final double computationMs;
  const ComputeResult(this.probability, this.engine, this.computationMs);
}

/// 2026-08-22 fix: hits used to be a bare int via _getInt(resp, 'hits') --
/// the real API's "hits" field is a JSON array of compound objects, not a
/// count, so the digit-only regex never matched and every real call
/// silently returned hits=0. This SDK deliberately has no JSON library
/// dependency for response parsing, so rather than hand-roll a fragile
/// per-field object parser, hitCount is computed correctly (top-level
/// object count, not confused by nested fields like pains_alert) and the
/// raw JSON array text is exposed for callers who want individual fields.
class ScreenResult {
  final int hitCount;
  final String hitsJson;
  const ScreenResult(this.hitCount, this.hitsJson);
}

class CreditsResult {
  final double balance;
  const CreditsResult(this.balance);
}

class BenchmarkResult {
  final double throughputOpsSec;
  const BenchmarkResult(this.throughputOpsSec);
}

class DevKeyResult {
  final String keyId;
  final String key;
  const DevKeyResult(this.keyId, this.key);
}

class CiteResult {
  final String apa;
  final String bibtex;
  const CiteResult(this.apa, this.bibtex);
}

class AqoeClient {
  static const String version     = '1.0.0';
  static const String apiEndpoint = '/api/v1';

  final String   _baseUrl;
  final String   _apiKey;
  final HttpFunc _http;

  AqoeClient({
    String   baseUrl = 'http://localhost:8000',
    String   apiKey  = '',
    HttpFunc? http,
  })  : _baseUrl = baseUrl,
        _apiKey  = apiKey,
        _http    = http ?? _defaultHttp;

  static Future<(int, String)> _defaultHttp(
      String method, String url, Map<String, String> headers, String body) async {
    try {
      final client = HttpClient();
      final uri    = Uri.parse(url);
      final req    = await client.openUrl(method, uri);
      headers.forEach(req.headers.set);
      if (body.isNotEmpty) {
        req.contentLength = utf8.encode(body).length;
        req.write(body);
      }
      final resp = await req.close();
      final text = await resp.transform(utf8.decoder).join();
      client.close();
      return (resp.statusCode, text);
    } catch (_) {
      return (0, '');
    }
  }

  Map<String, String> _authHeaders() {
    final h = <String, String>{'Content-Type': 'application/json'};
    if (_apiKey.startsWith('aqoe_')) {
      h['Authorization'] = 'Bearer $_apiKey';
    } else {
      h['X-License-Key'] = _apiKey;
    }
    return h;
  }

  Future<(int, String)> _request(String method, String path,
      [String body = '']) async {
    try {
      return await _http(method, '$_baseUrl$apiEndpoint$path', _authHeaders(), body);
    } catch (_) {
      return (0, '');
    }
  }

  double _getNum(String json, String key) {
    final re = RegExp('"${RegExp.escape(key)}":\\s*([0-9.eE+\\-]+)');
    final m  = re.firstMatch(json);
    return m != null ? double.tryParse(m.group(1)!) ?? 0.0 : 0.0;
  }

  String _getStr(String json, String key) {
    final re = RegExp('"${RegExp.escape(key)}":\\s*"([^"]*)"');
    final m  = re.firstMatch(json);
    return m?.group(1) ?? '';
  }

  int _getInt(String json, String key) {
    final re = RegExp('"${RegExp.escape(key)}":\\s*(\\d+)');
    final m  = re.firstMatch(json);
    return m != null ? int.tryParse(m.group(1)!) ?? 0 : 0;
  }

  /// Extracts the raw JSON array text for a "key":[...] field, correctly
  /// bracket-matched (handles nested objects/arrays inside each element,
  /// e.g. a hit's own pains_alert sub-object) -- unlike a naive regex,
  /// which cannot safely bound a nested structure.
  String _getArrayRaw(String json, String key) {
    final needle = '"$key":[';
    final start = json.indexOf(needle);
    if (start == -1) return '[]';
    final arrStart = start + needle.length - 1;
    var depth = 0;
    for (var i = arrStart; i < json.length; i++) {
      final c = json[i];
      if (c == '[' || c == '{') {
        depth++;
      } else if (c == ']' || c == '}') {
        depth--;
        if (depth == 0) return json.substring(arrStart, i + 1);
      }
    }
    return '[]';
  }

  /// Counts top-level objects directly inside a JSON array (depth 1),
  /// ignoring nested objects deeper than that.
  int _countTopLevelObjects(String arrayText) {
    var depth = 0;
    var count = 0;
    for (var i = 0; i < arrayText.length; i++) {
      final c = arrayText[i];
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

  Future<ComputeResult> compute(int qubits, {double target = 1.0}) async {
    final body = '{"qubits":$qubits,"target":$target}';
    final (status, resp) = await _request('POST', '/optimize', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return ComputeResult(_getNum(resp, 'probability'), _getStr(resp, 'engine'),
        _getNum(resp, 'computation_ms'));
  }

  Future<ScreenResult> screen(List<String> compounds, String targetProtein,
      {int topHits = 10}) async {
    if (compounds.isEmpty) throw ArgumentError('compounds must not be empty');
    final list = compounds.map((c) => '"$c"').join(',');
    final body =
        '{"compounds":[$list],"target_protein":"$targetProtein","top_hits":$topHits}';
    // 2026-08-22 fix: this called POST /pharma/screen (through
    // apiEndpoint -> /api/v1/pharma/screen), which requires full Compound
    // objects (id/smiles/molecular_weight/logp/hbd/hba, with
    // molecular_weight having no default) -- sending plain SMILES strings
    // there always failed with HTTP 422 ("Input should be a valid
    // dictionary or object"), confirmed live. The SMILES-native endpoint
    // is /pharma/screen-smiles (api/routes/pharma.py) -- every real call
    // through this SDK failed before this fix, not just returned wrong data.
    final (status, resp) = await _request('POST', '/pharma/screen-smiles', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    final hitsJson = _getArrayRaw(resp, 'hits');
    return ScreenResult(_countTopLevelObjects(hitsJson), hitsJson);
  }

  Future<void> admet(String smiles) async {
    if (smiles.isEmpty) throw ArgumentError('smiles must not be empty');
    // 2026-08-22 fix: same class of bug as screen() above -- this called
    // POST /pharma/admet (requires a `compounds` list of full Compound
    // objects, confirmed live: HTTP 422 "Field required: compounds") with
    // a {"smiles": ...} body that endpoint doesn't accept at all. The
    // SMILES-native endpoint is /pharma/admet-smiles.
    final (status, _) =
        await _request('POST', '/pharma/admet-smiles', '{"smiles":"$smiles"}');
    if (status == 0 || status >= 400) throw AqoeException(status);
  }

  Future<void> optimize(String problemJson, {String module = 'logistics'}) async {
    final body = '{"problem":$problemJson,"module":"$module"}';
    final (status, _) = await _request('POST', '/optimize', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
  }

  Future<void> health() async {
    try {
      final (status, _) =
          await _http('GET', '$_baseUrl/health', _authHeaders(), '');
      if (status == 0 || status >= 400) throw AqoeException(status);
    } on AqoeException {
      rethrow;
    } catch (_) {
      throw AqoeException(0);
    }
  }

  Future<CreditsResult> credits() async {
    final (status, resp) = await _request('GET', '/credits');
    if (status == 0 || status >= 400) throw AqoeException(status);
    return CreditsResult(_getNum(resp, 'balance'));
  }

  Future<BenchmarkResult> benchmark() async {
    final (status, resp) = await _request('GET', '/benchmark');
    if (status == 0 || status >= 400) throw AqoeException(status);
    return BenchmarkResult(_getNum(resp, 'throughput_ops_sec'));
  }

  Future<DevKeyResult> developerCreateKey(String name,
      {String tier = 'starter', String environment = 'live'}) async {
    final body =
        '{"name":"$name","tier":"$tier","environment":"$environment"}';
    final (status, resp) = await _request('POST', '/developer/keys', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return DevKeyResult(_getStr(resp, 'key_id'), _getStr(resp, 'key'));
  }

  Future<void> developerListKeys() async {
    final (status, _) = await _request('GET', '/developer/keys');
    if (status == 0 || status >= 400) throw AqoeException(status);
  }

  Future<void> developerRevokeKey(String keyId) async {
    try {
      final (status, _) = await _http(
          'DELETE', '$_baseUrl$apiEndpoint/developer/keys/$keyId', _authHeaders(), '');
      if (status == 0 || status >= 400) throw AqoeException(status);
    } on AqoeException {
      rethrow;
    } catch (_) {
      throw AqoeException(0);
    }
  }

  Future<void> developerKeyUsage(String keyId) async {
    final (status, _) = await _request('GET', '/developer/keys/$keyId/usage');
    if (status == 0 || status >= 400) throw AqoeException(status);
  }

  Future<void> developerTiers() async {
    final (status, _) = await _request('GET', '/developer/tiers');
    if (status == 0 || status >= 400) throw AqoeException(status);
  }

  Future<void> developerWebhookStats() async {
    final (status, _) = await _request('GET', '/developer/webhooks/stats');
    if (status == 0 || status >= 400) throw AqoeException(status);
  }

  Future<void> developerWebhookEvents({int limit = 50}) async {
    final (status, _) =
        await _request('GET', '/developer/webhooks/events?limit=$limit');
    if (status == 0 || status >= 400) throw AqoeException(status);
  }

  Future<Map<String, dynamic>> certify(int paramBudget,
      {String taskType = 'nlp', String target = 'balanced'}) async {
    if (paramBudget < 1000) throw ArgumentError('param_budget must be >= 1000');
    final body =
        '{"param_budget":$paramBudget,"task_type":"$taskType","target":"$target","eu_ai_act_compliance":true}';
    final (status, resp) = await _request('POST', '/synergy/certified-nas', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return {
      'status': _getStr(resp, 'status'),
      'pipeline_time_ms': _getNum(resp, 'pipeline_time_ms'),
      'engine': _getStr(resp, 'engine'),
    };
  }

  // ── Compliance: EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit ──────
  // Mirrors api/routes/compliance.py 1:1 (added 2026-08-23 -- see
  // audit/findings/K.md K-87/K-88). Bodies are built via jsonEncode
  // (dart:convert, already imported above, not an extra dependency)
  // rather than the manual string interpolation used elsewhere in this
  // file for simple SMILES/name values, since these free-text fields
  // are far more likely to contain quotes. Responses are decoded via
  // jsonDecode into Map<String, dynamic> -- these endpoints return
  // deeply nested objects, so a per-field regex extractor (this file's
  // usual pattern) would risk the same "hits" bug class fixed above.

  Future<Map<String, dynamic>> complianceAssess(
    String systemId,
    String domain, {
    int qubits = 1023,
    bool hasLogging = true,
    bool hasHumanOversight = true,
    double energyKwh = 0.0001,
    String? description,
  }) async {
    final payload = <String, dynamic>{
      'system_id': systemId,
      'domain': domain,
      'qubits': qubits,
      'has_logging': hasLogging,
      'has_human_oversight': hasHumanOversight,
      'energy_kwh': energyKwh,
    };
    if (description != null) payload['description'] = description;
    final (status, resp) =
        await _request('POST', '/compliance/article9/assess', jsonEncode(payload));
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceReport(String assessmentId) async {
    final (status, resp) =
        await _request('GET', '/compliance/article9/report/$assessmentId');
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceGapAnalysis(String assessmentId) async {
    final (status, resp) =
        await _request('GET', '/compliance/article9/gap-analysis/$assessmentId');
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceCertify(
    String systemId,
    String assessmentId, {
    bool includeEvidencePackage = false,
    bool includeAiComponents = false,
    bool includeDeclarationTemplate = false,
  }) async {
    final body = jsonEncode({
      'system_id': systemId,
      'assessment_id': assessmentId,
      'include_evidence_package': includeEvidencePackage,
      'include_ai_components': includeAiComponents,
      'include_declaration_template': includeDeclarationTemplate,
    });
    final (status, resp) =
        await _request('POST', '/compliance/article9/certify', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceFullPackage(
    String systemId,
    String domain, {
    int qubits = 1023,
    bool hasLogging = true,
    bool hasHumanOversight = true,
    double energyKwh = 0.0001,
    String? description,
    bool includeAiComponents = false,
  }) async {
    final payload = <String, dynamic>{
      'system_id': systemId,
      'domain': domain,
      'qubits': qubits,
      'has_logging': hasLogging,
      'has_human_oversight': hasHumanOversight,
      'energy_kwh': energyKwh,
      'include_ai_components': includeAiComponents,
    };
    if (description != null) payload['description'] = description;
    final (status, resp) = await _request(
        'POST', '/compliance/article9/full-package', jsonEncode(payload));
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceStandards() async {
    final (status, resp) = await _request('GET', '/compliance/standards');
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceDomains() async {
    final (status, resp) = await _request('GET', '/compliance/domains');
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> compliancePipelineDriftScan(
    String sourceCode, {
    String filename = 'client_pipeline',
    List<String>? hitVariableNames,
  }) async {
    final payload = <String, dynamic>{
      'source_code': sourceCode,
      'filename': filename,
    };
    if (hitVariableNames != null) payload['hit_variable_names'] = hitVariableNames;
    final (status, resp) = await _request(
        'POST', '/compliance/pipeline-drift/scan', jsonEncode(payload));
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceDataProvenanceCheck(
    String datasetId,
    String domain, {
    Map<String, dynamic> extraFields = const {},
  }) async {
    final payload = <String, dynamic>{
      'dataset_id': datasetId,
      'domain': domain,
      ...extraFields,
    };
    final (status, resp) = await _request(
        'POST', '/compliance/data-provenance/check', jsonEncode(payload));
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceHumanOversightCheck(
    String systemId,
    String domain, {
    bool involvesBiometricIdentification = false,
    Map<String, dynamic> extraFields = const {},
  }) async {
    final payload = <String, dynamic>{
      'system_id': systemId,
      'domain': domain,
      'involves_biometric_identification': involvesBiometricIdentification,
      ...extraFields,
    };
    final (status, resp) = await _request(
        'POST', '/compliance/human-oversight/check', jsonEncode(payload));
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceDataBiasCheck(
      String datasetId, List<String> smiles) async {
    final body = jsonEncode({'dataset_id': datasetId, 'smiles': smiles});
    final (status, resp) =
        await _request('POST', '/compliance/data-bias/check', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceUncertaintyQuantificationCheck(
      String smiles, String model) async {
    final body = jsonEncode({'smiles': smiles, 'model': model});
    final (status, resp) = await _request(
        'POST', '/compliance/uncertainty-quantification/check', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceAuditTrailCheck(
      List<Map<String, dynamic>> sampleRecords) async {
    final body = jsonEncode({'sample_records': sampleRecords});
    final (status, resp) =
        await _request('POST', '/compliance/audit-trail/check', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceGenomicSanitizerCheck(String text) async {
    final body = jsonEncode({'text': text});
    final (status, resp) =
        await _request('POST', '/compliance/genomic-sanitizer/check', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceRepresentationRobustnessCheck(
      String smiles, String model,
      {int nVariants = 10}) async {
    final body = jsonEncode(
        {'smiles': smiles, 'model': model, 'n_variants': nVariants});
    final (status, resp) = await _request(
        'POST', '/compliance/representation-robustness/check', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceFeatureAttributionCheck(
      String smiles, String model,
      {int topK = 10}) async {
    final body = jsonEncode({'smiles': smiles, 'model': model, 'top_k': topK});
    final (status, resp) = await _request(
        'POST', '/compliance/feature-attribution/check', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> complianceEngineConsensusCheck(int nQubits) async {
    final body = jsonEncode({'n_qubits': nQubits});
    final (status, resp) = await _request(
        'POST', '/compliance/engine-consensus/check', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return jsonDecode(resp) as Map<String, dynamic>;
  }

  CiteResult cite() {
    const apa =
        'Mironov, M. V. (2026). A.B.S.O.L.U.T.E.: Analytical Binary System for '
        'Optimized Log-Scalar Unified Transcendental Execution. RealityForge.';
    const bibtex =
        '@software{mironov2026absolute,\n'
        '  author={Mironov, Mykhailo Viktorovych},\n'
        '  title={{A.B.S.O.L.U.T.E.}},\n'
        '  year={2026}\n'
        '}';
    return const CiteResult(apa, bibtex);
  }
}
