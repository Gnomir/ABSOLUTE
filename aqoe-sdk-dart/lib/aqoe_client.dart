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

class ScreenResult {
  final int hits;
  const ScreenResult(this.hits);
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
    final (status, resp) = await _request('POST', '/pharma/screen', body);
    if (status == 0 || status >= 400) throw AqoeException(status);
    return ScreenResult(_getInt(resp, 'hits'));
  }

  Future<void> admet(String smiles) async {
    if (smiles.isEmpty) throw ArgumentError('smiles must not be empty');
    final (status, _) =
        await _request('POST', '/pharma/admet', '{"smiles":"$smiles"}');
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
