import 'dart:collection';
import 'package:test/test.dart';
import '../lib/aqoe_client.dart';

void main() {
  final mockQueue = Queue<(int, String)>();
  var lastMethod = '';
  var lastUrl    = '';
  var lastAuth   = '';
  var lastBody   = '';

  Future<(int, String)> mockHttp(
      String method, String url, Map<String, String> headers, String body) async {
    lastMethod = method;
    lastUrl    = url;
    lastAuth   = headers['Authorization'] ?? headers['X-License-Key'] ?? '';
    lastBody   = body;
    return mockQueue.isEmpty ? (200, '{}') : mockQueue.removeFirst();
  }

  setUp(() {
    mockQueue.clear();
    lastMethod = ''; lastUrl = ''; lastAuth = ''; lastBody = '';
  });

  void push(int status, String body) => mockQueue.add((status, body));

  AqoeClient client([String key = 'aqoe_test_key']) =>
      AqoeClient(baseUrl: 'http://localhost:8000', apiKey: key, http: mockHttp);

  test('version constant', () {
    expect(AqoeClient.version, equals('1.0.0'));
  });

  test('auth bearer', () async {
    push(200, '{"probability":0.9375,"engine":"rust_native","computation_ms":1.2}');
    await client().compute(1000);
    expect(lastAuth, equals('Bearer aqoe_test_key'));
  });

  test('auth x-license-key', () async {
    push(200, '{"probability":0.5,"engine":"wasm","computation_ms":2.0}');
    await client('legacy_key').compute(100);
    expect(lastAuth, equals('legacy_key'));
  });

  test('compute result', () async {
    push(200, '{"probability":0.9375,"engine":"rust_native","computation_ms":1.5}');
    final r = await client().compute(1000);
    expect(r.probability,   closeTo(0.9375, 1e-5));
    expect(r.engine,        equals('rust_native'));
    expect(r.computationMs, closeTo(1.5, 1e-5));
  });

  test('compute error', () async {
    push(402, '');
    expect(() => client().compute(100), throwsA(isA<AqoeException>()));
  });

  test('compute error status', () async {
    push(402, '');
    try {
      await client().compute(100);
    } on AqoeException catch (e) {
      expect(e.status, equals(402));
    }
  });

  test('compute url', () async {
    push(200, '{"probability":0.5,"engine":"wasm","computation_ms":0.8}');
    await client().compute(500);
    expect(lastUrl, contains('/api/v1/optimize'));
    expect(lastMethod, equals('POST'));
  });

  test('screen result', () async {
    // 2026-08-22 fix: this mock used to fake "hits" as a bare integer
    // ('{"hits":5}') and never checked which URL was actually called --
    // both hid real bugs: screen() called /pharma/screen (needs full
    // Compound objects, always 422s on plain SMILES, confirmed live)
    // instead of /pharma/screen-smiles, and "hits" is really an array of
    // compound objects, not a count.
    push(200, '{"hits":['
        '{"id":"c0","smiles":"CC","candidate_score":0.58,"pains_alert":{"type":"NONE","count":0}},'
        '{"id":"c1","smiles":"CCO","candidate_score":0.31,"pains_alert":{"type":"NONE","count":0}}'
        ']}');
    final r = await client().screen(['CC', 'CCO'], 'EGFR');
    expect(r.hitCount, equals(2));
    expect(r.hitsJson, contains('"candidate_score":0.58'));
    expect(lastMethod, equals('POST'));
    expect(lastUrl, contains('/pharma/screen-smiles'));
  });

  test('screen empty error', () {
    expect(() => client().screen([], 'EGFR'), throwsArgumentError);
  });

  test('admet success', () async {
    push(200, '{}');
    await client().admet('CC(=O)O');
    // 2026-08-22 fix regression: admet() used to call /pharma/admet (needs
    // a `compounds` list, always 422s, confirmed live) instead of
    // /pharma/admet-smiles.
    expect(lastUrl, contains('/pharma/admet-smiles'));
  });

  test('admet empty error', () {
    expect(() => client().admet(''), throwsArgumentError);
  });

  test('health direct url', () async {
    push(200, '{}');
    await client().health();
    expect(lastUrl, equals('http://localhost:8000/health'));
  });

  test('health error', () async {
    push(503, '');
    expect(() => client().health(), throwsA(isA<AqoeException>()));
  });

  test('credits balance', () async {
    push(200, '{"balance":42.5}');
    final r = await client().credits();
    expect(r.balance, closeTo(42.5, 1e-5));
    expect(lastMethod, equals('GET'));
  });

  test('benchmark throughput', () async {
    push(200, '{"throughput_ops_sec":1234567.0}');
    final r = await client().benchmark();
    expect(r.throughputOpsSec, closeTo(1234567.0, 1.0));
  });

  test('developer create key', () async {
    push(201, '{"key_id":"kid1","key":"aqoe_live_xyz"}');
    final r = await client().developerCreateKey('my-app');
    expect(r.keyId,    equals('kid1'));
    expect(r.key,      equals('aqoe_live_xyz'));
    expect(lastMethod, equals('POST'));
  });

  test('developer list keys', () async {
    push(200, '{}');
    await client().developerListKeys();
  });

  test('developer revoke key', () async {
    push(204, '');
    await client().developerRevokeKey('kid1');
    expect(lastMethod, equals('DELETE'));
    expect(lastUrl, contains('kid1'));
  });

  test('developer webhook events', () async {
    push(200, '{}');
    await client().developerWebhookEvents(limit: 15);
    expect(lastUrl, contains('limit=15'));
  });

  test('cite strings', () {
    final r = client().cite();
    expect(r.apa,    contains('Mironov'));
    expect(r.bibtex, contains('mironov2026absolute'));
  });

  test('connection error', () async {
    final bad = AqoeClient(
      baseUrl: 'http://localhost:8000',
      apiKey:  'aqoe_key',
      http:    (_, __, ___, ____) async => (0, ''),
    );
    expect(() => bad.compute(100), throwsA(isA<AqoeException>()));
  });

  test('compliance assess sends system_id and domain', () async {
    push(200, '{"assessment_id":"a-1"}');
    final r = await client().complianceAssess('sys-1', 'pharma');
    expect(lastUrl, contains('/compliance/article9/assess'));
    expect(lastBody, contains('"system_id":"sys-1"'));
    expect(lastBody, contains('"domain":"pharma"'));
    expect(lastBody, isNot(contains('description')));
    expect(r['assessment_id'], equals('a-1'));
  });

  test('compliance report and gap analysis use assessment id', () async {
    push(200, '{"status":"ok"}');
    await client().complianceReport('assess-1');
    expect(lastUrl, contains('/compliance/article9/report/assess-1'));
    push(200, '{"status":"ok"}');
    await client().complianceGapAnalysis('assess-1');
    expect(lastUrl, contains('/compliance/article9/gap-analysis/assess-1'));
  });

  test('compliance data provenance check requires domain', () async {
    push(200, '{"status":"ok"}');
    await client().complianceDataProvenanceCheck('ds-1', 'pharma', extraFields: {
      'design_choices': 'a real, sufficiently long design rationale',
      'quality_attestation': true,
    });
    expect(lastBody, contains('"dataset_id":"ds-1"'));
    expect(lastBody, contains('"domain":"pharma"'));
    expect(lastBody, contains('"quality_attestation":true'));
    expect(lastBody, isNot(contains('collection_origin_and_purpose')));
  });

  test('compliance human oversight check defaults biometric false', () async {
    push(200, '{"status":"ok"}');
    await client().complianceHumanOversightCheck('sys-1', 'pharma', extraFields: {
      'monitoring_and_anomaly_detection': 'real-time drift monitor',
    });
    expect(lastBody, contains('"involves_biometric_identification":false'));
    expect(lastBody, contains('"monitoring_and_anomaly_detection":"real-time drift monitor"'));
  });

  test('compliance engine consensus check sends n_qubits', () async {
    push(200, '{"consensus":true}');
    await client().complianceEngineConsensusCheck(53);
    expect(lastUrl, contains('/compliance/engine-consensus/check'));
    expect(lastBody, contains('"n_qubits":53'));
  });
}
