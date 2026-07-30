================================================================================
EMPIRICAL CODEBASE INVESTIGATION REPORT
================================================================================
Files examined: 3155
Total lines analyzed: 1381319
Total findings: 3348

Issues by severity:
  CRITICAL: 12
  HIGH: 2505
  MEDIUM: 71
  LOW: 6
  INFO: 754

Issues by category:
  Performance: 70
  Quality: 760
  Security: 2518

================================================================================
DETAILED FINDINGS
================================================================================

--- Finding #1 ---
Severity: CRITICAL
Category: Security
File: inspect_db.py
Line: 24
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute(f"SELECT COUNT(*) FROM {table_name}")

--- Finding #2 ---
Severity: CRITICAL
Category: Security
File: inspect_db.py
Line: 56
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute(f"SELECT COUNT(*) FROM {table_name}")

--- Finding #3 ---
Severity: CRITICAL
Category: Security
File: migrate_to_postgresql.py
Line: 111
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute(f"SELECT COUNT(*) FROM {table_name}")

--- Finding #4 ---
Severity: CRITICAL
Category: Security
File: migrate_to_postgresql.py
Line: 120
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute(f"SELECT * FROM {table_name}")

--- Finding #5 ---
Severity: CRITICAL
Category: Security
File: migrate_to_postgresql.py
Line: 240
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute(f"SELECT COUNT(*) FROM {table_name}")

--- Finding #6 ---
Severity: CRITICAL
Category: Security
File: sqlite_quality_audit.py
Line: 118
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute(f"SELECT COUNT(*) FROM {table}")

--- Finding #7 ---
Severity: CRITICAL
Category: Security
File: sqlite_quality_audit.py
Line: 150
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute(f"SELECT COUNT(*) FROM {test_table}")

--- Finding #8 ---
Severity: CRITICAL
Category: Security
File: sqlite_quality_audit.py
Line: 155
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute(f"SELECT COUNT(*) FROM {test_table}")

--- Finding #9 ---
Severity: CRITICAL
Category: Security
File: core\local_database.py
Line: 582
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute(f"SELECT COUNT(*) as count FROM {table}")

--- Finding #10 ---
Severity: CRITICAL
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\base.py
Line: 2848
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute("SELECT VERSION() LIKE '%MariaDB%'")

--- Finding #11 ---
Severity: CRITICAL
Category: Security
File: license_server\db_browser.py
Line: 185
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute(f"SELECT COUNT(*) FROM {table}")

--- Finding #12 ---
Severity: CRITICAL
Category: Security
File: license_server\db_adapters\sqlite_adapter.py
Line: 632
Issue: Potential SQL injection vulnerability
Recommendation: Use parameterized queries with ? placeholders
Code: cursor.execute(f"SELECT COUNT(*) FROM {table}")

--- Finding #13 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 638
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: access_token = auth.generate_access_token(user_id)

--- Finding #14 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 639
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: refresh_token = auth.generate_refresh_token(user_id)

--- Finding #15 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 640
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key = auth.generate_api_key(user_id)

--- Finding #16 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 643
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: access_valid = auth.verify_token(access_token) is not None

--- Finding #17 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 644
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: refresh_works = auth.generate_access_token(

--- Finding #18 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 646
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key_valid = api_key is not None and len(api_key) > 0

--- Finding #19 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 661
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_expiry_hours=0)  # Immediate expiry

--- Finding #20 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 662
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: test_token = auth_test_expiry.generate_access_token("test")

--- Finding #21 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 771
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password1 = "secure_password_123"

--- Finding #22 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 772
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password2 = "secure_password_123"

--- Finding #23 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 773
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password3 = "different_password"

--- Finding #24 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 775
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: hash1 = auth_test.hash_password(password1)

--- Finding #25 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 776
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: hash2 = auth_test.hash_password(password2)

--- Finding #26 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 777
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: hash3 = auth_test.hash_password(password3)

--- Finding #27 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 779
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: same_passwords_match = hash1 == hash2

--- Finding #28 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 780
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: different_passwords_differ = hash1 != hash3

--- Finding #29 ---
Severity: HIGH
Category: Security
File: architect_verification_suite.py
Line: 790
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.results['security_password_hashing'] = {

--- Finding #30 ---
Severity: HIGH
Category: Security
File: empirical_codebase_investigation.py
Line: 222
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret_patterns = [

--- Finding #31 ---
Severity: HIGH
Category: Security
File: empirical_codebase_investigation.py
Line: 251
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: finding=f"Potential hardcoded secret: {pattern}",

--- Finding #32 ---
Severity: HIGH
Category: Security
File: empirical_investigation.py
Line: 235
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: secret_patterns = ['password=', 'secret=', 'api_key=', 'token=']

--- Finding #33 ---
Severity: HIGH
Category: Security
File: empirical_investigation.py
Line: 235
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret_patterns = ['password=', 'secret=', 'api_key=', 'token=']

--- Finding #34 ---
Severity: HIGH
Category: Security
File: empirical_investigation.py
Line: 235
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: secret_patterns = ['password=', 'secret=', 'api_key=', 'token=']

--- Finding #35 ---
Severity: HIGH
Category: Security
File: empirical_investigation.py
Line: 235
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: secret_patterns = ['password=', 'secret=', 'api_key=', 'token=']

--- Finding #36 ---
Severity: HIGH
Category: Security
File: empirical_investigation.py
Line: 236
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: found_secrets = []

--- Finding #37 ---
Severity: HIGH
Category: Security
File: empirical_verification_critical.py
Line: 50
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = auth.generate_access_token("user123")

--- Finding #38 ---
Severity: HIGH
Category: Security
File: empirical_verification_critical.py
Line: 54
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: dot_count = token.count('.')

--- Finding #39 ---
Severity: HIGH
Category: Security
File: empirical_verification_critical.py
Line: 58
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: payload = auth.verify_token(token)

--- Finding #40 ---
Severity: HIGH
Category: Security
File: empirical_verification_critical.py
Line: 59
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: print(f"✓ Token verified: sub={payload['sub']}")

--- Finding #41 ---
Severity: HIGH
Category: Security
File: empirical_verification_critical.py
Line: 62
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if dot_count == 2 and len(token.split('.')) == 3:

--- Finding #42 ---
Severity: HIGH
Category: Security
File: empirical_verification_critical.py
Line: 64
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parts = token.split('.')

--- Finding #43 ---
Severity: HIGH
Category: Security
File: empirical_verification_critical.py
Line: 246
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = auth.generate_access_token("test")

--- Finding #44 ---
Severity: HIGH
Category: Security
File: empirical_verification_critical.py
Line: 247
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if token.count('.') == 2:

--- Finding #45 ---
Severity: HIGH
Category: Security
File: api\gateway.py
Line: 274
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token: Optional[str] = None

--- Finding #46 ---
Severity: HIGH
Category: Security
File: api\gateway.py
Line: 281
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: /ws/stream?client_id=xxx&token=yyy

--- Finding #47 ---
Severity: HIGH
Category: Security
File: api\gateway.py
Line: 291
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: reason="Authentication token required"

--- Finding #48 ---
Severity: HIGH
Category: Security
File: api\gateway.py
Line: 304
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: reason=f"Invalid authentication token: {str(e)}"

--- Finding #49 ---
Severity: HIGH
Category: Security
File: api\websocket.py
Line: 88
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key: Optional[str] = None

--- Finding #50 ---
Severity: HIGH
Category: Security
File: api\websocket.py
Line: 189
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key: Optional[str] = None

--- Finding #51 ---
Severity: HIGH
Category: Security
File: api\middleware\auth.py
Line: 31
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: key_hash = hashlib.sha256(api_key.encode()).hexdigest()[:16]

--- Finding #52 ---
Severity: HIGH
Category: Security
File: api\middleware\auth.py
Line: 64
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key = credentials.credentials

--- Finding #53 ---
Severity: HIGH
Category: Security
File: api\middleware\auth.py
Line: 84
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: key_data = api_key_registry[api_key]

--- Finding #54 ---
Severity: HIGH
Category: Security
File: api\middleware\auth.py
Line: 124
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key = await verify_api_key(credentials)

--- Finding #55 ---
Severity: HIGH
Category: Security
File: api\middleware\auth.py
Line: 127
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: key_data = api_key_registry[api_key]

--- Finding #56 ---
Severity: HIGH
Category: Security
File: api\middleware\auth_impl.py
Line: 20
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key_registry: Dict[str, dict] = {}

--- Finding #57 ---
Severity: HIGH
Category: Security
File: api\middleware\auth_impl.py
Line: 60
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: api_key = f"rf_{secrets.token_urlsafe(48)}"

--- Finding #58 ---
Severity: HIGH
Category: Security
File: api\middleware\auth_impl.py
Line: 60
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key = f"rf_{secrets.token_urlsafe(48)}"

--- Finding #59 ---
Severity: HIGH
Category: Security
File: api\middleware\auth_impl.py
Line: 60
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: api_key = f"rf_{secrets.token_urlsafe(48)}"

--- Finding #60 ---
Severity: HIGH
Category: Security
File: api\middleware\auth_impl.py
Line: 66
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key_registry[api_key] = {

--- Finding #61 ---
Severity: HIGH
Category: Security
File: api\middleware\auth_impl.py
Line: 95
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key_registry[api_key]["active"] = False

--- Finding #62 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 41
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret_key: str = None,

--- Finding #63 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 42
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_expiry_hours: int = 24,

--- Finding #64 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 43
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: refresh_token_expiry_days: int = 30

--- Finding #65 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 54
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self.secret_key = (

--- Finding #66 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 70
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.token_expiry_hours = token_expiry_hours

--- Finding #67 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 71
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.refresh_token_expiry_days = refresh_token_expiry_days

--- Finding #68 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 93
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.refresh_tokens: Dict[str, str] = {}

--- Finding #69 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 94
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: self.api_keys: Dict[str, Dict] = {}

--- Finding #70 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 103
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: digest = hashlib.sha256(token.encode()).hexdigest()

--- Finding #71 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 111
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def hash_password(self, password: str, rounds: int = 12) -> str:

--- Finding #72 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 172
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def generate_access_token(self, user_id: str, extra_claims: Dict[str, Any] = None) -> str:

--- Finding #73 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 184
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expiry = now + timedelta(hours=self.token_expiry_hours)

--- Finding #74 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 200
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = jwt.encode(

--- Finding #75 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 208
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = token.decode('utf-8')

--- Finding #76 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 223
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expiry = now + timedelta(days=self.refresh_token_expiry_days)

--- Finding #77 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 233
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = jwt.encode(

--- Finding #78 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 240
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = token.decode('utf-8')

--- Finding #79 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 243
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.refresh_tokens[token] = {

--- Finding #80 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 277
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: detail="Token has been revoked"

--- Finding #81 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 293
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: detail="Token has expired"

--- Finding #82 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 298
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: detail=f"Invalid token: {str(e)}"

--- Finding #83 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 315
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ttl = self.token_expiry_hours * 3600

--- Finding #84 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 336
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._cache.set(self._revocation_key(token), "1", ttl=ttl)

--- Finding #85 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 337
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: logger.debug(f"Token revoked in Redis (TTL={ttl}s)")

--- Finding #86 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 358
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: payload = self.verify_token(refresh_token)

--- Finding #87 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 364
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: detail="Invalid token type (expected refresh)"

--- Finding #88 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 374
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: detail="Refresh token already used (possible theft)"

--- Finding #89 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 378
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.refresh_tokens[refresh_token]["used"] = True

--- Finding #90 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 395
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: api_key = f"rf_{secrets.token_urlsafe(32)}"

--- Finding #91 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 395
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key = f"rf_{secrets.token_urlsafe(32)}"

--- Finding #92 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 395
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: api_key = f"rf_{secrets.token_urlsafe(32)}"

--- Finding #93 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 397
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: self.api_keys[api_key] = {

--- Finding #94 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 425
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: key_data = self.api_keys[api_key]

--- Finding #95 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 446
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: self.api_keys[api_key]["active"] = False

--- Finding #96 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 484
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = credentials.credentials

--- Finding #97 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth.py
Line: 485
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: payload = auth_manager.verify_token(token)

--- Finding #98 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 36
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret_key: str = None,

--- Finding #99 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 37
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_expiry_hours: int = 24,

--- Finding #100 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 38
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: refresh_token_expiry_days: int = 30

--- Finding #101 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 48
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self.secret_key = (

--- Finding #102 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 52
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.token_expiry_hours = token_expiry_hours

--- Finding #103 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 53
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.refresh_token_expiry_days = refresh_token_expiry_days

--- Finding #104 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 54
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.tokens: Dict[str, Dict] = {}

--- Finding #105 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 55
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.refresh_tokens: Dict[str, str] = {}

--- Finding #106 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 56
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: self.api_keys: Dict[str, Dict] = {}

--- Finding #107 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 58
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def hash_password(self, password: str, rounds: int = 12) -> str:

--- Finding #108 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 74
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: sha3_hash = hashlib.sha3_512(password.encode('utf-8')).hexdigest()

--- Finding #109 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 117
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: token = secrets.token_urlsafe(64)

--- Finding #110 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 117
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = secrets.token_urlsafe(64)

--- Finding #111 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 119
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: hours=self.token_expiry_hours

--- Finding #112 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 122
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.tokens[token] = {

--- Finding #113 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 141
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: refresh_token = secrets.token_urlsafe(64)

--- Finding #114 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 141
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: refresh_token = secrets.token_urlsafe(64)

--- Finding #115 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 143
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: days=self.refresh_token_expiry_days

--- Finding #116 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 146
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.refresh_tokens[refresh_token] = user_id

--- Finding #117 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 163
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_data = self.tokens[token]

--- Finding #118 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 188
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: user_id = self.refresh_tokens[refresh_token]

--- Finding #119 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 216
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: api_key = f"rf_{secrets.token_urlsafe(48)}"

--- Finding #120 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 216
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key = f"rf_{secrets.token_urlsafe(48)}"

--- Finding #121 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 216
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: api_key = f"rf_{secrets.token_urlsafe(48)}"

--- Finding #122 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 218
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: self.api_keys[api_key] = {

--- Finding #123 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 239
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: key_data = self.api_keys[api_key]

--- Finding #124 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 257
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: self.api_keys[api_key]["active"] = False

--- Finding #125 ---
Severity: HIGH
Category: Security
File: api\middleware\jwt_auth_MOCK_BACKUP.py
Line: 266
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expired_tokens = [

--- Finding #126 ---
Severity: HIGH
Category: Security
File: api\routes\defense.py
Line: 305
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: description="unclassified | confidential | secret | top_secret"

--- Finding #127 ---
Severity: HIGH
Category: Security
File: api\routes\kernel_route.py
Line: 96
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token = getattr(request.state, 'session_token', None)

--- Finding #128 ---
Severity: HIGH
Category: Security
File: api\routes\kernel_route.py
Line: 104
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=session_token,

--- Finding #129 ---
Severity: HIGH
Category: Security
File: config\validate_env.py
Line: 55
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: "print(\"JWT_SECRET=\" + secrets.token_hex(32))' >> .env\n"

--- Finding #130 ---
Severity: HIGH
Category: Security
File: config\validate_env.py
Line: 55
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: "print(\"JWT_SECRET=\" + secrets.token_hex(32))' >> .env\n"

--- Finding #131 ---
Severity: HIGH
Category: Security
File: config\validate_env.py
Line: 57
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: "print(\"LICENSE_SECRET_KEY=\" + secrets.token_hex(32))' >> .env"

--- Finding #132 ---
Severity: HIGH
Category: Security
File: config\validate_env.py
Line: 57
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: "print(\"LICENSE_SECRET_KEY=\" + secrets.token_hex(32))' >> .env"

--- Finding #133 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 28
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key: Optional[str] = None

--- Finding #134 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 53
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.session_token: Optional[str] = None

--- Finding #135 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 114
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key = self._generate_api_key()

--- Finding #136 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 122
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key=api_key,

--- Finding #137 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 210
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_data = response.json()

--- Finding #138 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 255
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key=token_data["access_token"],

--- Finding #139 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 255
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: api_key=token_data["access_token"],

--- Finding #140 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 256
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: api_secret=token_data.get("refresh_token", ""),

--- Finding #141 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 256
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: api_secret=token_data.get("refresh_token", ""),

--- Finding #142 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 258
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: seconds=token_data.get("expires_in", 3600)

--- Finding #143 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 263
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.session_token = token_data["access_token"]

--- Finding #144 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 271
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.session_token = None

--- Finding #145 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 321
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.session_token = session_data.get("session_token")

--- Finding #146 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 339
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: header = secrets.token_urlsafe(16)

--- Finding #147 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 339
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: header = secrets.token_urlsafe(16)

--- Finding #148 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 340
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: payload = secrets.token_urlsafe(32)

--- Finding #149 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 340
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: payload = secrets.token_urlsafe(32)

--- Finding #150 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 341
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: signature = secrets.token_urlsafe(16)

--- Finding #151 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 341
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: signature = secrets.token_urlsafe(16)

--- Finding #152 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 347
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: new_key = self._generate_api_key()

--- Finding #153 ---
Severity: HIGH
Category: Security
File: core\auth_manager.py
Line: 348
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: self.current_user.api_key = new_key

--- Finding #154 ---
Severity: HIGH
Category: Security
File: core\local_database.py
Line: 348
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: api_secret: Optional[str] = None,

--- Finding #155 ---
Severity: HIGH
Category: Security
File: core\local_database.py
Line: 349
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token: Optional[str] = None,

--- Finding #156 ---
Severity: HIGH
Category: Security
File: core\redis_cache.py
Line: 36
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: str = None,

--- Finding #157 ---
Severity: HIGH
Category: Security
File: core\redis_cache.py
Line: 74
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=self.password,

--- Finding #158 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\from_thread.py
Line: 70
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token: EventLoopToken | None = None,

--- Finding #159 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\from_thread.py
Line: 88
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: explicit_token = token is not None

--- Finding #160 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\from_thread.py
Line: 89
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = _token_or_error(token)

--- Finding #161 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\from_thread.py
Line: 91
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: func, args, token=token.native_token if explicit_token else None

--- Finding #162 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\from_thread.py
Line: 98
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token: EventLoopToken | None = None,

--- Finding #163 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\from_thread.py
Line: 116
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: explicit_token = token is not None

--- Finding #164 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\from_thread.py
Line: 117
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = _token_or_error(token)

--- Finding #165 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\from_thread.py
Line: 119
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: func, args, token=token.native_token if explicit_token else None

--- Finding #166 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\from_thread.py
Line: 194
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._token = current_token()

--- Finding #167 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\from_thread.py
Line: 304
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token=self._token,

--- Finding #168 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\from_thread.py
Line: 572
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token: EventLoopToken = threadlocals.current_token

--- Finding #169 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\lowlevel.py
Line: 93
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: raw_token = backend_class.current_token()

--- Finding #170 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\lowlevel.py
Line: 144
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: native_token = current_token().native_token

--- Finding #171 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\lowlevel.py
Line: 148
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: run_vars = _run_vars[native_token] = {}

--- Finding #172 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\lowlevel.py
Line: 174
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = RunvarToken(self, current_vars.get(self, RunVar.NO_VALUE_SET))

--- Finding #173 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\lowlevel.py
Line: 191
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._current_vars[self] = token._value

--- Finding #174 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\lowlevel.py
Line: 193
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token._redeemed = True

--- Finding #175 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_asyncio.py
Line: 1966
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _total_tokens: float = 0

--- Finding #176 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_asyncio.py
Line: 1974
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.total_tokens = total_tokens

--- Finding #177 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_asyncio.py
Line: 1997
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: raise ValueError("total_tokens must be >= 0")

--- Finding #178 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_asyncio.py
Line: 1999
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: waiters_to_notify = max(value - self._total_tokens, 0)

--- Finding #179 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_asyncio.py
Line: 2000
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._total_tokens = value

--- Finding #180 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_asyncio.py
Line: 2031
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if self._wait_queue or len(self._borrowers) >= self._total_tokens:

--- Finding #181 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_trio.py
Line: 737
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: total_tokens: float | None = None,

--- Finding #182 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_trio.py
Line: 745
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: total_tokens: float | None = None,

--- Finding #183 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_trio.py
Line: 753
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.__original = trio.CapacityLimiter(total_tokens)

--- Finding #184 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_trio.py
Line: 772
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.__original.total_tokens = value

--- Finding #185 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_trio.py
Line: 803
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: borrowed_tokens=orig.borrowed_tokens,

--- Finding #186 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_trio.py
Line: 804
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: total_tokens=orig.total_tokens,

--- Finding #187 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_trio.py
Line: 1043
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = TrioBackend.current_token()

--- Finding #188 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_trio.py
Line: 1061
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: trio_token = cast("trio.lowlevel.TrioToken | None", token)

--- Finding #189 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_trio.py
Line: 1063
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: return trio.from_thread.run(func, *args, trio_token=trio_token)

--- Finding #190 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_trio.py
Line: 1074
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: trio_token = cast("trio.lowlevel.TrioToken | None", token)

--- Finding #191 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_backends\_trio.py
Line: 1076
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: return trio.from_thread.run_sync(func, *args, trio_token=trio_token)

--- Finding #192 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_core\_eventloop.py
Line: 69
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = None

--- Finding #193 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_core\_eventloop.py
Line: 73
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = set_current_async_library(backend)

--- Finding #194 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_core\_eventloop.py
Line: 178
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: threadlocals.current_token = EventLoopToken(backend_class, token)

--- Finding #195 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_core\_synchronization.py
Line: 639
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.total_tokens = total_tokens

--- Finding #196 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_core\_synchronization.py
Line: 673
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: raise ValueError("total_tokens must be >= 1")

--- Finding #197 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_core\_synchronization.py
Line: 676
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._total_tokens = value

--- Finding #198 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_core\_synchronization.py
Line: 679
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._limiter.total_tokens = value

--- Finding #199 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_core\_synchronization.py
Line: 716
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: borrowed_tokens=0,

--- Finding #200 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\anyio\_core\_synchronization.py
Line: 717
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: total_tokens=self.total_tokens,

--- Finding #201 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cffi\_imp_emulation.py
Line: 76
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: encoding = tokenize.detect_encoding(file.readline)[0]

--- Finding #202 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\click\core.py
Line: 288
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_normalize_func: t.Callable[[str], str] | None = None,

--- Finding #203 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\click\core.py
Line: 395
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_normalize_func = parent.token_normalize_func

--- Finding #204 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\click\core.py
Line: 399
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.token_normalize_func: t.Callable[[str], str] | None = token_normalize_func

--- Finding #205 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\click\core.py
Line: 1919
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: cmd_name = ctx.token_normalize_func(cmd_name)

--- Finding #206 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\click\decorators.py
Line: 413
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: param_decls = ("--password",)

--- Finding #207 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\click\types.py
Line: 301
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: normed_value = ctx.token_normalize_func(normed_value)

--- Finding #208 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\debug.py
Line: 649
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: CLOAK = {"API", "TOKEN", "KEY", "SECRET", "PASS", "SIGNATURE"}

--- Finding #209 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\debug.py
Line: 649
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: CLOAK = {"API", "TOKEN", "KEY", "SECRET", "PASS", "SIGNATURE"}

--- Finding #210 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\files.py
Line: 347
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: G2RX_TOKENS = [(re.compile(rx), sub) for rx, sub in [

--- Finding #211 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\html.py
Line: 152
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: for lineno, tokens in enumerate(fr.source_token_lines(), start=1):

--- Finding #212 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\html.py
Line: 208
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens=tokens,

--- Finding #213 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\parser.py
Line: 90
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.show_tokens = False

--- Finding #214 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\parser.py
Line: 149
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokgen = generate_tokens(self.text)

--- Finding #215 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\parser.py
Line: 161
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if toktype == token.INDENT:

--- Finding #216 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\parser.py
Line: 163
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: elif toktype == token.DEDENT:

--- Finding #217 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\parser.py
Line: 165
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: elif toktype == token.OP:

--- Finding #218 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\parser.py
Line: 179
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: elif toktype == token.NEWLINE:

--- Finding #219 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\parser.py
Line: 188
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if ttext.strip() and toktype != tokenize.COMMENT:

--- Finding #220 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\parser.py
Line: 270
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: lineno = err.args[1][0]  # TokenError

--- Finding #221 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\phystokens.py
Line: 20
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: TokenInfos = Iterable[tokenize.TokenInfo]

--- Finding #222 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\phystokens.py
Line: 57
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: elif ttype == token.STRING:

--- Finding #223 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\phystokens.py
Line: 73
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: elif env.PYBEHAVIOR.fstring_syntax and ttype == token.FSTRING_MIDDLE:

--- Finding #224 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\phystokens.py
Line: 124
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ws_tokens = {token.INDENT, token.DEDENT, token.NEWLINE, tokenize.NL}

--- Finding #225 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\phystokens.py
Line: 129
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokgen = generate_tokens(source)

--- Finding #226 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\phystokens.py
Line: 146
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if env.PYBEHAVIOR.fstring_syntax and ttype == token.FSTRING_MIDDLE:

--- Finding #227 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\phystokens.py
Line: 152
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tok_class = tokenize.tok_name.get(ttype, "xx").lower()[:3]

--- Finding #228 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\phystokens.py
Line: 153
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if ttype == token.NAME:

--- Finding #229 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\plugin_support.py
Line: 297
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret = list(self.reporter.source_token_lines())

--- Finding #230 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\templite.py
Line: 164
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = re.split(r"(?s)({{.*?}}|{%.*?%}|{#.*?#})", text)

--- Finding #231 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\templite.py
Line: 171
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: squash = (token[-3] == "-")  # fmt: skip

--- Finding #232 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\templite.py
Line: 180
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expr = self._expr_code(token[start:end].strip())

--- Finding #233 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\templite.py
Line: 187
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: words = token[start:end].strip().split()

--- Finding #234 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\templite.py
Line: 235
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = re.sub(r"\s*\n\s*", "", token.strip())

--- Finding #235 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\templite.py
Line: 237
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = token.lstrip()

--- Finding #236 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\coverage\types.py
Line: 171
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: TSourceTokenLines = Iterable[list[tuple[str, str]]]

--- Finding #237 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\ChaCha20_Poly1305.py
Line: 224
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #238 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\ChaCha20_Poly1305.py
Line: 228
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = BLAKE2s.new(digest_bits=160, key=secret,

--- Finding #239 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\ChaCha20_Poly1305.py
Line: 230
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = BLAKE2s.new(digest_bits=160, key=secret,

--- Finding #240 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_ccm.py
Line: 553
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #241 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_ccm.py
Line: 555
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = BLAKE2s.new(digest_bits=160, key=secret, data=self._mac_tag)

--- Finding #242 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_ccm.py
Line: 556
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = BLAKE2s.new(digest_bits=160, key=secret, data=received_mac_tag)

--- Finding #243 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_eax.py
Line: 303
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #244 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_eax.py
Line: 305
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = BLAKE2s.new(digest_bits=160, key=secret, data=self._mac_tag)

--- Finding #245 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_eax.py
Line: 306
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = BLAKE2s.new(digest_bits=160, key=secret, data=received_mac_tag)

--- Finding #246 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_gcm.py
Line: 500
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #247 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_gcm.py
Line: 502
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = BLAKE2s.new(digest_bits=160, key=secret,

--- Finding #248 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_gcm.py
Line: 504
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = BLAKE2s.new(digest_bits=160, key=secret,

--- Finding #249 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_ocb.py
Line: 443
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #250 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_ocb.py
Line: 444
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = BLAKE2s.new(digest_bits=160, key=secret, data=self._mac_tag)

--- Finding #251 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_ocb.py
Line: 445
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = BLAKE2s.new(digest_bits=160, key=secret, data=received_mac_tag)

--- Finding #252 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_siv.py
Line: 251
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #253 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_siv.py
Line: 253
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = BLAKE2s.new(digest_bits=160, key=secret, data=self._mac_tag)

--- Finding #254 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Cipher\_mode_siv.py
Line: 254
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = BLAKE2s.new(digest_bits=160, key=secret, data=received_mac_tag)

--- Finding #255 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\BLAKE2b.py
Line: 162
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #256 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\BLAKE2b.py
Line: 164
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = new(digest_bits=160, key=secret, data=mac_tag)

--- Finding #257 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\BLAKE2b.py
Line: 165
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = new(digest_bits=160, key=secret, data=self.digest())

--- Finding #258 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\BLAKE2s.py
Line: 162
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #259 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\BLAKE2s.py
Line: 164
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = new(digest_bits=160, key=secret, data=mac_tag)

--- Finding #260 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\BLAKE2s.py
Line: 165
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = new(digest_bits=160, key=secret, data=self.digest())

--- Finding #261 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\CMAC.py
Line: 236
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #262 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\CMAC.py
Line: 238
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = BLAKE2s.new(digest_bits=160, key=secret, data=mac_tag)

--- Finding #263 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\CMAC.py
Line: 239
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = BLAKE2s.new(digest_bits=160, key=secret, data=self.digest())

--- Finding #264 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\HMAC.py
Line: 184
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #265 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\HMAC.py
Line: 186
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = BLAKE2s.new(digest_bits=160, key=secret, data=mac_tag)

--- Finding #266 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\HMAC.py
Line: 187
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = BLAKE2s.new(digest_bits=160, key=secret, data=self.digest())

--- Finding #267 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\KMAC128.py
Line: 109
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #268 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\KMAC128.py
Line: 111
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = SHA3_256.new(secret + mac_tag)

--- Finding #269 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\KMAC128.py
Line: 112
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = SHA3_256.new(secret + self.digest())

--- Finding #270 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\Poly1305.py
Line: 151
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #271 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\Poly1305.py
Line: 153
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = BLAKE2s.new(digest_bits=160, key=secret, data=mac_tag)

--- Finding #272 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Hash\Poly1305.py
Line: 154
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = BLAKE2s.new(digest_bits=160, key=secret, data=self.digest())

--- Finding #273 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\PKCS8.py
Line: 50
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: def wrap(private_key, key_oid, passphrase=None, protection=None,

--- Finding #274 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\PKCS8.py
Line: 129
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: def unwrap(p8_private_key, passphrase=None):

--- Finding #275 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\PKCS8.py
Line: 156
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: p8_private_key = PBES1.decrypt(p8_private_key, passphrase)

--- Finding #276 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\PKCS8.py
Line: 165
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: p8_private_key = PBES2.decrypt(p8_private_key, passphrase)

--- Finding #277 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\PKCS8.py
Line: 175
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: pk_info = DerSequence().decode(p8_private_key, nr_elements=(2, 3, 4, 5))

--- Finding #278 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\PKCS8.py
Line: 222
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = DerOctetString().decode(pk_info[2]).payload

--- Finding #279 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\_PBES.py
Line: 147
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: enc_private_key_info = DerSequence().decode(data)

--- Finding #280 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\_PBES.py
Line: 148
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: encrypted_algorithm = DerSequence().decode(enc_private_key_info[0])

--- Finding #281 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\_PBES.py
Line: 149
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: encrypted_data = DerOctetString().decode(enc_private_key_info[1]).payload

--- Finding #282 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\_PBES.py
Line: 381
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: enc_private_key_info = DerSequence([

--- Finding #283 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\_PBES.py
Line: 409
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: enc_private_key_info = DerSequence().decode(data, nr_elements=2)

--- Finding #284 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\_PBES.py
Line: 410
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: enc_algo = DerSequence().decode(enc_private_key_info[0])

--- Finding #285 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\IO\_PBES.py
Line: 411
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: encrypted_data = DerOctetString().decode(enc_private_key_info[1]).payload

--- Finding #286 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 71
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: Nsecret = hashmod.digest_size

--- Finding #287 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 79
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: shared_secret = _labeled_expand(eae_prk,

--- Finding #288 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 126
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: shared_secret, self.enc = self._encap(receiver_key,

--- Finding #289 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 134
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: shared_secret = self._decap(enc,

--- Finding #290 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 145
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self._export_secret = self._key_schedule(shared_secret,

--- Finding #291 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 178
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: shared_secret = key_agreement(eph_priv=eph_key,

--- Finding #292 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 218
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: shared_secret = key_agreement(eph_pub=pkE,

--- Finding #293 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 265
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = _labeled_extract(shared_secret,

--- Finding #294 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 271
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: key = _labeled_expand(secret,

--- Finding #295 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 278
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: base_nonce = _labeled_expand(secret,

--- Finding #296 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 285
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: exporter_secret = _labeled_expand(secret,

--- Finding #297 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 460
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: count_private_keys = int(receiver_key.has_private()) + \

--- Finding #298 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\HPKE.py
Line: 462
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: if count_private_keys != 1:

--- Finding #299 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 57
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def PBKDF1(password, salt, dkLen, count=1000, hashAlgo=None):

--- Finding #300 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 88
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = tobytes(password)

--- Finding #301 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 89
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: pHash = hashAlgo.new(password+salt)

--- Finding #302 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 100
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def PBKDF2(password, salt, dkLen=16, count=1000, prf=None, hmac_hash_module=None):

--- Finding #303 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 148
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = tobytes(password)

--- Finding #304 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 164
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: s[0], s[1] = s[1], prf(password, s[1])

--- Finding #305 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 170
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: s = [prf(password, salt + struct.pack(">I", i))] * 2

--- Finding #306 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 179
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: base = HMAC.new(password, b"", hmac_hash_module)

--- Finding #307 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 351
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def scrypt(password, salt, key_len, N, r, p, num_keys=1):

--- Finding #308 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 399
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: stage_1 = PBKDF2(password, salt, p * 128 * r, 1, prf=prf_hmac_sha256)

--- Finding #309 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 418
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: dk = PBKDF2(password,

--- Finding #310 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 492
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: cipher = _EKSBlowfish.new(password, _EKSBlowfish.MODE_ECB, salt, cost, invert)

--- Finding #311 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 499
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def bcrypt(password, cost, salt=None):

--- Finding #312 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 525
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = tobytes(password, "utf-8")

--- Finding #313 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 527
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: if password.find(bchr(0)[0]) != -1:

--- Finding #314 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 531
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password += b"\x00"

--- Finding #315 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 538
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ctext = _bcrypt_hash(password, cost, salt, b"OrpheanBeholderScryDoubt", True)

--- Finding #316 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 581
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: bcrypt_hash2 = bcrypt(password, cost, salt)

--- Finding #317 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 583
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = get_random_bytes(16)

--- Finding #318 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 585
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac1 = BLAKE2s.new(digest_bits=160, key=secret, data=bcrypt_hash).digest()

--- Finding #319 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\KDF.py
Line: 586
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mac2 = BLAKE2s.new(digest_bits=160, key=secret, data=bcrypt_hash2).digest()

--- Finding #320 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\SecretSharing.py
Line: 170
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: def split(k, n, secret, ssss=False):

--- Finding #321 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Protocol\__init__.py
Line: 31
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: __all__ = ['KDF', 'SecretSharing', 'DH']

--- Finding #322 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\DSA.py
Line: 300
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = DerInteger(self.x).encode()

--- Finding #323 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 361
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = DerOctetString(self._seed).encode()

--- Finding #324 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 365
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = self._export_rfc5915_private_der(include_ec_params=False)

--- Finding #325 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 368
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: result = PKCS8.wrap(private_key,

--- Finding #326 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 829
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: ec_private_key = DerSequence().decode(encoded, nr_elements=(2, 3, 4))

--- Finding #327 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 830
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: if ec_private_key[0] != 1:

--- Finding #328 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 833
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: scalar_bytes = DerOctetString().decode(ec_private_key[1]).payload

--- Finding #329 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 840
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: parameters = DerObjectId(explicit=0).decode(ec_private_key[next_element]).value

--- Finding #330 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 865
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: public_key_enc = DerBitString(explicit=1).decode(ec_private_key[next_element]).value

--- Finding #331 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 880
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: algo_oid, private_key, params = PKCS8.unwrap(encoded, passphrase)

--- Finding #332 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 903
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: seed = DerOctetString().decode(private_key).payload

--- Finding #333 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 911
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: seed = DerOctetString().decode(private_key).payload

--- Finding #334 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 1007
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key_type, decrypted = import_openssh_private_generic(data, password)

--- Finding #335 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 1032
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key, decrypted = read_bytes(decrypted)

--- Finding #336 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\ECC.py
Line: 1033
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: d = Integer.from_bytes(private_key)

--- Finding #337 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\RSA.py
Line: 762
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ssh_name, decrypted = import_openssh_private_generic(data, password)

--- Finding #338 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\PublicKey\_openssh.py
Line: 106
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: pwd_sha512 = SHA512.new(password).digest()

--- Finding #339 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Signature\DSS.py
Line: 172
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self._private_key = private_key

--- Finding #340 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Signature\DSS.py
Line: 381
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key_attr = 'd'

--- Finding #341 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Signature\DSS.py
Line: 386
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key_attr = 'x'

--- Finding #342 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Signature\DSS.py
Line: 391
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = getattr(key, private_key_attr)

--- Finding #343 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Signature\DSS.py
Line: 393
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = None

--- Finding #344 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\fernet.py
Line: 84
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def decrypt(self, token: bytes | str, ttl: int | None = None) -> bytes:

--- Finding #345 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\fernet.py
Line: 85
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: timestamp, data = Fernet._get_unverified_token_data(token)

--- Finding #346 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\fernet.py
Line: 99
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: timestamp, data = Fernet._get_unverified_token_data(token)

--- Finding #347 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\fernet.py
Line: 103
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: timestamp, data = Fernet._get_unverified_token_data(token)

--- Finding #348 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\fernet.py
Line: 114
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: data = base64.urlsafe_b64decode(token)

--- Finding #349 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\fernet.py
Line: 187
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: timestamp, data = Fernet._get_unverified_token_data(msg)

--- Finding #350 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\_oid.py
Line: 17
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: PRIVATE_KEY_USAGE_PERIOD = ObjectIdentifier("2.5.29.16")

--- Finding #351 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\_oid.py
Line: 227
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: CHALLENGE_PASSWORD = ObjectIdentifier("1.2.840.113549.1.9.7")

--- Finding #352 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\_serialization.py
Line: 65
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: if not isinstance(password, bytes) or len(password) == 0:

--- Finding #353 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\_serialization.py
Line: 68
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password

--- Finding #354 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\_serialization.py
Line: 141
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: if not isinstance(password, bytes) or len(password) == 0:

--- Finding #355 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\_serialization.py
Line: 164
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password

--- Finding #356 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\asymmetric\ec.py
Line: 396
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: generate_private_key = rust_openssl.ec.generate_private_key

--- Finding #357 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\asymmetric\types.py
Line: 51
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: PRIVATE_KEY_TYPES = PrivateKeyTypes

--- Finding #358 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\asymmetric\types.py
Line: 57
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: name="PRIVATE_KEY_TYPES",

--- Finding #359 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\asymmetric\types.py
Line: 68
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: CERTIFICATE_PRIVATE_KEY_TYPES = CertificateIssuerPrivateKeyTypes

--- Finding #360 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\asymmetric\types.py
Line: 74
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: name="CERTIFICATE_PRIVATE_KEY_TYPES",

--- Finding #361 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\base.py
Line: 7
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: load_pem_private_key = rust_openssl.keys.load_pem_private_key

--- Finding #362 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\base.py
Line: 8
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: load_der_private_key = rust_openssl.keys.load_der_private_key

--- Finding #363 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 352
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = private_numbers.private_key(

--- Finding #364 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 369
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_numbers = private_key.private_numbers()

--- Finding #365 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 422
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = private_numbers.private_key()

--- Finding #366 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 494
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret, data = _get_mpint(data)

--- Finding #367 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 498
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: private_key = ec.derive_private_key(secret, self.curve)

--- Finding #368 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 498
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = ec.derive_private_key(secret, self.curve)

--- Finding #369 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 515
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: public_key = private_key.public_key()

--- Finding #370 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 516
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_numbers = private_key.private_numbers()

--- Finding #371 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 556
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = keypair[:32]

--- Finding #372 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 560
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: private_key = ed25519.Ed25519PrivateKey.from_private_bytes(secret)

--- Finding #373 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 560
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = ed25519.Ed25519PrivateKey.from_private_bytes(secret)

--- Finding #374 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 576
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: public_key = private_key.public_key()

--- Finding #375 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 577
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: raw_private_key = private_key.private_bytes(

--- Finding #376 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 583
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: f_keypair = _FragList([raw_private_key, raw_public_key])

--- Finding #377 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 743
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ciph = _init_cipher(ciphername_bytes, password, salt.tobytes(), rounds)

--- Finding #378 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 772
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key, edata = kformat.load_private(

--- Finding #379 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 811
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: key_type = _get_ssh_key_type(private_key)

--- Finding #380 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 829
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ciph = _init_cipher(ciphername, password, salt, rounds)

--- Finding #381 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 843
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: f_secrets = _FragList([checkval, checkval])

--- Finding #382 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 860
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: slen = f_secrets.size()

--- Finding #383 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 1571
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: ca_type = _get_ssh_key_type(private_key)

--- Finding #384 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 1581
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: signature = private_key.sign(f.tobytes())

--- Finding #385 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 1587
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: hash_alg = _get_ec_hash_alg(private_key.curve)

--- Finding #386 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 1588
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: signature = private_key.sign(f.tobytes(), ec.ECDSA(hash_alg))

--- Finding #387 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\serialization\ssh.py
Line: 1606
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: signature = private_key.sign(

--- Finding #388 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\x509\extensions.py
Line: 1270
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: oid = ExtensionOID.PRIVATE_KEY_USAGE_PERIOD

--- Finding #389 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\cryptography\x509\__init__.py
Line: 119
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: OID_PRIVATE_KEY_USAGE_PERIOD = ExtensionOID.PRIVATE_KEY_USAGE_PERIOD

--- Finding #390 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdh.py
Line: 53
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: def __init__(self, curve=None, private_key=None, public_key=None):

--- Finding #391 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdh.py
Line: 70
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.private_key = None

--- Finding #392 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdh.py
Line: 87
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.private_key.curve == self.curve == remote_public_key.curve

--- Finding #393 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdh.py
Line: 123
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: return self.load_private_key(SigningKey.generate(curve=self.curve))

--- Finding #394 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdh.py
Line: 141
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.curve = private_key.curve

--- Finding #395 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdh.py
Line: 142
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: if self.curve != private_key.curve:

--- Finding #396 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdh.py
Line: 144
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.private_key = private_key

--- Finding #397 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdh.py
Line: 166
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: SigningKey.from_string(private_key, curve=self.curve)

--- Finding #398 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdh.py
Line: 327
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: shared secret(local private key, remote public key) ==

--- Finding #399 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdsa.py
Line: 31
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = randrange( 1, n )

--- Finding #400 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdsa.py
Line: 32
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: pubkey = Public_key( g, g * secret )

--- Finding #401 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdsa.py
Line: 33
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: privkey = Private_key( pubkey, secret )

--- Finding #402 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdsa.py
Line: 33
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: privkey = Private_key( pubkey, secret )

--- Finding #403 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdsa.py
Line: 219
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self.secret_multiplier = secret_multiplier

--- Finding #404 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\ecdsa.py
Line: 226
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: and self.secret_multiplier == other.secret_multiplier

--- Finding #405 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\eddsa.py
Line: 170
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: if len(private_key) != self.baselen:

--- Finding #406 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\eddsa.py
Line: 176
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.__private_key = bytes(private_key)

--- Finding #407 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\eddsa.py
Line: 177
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.__h = bytearray(self.curve.hash_func(private_key))

--- Finding #408 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\eddsa.py
Line: 193
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: and self.__private_key == other.__private_key

--- Finding #409 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 788
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = eddsa.PrivateKey(curve.generator, random)

--- Finding #410 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 789
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: public_key = private_key.public_key()

--- Finding #411 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 799
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.privkey = private_key

--- Finding #412 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 834
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: def from_secret_exponent(cls, secexp, curve=NIST192p, hashfunc=sha1):

--- Finding #413 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 880
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.privkey = ecdsa.Private_key(pubkey, secexp)

--- Finding #414 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 972
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key_index = string.find(b"-----BEGIN EC PRIVATE KEY-----")

--- Finding #415 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 973
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: if private_key_index == -1:

--- Finding #416 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 974
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key_index = string.index(b"-----BEGIN PRIVATE KEY-----")

--- Finding #417 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 1169
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secexp = self.privkey.secret_multiplier

--- Finding #418 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 1214
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: ec_private_key = der.encode_octet_string(self.to_string())

--- Finding #419 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 1274
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: ec_private_key = der.encode_sequence(*priv_key_elems)

--- Finding #420 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 1426
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secexp = self.privkey.secret_multiplier

--- Finding #421 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\rfc6979.py
Line: 105
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = bits2int(t, qlen)

--- Finding #422 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\ecdsa\rfc6979.py
Line: 107
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: if 1 <= secret < order:

--- Finding #423 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\applications.py
Line: 1403
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: dependencies=[Depends(get_token_header)],

--- Finding #424 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\openapi\models.py
Line: 379
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: OAuthFlowPassword | None = None

--- Finding #425 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\api_key.py
Line: 78
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: query_scheme = APIKeyQuery(name="api_key")

--- Finding #426 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\api_key.py
Line: 82
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: async def read_items(api_key: str = Depends(query_scheme)):

--- Finding #427 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\api_key.py
Line: 143
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key = request.query_params.get(self.model.name)

--- Finding #428 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\api_key.py
Line: 231
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key = request.headers.get(self.model.name)

--- Finding #429 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\api_key.py
Line: 319
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key = request.cookies.get(self.model.name)

--- Finding #430 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\http.py
Line: 216
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, separator, password = data.partition(":")

--- Finding #431 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\http.py
Line: 219
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: return HTTPBasicCredentials(username=username, password=password)

--- Finding #432 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\http.py
Line: 257
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: bearerFormat: Annotated[str | None, Doc("Bearer token format.")] = None,

--- Finding #433 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\oauth2.py
Line: 48
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: data["client_secret"] = form_data.client_secret

--- Finding #434 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\oauth2.py
Line: 64
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: Form(pattern="^password$"),

--- Finding #435 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\oauth2.py
Line: 92
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: Form(json_schema_extra={"format": "password"}),

--- Finding #436 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\oauth2.py
Line: 143
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: Form(json_schema_extra={"format": "password"}),

--- Finding #437 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\oauth2.py
Line: 156
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password

--- Finding #438 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\oauth2.py
Line: 159
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self.client_secret = client_secret

--- Finding #439 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\oauth2.py
Line: 202
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: data["client_secret"] = form_data.client_secret

--- Finding #440 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\oauth2.py
Line: 230
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: Form(pattern="^password$"),

--- Finding #441 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\oauth2.py
Line: 323
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=password,

--- Finding #442 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\oauth2.py
Line: 326
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: client_secret=client_secret,

--- Finding #443 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\fastapi\security\oauth2.py
Line: 520
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=cast(

--- Finding #444 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\h11\_abnf.py
Line: 17
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = r"[-!#$%&'*+.^_`|~0-9a-zA-Z]+"

--- Finding #445 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\h11\_abnf.py
Line: 21
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: field_name = token

--- Finding #446 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\h11\_abnf.py
Line: 82
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: method = token

--- Finding #447 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\iniconfig\_parse.py
Line: 37
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = parse_lines(

--- Finding #448 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwe.py
Line: 41
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: >>> jwe.encrypt('Hello, World!', 'asecret128bitkey', algorithm='dir', encryption='A128GCM')

--- Finding #449 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jws.py
Line: 37
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: >>> jws.sign({'a': 'b'}, 'secret', algorithm='HS256')

--- Finding #450 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jws.py
Line: 52
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def verify(token, key, algorithms, verify=True):

--- Finding #451 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jws.py
Line: 69
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: >>> token = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhIjoiYiJ9.jiMyrsmD8AoHWeQgmxZ5yq8z0lXS67_QGs52A

--- Finding #452 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jws.py
Line: 70
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: >>> jws.verify(token, 'secret', algorithms='HS256')

--- Finding #453 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jws.py
Line: 70
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: >>> jws.verify(token, 'secret', algorithms='HS256')

--- Finding #454 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jws.py
Line: 74
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: header, payload, signing_input, signature = _load(token)

--- Finding #455 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jws.py
Line: 94
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: header, claims, signing_input, signature = _load(token)

--- Finding #456 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jws.py
Line: 128
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: header, claims, signing_input, signature = _load(token)

--- Finding #457 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 24
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def encode(claims, key, algorithm=ALGORITHMS.HS256, headers=None, access_token=None):

--- Finding #458 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 50
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: >>> jwt.encode({'a': 'b'}, 'secret', algorithm='HS256')

--- Finding #459 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 61
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: claims["at_hash"] = calculate_at_hash(access_token, ALGORITHMS.HASHES[algorithm])

--- Finding #460 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 66
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def decode(token, key, algorithms=None, options=None, audience=None, issuer=None, subject=None, acce

--- Finding #461 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 128
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: >>> jwt.decode(payload, 'secret', algorithms='HS256')

--- Finding #462 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 159
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: payload = jws.verify(token, key, algorithms, verify=verify_signature)

--- Finding #463 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 164
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: algorithm = jws.get_unverified_header(token)["alg"]

--- Finding #464 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 180
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: access_token=access_token,

--- Finding #465 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 200
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: headers = jws.get_unverified_headers(token)

--- Finding #466 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 238
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: claims = jws.get_unverified_claims(token)

--- Finding #467 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 462
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: msg = "No access_token provided to compare against at_hash claim."

--- Finding #468 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 466
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expected_hash = calculate_at_hash(access_token, ALGORITHMS.HASHES[algorithm])

--- Finding #469 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 468
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: msg = "Unable to calculate at_hash to verify against token claims."

--- Finding #470 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\jwt.py
Line: 475
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def _validate_claims(claims, audience=None, issuer=None, subject=None, algorithm=None, access_token=

--- Finding #471 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\utils.py
Line: 59
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: hash_digest = hash_alg(access_token.encode("utf-8")).digest()

--- Finding #472 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\backends\cryptography_backend.py
Line: 74
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key = load_pem_private_key(key, password=None, backend=self.cryptography_backend())

--- Finding #473 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\backends\cryptography_backend.py
Line: 74
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: key = load_pem_private_key(key, password=None, backend=self.cryptography_backend())

--- Finding #474 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\backends\cryptography_backend.py
Line: 252
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.prepared_key = load_pem_private_key(key, password=None, backend=self.cryptography_backend())

--- Finding #475 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\backends\cryptography_backend.py
Line: 252
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.prepared_key = load_pem_private_key(key, password=None, backend=self.cryptography_backend())

--- Finding #476 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\backends\ecdsa_backend.py
Line: 148
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: data["d"] = long_to_base64(self.prepared_key.privkey.secret_multiplier, size=key_size).decode("ASCII

--- Finding #477 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\backends\rsa_backend.py
Line: 163
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: pkcs1_key = rsa_private_key_pkcs8_to_pkcs1(der)

--- Finding #478 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\backends\rsa_backend.py
Line: 168
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: pkcs1_key = _legacy_private_key_pkcs8_to_pkcs1(der)

--- Finding #479 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\jose\backends\rsa_backend.py
Line: 227
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: pkcs8_der = rsa_private_key_pkcs1_to_pkcs8(der)

--- Finding #480 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 1165
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = f.split('+')

--- Finding #481 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 1865
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = ""

--- Finding #482 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 1880
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens += line

--- Finding #483 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 1883
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: end_pos += len(tokens) - len(line)

--- Finding #484 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 1891
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = tokens[start_pos:end_pos]

--- Finding #485 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 1901
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = list(filter(None, re.split(self._parse_regex_arg, req_features)))

--- Finding #486 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 1962
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = list(filter(None, re.split(self._parse_regex_target, tokens)))

--- Finding #487 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 2070
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if len(token) <= 1 or token[-1:] == token[0]:

--- Finding #488 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 2072
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = token[1:]

--- Finding #489 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 2082
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if len(token) <= 1 or token[-1:] == token[0]:

--- Finding #490 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 2085
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = token[1:]

--- Finding #491 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\mingw32ccompiler.py
Line: 552
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: <assemblyIdentity type="win32" name="Microsoft.VC%(maj)d%(min)d.CRT" version="%(fullver)s" processor

--- Finding #492 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_format_impl.py
Line: 606
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = []

--- Finding #493 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_format_impl.py
Line: 607
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: last_token_was_number = False

--- Finding #494 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_format_impl.py
Line: 609
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_type = token[0]

--- Finding #495 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_format_impl.py
Line: 610
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_string = token[1]

--- Finding #496 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_format_impl.py
Line: 612
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_type == tokenize.NAME and

--- Finding #497 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_format_impl.py
Line: 613
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_string == "L"):

--- Finding #498 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_format_impl.py
Line: 617
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: last_token_was_number = (token_type == tokenize.NUMBER)

--- Finding #499 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\arrayprint.py
Line: 430
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = _set_printoptions(*args, **kwargs)

--- Finding #500 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\_ufunc_config.py
Line: 464
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._token = None

--- Finding #501 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\_ufunc_config.py
Line: 486
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._token = _extobj_contextvar.set(extobj)

--- Finding #502 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\_ufunc_config.py
Line: 508
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token = _extobj_contextvar.set(extobj)

--- Finding #503 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 80
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: name_token = tokenizer.expect(

--- Finding #504 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 83
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: name = name_token.text

--- Finding #505 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 86
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: extras = _parse_extras(tokenizer)

--- Finding #506 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 89
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: url, specifier, marker = _parse_requirement_details(tokenizer)

--- Finding #507 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 90
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenizer.expect("END", expected="end of dependency specifier")

--- Finding #508 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 111
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: url_start = tokenizer.position

--- Finding #509 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 112
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: url = tokenizer.expect("URL", expected="URL after @").text

--- Finding #510 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 113
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if tokenizer.check("END", peek=True):

--- Finding #511 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 116
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenizer.expect("WS", expected="whitespace after URL")

--- Finding #512 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 119
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if tokenizer.check("END", peek=True):

--- Finding #513 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 128
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: specifier_start = tokenizer.position

--- Finding #514 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 129
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: specifier = _parse_specifier(tokenizer)

--- Finding #515 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 132
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if tokenizer.check("END", peek=True):

--- Finding #516 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 163
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: marker = _parse_marker(tokenizer)

--- Finding #517 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 173
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if not tokenizer.check("LEFT_BRACKET", peek=True):

--- Finding #518 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 182
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: extras = _parse_extras_list(tokenizer)

--- Finding #519 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 201
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if tokenizer.check("IDENTIFIER", peek=True):

--- Finding #520 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 209
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: extra_token = tokenizer.expect("IDENTIFIER", expected="extra name after comma")

--- Finding #521 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 226
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parsed_specifiers = _parse_version_many(tokenizer)

--- Finding #522 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 238
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: span_start = tokenizer.position

--- Finding #523 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 239
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parsed_specifiers += tokenizer.read().text

--- Finding #524 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 240
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if tokenizer.check("VERSION_PREFIX_TRAIL", peek=True):

--- Finding #525 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 244
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: span_end=tokenizer.position + 1,

--- Finding #526 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 246
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if tokenizer.check("VERSION_LOCAL_LABEL_TRAIL", peek=True):

--- Finding #527 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 250
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: span_end=tokenizer.position,

--- Finding #528 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 255
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parsed_specifiers += tokenizer.read().text

--- Finding #529 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 269
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: retval = _parse_marker(tokenizer)

--- Finding #530 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 270
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenizer.expect("END", expected="end of marker expression")

--- Finding #531 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 278
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expression = [_parse_marker_atom(tokenizer)]

--- Finding #532 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 280
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = tokenizer.read()

--- Finding #533 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 281
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expr_right = _parse_marker_atom(tokenizer)

--- Finding #534 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 293
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if tokenizer.check("LEFT_PARENTHESIS", peek=True):

--- Finding #535 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 300
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: marker: MarkerAtom = _parse_marker(tokenizer)

--- Finding #536 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 303
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: marker = _parse_marker_item(tokenizer)

--- Finding #537 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 313
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: marker_var_left = _parse_marker_var(tokenizer)

--- Finding #538 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 315
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: marker_op = _parse_marker_op(tokenizer)

--- Finding #539 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 317
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: marker_var_right = _parse_marker_var(tokenizer)

--- Finding #540 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 357
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenizer.expect("WS", expected="whitespace after 'not'")

--- Finding #541 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_parser.py
Line: 358
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenizer.expect("IN", expected="'in' after 'not'")

--- Finding #542 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_tokenizer.py
Line: 106
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.next_token: Token | None = None

--- Finding #543 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_tokenizer.py
Line: 132
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.next_token = Token(name, match[0], self.position)

--- Finding #544 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_tokenizer.py
Line: 146
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = self.next_token

--- Finding #545 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_tokenizer.py
Line: 149
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.position += len(token.text)

--- Finding #546 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\_tokenizer.py
Line: 150
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.next_token = None

--- Finding #547 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 81
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = license_expression.split()

--- Finding #548 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 87
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: python_tokens = []

--- Finding #549 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 91
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: elif token == "with":

--- Finding #550 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 94
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token == "("

--- Finding #551 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 97
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ) or (token == ")" and python_tokens and python_tokens[-1] == "("):

--- Finding #552 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 103
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: python_expression = " ".join(python_tokens)

--- Finding #553 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 111
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: normalized_tokens = []

--- Finding #554 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 117
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if normalized_tokens and normalized_tokens[-1] == "WITH":

--- Finding #555 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 119
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: message = f"Unknown license exception: {token!r}"

--- Finding #556 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 125
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: final_token = token[:-1]

--- Finding #557 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 128
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: final_token = token

--- Finding #558 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 133
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: message = f"Invalid licenseref: {final_token!r}"

--- Finding #559 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 138
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: message = f"Unknown license: {final_token!r}"

--- Finding #560 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\packaging\licenses\__init__.py
Line: 142
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: normalized_expression = " ".join(normalized_tokens)

--- Finding #561 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 93
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = self.keyring.get_password(url, username)

--- Finding #562 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 120
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = self._get_password(url, username)

--- Finding #563 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 154
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: input=f"{password}{os.linesep}".encode("utf-8"),

--- Finding #564 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 233
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.passwords: Dict[str, AuthInfo] = {}

--- Finding #565 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 339
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: url, netloc, url_user_password = split_auth_netloc_from_url(

--- Finding #566 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 344
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = url_user_password

--- Finding #567 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 355
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: index_url, _, index_url_user_password = index_info

--- Finding #568 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 360
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = index_url_user_password

--- Finding #569 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 402
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = self._get_new_credentials(original_url)

--- Finding #570 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 409
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: un, pw = self.passwords[netloc]

--- Finding #571 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 413
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = un, pw

--- Finding #572 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 421
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = password or ""

--- Finding #573 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 424
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.passwords[netloc] = (username, password)

--- Finding #574 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 437
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: url, username, password = self._get_url_and_credentials(req.url)

--- Finding #575 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 444
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: req = HTTPBasicAuth(username, password)(req)

--- Finding #576 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 462
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = ask_password("Password: ")

--- Finding #577 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 481
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = None, None

--- Finding #578 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 485
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = self._get_new_credentials(

--- Finding #579 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 500
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password, save = self._prompt_for_password(parsed.netloc)

--- Finding #580 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 505
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.passwords[parsed.netloc] = (username, password)

--- Finding #581 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 512
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=password,

--- Finding #582 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\auth.py
Line: 523
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: req = HTTPBasicAuth(username or "", password or "")(resp.request)

--- Finding #583 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\req\req_file.py
Line: 423
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = line.split(" ")

--- Finding #584 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\req\req_file.py
Line: 425
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: options = tokens[:]

--- Finding #585 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\utils\misc.py
Line: 512
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: netloc, (user, password) = split_auth_from_netloc(netloc)

--- Finding #586 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\utils\misc.py
Line: 517
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = ""

--- Finding #587 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\utils\misc.py
Line: 520
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = ":****"

--- Finding #588 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\utils\misc.py
Line: 585
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self.secret = secret

--- Finding #589 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\utils\misc.py
Line: 601
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: return self.secret == other.secret

--- Finding #590 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\vcs\subversion.py
Line: 104
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: extra_args += ["--password", password]

--- Finding #591 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\vcs\versioncontrol.py
Line: 441
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret_url, rev, user_pass = self.get_url_rev_and_auth(url.secret)

--- Finding #592 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\vcs\versioncontrol.py
Line: 442
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, secret_password = user_pass

--- Finding #593 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\vcs\versioncontrol.py
Line: 442
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: username, secret_password = user_pass

--- Finding #594 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\vcs\versioncontrol.py
Line: 443
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: Optional[HiddenText] = None

--- Finding #595 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\vcs\versioncontrol.py
Line: 445
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = hide_value(secret_password)

--- Finding #596 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\vcs\versioncontrol.py
Line: 445
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: password = hide_value(secret_password)

--- Finding #597 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\vcs\versioncontrol.py
Line: 446
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: extra_args = self.make_rev_args(username, password)

--- Finding #598 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\index.py
Line: 49
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password_handler = None

--- Finding #599 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\index.py
Line: 83
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = cfg.get('password')

--- Finding #600 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\index.py
Line: 103
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: pm = HTTPPasswordMgr()

--- Finding #601 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\index.py
Line: 106
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password_handler = HTTPBasicAuthHandler(pm)

--- Finding #602 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\index.py
Line: 146
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def get_sign_command(self, filename, signer, sign_password, keystore=None):  # pragma: no cover

--- Finding #603 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\index.py
Line: 209
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def sign_file(self, filename, signer, sign_password, keystore=None):  # pragma: no cover

--- Finding #604 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\index.py
Line: 223
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: cmd, sig_file = self.get_sign_command(filename, signer, sign_password,

--- Finding #605 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\index.py
Line: 232
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def upload_file(self, metadata, filename, signer=None, sign_password=None,

--- Finding #606 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\index.py
Line: 265
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: sig_file = self.sign_file(filename, signer, sign_password,

--- Finding #607 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\util.py
Line: 837
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username = password = None

--- Finding #608 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\util.py
Line: 843
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = prefix.split(':', 1)

--- Finding #609 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\util.py
Line: 847
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = unquote(password)

--- Finding #610 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distro\distro.py
Line: 1117
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = list(lexer)

--- Finding #611 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distro\distro.py
Line: 1126
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if "=" in token:

--- Finding #612 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distro\distro.py
Line: 1127
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: k, v = token.split("=", 1)

--- Finding #613 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\cmdline.py
Line: 548
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: help='Add a filter to the token stream.  (Query names with -L.) '

--- Finding #614 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 193
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens(self, text, unfiltered=False):

--- Finding #615 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 514
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: itokens = []

--- Finding #616 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 519
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: processed[tmp_state] = itokens

--- Finding #617 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 537
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = processed[state] = []

--- Finding #618 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 564
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = cls._process_token(tdef[1])

--- Finding #619 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 575
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def process_tokendef(cls, name, tokendefs=None):

--- Finding #620 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 577
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: processed = cls._all_tokens[name] = {}

--- Finding #621 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 578
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokendefs = tokendefs or cls.tokens[name]

--- Finding #622 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 595
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {}

--- Finding #623 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 598
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: toks = c.__dict__.get('tokens', {})

--- Finding #624 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 601
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: curitems = tokens.get(state)

--- Finding #625 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 607
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens[state] = items

--- Finding #626 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 635
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: cls._all_tokens = {}

--- Finding #627 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 641
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: cls._tokens = cls.process_tokendef('', cls.get_tokendefs())

--- Finding #628 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 679
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {}

--- Finding #629 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 681
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text, stack=('root',)):

--- Finding #630 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 688
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokendefs = self._tokens

--- Finding #631 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 690
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs[statestack[-1]]

--- Finding #632 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 724
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs[statestack[-1]]

--- Finding #633 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 733
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs['root']

--- Finding #634 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 764
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text=None, context=None):

--- Finding #635 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 769
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokendefs = self._tokens

--- Finding #636 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 772
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs['root']

--- Finding #637 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 775
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs[ctx.stack[-1]]

--- Finding #638 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 789
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs[ctx.stack[-1]]

--- Finding #639 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 812
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs[ctx.stack[-1]]

--- Finding #640 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 821
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs['root']

--- Finding #641 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 847
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: index, itokens = next(insertions)

--- Finding #642 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 873
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: index, itokens = next(insertions)

--- Finding #643 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 889
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: index, itokens = next(insertions)

--- Finding #644 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 923
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text, stack=('root',)):

--- Finding #645 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\style.py
Line: 64
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: obj.styles[token] = ''

--- Finding #646 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\style.py
Line: 87
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ndef = _styles.get(token.parent, None)

--- Finding #647 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\style.py
Line: 88
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: styledefs = obj.styles.get(token, '').split()

--- Finding #648 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\style.py
Line: 92
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ndef = _styles[Token][:]

--- Finding #649 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\style.py
Line: 95
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _styles[token] = ndef

--- Finding #650 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\style.py
Line: 127
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: t = cls._styles[token]

--- Finding #651 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 37
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: new = _TokenType(self + (val,))

--- Finding #652 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 55
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Token = _TokenType()

--- Finding #653 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 58
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Text = Token.Text

--- Finding #654 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 60
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Escape = Token.Escape

--- Finding #655 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 61
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Error = Token.Error

--- Finding #656 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 63
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Other = Token.Other

--- Finding #657 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 66
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Keyword = Token.Keyword

--- Finding #658 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 67
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Name = Token.Name

--- Finding #659 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 68
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Literal = Token.Literal

--- Finding #660 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 71
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Punctuation = Token.Punctuation

--- Finding #661 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 72
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Operator = Token.Operator

--- Finding #662 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 73
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Comment = Token.Comment

--- Finding #663 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 76
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Generic = Token.Generic

--- Finding #664 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 80
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Token.Token = Token

--- Finding #665 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 81
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Token.String = String

--- Finding #666 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 82
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Token.Number = Number

--- Finding #667 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\token.py
Line: 114
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: node = Token

--- Finding #668 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\__init__.py
Line: 52
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def format(tokens, formatter, outfile=None):  # pylint: disable=redefined-builtin

--- Finding #669 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\filters\__init__.py
Line: 722
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokentype=Name.Function,

--- Finding #670 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\filters\__init__.py
Line: 742
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokentype = options.get('tokentype')

--- Finding #671 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\filters\__init__.py
Line: 744
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.tokentype = string_to_tokentype(tokentype)

--- Finding #672 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\filters\__init__.py
Line: 746
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.tokentype = Name.Function

--- Finding #673 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\filters\__init__.py
Line: 774
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.exception = options.get('excclass', ErrorToken)

--- Finding #674 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\filters\__init__.py
Line: 834
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.wstt = get_bool_opt(options, 'wstokentype', True)

--- Finding #675 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\html.py
Line: 426
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.debug_token_types = get_bool_opt(options, 'debug_token_types', False)

--- Finding #676 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\html.py
Line: 484
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: t2c = self.ttype2class = {Token: ''}

--- Finding #677 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\html.py
Line: 521
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_token_style_defs(self, arg=None):

--- Finding #678 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\html.py
Line: 845
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: title = ' title="%s"' % '.'.join(ttype) if self.debug_token_types else ''

--- Finding #679 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\html.py
Line: 966
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: source = self._format_lines(tokensource)

--- Finding #680 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\latex.py
Line: 280
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: t2n = self.ttype2name = {Token: ''}

--- Finding #681 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\latex.py
Line: 506
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: """ Find escape tokens within text, give token=None otherwise """

--- Finding #682 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\other.py
Line: 16
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: __all__ = ['NullFormatter', 'RawTokenFormatter', 'TestcaseFormatter']

--- Finding #683 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\other.py
Line: 56
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: name = 'Raw tokens'

--- Finding #684 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\other.py
Line: 57
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: aliases = ['raw', 'tokens']

--- Finding #685 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\other.py
Line: 122
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = [

--- Finding #686 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\other.py
Line: 126
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: assert list(lexer.get_tokens(fragment)) == tokens

--- Finding #687 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\pangomarkup.py
Line: 59
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.styles[token] = (start, end)

--- Finding #688 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\rtf.py
Line: 124
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: style = self.style.style_for_token(ttype)

--- Finding #689 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\svg.py
Line: 176
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: otokentype = tokentype

--- Finding #690 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\svg.py
Line: 178
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokentype = tokentype.parent

--- Finding #691 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\svg.py
Line: 179
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: value = self.style.style_for_token(tokentype)

--- Finding #692 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\svg.py
Line: 187
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._stylecache[otokentype] = result

--- Finding #693 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexers\python.py
Line: 101
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #694 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexers\python.py
Line: 446
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #695 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexers\python.py
Line: 648
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #696 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexers\python.py
Line: 736
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #697 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexers\python.py
Line: 793
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #698 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexers\python.py
Line: 838
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #699 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexers\python.py
Line: 1018
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #700 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\actions.py
Line: 147
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if attrValue != with_attribute.ANY_VALUE and tokens[attrName] != attrValue:

--- Finding #701 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\common.py
Line: 154
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: convert_to_integer = token_map(int)

--- Finding #702 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\common.py
Line: 159
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: convert_to_float = token_map(float)

--- Finding #703 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\common.py
Line: 356
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: upcase_tokens = staticmethod(token_map(lambda t: t.upper()))

--- Finding #704 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\common.py
Line: 359
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: downcase_tokens = staticmethod(token_map(lambda t: t.lower()))

--- Finding #705 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\common.py
Line: 424
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: upcaseTokens = upcase_tokens

--- Finding #706 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\common.py
Line: 426
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: downcaseTokens = downcase_tokens

--- Finding #707 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 108
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: collect_all_And_tokens = True

--- Finding #708 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 119
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_multiple_tokens_in_named_alternation = False

--- Finding #709 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 120
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_ungrouped_named_tokens_in_collection = False

--- Finding #710 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 162
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_multiple_tokens_in_named_alternation = 0

--- Finding #711 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 163
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_ungrouped_named_tokens_in_collection = 1

--- Finding #712 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 629
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: - ``toks`` = a list of the matched tokens, packaged as a :class:`ParseResults` object

--- Finding #713 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 818
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens_start = pre_loc

--- Finding #714 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 823
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #715 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 827
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #716 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 842
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens_start = pre_loc

--- Finding #717 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 845
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #718 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 849
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #719 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 851
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = self.postParse(instring, loc, tokens)

--- Finding #720 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 853
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults(

--- Finding #721 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 854
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens, self.resultsName, asList=self.saveAsList, modal=self.modalResults

--- Finding #722 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 861
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = fn(instring, tokens_start, ret_tokens)  # type: ignore [call-arg, arg-type]

--- Finding #723 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 867
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults(

--- Finding #724 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 884
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = fn(instring, tokens_start, ret_tokens)  # type: ignore [call-arg, arg-type]

--- Finding #725 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 890
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults(

--- Finding #726 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 1180
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self._parse(instring, 0)

--- Finding #727 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 1253
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: nextLoc, tokens = parseFn(instring, preloc, callPreParse=False)

--- Finding #728 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 2393
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.errmsg = "Unmatchable token"

--- Finding #729 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4027
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, exprtokens = e._parse(instring, loc, doActions)

--- Finding #730 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4038
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, exprtokens = e._parse(instring, loc, doActions)

--- Finding #731 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4039
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: resultlist += exprtokens

--- Finding #732 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4890
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.expr._parse(instring, start, doActions, callPreParse=False)

--- Finding #733 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4891
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults([start, tokens, loc])

--- Finding #734 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4892
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens["locn_start"] = start

--- Finding #735 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4893
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens["value"] = tokens

--- Finding #736 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4894
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens["locn_end"] = loc

--- Finding #737 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4934
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.errmsg = "Found unwanted token, " + str(self.expr)

--- Finding #738 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4978
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self_expr_parse(instring, loc, doActions)

--- Finding #739 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4988
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tmptokens = self_expr_parse(instring, preloc, doActions)

--- Finding #740 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 4989
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens += tmptokens

--- Finding #741 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 5201
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: __optionalNotMatched = _NullToken()

--- Finding #742 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 5214
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self_expr._parse(instring, loc, doActions, callPreParse=False)

--- Finding #743 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 5224
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = []

--- Finding #744 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 5688
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: retToks = tokenlist.copy()

--- Finding #745 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 5691
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ["".join(tokenlist._asStringList(self.joinString))], modal=self.modalResults

--- Finding #746 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 5794
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset("", i)

--- Finding #747 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 5797
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset(tok[1], i)

--- Finding #748 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 5814
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset(dictvalue, i)

--- Finding #749 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 5816
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset(dictvalue[0], i)

--- Finding #750 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 5994
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ``hex_integer = Word(hexnums).set_parse_action(token_map(int, 16))``,

--- Finding #751 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 5999
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: hex_ints = Word(hexnums)[1, ...].set_parse_action(token_map(int, 16))

--- Finding #752 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 6004
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: upperword = Word(alphas).set_parse_action(token_map(str.upper))

--- Finding #753 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\core.py
Line: 6009
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: wd = Word(alphas).set_parse_action(token_map(str.title))

--- Finding #754 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\helpers.py
Line: 108
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expr.add_parse_action(copy_token_to_repeater, callDuringTry=True)

--- Finding #755 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\helpers.py
Line: 133
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: matchTokens = _flatten(t.as_list())

--- Finding #756 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\helpers.py
Line: 136
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: theseTokens = _flatten(t.as_list())

--- Finding #757 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\helpers.py
Line: 137
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if theseTokens != matchTokens:

--- Finding #758 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\helpers.py
Line: 142
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: rep.set_parse_action(must_match_these_tokens, callDuringTry=True)

--- Finding #759 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\helpers.py
Line: 144
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expr.add_parse_action(copy_token_to_repeater, callDuringTry=True)

--- Finding #760 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pyparsing\diagram\__init__.py
Line: 569
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if label == "tokenconverter":

--- Finding #761 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\adapters.py
Line: 214
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = get_auth_from_url(proxy)

--- Finding #762 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\adapters.py
Line: 218
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=password,

--- Finding #763 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\adapters.py
Line: 427
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = get_auth_from_url(proxy)

--- Finding #764 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\adapters.py
Line: 430
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: headers["Proxy-Authorization"] = _basic_auth_str(username, password)

--- Finding #765 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\auth.py
Line: 53
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = str(password)

--- Finding #766 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\auth.py
Line: 60
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = password.encode("latin1")

--- Finding #767 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\auth.py
Line: 81
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password

--- Finding #768 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\auth.py
Line: 87
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password == getattr(other, "password", None),

--- Finding #769 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\auth.py
Line: 95
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: r.headers["Authorization"] = _basic_auth_str(self.username, self.password)

--- Finding #770 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\auth.py
Line: 103
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: r.headers["Proxy-Authorization"] = _basic_auth_str(self.username, self.password)

--- Finding #771 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\auth.py
Line: 112
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password

--- Finding #772 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\auth.py
Line: 189
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: A1 = f"{self.username}:{realm}:{self.password}"

--- Finding #773 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\auth.py
Line: 310
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password == getattr(other, "password", None),

--- Finding #774 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\sessions.py
Line: 323
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = get_auth_from_url(new_proxies[scheme])

--- Finding #775 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\sessions.py
Line: 325
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = None, None

--- Finding #776 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\sessions.py
Line: 330
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: headers["Proxy-Authorization"] = _basic_auth_str(username, password)

--- Finding #777 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\utils.py
Line: 521
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = header.split(";")

--- Finding #778 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\utils.py
Line: 522
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: content_type, params = tokens[0].strip(), tokens[1:]

--- Finding #779 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\utils.py
Line: 1025
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: auth = (unquote(parsed.username), unquote(parsed.password))

--- Finding #780 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\console.py
Line: 2098
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: bool = False,

--- Finding #781 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\containers.py
Line: 157
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens: List[Text] = []

--- Finding #782 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\containers.py
Line: 166
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens.append(Text(" " * spaces[index], style=space_style))

--- Finding #783 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\containers.py
Line: 167
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self[line_index] = Text("").join(tokens)

--- Finding #784 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\pretty.py
Line: 438
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: total_length += cell_len(token)

--- Finding #785 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\pretty.py
Line: 444
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: repr_text = "".join(self.iter_tokens())

--- Finding #786 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 58
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: bool = False,

--- Finding #787 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 69
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password

--- Finding #788 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 82
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: bool = False,

--- Finding #789 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 98
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: bool = False,

--- Finding #790 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 112
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: bool = False,

--- Finding #791 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 136
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=password,

--- Finding #792 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 203
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: return console.input(prompt, password=password, stream=stream)

--- Finding #793 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 274
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: value = self.get_input(self.console, prompt, self.password, stream=stream)

--- Finding #794 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 363
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = Prompt.ask(

--- Finding #795 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 365
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=True,

--- Finding #796 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 367
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: if len(password) >= 5:

--- Finding #797 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\prompt.py
Line: 370
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: print(f"password={password!r}")

--- Finding #798 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 53
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: TokenType = Tuple[str, ...]

--- Finding #799 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 61
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ANSI_LIGHT: Dict[TokenType, Style] = {

--- Finding #800 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 90
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ANSI_DARK: Dict[TokenType, Style] = {

--- Finding #801 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 141
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._style_cache: Dict[TokenType, Style] = {}

--- Finding #802 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 159
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: pygments_style = self._pygments_style_class.style_for_token(token_type)

--- Finding #803 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 172
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._style_cache[token_type] = style

--- Finding #804 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 186
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._style_cache: Dict[TokenType, Style] = {}

--- Finding #805 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 197
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = tuple(token_type)

--- Finding #806 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 200
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _style = get_style(token)

--- Finding #807 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 204
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = token[:-1]

--- Finding #808 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 205
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._style_cache[token_type] = style

--- Finding #809 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 420
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: style = self._theme.get_style_for_token(token_type)

--- Finding #810 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 468
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _get_theme_style = self._theme.get_style_for_token

--- Finding #811 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 486
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: line_token, new_line, token = token.partition("\n")

--- Finding #812 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 491
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = iter(line_tokenize())

--- Finding #813 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 498
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token_type, token = next(tokens)

--- Finding #814 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\syntax.py
Line: 546
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: foreground_color = self._get_token_color(Token.Text)

--- Finding #815 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\traceback.py
Line: 492
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_style = theme.get_style_for_token

--- Finding #816 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\traceback.py
Line: 501
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: "repr.indent": token_style(Comment) + Style(dim=True),

--- Finding #817 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\traceback.py
Line: 503
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: "repr.brace": token_style(TextToken) + Style(bold=True),

--- Finding #818 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\traceback.py
Line: 511
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: "scope.key.special": token_style(Name.Constant) + Style(dim=True),

--- Finding #819 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\truststore\_api.py
Line: 28
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: _PasswordType: typing.TypeAlias = str | bytes | typing.Callable[[], str | bytes]

--- Finding #820 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\truststore\_api.py
Line: 142
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: _PasswordType | None = None,

--- Finding #821 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\truststore\_api.py
Line: 145
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: certfile=certfile, keyfile=keyfile, password=password

--- Finding #822 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\connection.py
Line: 308
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key_password=None,

--- Finding #823 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\connection.py
Line: 320
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.key_password = key_password

--- Finding #824 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\connection.py
Line: 333
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key_password=None,

--- Finding #825 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\connection.py
Line: 354
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.key_password = key_password

--- Finding #826 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\connection.py
Line: 423
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key_password=self.key_password,

--- Finding #827 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\connectionpool.py
Line: 940
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key_password=None,

--- Finding #828 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\connectionpool.py
Line: 967
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.key_password = key_password

--- Finding #829 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\connectionpool.py
Line: 983
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key_password=self.key_password,

--- Finding #830 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\connectionpool.py
Line: 1039
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key_password=self.key_password,

--- Finding #831 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\pyopenssl.py
Line: 473
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def load_cert_chain(self, certfile, keyfile=None, password=None):

--- Finding #832 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\pyopenssl.py
Line: 477
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = password.encode("utf-8")

--- Finding #833 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\securetransport.py
Line: 873
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def load_cert_chain(self, certfile, keyfile=None, password=None):

--- Finding #834 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\securetransport.py
Line: 876
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self._client_cert_passphrase = password

--- Finding #835 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\socks.py
Line: 38
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: proxy_url="socks5h://<username>:<password>@proxy-host"

--- Finding #836 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\socks.py
Line: 102
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: proxy_password=self._socks_options["password"],

--- Finding #837 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\socks.py
Line: 174
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=None,

--- Finding #838 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\socks.py
Line: 184
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = split

--- Finding #839 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\_securetransport\low_level.py
Line: 231
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = base64.b16encode(random_bytes[8:])  # Must be valid UTF-8

--- Finding #840 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\util\ssl_.py
Line: 366
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key_password=None,

--- Finding #841 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\actions.py
Line: 147
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if attrValue != with_attribute.ANY_VALUE and tokens[attrName] != attrValue:

--- Finding #842 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\common.py
Line: 154
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: convert_to_integer = token_map(int)

--- Finding #843 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\common.py
Line: 159
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: convert_to_float = token_map(float)

--- Finding #844 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\common.py
Line: 356
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: upcase_tokens = staticmethod(token_map(lambda t: t.upper()))

--- Finding #845 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\common.py
Line: 359
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: downcase_tokens = staticmethod(token_map(lambda t: t.lower()))

--- Finding #846 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\common.py
Line: 418
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: upcaseTokens = upcase_tokens

--- Finding #847 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\common.py
Line: 419
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: downcaseTokens = downcase_tokens

--- Finding #848 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 104
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: collect_all_And_tokens = True

--- Finding #849 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 115
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_multiple_tokens_in_named_alternation = False

--- Finding #850 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 116
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_ungrouped_named_tokens_in_collection = False

--- Finding #851 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 157
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_multiple_tokens_in_named_alternation = 0

--- Finding #852 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 158
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_ungrouped_named_tokens_in_collection = 1

--- Finding #853 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 606
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: - toks = a list of the matched tokens, packaged as a :class:`ParseResults` object

--- Finding #854 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 790
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens_start = pre_loc

--- Finding #855 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 795
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #856 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 799
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #857 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 814
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens_start = pre_loc

--- Finding #858 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 817
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #859 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 821
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #860 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 823
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = self.postParse(instring, loc, tokens)

--- Finding #861 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 825
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults(

--- Finding #862 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 826
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens, self.resultsName, asList=self.saveAsList, modal=self.modalResults

--- Finding #863 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 833
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = fn(instring, tokens_start, ret_tokens)

--- Finding #864 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 839
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults(

--- Finding #865 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 856
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = fn(instring, tokens_start, ret_tokens)

--- Finding #866 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 862
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults(

--- Finding #867 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 1131
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self._parse(instring, 0)

--- Finding #868 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 1202
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: nextLoc, tokens = parseFn(instring, preloc, callPreParse=False)

--- Finding #869 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 2293
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.errmsg = "Unmatchable token"

--- Finding #870 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 3875
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, exprtokens = e._parse(instring, loc, doActions)

--- Finding #871 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 3886
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, exprtokens = e._parse(instring, loc, doActions)

--- Finding #872 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 3888
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: resultlist += exprtokens

--- Finding #873 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4702
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.expr._parse(instring, start, doActions, callPreParse=False)

--- Finding #874 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4703
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults([start, tokens, loc])

--- Finding #875 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4704
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens["locn_start"] = start

--- Finding #876 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4705
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens["value"] = tokens

--- Finding #877 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4706
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens["locn_end"] = loc

--- Finding #878 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4746
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.errmsg = "Found unwanted token, " + str(self.expr)

--- Finding #879 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4790
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self_expr_parse(instring, loc, doActions)

--- Finding #880 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4800
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tmptokens = self_expr_parse(instring, preloc, doActions)

--- Finding #881 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4802
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens += tmptokens

--- Finding #882 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4946
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: __optionalNotMatched = _NullToken()

--- Finding #883 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4959
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self_expr._parse(instring, loc, doActions, callPreParse=False)

--- Finding #884 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 4969
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = []

--- Finding #885 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 5418
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: retToks = tokenlist.copy()

--- Finding #886 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 5421
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ["".join(tokenlist._asStringList(self.joinString))], modal=self.modalResults

--- Finding #887 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 5524
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset("", i)

--- Finding #888 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 5527
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset(tok[1], i)

--- Finding #889 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 5544
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset(dictvalue, i)

--- Finding #890 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 5546
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset(dictvalue[0], i)

--- Finding #891 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 5726
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ``hex_integer = Word(hexnums).set_parse_action(token_map(int, 16))``,

--- Finding #892 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 5731
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: hex_ints = Word(hexnums)[1, ...].set_parse_action(token_map(int, 16))

--- Finding #893 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 5736
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: upperword = Word(alphas).set_parse_action(token_map(str.upper))

--- Finding #894 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 5741
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: wd = Word(alphas).set_parse_action(token_map(str.title))

--- Finding #895 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\core.py
Line: 5803
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenMap = token_map

--- Finding #896 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\helpers.py
Line: 159
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expr.add_parse_action(copy_token_to_repeater, callDuringTry=True)

--- Finding #897 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\helpers.py
Line: 184
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: matchTokens = _flatten(t.as_list())

--- Finding #898 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\helpers.py
Line: 187
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: theseTokens = _flatten(t.as_list())

--- Finding #899 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\helpers.py
Line: 188
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if theseTokens != matchTokens:

--- Finding #900 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\helpers.py
Line: 193
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: rep.set_parse_action(must_match_these_tokens, callDuringTry=True)

--- Finding #901 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\pyparsing\helpers.py
Line: 195
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expr.add_parse_action(copy_token_to_repeater, callDuringTry=True)

--- Finding #902 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\psutil\_pslinux.py
Line: 878
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = line.split()

--- Finding #903 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\psutil\_pslinux.py
Line: 880
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _, _, _, _, type_, _, inode = tokens[0:7]

--- Finding #904 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\psutil\_pslinux.py
Line: 899
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: path = tokens[-1] if len(tokens) == 8 else ''

--- Finding #905 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 346
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password: str | None = None

--- Finding #906 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 399
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.compressor = SevenZipCompressor(filters=filters, password=self.password)

--- Finding #907 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 442
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.decompressor = SevenZipDecompressor(self.coders, packsize, self.unpacksizes, self.crc, self.pas

--- Finding #908 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 909
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password: str | None = None

--- Finding #909 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 914
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def retrieve(cls, fp: BinaryIO, buffer: BytesIO, start_pos: int, password=None):

--- Finding #910 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 946
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: folder.password = password

--- Finding #911 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 974
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: folder.password = self.password

--- Finding #912 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 1033
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: header.password = password

--- Finding #913 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 1041
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: folder.password = self.password

--- Finding #914 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 1068
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.main_streams.packinfo.enable_digests = self.password is not None

--- Finding #915 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\cli.py
Line: 124
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: help="Password protected archive(you will be asked a password).",

--- Finding #916 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\cli.py
Line: 136
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: help="Password protected archive(you will be asked a password).",

--- Finding #917 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\cli.py
Line: 330
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: str | None = None

--- Finding #918 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\cli.py
Line: 333
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = getpass.getpass()

--- Finding #919 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\cli.py
Line: 338
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: a = py7zr.SevenZipFile(target, "r", password=password)

--- Finding #920 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\cli.py
Line: 420
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: str | None = None

--- Finding #921 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\cli.py
Line: 423
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = getpass.getpass()

--- Finding #922 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\cli.py
Line: 428
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: with py7zr.SevenZipFile(target, "w", password=password) as szf:

--- Finding #923 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\cli.py
Line: 439
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: with py7zr.SevenZipFile(mvf, "w", password=password) as szf:

--- Finding #924 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\compressor.py
Line: 119
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def __init__(self, password: str, blocksize: int | None = None) -> None:

--- Finding #925 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\compressor.py
Line: 124
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key = calculate_key(password.encode("utf-16LE"), self.cycles, self.salt, "sha256")

--- Finding #926 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\compressor.py
Line: 188
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def __init__(self, aes_properties: bytes, password: str, blocksize: int | None = None) -> None:

--- Finding #927 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\compressor.py
Line: 205
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key = calculate_key(password.encode("utf-16LE"), numcyclespower, salt, "sha256")

--- Finding #928 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\compressor.py
Line: 598
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: str | None = None,

--- Finding #929 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\compressor.py
Line: 763
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self, coder: dict[str, Any], unpacksize=None, password=None

--- Finding #930 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\compressor.py
Line: 808
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def __init__(self, filters=None, password=None, blocksize: int | None = None):

--- Finding #931 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\compressor.py
Line: 862
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def _set_alternate_compressors_coders(self, alt_filter, password=None):

--- Finding #932 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\compressor.py
Line: 868
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: compressor = algorithm_class_map[filter_id][0](password)

--- Finding #933 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\helpers.py
Line: 73
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ba = bytearray(salt + password + bytes(32))

--- Finding #934 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\helpers.py
Line: 79
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: m.update(salt + password + round.to_bytes(8, byteorder="little", signed=False))

--- Finding #935 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\helpers.py
Line: 89
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: key: bytes = bytes(bytearray(salt + password + bytes(32))[:32])

--- Finding #936 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\helpers.py
Line: 93
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: length = len(salt) + len(password)

--- Finding #937 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\helpers.py
Line: 104
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: buf.saltpassword[i] = c

--- Finding #938 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\helpers.py
Line: 119
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ba = bytearray(salt + password + bytes(32))

--- Finding #939 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\helpers.py
Line: 130
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: saltpassword = salt + password

--- Finding #940 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\helpers.py
Line: 137
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: [saltpassword + (s + i).to_bytes(8, byteorder="little", signed=False) for i in range(rounds)]

--- Finding #941 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\helpers.py
Line: 145
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: b"".join([saltpassword + (s + i).to_bytes(8, byteorder="little", signed=False) for i in range(rounds

--- Finding #942 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 367
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: str | None = None,

--- Finding #943 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 377
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password_protected = password is not None

--- Finding #944 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 471
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: header = Header.retrieve(self.fp, buffer, self.afterheader, password)  # type: ignore[arg-type]

--- Finding #945 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 484
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: folder.password = password

--- Finding #946 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 557
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password_protected = any(

--- Finding #947 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 655
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: parallel=(not self.password_protected and not self._filePassed),

--- Finding #948 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 662
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: parallel=(not self.password_protected and not self._filePassed),

--- Finding #949 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 700
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.header.password = password

--- Finding #950 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 717
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.header = Header.build_header(filters, password)

--- Finding #951 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 1202
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.fp, None, parallel=(not self.password_protected), skip_notarget=False

--- Finding #952 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 69
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._pending_tok: Optional[_Token] = None

--- Finding #953 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 132
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tok = self._make_token("PPHASH", "#", self._pos)

--- Finding #954 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 136
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if tok := self._match_token():

--- Finding #955 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 173
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if bucket := _fixed_tokens_by_first.get(text[pos]):

--- Finding #956 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 208
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tok = self._make_token(tok_type, value, pos)

--- Finding #957 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 226
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tok = _Token(tok_type, value, self._lineno, column)

--- Finding #958 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 358
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: toks = [self._make_token("PPPRAGMA", "pragma", pragma_pos)]

--- Finding #959 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 563
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: TOKEN = 0

--- Finding #960 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 645
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _fixed_tokens: List[_FixedToken] = [

--- Finding #961 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 647
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("LSHIFTEQUAL", "<<="),

--- Finding #962 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 648
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("RSHIFTEQUAL", ">>="),

--- Finding #963 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 656
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("LE", "<="),

--- Finding #964 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 657
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("GE", ">="),

--- Finding #965 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 658
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("EQ", "=="),

--- Finding #966 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 659
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("NE", "!="),

--- Finding #967 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 660
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("TIMESEQUAL", "*="),

--- Finding #968 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 661
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("DIVEQUAL", "/="),

--- Finding #969 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 662
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("MODEQUAL", "%="),

--- Finding #970 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 663
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("PLUSEQUAL", "+="),

--- Finding #971 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 664
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("MINUSEQUAL", "-="),

--- Finding #972 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 665
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("ANDEQUAL", "&="),

--- Finding #973 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 666
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("OREQUAL", "|="),

--- Finding #974 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 667
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("XOREQUAL", "^="),

--- Finding #975 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 668
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _FixedToken("EQUALS", "="),

--- Finding #976 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_lexer.py
Line: 699
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _fixed_tokens_by_first: Dict[str, List[_FixedToken]] = {}

--- Finding #977 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 88
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokens: _TokenStream = _TokenStream(self.clex)

--- Finding #978 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 107
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokens = _TokenStream(self.clex)

--- Finding #979 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 446
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if token == "struct":

--- Finding #980 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 454
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def _peek(self, k: int = 1) -> Optional[_Token]:

--- Finding #981 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 464
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tok = self._tokens.next()

--- Finding #982 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 477
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if tok is not None and tok.type == token_type:

--- Finding #983 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 483
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if tok.type != token_type:

--- Finding #984 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 496
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def _starts_declaration(self, tok: Optional[_Token] = None) -> bool:

--- Finding #985 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 502
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def _starts_expression(self, tok: Optional[_Token] = None) -> bool:

--- Finding #986 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 2311
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._buffer: List[Optional[_Token]] = []

--- Finding #987 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 2314
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def peek(self, k: int = 1) -> Optional[_Token]:

--- Finding #988 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 2318
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: k=1 returns the immediate next token.

--- Finding #989 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 2319
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: k=2 returns the token after that.

--- Finding #990 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pycparser\c_parser.py
Line: 2346
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tok = self._lexer.token()

--- Finding #991 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\networks.py
Line: 267
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: str | None = None,

--- Finding #992 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\networks.py
Line: 293
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=password,

--- Finding #993 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\networks.py
Line: 448
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: str | None = None,

--- Finding #994 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\networks.py
Line: 479
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=password,

--- Finding #995 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1533
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: SecretType = TypeVar('SecretType', covariant=True)

--- Finding #996 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1538
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self._secret_value: SecretType = secret_value

--- Finding #997 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1549
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: return isinstance(other, self.__class__) and self.get_secret_value() == other.get_secret_value()

--- Finding #998 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1583
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: SecretBool = Secret[bool]

--- Finding #999 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1588
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: m = Model(secret_bool=True)

--- Finding #1000 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1613
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: m = Model(secret_date=date(2022, 1, 1))

--- Finding #1001 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1634
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: SecretPosInt = Secret[Annotated[int, Field(gt=0, strict=True)]]

--- Finding #1002 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1703
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: value = value.get_secret_value()

--- Finding #1003 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1758
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: format='password',

--- Finding #1004 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1785
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: lax_schema=get_secret_schema(strict=False),

--- Finding #1005 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1786
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: strict_schema=get_secret_schema(strict=True),

--- Finding #1006 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1814
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: user = User(username='scolvin', password='password1')

--- Finding #1007 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1837
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: @field_serializer('password', 'password_bytes', when_used='json')

--- Finding #1008 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1841
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: model = Model(password='IAmSensitive', password_bytes=b'IAmSensitiveBytes')

--- Finding #1009 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\types.py
Line: 1882
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: user = User(username='scolvin', password=b'password1')

--- Finding #1010 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 36
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: _secrets_dir: Optional[StrPath] = None,

--- Finding #1011 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 46
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: _secrets_dir=_secrets_dir,

--- Finding #1012 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 56
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: _secrets_dir: Optional[StrPath] = None,

--- Finding #1013 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 70
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: file_secret_settings = SecretsSettingsSource(secrets_dir=_secrets_dir or self.__config__.secrets_dir

--- Finding #1014 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 73
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: init_settings=init_settings, env_settings=env_settings, file_secret_settings=file_secret_settings

--- Finding #1015 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 87
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secrets_dir: Optional[StrPath] = None

--- Finding #1016 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 276
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: __slots__ = ('secrets_dir',)

--- Finding #1017 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 279
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self.secrets_dir: Optional[StrPath] = secrets_dir

--- Finding #1018 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 285
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secrets: Dict[str, Optional[str]] = {}

--- Finding #1019 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 290
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secrets_path = Path(self.secrets_dir).expanduser()

--- Finding #1020 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 301
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: path = find_case_path(secrets_path, env_name, settings.__config__.case_sensitive)

--- Finding #1021 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 307
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret_value = path.read_text().strip()

--- Finding #1022 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 310
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret_value = settings.__config__.parse_env_var(field.name, secret_value)

--- Finding #1023 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 314
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secrets[field.alias] = secret_value

--- Finding #1024 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\env_settings.py
Line: 323
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: return f'SecretsSettingsSource(secrets_dir={self.secrets_dir!r})'

--- Finding #1025 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\networks.py
Line: 107
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: _user_info_regex = r'(?:(?P<user>[^\s:/]*)(?::(?P<password>[^\s/]*))?@)?'

--- Finding #1026 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\networks.py
Line: 181
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: __slots__ = ('scheme', 'user', 'password', 'host', 'tld', 'host_type', 'port', 'path', 'query', 'fra

--- Finding #1027 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\networks.py
Line: 193
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: Optional[str] = None,

--- Finding #1028 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\networks.py
Line: 205
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password

--- Finding #1029 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\networks.py
Line: 220
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: Optional[str] = None,

--- Finding #1030 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\networks.py
Line: 231
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=password,

--- Finding #1031 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\networks.py
Line: 244
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: url += ':' + password

--- Finding #1032 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\networks.py
Line: 300
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=parts['password'],

--- Finding #1033 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\networks.py
Line: 462
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=parts['password'],

--- Finding #1034 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\networks.py
Line: 476
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=parts['password'],

--- Finding #1035 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\types.py
Line: 862
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: return isinstance(other, self.__class__) and self.get_secret_value() == other.get_secret_value()

--- Finding #1036 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\types.py
Line: 885
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: format='password',

--- Finding #1037 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\types.py
Line: 903
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self._secret_value = value

--- Finding #1038 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\types.py
Line: 929
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: format='password',

--- Finding #1039 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\types.py
Line: 947
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self._secret_value = value

--- Finding #1040 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generics.py
Line: 412
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = _generic_recursion_cache.set(previously_seen_type_refs)

--- Finding #1041 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generics.py
Line: 414
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = None

--- Finding #1042 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\cmdline.py
Line: 548
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: help='Add a filter to the token stream.  (Query names with -L.) '

--- Finding #1043 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 253
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens(self, text, unfiltered=False):

--- Finding #1044 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 536
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: itokens = []

--- Finding #1045 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 541
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: processed[tmp_state] = itokens

--- Finding #1046 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 559
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = processed[state] = []

--- Finding #1047 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 585
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = cls._process_token(tdef[1])

--- Finding #1048 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 596
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def process_tokendef(cls, name, tokendefs=None):

--- Finding #1049 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 598
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: processed = cls._all_tokens[name] = {}

--- Finding #1050 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 599
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokendefs = tokendefs or cls.tokens[name]

--- Finding #1051 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 616
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {}

--- Finding #1052 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 619
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: toks = c.__dict__.get('tokens', {})

--- Finding #1053 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 622
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: curitems = tokens.get(state)

--- Finding #1054 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 628
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens[state] = items

--- Finding #1055 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 656
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: cls._all_tokens = {}

--- Finding #1056 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 662
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: cls._tokens = cls.process_tokendef('', cls.get_tokendefs())

--- Finding #1057 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 700
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {}

--- Finding #1058 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 702
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text, stack=('root',)):

--- Finding #1059 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 709
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokendefs = self._tokens

--- Finding #1060 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 711
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs[statestack[-1]]

--- Finding #1061 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 745
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs[statestack[-1]]

--- Finding #1062 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 754
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs['root']

--- Finding #1063 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 784
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text=None, context=None):

--- Finding #1064 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 789
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokendefs = self._tokens

--- Finding #1065 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 792
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs['root']

--- Finding #1066 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 795
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs[ctx.stack[-1]]

--- Finding #1067 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 809
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs[ctx.stack[-1]]

--- Finding #1068 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 832
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs[ctx.stack[-1]]

--- Finding #1069 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 841
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statetokens = tokendefs['root']

--- Finding #1070 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 867
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: index, itokens = next(insertions)

--- Finding #1071 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 893
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: index, itokens = next(insertions)

--- Finding #1072 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 909
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: index, itokens = next(insertions)

--- Finding #1073 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 943
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text, stack=('root',)):

--- Finding #1074 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\style.py
Line: 64
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: obj.styles[token] = ''

--- Finding #1075 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\style.py
Line: 87
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ndef = _styles.get(token.parent, None)

--- Finding #1076 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\style.py
Line: 88
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: styledefs = obj.styles.get(token, '').split()

--- Finding #1077 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\style.py
Line: 92
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ndef = _styles[Token][:]

--- Finding #1078 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\style.py
Line: 95
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _styles[token] = ndef

--- Finding #1079 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\style.py
Line: 127
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: t = cls._styles[token]

--- Finding #1080 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 37
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: new = _TokenType(self + (val,))

--- Finding #1081 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 55
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Token = _TokenType()

--- Finding #1082 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 58
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Text = Token.Text

--- Finding #1083 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 60
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Escape = Token.Escape

--- Finding #1084 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 61
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Error = Token.Error

--- Finding #1085 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 63
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Other = Token.Other

--- Finding #1086 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 66
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Keyword = Token.Keyword

--- Finding #1087 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 67
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Name = Token.Name

--- Finding #1088 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 68
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Literal = Token.Literal

--- Finding #1089 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 71
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Punctuation = Token.Punctuation

--- Finding #1090 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 72
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Operator = Token.Operator

--- Finding #1091 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 73
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Comment = Token.Comment

--- Finding #1092 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 76
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Generic = Token.Generic

--- Finding #1093 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 80
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Token.Token = Token

--- Finding #1094 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 81
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Token.String = String

--- Finding #1095 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 82
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Token.Number = Number

--- Finding #1096 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\token.py
Line: 114
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: node = Token

--- Finding #1097 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\__init__.py
Line: 52
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def format(tokens, formatter, outfile=None):  # pylint: disable=redefined-builtin

--- Finding #1098 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\filters\__init__.py
Line: 725
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokentype=Name.Function,

--- Finding #1099 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\filters\__init__.py
Line: 745
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokentype = options.get('tokentype')

--- Finding #1100 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\filters\__init__.py
Line: 747
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.tokentype = string_to_tokentype(tokentype)

--- Finding #1101 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\filters\__init__.py
Line: 749
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.tokentype = Name.Function

--- Finding #1102 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\filters\__init__.py
Line: 777
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.exception = options.get('excclass', ErrorToken)

--- Finding #1103 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\filters\__init__.py
Line: 837
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.wstt = get_bool_opt(options, 'wstokentype', True)

--- Finding #1104 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\html.py
Line: 437
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.debug_token_types = get_bool_opt(options, 'debug_token_types', False)

--- Finding #1105 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\html.py
Line: 495
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: t2c = self.ttype2class = {Token: ''}

--- Finding #1106 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\html.py
Line: 532
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_token_style_defs(self, arg=None):

--- Finding #1107 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\html.py
Line: 854
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: title = ' title="{}"'.format('.'.join(ttype)) if self.debug_token_types else ''

--- Finding #1108 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\html.py
Line: 974
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: source = self._format_lines(tokensource)

--- Finding #1109 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\latex.py
Line: 280
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: t2n = self.ttype2name = {Token: ''}

--- Finding #1110 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\latex.py
Line: 503
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: """ Find escape tokens within text, give token=None otherwise """

--- Finding #1111 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\other.py
Line: 16
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: __all__ = ['NullFormatter', 'RawTokenFormatter', 'TestcaseFormatter']

--- Finding #1112 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\other.py
Line: 56
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: name = 'Raw tokens'

--- Finding #1113 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\other.py
Line: 57
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: aliases = ['raw', 'tokens']

--- Finding #1114 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\other.py
Line: 121
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = [

--- Finding #1115 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\other.py
Line: 125
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: assert list(lexer.get_tokens(fragment)) == tokens

--- Finding #1116 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\pangomarkup.py
Line: 59
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.styles[token] = (start, end)

--- Finding #1117 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\rtf.py
Line: 282
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokensource = self._split_tokens_on_newlines(tokensource)

--- Finding #1118 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\rtf.py
Line: 287
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = [] # for copying the token source generator

--- Finding #1119 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\rtf.py
Line: 296
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokensource = tokens

--- Finding #1120 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\rtf.py
Line: 315
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: style = self.style.style_for_token(ttype)

--- Finding #1121 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\svg.py
Line: 173
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: otokentype = tokentype

--- Finding #1122 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\svg.py
Line: 175
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokentype = tokentype.parent

--- Finding #1123 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\svg.py
Line: 176
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: value = self.style.style_for_token(tokentype)

--- Finding #1124 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\svg.py
Line: 184
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._stylecache[otokentype] = result

--- Finding #1125 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\actionscript.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1126 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\actionscript.py
Line: 135
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1127 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\actionscript.py
Line: 215
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1128 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ada.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1129 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\algebra.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1130 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\algebra.py
Line: 176
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1131 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\algebra.py
Line: 208
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1132 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\algebra.py
Line: 279
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1133 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ambient.py
Line: 37
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1134 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\amdgpu.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1135 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ampl.py
Line: 28
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1136 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\apdlexer.py
Line: 558
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1137 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\apl.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1138 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\archetype.py
Line: 30
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1139 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\archetype.py
Line: 146
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1140 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\archetype.py
Line: 194
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1141 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\archetype.py
Line: 260
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1142 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\arrow.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1143 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\arturo.py
Line: 74
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1144 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asc.py
Line: 38
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1145 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asm.py
Line: 44
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1146 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asm.py
Line: 175
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = _objdump_lexer_tokens(GasLexer)

--- Finding #1147 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asm.py
Line: 263
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1148 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asm.py
Line: 375
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1149 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asm.py
Line: 521
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1150 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asm.py
Line: 664
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1151 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asm.py
Line: 764
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1152 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asm.py
Line: 827
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = _objdump_lexer_tokens(NasmLexer)

--- Finding #1153 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asm.py
Line: 863
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1154 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asm.py
Line: 930
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1155 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asm.py
Line: 1005
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1156 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\asn1.py
Line: 131
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1157 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\automation.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1158 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\automation.py
Line: 315
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1159 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\bare.py
Line: 50
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1160 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\basic.py
Line: 44
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1161 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\basic.py
Line: 128
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1162 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\basic.py
Line: 213
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1163 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\basic.py
Line: 329
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1164 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\basic.py
Line: 420
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1165 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\basic.py
Line: 508
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1166 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\basic.py
Line: 602
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1167 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\bdd.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1168 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\berry.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1169 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\bibtex.py
Line: 55
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1170 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\bibtex.py
Line: 128
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1171 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\blueprint.py
Line: 41
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1172 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\boa.py
Line: 80
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1173 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\bqn.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1174 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\business.py
Line: 45
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1175 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\business.py
Line: 235
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1176 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\business.py
Line: 255
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1177 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\business.py
Line: 472
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1178 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\business.py
Line: 535
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1179 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\business.py
Line: 579
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1180 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\capnproto.py
Line: 27
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1181 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\carbon.py
Line: 32
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1182 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\cddl.py
Line: 105
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1183 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\chapel.py
Line: 61
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1184 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\clean.py
Line: 47
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1185 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\codeql.py
Line: 32
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1186 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\comal.py
Line: 39
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1187 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 42
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1188 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 94
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1189 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 126
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1190 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 168
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1191 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 212
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1192 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 304
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1193 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 364
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1194 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 427
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1195 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 562
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1196 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 596
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1197 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 642
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1198 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 675
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1199 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 790
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1200 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 881
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1201 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 928
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1202 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 970
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1203 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 1038
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1204 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 1081
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1205 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 1141
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1206 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 1297
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1207 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 1381
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1208 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\configs.py
Line: 1424
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1209 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\console.py
Line: 30
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1210 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\console.py
Line: 56
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1211 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\cplint.py
Line: 30
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1212 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\crystal.py
Line: 59
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: yield from self.get_tokens_unprocessed(context=ctx)

--- Finding #1213 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\crystal.py
Line: 160
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1214 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\csound.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1215 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\csound.py
Line: 146
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1216 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\csound.py
Line: 219
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: type_annotation_token = Keyword.Type

--- Finding #1217 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\csound.py
Line: 227
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: type_annotation_token = Name

--- Finding #1218 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\csound.py
Line: 239
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1219 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\csound.py
Line: 428
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1220 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\css.py
Line: 183
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1221 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\css.py
Line: 296
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: common_sass_tokens = {

--- Finding #1222 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\css.py
Line: 460
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1223 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\css.py
Line: 523
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens[group] = copy.copy(common)

--- Finding #1224 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\css.py
Line: 541
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1225 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\css.py
Line: 575
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens[group] = copy.copy(common)

--- Finding #1226 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\css.py
Line: 592
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1227 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_cpp.py
Line: 56
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1228 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_cpp.py
Line: 255
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text, stack=('root',)):

--- Finding #1229 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_cpp.py
Line: 260
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Type

--- Finding #1230 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_cpp.py
Line: 262
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Type

--- Finding #1231 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_cpp.py
Line: 264
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Type

--- Finding #1232 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_cpp.py
Line: 266
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Type

--- Finding #1233 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_cpp.py
Line: 301
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1234 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_cpp.py
Line: 356
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1235 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1236 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 77
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1237 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 105
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1238 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 157
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1239 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 190
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1240 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 306
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text, stack=('root',)):

--- Finding #1241 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 310
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Type

--- Finding #1242 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 312
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Type

--- Finding #1243 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 314
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Builtin

--- Finding #1244 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 316
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Pseudo

--- Finding #1245 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 318
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Reserved

--- Finding #1246 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 320
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Function

--- Finding #1247 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 335
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1248 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 400
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1249 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 524
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text, stack=('root',)):

--- Finding #1250 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 552
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1251 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 583
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1252 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 679
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1253 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\d.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1254 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\d.py
Line: 198
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1255 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dalvik.py
Line: 32
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1256 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\data.py
Line: 65
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def save_indent(token_class, start=False):

--- Finding #1257 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\data.py
Line: 87
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def set_indent(token_class, implicit=False):

--- Finding #1258 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\data.py
Line: 167
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1259 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\data.py
Line: 430
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text=None, context=None):

--- Finding #1260 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dax.py
Line: 30
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1261 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\devicetree.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1262 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\diff.py
Line: 32
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1263 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\diff.py
Line: 73
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1264 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\diff.py
Line: 144
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1265 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dns.py
Line: 45
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1266 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 71
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {}

--- Finding #1267 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 72
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_variants = True

--- Finding #1268 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 75
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens[levelname] = {

--- Finding #1269 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 166
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: level = get_choice_opt(options, 'unicodelevel', list(self.tokens), 'basic')

--- Finding #1270 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 169
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokens = self.__class__.process_tokendef(level)

--- Finding #1271 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 171
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokens = self._all_tokens[level]

--- Finding #1272 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 220
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {}

--- Finding #1273 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 221
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_variants = True

--- Finding #1274 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 224
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens[levelname] = {

--- Finding #1275 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 332
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: level = get_choice_opt(options, 'unicodelevel', list(self.tokens),

--- Finding #1276 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 336
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokens = self.__class__.process_tokendef(level)

--- Finding #1277 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 338
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokens = self._all_tokens[level]

--- Finding #1278 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 365
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1279 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 440
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1280 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 546
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1281 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 656
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1282 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 824
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {}

--- Finding #1283 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 826
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1284 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1285 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 95
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1286 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 203
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1287 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 360
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1288 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 452
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1289 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 512
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1290 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 561
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1291 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 600
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1292 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 663
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1293 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 748
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1294 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 827
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1295 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 918
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1296 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dsls.py
Line: 968
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text=None, context=None):

--- Finding #1297 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dylan.py
Line: 111
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1298 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dylan.py
Line: 226
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1299 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ecl.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1300 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\eiffel.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1301 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\elm.py
Line: 45
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1302 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\elpi.py
Line: 44
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1303 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\email.py
Line: 44
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1304 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\erlang.py
Line: 89
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1305 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\erlang.py
Line: 202
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def gen_elixir_sigstr_rules(term, term_class, token, interpol=True):

--- Finding #1306 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\erlang.py
Line: 299
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String.Other

--- Finding #1307 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\erlang.py
Line: 331
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: gen_elixir_sigstr_rules(rterm, rterm_class, token, interpol=False)

--- Finding #1308 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\erlang.py
Line: 350
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1309 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\erlang.py
Line: 522
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Generic.Error if in_error else Generic.Output

--- Finding #1310 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\esoteric.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1311 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\esoteric.py
Line: 88
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1312 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\esoteric.py
Line: 116
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1313 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\esoteric.py
Line: 190
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1314 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\esoteric.py
Line: 248
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1315 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\esoteric.py
Line: 279
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1316 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ezhil.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1317 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\factor.py
Line: 192
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1318 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\fantom.py
Line: 45
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1319 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\felix.py
Line: 97
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1320 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\fift.py
Line: 28
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1321 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\floscript.py
Line: 42
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1322 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\forth.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1323 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\fortran.py
Line: 39
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1324 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\fortran.py
Line: 193
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1325 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\foxpro.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1326 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\freefem.py
Line: 874
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text, stack=('root',)):

--- Finding #1327 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\func.py
Line: 35
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1328 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\futhark.py
Line: 50
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1329 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\gcodelexer.py
Line: 27
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1330 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\gdscript.py
Line: 50
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1331 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\gleam.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1332 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\go.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1333 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\grammar_notation.py
Line: 51
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1334 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\grammar_notation.py
Line: 85
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1335 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\grammar_notation.py
Line: 143
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1336 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\grammar_notation.py
Line: 234
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1337 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graph.py
Line: 35
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1338 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphics.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1339 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphics.py
Line: 162
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1340 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphics.py
Line: 322
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1341 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphics.py
Line: 413
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1342 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphics.py
Line: 510
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Function

--- Finding #1343 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphics.py
Line: 512
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Variable

--- Finding #1344 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphics.py
Line: 538
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1345 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphics.py
Line: 697
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1346 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphql.py
Line: 67
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1347 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphviz.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1348 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\gsql.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1349 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\hare.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1350 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 43
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1351 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 168
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1352 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 209
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1353 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 312
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1354 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 382
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1355 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 710
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenType = Name.Attribute

--- Finding #1356 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 711
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenTypeDef = Name.Class

--- Finding #1357 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 712
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenConstructor = Generic.Emph

--- Finding #1358 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 715
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1359 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haxe.py
Line: 84
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1360 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haxe.py
Line: 913
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1361 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\hdl.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1362 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\hdl.py
Line: 161
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1363 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\hdl.py
Line: 385
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1364 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\hexdump.py
Line: 44
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1365 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\html.py
Line: 42
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1366 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\html.py
Line: 121
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1367 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\html.py
Line: 211
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1368 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\html.py
Line: 299
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1369 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\html.py
Line: 408
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1370 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\html.py
Line: 518
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1371 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\html.py
Line: 622
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1372 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\html.py
Line: 642
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1373 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\idl.py
Line: 250
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1374 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\igor.py
Line: 414
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1375 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\inferno.py
Line: 35
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1376 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\installers.py
Line: 35
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1377 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\installers.py
Line: 162
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1378 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\installers.py
Line: 232
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1379 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\installers.py
Line: 257
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1380 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\installers.py
Line: 303
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1381 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 45
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1382 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 422
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: 'objects', 'off', 'on', 'symbols', 'tokens', 'verbs'), suffix=r'\b'),

--- Finding #1383 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 508
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: objectloop_token_count = -1

--- Finding #1384 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 509
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: previous_token = None

--- Finding #1385 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 512
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if previous_token is Name.Variable and value == 'in':

--- Finding #1386 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 513
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: objectloop_queue = [[index, token, value]]

--- Finding #1387 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 514
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: objectloop_token_count = 2

--- Finding #1388 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 517
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: objectloop_token_count -= 1

--- Finding #1389 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 520
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if objectloop_token_count == 0:

--- Finding #1390 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 525
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: objectloop_token_count = -1

--- Finding #1391 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 528
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: previous_token = token

--- Finding #1392 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 565
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {}

--- Finding #1393 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 566
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_variants = ['+i6t-not-inline', '+i6t-inline', '+i6t-use-option']

--- Finding #1394 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 569
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens[level] = {

--- Finding #1395 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 728
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if token == 'root':

--- Finding #1396 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 730
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens[level][token] = list(Inform6Lexer.tokens[token])

--- Finding #1397 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 732
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens[level][token][:0] = [include('+i6t'), include(level)]

--- Finding #1398 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 737
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokens = self.__class__.process_tokendef(level)

--- Finding #1399 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 739
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokens = self._all_tokens[level]

--- Finding #1400 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 753
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text, stack=('+i6t-root',)):

--- Finding #1401 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 786
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String.Double if double else String.Single

--- Finding #1402 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 830
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String.Double if double else String.Single

--- Finding #1403 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 851
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = (String.Double if terminator == r'"' else

--- Finding #1404 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 855
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: host_token = String.Double if host_double else String.Single

--- Finding #1405 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 871
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1406 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\int_fiction.py
Line: 1355
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Comment

--- Finding #1407 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\iolang.py
Line: 28
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1408 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\j.py
Line: 32
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1409 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 48
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1410 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 156
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1411 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 192
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1412 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 325
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1413 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 438
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1414 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 553
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1415 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 809
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1416 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 1033
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1417 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 1140
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1418 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 1261
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1419 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 1478
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1420 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jmespath.py
Line: 28
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1421 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jslt.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1422 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\json5.py
Line: 42
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1423 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jsonnet.py
Line: 17
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: jsonnet_token = r'[^\W\d]\w*'

--- Finding #1424 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jsonnet.py
Line: 18
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: jsonnet_function_token = jsonnet_token + r'(?=\()'

--- Finding #1425 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jsonnet.py
Line: 44
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1426 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jsonnet.py
Line: 122
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (fr'(?={jsonnet_token})', Text, 'field_name'),

--- Finding #1427 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jsx.py
Line: 73
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1428 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jsx.py
Line: 95
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1429 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\julia.py
Line: 39
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1430 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 40
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1431 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 210
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1432 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 462
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1433 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 559
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1434 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 633
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1435 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 895
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1436 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 975
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1437 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 1029
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1438 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 1121
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1439 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 1260
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1440 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 1325
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1441 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 1389
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1442 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 1509
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1443 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 1765
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1444 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\kuin.py
Line: 28
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1445 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\kusto.py
Line: 54
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1446 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ldap.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1447 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ldap.py
Line: 126
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1448 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lean.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1449 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lean.py
Line: 191
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1450 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lilypond.py
Line: 80
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Token.Name.Builtin.SchemeFunction

--- Finding #1451 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lilypond.py
Line: 82
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Token.Name.Builtin.SchemeBuiltin

--- Finding #1452 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lilypond.py
Line: 85
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1453 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lilypond.py
Line: 125
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(pitches, suffix=r"=?[',]*!?\??" + NAME_END_RE), Token.Pitch),

--- Finding #1454 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 50
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_end = r'''

--- Finding #1455 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 178
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_type = Number.Float # includes [+-](inf|nan).0

--- Finding #1456 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 180
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_type = Number.Integer

--- Finding #1457 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 196
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1458 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 359
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1459 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 527
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1460 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 1401
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1461 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 1608
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1462 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2224
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1463 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2366
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1464 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2393
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = RegexLexer.get_tokens_unprocessed(self, text)

--- Finding #1465 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2394
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = self._process_symbols(tokens)

--- Finding #1466 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2395
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = self._process_declarations(tokens)

--- Finding #1467 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2406
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if opening_paren and token == Keyword and value in self.DECLARATIONS:

--- Finding #1468 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2409
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: opening_paren = value == '(' and token == Punctuation

--- Finding #1469 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2415
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = self.MAPPINGS.get(value, Name.Function)

--- Finding #1470 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2416
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: elif token == Literal and value in self.BUILTINS_ANYWHERE:

--- Finding #1471 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2417
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Builtin

--- Finding #1472 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2418
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: opening_paren = value == '(' and token == Punctuation

--- Finding #1473 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2429
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Type if token == Literal else token

--- Finding #1474 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2432
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if prev_was_colon and token == Literal:

--- Finding #1475 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2433
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Type

--- Finding #1476 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2436
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: prev_was_colon = token == Literal and value == ':'

--- Finding #1477 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2438
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Namespace if token == Literal else token

--- Finding #1478 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2441
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Function if token == Literal else token

--- Finding #1479 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2447
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if value == '{' and token == Literal:

--- Finding #1480 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2454
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Function if token == Literal else token

--- Finding #1481 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2461
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if token == Literal and value == '}':

--- Finding #1482 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2465
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Variable if value.istitle() else Keyword.Type

--- Finding #1483 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2497
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1484 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2654
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1485 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 2795
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1486 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 3047
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token_end = r'(?=\s|#|[)\]]|$)'

--- Finding #1487 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 3069
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1488 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 3124
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(constants, suffix=_token_end), Keyword.Constants),

--- Finding #1489 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 3130
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(builtin_variables, suffix=_token_end),

--- Finding #1490 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 3133
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(special_forms, prefix=r'(?<=\()', suffix=_token_end),

--- Finding #1491 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 3136
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(builtin_macros, prefix=r'(?<=\()', suffix=_token_end),

--- Finding #1492 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\lisp.py
Line: 3139
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(builtin_functions, prefix=r'(?<=\()', suffix=_token_end),

--- Finding #1493 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\macaulay2.py
Line: 1818
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1494 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\make.py
Line: 81
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1495 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\make.py
Line: 142
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1496 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\maple.py
Line: 259
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: yield from self.get_tokens_unprocessed(context=ctx)

--- Finding #1497 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\maple.py
Line: 265
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1498 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 43
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1499 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 79
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1500 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 178
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1501 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 288
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1502 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 349
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1503 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 405
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1504 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 446
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1505 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 541
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1506 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 635
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1507 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 698
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (_inline(r'=', r'='), String), # TODO token

--- Finding #1508 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 803
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1509 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 953
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: yield from self.get_tokens_unprocessed(attr_content, stack=['root', 'attr'])

--- Finding #1510 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 956
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: yield from self.get_tokens_unprocessed(attr, stack=['root', 'attr'])

--- Finding #1511 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 989
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: yield from self.get_tokens_unprocessed(attr_content, stack=['root', 'attr'])

--- Finding #1512 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 993
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: yield from self.get_tokens_unprocessed(attr, stack=['root', 'attr'])

--- Finding #1513 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 1111
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1514 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\matlab.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1515 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\matlab.py
Line: 2778
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = (0, Generic.Traceback, line)

--- Finding #1516 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\matlab.py
Line: 3147
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1517 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\matlab.py
Line: 3240
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1518 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\maxima.py
Line: 46
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1519 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\meson.py
Line: 37
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1520 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\mime.py
Line: 185
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1521 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\minecraft.py
Line: 40
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1522 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\minecraft.py
Line: 117
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1523 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\minecraft.py
Line: 332
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1524 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\mips.py
Line: 107
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1525 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 77
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Error

--- Finding #1526 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 79
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Namespace

--- Finding #1527 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 85
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Error

--- Finding #1528 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 87
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Error

--- Finding #1529 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 89
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name

--- Finding #1530 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 95
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Reserved

--- Finding #1531 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 97
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Punctuation

--- Finding #1532 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 99
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name

--- Finding #1533 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 102
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1534 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 389
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1535 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 476
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1536 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 803
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1537 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ml.py
Line: 900
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1538 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modeling.py
Line: 38
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1539 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modeling.py
Line: 150
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1540 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modeling.py
Line: 226
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1541 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modeling.py
Line: 295
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1542 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 168
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1543 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1456
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if not self.dialect_set_by_tag and token == Comment.Special:

--- Finding #1544 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1467
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Reserved

--- Finding #1545 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1472
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Builtin

--- Finding #1546 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1477
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Builtin.Pseudo

--- Finding #1547 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1483
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Namespace

--- Finding #1548 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1485
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Builtin.Pseudo

--- Finding #1549 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1490
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Namespace

--- Finding #1550 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1493
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Class

--- Finding #1551 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1496
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Function

--- Finding #1552 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1499
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Variable

--- Finding #1553 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1502
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Constant

--- Finding #1554 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1509
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Error

--- Finding #1555 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1514
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Error

--- Finding #1556 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1517
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Error

--- Finding #1557 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1520
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Error

--- Finding #1558 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1527
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Error

--- Finding #1559 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1533
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Error

--- Finding #1560 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1538
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Comment.Multiline

--- Finding #1561 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 1544
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Error

--- Finding #1562 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\mojo.py
Line: 100
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1563 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\monte.py
Line: 88
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1564 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\mosel.py
Line: 401
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1565 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ncl.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1566 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\nimrod.py
Line: 70
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1567 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\nit.py
Line: 28
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1568 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\nix.py
Line: 41
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1569 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\numbair.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1570 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\oberon.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1571 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\objective.py
Line: 47
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1572 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\objective.py
Line: 178
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text, stack=('root',)):

--- Finding #1573 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\objective.py
Line: 187
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Builtin.Pseudo

--- Finding #1574 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\objective.py
Line: 233
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1575 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\objective.py
Line: 295
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1576 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\objective.py
Line: 511
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Builtin.Pseudo

--- Finding #1577 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ooc.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1578 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\openscad.py
Line: 27
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1579 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\parasail.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1580 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\parsers.py
Line: 49
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1581 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\parsers.py
Line: 143
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1582 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\parsers.py
Line: 334
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _TOKEN_REF = r'[A-Z]\w*'

--- Finding #1583 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\parsers.py
Line: 339
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1584 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\parsers.py
Line: 436
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (r'(' + _TOKEN_REF + r')(\s*)(=)?(\s*)(' + _STRING_LITERAL

--- Finding #1585 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\parsers.py
Line: 674
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1586 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\parsers.py
Line: 764
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1587 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 428
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: next_token_is_function = False

--- Finding #1588 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 429
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: next_token_is_property = False

--- Finding #1589 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 435
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Error

--- Finding #1590 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 439
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Whitespace

--- Finding #1591 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 442
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Comment.Preproc

--- Finding #1592 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 444
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Comment.Multiline

--- Finding #1593 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 446
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Comment.Single

--- Finding #1594 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 448
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Operator

--- Finding #1595 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 450
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Operator

--- Finding #1596 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 455
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Punctuation

--- Finding #1597 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 457
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: next_token_is_function = False

--- Finding #1598 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 473
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Builtin.Pseudo

--- Finding #1599 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 475
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword

--- Finding #1600 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 482
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: next_token_is_function = True

--- Finding #1601 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 498
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: next_token_is_property = True

--- Finding #1602 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 503
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: next_token_is_function = True

--- Finding #1603 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 509
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Pseudo

--- Finding #1604 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 514
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Pseudo

--- Finding #1605 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 515
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: next_token_is_function = True

--- Finding #1606 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 524
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Class

--- Finding #1607 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 527
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Function

--- Finding #1608 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 528
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: next_token_is_function = False

--- Finding #1609 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 535
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Property

--- Finding #1610 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 536
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: next_token_is_property = False

--- Finding #1611 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 540
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Label

--- Finding #1612 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 544
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Label

--- Finding #1613 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 546
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Type

--- Finding #1614 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 548
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Type

--- Finding #1615 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 550
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Pseudo

--- Finding #1616 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 554
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Builtin

--- Finding #1617 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 556
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name

--- Finding #1618 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 558
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String

--- Finding #1619 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 561
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String

--- Finding #1620 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 564
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String.Char

--- Finding #1621 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 566
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Number.Hex

--- Finding #1622 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 568
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Number.Integer

--- Finding #1623 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 570
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Number.Float

--- Finding #1624 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 580
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String.Escape

--- Finding #1625 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 582
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String

--- Finding #1626 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 585
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String

--- Finding #1627 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 591
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String.Escape

--- Finding #1628 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 593
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String

--- Finding #1629 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 596
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String

--- Finding #1630 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 602
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Whitespace

--- Finding #1631 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 604
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword

--- Finding #1632 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 608
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Comment.Preproc

--- Finding #1633 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 610
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Comment.Multiline

--- Finding #1634 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 612
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Comment.Single

--- Finding #1635 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 614
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = String

--- Finding #1636 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 617
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Label

--- Finding #1637 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 621
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword

--- Finding #1638 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 623
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Builtin

--- Finding #1639 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 625
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name

--- Finding #1640 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 627
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Operator

--- Finding #1641 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 629
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Punctuation

--- Finding #1642 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 631
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Number.Hex

--- Finding #1643 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 633
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Number.Integer

--- Finding #1644 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pascal.py
Line: 635
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Number.Float

--- Finding #1645 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pawn.py
Line: 35
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1646 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pawn.py
Line: 123
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Keyword.Type

--- Finding #1647 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pawn.py
Line: 125
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Name.Builtin

--- Finding #1648 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pawn.py
Line: 146
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1649 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pddl.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1650 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\perl.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1651 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\perl.py
Line: 570
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if len(stack) > 2 and stack[-2] == 'token':

--- Finding #1652 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\perl.py
Line: 571
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: context.perl6_token_nesting_level += 1

--- Finding #1653 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\perl.py
Line: 582
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if len(stack) > 2 and stack[-2] == 'token':

--- Finding #1654 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\perl.py
Line: 583
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: context.perl6_token_nesting_level -= 1

--- Finding #1655 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\perl.py
Line: 584
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if context.perl6_token_nesting_level == 0:

--- Finding #1656 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\perl.py
Line: 588
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: context.perl6_token_nesting_level = 1

--- Finding #1657 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\perl.py
Line: 597
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1658 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\phix.py
Line: 337
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1659 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\php.py
Line: 41
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1660 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\php.py
Line: 182
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1661 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pointless.py
Line: 42
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1662 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\pony.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1663 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\praat.py
Line: 118
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1664 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\procfile.py
Line: 30
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1665 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\prolog.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1666 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\prolog.py
Line: 103
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1667 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\promql.py
Line: 128
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1668 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\prql.py
Line: 61
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1669 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ptx.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1670 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\python.py
Line: 101
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1671 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\python.py
Line: 448
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1672 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\python.py
Line: 651
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1673 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\python.py
Line: 743
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1674 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\python.py
Line: 800
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1675 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\python.py
Line: 844
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1676 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\python.py
Line: 1025
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1677 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\q.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1678 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\q.py
Line: 162
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1679 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\qlik.py
Line: 35
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1680 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\qvt.py
Line: 47
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1681 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\r.py
Line: 84
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1682 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\r.py
Line: 178
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1683 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\rdf.py
Line: 95
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1684 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\rdf.py
Line: 241
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1685 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\rdf.py
Line: 399
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1686 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\rebol.py
Line: 120
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1687 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\rebol.py
Line: 310
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1688 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\rego.py
Line: 37
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1689 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\rell.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1690 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\resource.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1691 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ride.py
Line: 84
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1692 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\rita.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1693 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\rnc.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1694 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\roboconf.py
Line: 28
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1695 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\roboconf.py
Line: 63
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1696 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: HEADING = Token.Generic.Heading

--- Finding #1697 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: SETTING = Token.Keyword.Namespace

--- Finding #1698 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 35
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: IMPORT = Token.Name.Namespace

--- Finding #1699 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: TC_KW_NAME = Token.Generic.Subheading

--- Finding #1700 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 37
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: KEYWORD = Token.Name.Function

--- Finding #1701 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 38
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ARGUMENT = Token.String

--- Finding #1702 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 39
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: VARIABLE = Token.Name.Variable

--- Finding #1703 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 40
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: COMMENT = Token.Comment

--- Finding #1704 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 41
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: SEPARATOR = Token.Punctuation

--- Finding #1705 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 42
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: SYNTAX = Token.Punctuation

--- Finding #1706 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 43
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: GHERKIN = Token.Generic.Emph

--- Finding #1707 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 44
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ERROR = Token.Error

--- Finding #1708 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 74
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: row_tokenizer = RowTokenizer()

--- Finding #1709 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 75
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: var_tokenizer = VariableTokenizer()

--- Finding #1710 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 181
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokens = None

--- Finding #1711 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 187
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: values_and_tokens = self._tokenize(value, self._index)

--- Finding #1712 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 190
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: values_and_tokens = [(value, values_and_tokens)]

--- Finding #1713 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 194
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: index = min(index, len(self._tokens) - 1)

--- Finding #1714 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 205
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokens = (COMMENT,)

--- Finding #1715 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 209
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokens = (SETTING, ARGUMENT)

--- Finding #1716 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 216
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _custom_tokenizer = None

--- Finding #1717 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 228
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._custom_tokenizer = KeywordCall(support_assign=False)

--- Finding #1718 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 230
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._custom_tokenizer = ImportSetting()

--- Finding #1719 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 239
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokens = (IMPORT, ARGUMENT)

--- Finding #1720 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 250
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: type = Setting._tokenize(self, value[1:-1], index)

--- Finding #1721 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 261
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokens = (SYNTAX, ARGUMENT)

--- Finding #1722 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 270
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokens = (KEYWORD, ARGUMENT)

--- Finding #1723 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 299
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokens = (ARGUMENT,)

--- Finding #1724 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 309
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = self._in_arguments and ARGUMENT or SYNTAX

--- Finding #1725 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 316
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokenizer_class = None

--- Finding #1726 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 318
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def __init__(self, prev_tokenizer=None):

--- Finding #1727 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 319
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokenizer = self._tokenizer_class()

--- Finding #1728 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 320
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._prev_tokenizer = prev_tokenizer

--- Finding #1729 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 325
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokenizer = self._prev_tokenizer

--- Finding #1730 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 342
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.__init__(prev_tokenizer=self._tokenizer)

--- Finding #1731 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 346
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokenizer_class = Comment

--- Finding #1732 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 353
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokenizer_class = Variable

--- Finding #1733 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 357
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokenizer_class = Setting

--- Finding #1734 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 359
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def __init__(self, template_setter, prev_tokenizer=None):

--- Finding #1735 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 365
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokenizer = Setting(self._template_setter)

--- Finding #1736 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 369
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.__init__(self._template_setter, prev_tokenizer=self._tokenizer)

--- Finding #1737 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 395
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokenizer = self._setting_class(self.set_test_template)

--- Finding #1738 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 397
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokenizer = self._setting_class()

--- Finding #1739 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 399
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._tokenizer = ForLoop()

--- Finding #1740 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\robotframework.py
Line: 424
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _tokenizer_class = KeywordCall

--- Finding #1741 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ruby.py
Line: 61
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: yield from self.get_tokens_unprocessed(context=ctx)

--- Finding #1742 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ruby.py
Line: 94
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: for i, t, v in self.get_tokens_unprocessed(context=nctx):

--- Finding #1743 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ruby.py
Line: 102
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: for i, t, v in self.get_tokens_unprocessed(context=nctx):

--- Finding #1744 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ruby.py
Line: 193
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1745 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ruby.py
Line: 450
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1746 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\rust.py
Line: 66
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1747 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sas.py
Line: 121
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1748 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\savi.py
Line: 45
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1749 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scdoc.py
Line: 30
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1750 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 70
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1751 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 257
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1752 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 519
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1753 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 584
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if token == Punctuation and value == ".":

--- Finding #1754 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 585
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = Operator

--- Finding #1755 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 603
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1756 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 688
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1757 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 1013
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1758 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 1075
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1759 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 1185
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1760 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 1230
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1761 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 1378
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1762 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 1519
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1763 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 1599
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1764 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sgf.py
Line: 30
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1765 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 41
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1766 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 211
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: toks = innerlexer.get_tokens_unprocessed(curcode)

--- Finding #1767 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 263
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token_terminator = rf'(?=\^?[{_ws}]|[{_punct}{_nl}])'

--- Finding #1768 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 267
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _number = rf'(?:-?(?:0[0-7]+|0x[\da-f]+|\d+){_token_terminator})'

--- Finding #1769 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 275
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _core_token = rf'(?:(?:(?:\^[{_nl}]?)?[^"{_nlws}{_punct}])+)'

--- Finding #1770 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 276
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _core_token_compound = rf'(?:(?:(?:\^[{_nl}]?)?[^"{_nlws}{_punct})])+)'

--- Finding #1771 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 277
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token = rf'(?:[{_punct}]+|{_core_token})'

--- Finding #1772 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 278
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token_compound = rf'(?:[{_punct}]+|{_core_token_compound})'

--- Finding #1773 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 279
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _stoken = (rf'(?:[{_punct}]+|(?:{_string}|{_variable}|{_core_token})+)')

--- Finding #1774 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 281
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def _make_begin_state(compound, _core_token=_core_token,

--- Finding #1775 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 282
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _core_token_compound=_core_token_compound,

--- Finding #1776 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 286
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _stoken=_stoken, _token_terminator=_token_terminator,

--- Finding #1777 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 296
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token_terminator = rf'(?:(?=\))|{_token_terminator})'

--- Finding #1778 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 300
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (rf'\)((?=\()|{_token_terminator}){rest_of_line}',

--- Finding #1779 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 309
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: rf'(?<=m))(?:(?=\()|{_token_terminator})))({_space}?{_core_token_compound if compound else _core_tok

--- Finding #1780 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 336
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (rf'(if(?:(?=\()|{_token_terminator})(?!\^))({_space}?)((?:/i{_token_terminator})?)({_space}?)((?:no

--- Finding #1781 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 340
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (rf'rem(((?=\()|{_token_terminator}){_space}?{_stoken}?.*|{_keyword_terminator}{rest_of_line_compoun

--- Finding #1782 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 358
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token=_token, _token_compound=_token_compound,

--- Finding #1783 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 417
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _core_token_compound=_core_token_compound,

--- Finding #1784 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 418
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _nl=_nl, _punct=_punct, _stoken=_stoken,

--- Finding #1785 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 421
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: stoken_compound = (rf'(?:[{_punct}]+|(?:{_string}|{_variable}|{_core_token_compound})+)')

--- Finding #1786 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 425
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (rf'((?:(?<=[{_nlws}])(?<!\^[{_nl}])\d)?)(>>?|<)({_space}?{stoken_compound if compound else _stoken}

--- Finding #1787 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 429
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1788 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 511
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (_stoken, using(this, state='text'), ('#pop', 'if2')),

--- Finding #1789 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 514
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (rf'({_space}?)(==)({_space}?{_stoken})',

--- Finding #1790 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 565
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1791 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 700
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1792 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 786
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1793 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\shell.py
Line: 857
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1794 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sieve.py
Line: 37
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1795 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\slash.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1796 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\smalltalk.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1797 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\smalltalk.py
Line: 150
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1798 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\smithy.py
Line: 42
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1799 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\smv.py
Line: 30
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1800 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\snobol.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1801 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\solidity.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1802 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\soong.py
Line: 24
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1803 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sophia.py
Line: 46
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1804 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\special.py
Line: 18
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: __all__ = ['TextLexer', 'OutputLexer', 'RawTokenLexer']

--- Finding #1805 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\special.py
Line: 68
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: name = 'Raw token data'

--- Finding #1806 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\special.py
Line: 71
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: mimetypes = ['application/x-pygments-tokens']

--- Finding #1807 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\special.py
Line: 72
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: url = 'https://pygments.org/docs/formatters/#RawTokenFormatter'

--- Finding #1808 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\special.py
Line: 108
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ttype = Token

--- Finding #1809 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\spice.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1810 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 167
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1811 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 224
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {name: state[:] for (name, state) in PostgresLexer.tokens.items()}

--- Finding #1812 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 229
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens['root'][i] = (

--- Finding #1813 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 239
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens['root'][:0] = [

--- Finding #1814 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 259
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {name: state[:] for (name, state) in PostgresLexer.tokens.items()}

--- Finding #1815 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 263
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens['psql-command'] = [

--- Finding #1816 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 358
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: out_token = Generic.Output

--- Finding #1817 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 370
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: out_token = Generic.Error

--- Finding #1818 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 391
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1819 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 581
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1820 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 625
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1821 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 710
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1822 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 898
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1823 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 1038
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = collections.Counter(text.split())

--- Finding #1824 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 1097
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1825 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\srcinfo.py
Line: 45
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1826 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\stata.py
Line: 38
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1827 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\supercollider.py
Line: 33
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1828 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\tablegen.py
Line: 116
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1829 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\tact.py
Line: 27
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1830 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\tal.py
Line: 39
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1831 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\tcl.py
Line: 59
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1832 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\teal.py
Line: 56
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1833 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 80
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = self._block_re.split(text)

--- Finding #1834 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 87
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: val = tokens.pop()

--- Finding #1835 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 93
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tag = tokens.pop()

--- Finding #1836 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 102
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: val = tokens.pop()

--- Finding #1837 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 110
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: data = tokens.pop()

--- Finding #1838 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 132
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tag = tokens.pop()

--- Finding #1839 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 164
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1840 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 223
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1841 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 348
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1842 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 429
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1843 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 540
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1844 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 595
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1845 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 724
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if type_ == Token.Error and value == '$':

--- Finding #1846 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 745
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1847 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 839
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1848 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 872
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1849 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 1400
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1850 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 1453
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1851 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 1548
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1852 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 1596
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1853 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 1696
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1854 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 1848
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1855 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 1957
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1856 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 2175
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1857 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 2266
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1858 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\teraterm.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1859 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textedit.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1860 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textedit.py
Line: 91
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1861 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textedit.py
Line: 129
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1862 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textfmts.py
Line: 58
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1863 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textfmts.py
Line: 99
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1864 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textfmts.py
Line: 128
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def get_tokens_unprocessed(self, text, stack=('root',)):

--- Finding #1865 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textfmts.py
Line: 176
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1866 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textfmts.py
Line: 252
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1867 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textfmts.py
Line: 337
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1868 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textfmts.py
Line: 400
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1869 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\theorem.py
Line: 110
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1870 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\theorem.py
Line: 333
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1871 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\thingsdb.py
Line: 28
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1872 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\tlb.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1873 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\tls.py
Line: 32
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1874 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\trafficscript.py
Line: 27
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1875 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\typoscript.py
Line: 39
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1876 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\typoscript.py
Line: 74
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1877 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\typoscript.py
Line: 113
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1878 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\typst.py
Line: 44
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1879 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ul4.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1880 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\unicon.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1881 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\unicon.py
Line: 179
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1882 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\unicon.py
Line: 320
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1883 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\urbi.py
Line: 59
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1884 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\usd.py
Line: 41
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1885 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\varnish.py
Line: 41
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1886 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\varnish.py
Line: 175
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1887 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\verification.py
Line: 28
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1888 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\verification.py
Line: 75
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1889 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\verifpal.py
Line: 30
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1890 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\verifpal.py
Line: 42
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: (words(('password',), suffix=r'\b'), Keyword.Constant),

--- Finding #1891 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\vip.py
Line: 25
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1892 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\vip.py
Line: 101
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1893 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\vip.py
Line: 134
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1894 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\vyper.py
Line: 27
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1895 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\webassembly.py
Line: 74
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1896 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\webidl.py
Line: 50
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1897 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\webmisc.py
Line: 40
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1898 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\webmisc.py
Line: 318
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1899 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\webmisc.py
Line: 829
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1900 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\webmisc.py
Line: 901
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1901 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\webmisc.py
Line: 950
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1902 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\wgsl.py
Line: 30
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ident_pattern_token = f'([{uni.xid_start}][{uni.xid_continue}]+)|[{uni.xid_start}]'

--- Finding #1903 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\wgsl.py
Line: 317
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1904 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\whiley.py
Line: 32
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1905 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\wowtoc.py
Line: 27
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def _create_tag_line_token(inner_pattern, inner_token, ignore_case=False):

--- Finding #1906 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\wowtoc.py
Line: 57
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1907 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\wren.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1908 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\x10.py
Line: 53
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1909 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\xorg.py
Line: 26
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1910 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\yang.py
Line: 63
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1911 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\yang.py
Line: 90
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(TOP_STMTS_KEYWORDS, suffix=suffix_re_pattern), Token.Keyword),

--- Finding #1912 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\yang.py
Line: 91
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(MODULE_HEADER_STMT_KEYWORDS, suffix=suffix_re_pattern), Token.Keyword),

--- Finding #1913 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\yang.py
Line: 92
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(META_STMT_KEYWORDS, suffix=suffix_re_pattern), Token.Keyword),

--- Finding #1914 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\yang.py
Line: 93
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(LINKAGE_STMTS_KEYWORDS, suffix=suffix_re_pattern), Token.Keyword),

--- Finding #1915 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\yang.py
Line: 94
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(BODY_STMT_KEYWORDS, suffix=suffix_re_pattern), Token.Keyword),

--- Finding #1916 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\yang.py
Line: 95
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(DATA_DEF_STMT_KEYWORDS, suffix=suffix_re_pattern), Token.Keyword),

--- Finding #1917 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\yang.py
Line: 96
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(TYPE_STMT_KEYWORDS, suffix=suffix_re_pattern), Token.Keyword),

--- Finding #1918 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\yang.py
Line: 97
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: (words(LIST_STMT_KEYWORDS, suffix=suffix_re_pattern), Token.Keyword),

--- Finding #1919 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\yara.py
Line: 30
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1920 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\zig.py
Line: 72
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = {

--- Finding #1921 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\_cocoa_builtins.py
Line: 16
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: COCOA_PRIMITIVES = {'ACErrorCode', 'ALCcontext_struct', 'ALCdevice_struct', 'ALMXGlyphEntry', 'ALMXH

--- Finding #1922 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\client.py
Line: 147
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: unix://[username@]/path/to/socket.sock?db=0[&password=password]

--- Finding #1923 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\client.py
Line: 220
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: Optional[str] = None,

--- Finding #1924 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\client.py
Line: 245
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ssl_password: Optional[str] = None,

--- Finding #1925 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\cluster.py
Line: 566
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: unix://[username@]/path/to/socket.sock?db=0[&password=password]

--- Finding #1926 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 770
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: Optional[str] = None,

--- Finding #1927 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 843
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password

--- Finding #1928 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 878
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._re_auth_token: Optional[TokenInterface] = None

--- Finding #1929 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 1415
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._re_auth_token = token

--- Finding #1930 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 1425
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._re_auth_token = None

--- Finding #1931 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 1921
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ssl_password=None,

--- Finding #1932 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 1982
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.certificate_password = ssl_password

--- Finding #1933 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 2025
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=self.certificate_password,

--- Finding #1934 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 2193
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: kwargs["password"] = unquote(url.password)

--- Finding #1935 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 2734
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: unix://[username@]/path/to/socket.sock?db=0[&password=password]

--- Finding #1936 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 2839
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self._pool_id = secrets.token_hex(4)

--- Finding #1937 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 2839
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._pool_id = secrets.token_hex(4)

--- Finding #1938 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\credentials.py
Line: 55
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def __init__(self, username: Optional[str] = None, password: Optional[str] = None):

--- Finding #1939 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\credentials.py
Line: 57
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password or ""

--- Finding #1940 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 31
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: local token = redis.call('get', KEYS[1])

--- Finding #1941 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 32
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if not token or token ~= ARGV[1] then

--- Finding #1942 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 46
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: local token = redis.call('get', KEYS[1])

--- Finding #1943 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 47
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if not token or token ~= ARGV[1] then

--- Finding #1944 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 71
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: local token = redis.call('get', KEYS[1])

--- Finding #1945 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 72
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if not token or token ~= ARGV[1] then

--- Finding #1946 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 154
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.local.token = None

--- Finding #1947 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 195
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token: Optional[str] = None,

--- Finding #1948 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 215
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = uuid.uuid1().hex.encode()

--- Finding #1949 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 218
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = encoder.encode(token)

--- Finding #1950 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 228
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.local.token = token

--- Finding #1951 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 243
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if self.redis.set(self.name, token, nx=True, px=timeout):

--- Finding #1952 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 257
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: stored_token = self.redis.get(self.name)

--- Finding #1953 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 262
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: stored_token = encoder.encode(stored_token)

--- Finding #1954 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 263
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: return self.local.token is not None and stored_token == self.local.token

--- Finding #1955 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 269
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expected_token = self.local.token

--- Finding #1956 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 275
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.local.token = None

--- Finding #1957 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 280
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.lua_release(keys=[self.name], args=[expected_token], client=self.redis)

--- Finding #1958 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 309
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: args=[self.local.token, additional_time, "1" if replace_ttl else "0"],

--- Finding #1959 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 336
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: keys=[self.name], args=[self.local.token, timeout], client=self.redis

--- Finding #1960 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\client.py
Line: 149
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: unix://[username@]/path/to/socket.sock?db=0[&password=password]

--- Finding #1961 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\client.py
Line: 235
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: Optional[str] = None,

--- Finding #1962 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\client.py
Line: 262
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ssl_password: Optional[str] = None,

--- Finding #1963 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\cluster.py
Line: 290
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: Optional[str] = None,

--- Finding #1964 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 166
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: Optional[str] = None,

--- Finding #1965 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 221
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password

--- Finding #1966 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 255
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._re_auth_token: Optional[TokenInterface] = None

--- Finding #1967 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 850
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._re_auth_token = token

--- Finding #1968 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 860
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._re_auth_token = None

--- Finding #1969 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 939
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ssl_password: Optional[str] = None,

--- Finding #1970 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 957
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=ssl_password,

--- Finding #1971 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 1033
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: Optional[str] = None,

--- Finding #1972 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 1064
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password

--- Finding #1973 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 1082
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=self.password,

--- Finding #1974 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 1191
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: kwargs["password"] = unquote(parsed.password)

--- Finding #1975 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\connection.py
Line: 1252
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: unix://[username@]/path/to/socket.sock?db=0[&password=password]

--- Finding #1976 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 34
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: local token = redis.call('get', KEYS[1])

--- Finding #1977 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 35
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if not token or token ~= ARGV[1] then

--- Finding #1978 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 49
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: local token = redis.call('get', KEYS[1])

--- Finding #1979 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 50
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if not token or token ~= ARGV[1] then

--- Finding #1980 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 74
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: local token = redis.call('get', KEYS[1])

--- Finding #1981 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 75
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if not token or token ~= ARGV[1] then

--- Finding #1982 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 157
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.local.token = None

--- Finding #1983 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 189
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token: Optional[Union[str, bytes]] = None,

--- Finding #1984 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 208
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = uuid.uuid1().hex.encode()

--- Finding #1985 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 215
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = encoder.encode(token)

--- Finding #1986 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 225
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.local.token = token

--- Finding #1987 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 240
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if await self.redis.set(self.name, token, nx=True, px=timeout):

--- Finding #1988 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 254
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: stored_token = await self.redis.get(self.name)

--- Finding #1989 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 263
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: stored_token = encoder.encode(stored_token)

--- Finding #1990 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 264
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: return self.local.token is not None and stored_token == self.local.token

--- Finding #1991 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 273
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expected_token = self.local.token

--- Finding #1992 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 283
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.local.token = None

--- Finding #1993 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 286
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.local.token = None

--- Finding #1994 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 291
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: keys=[self.name], args=[expected_token], client=self.redis

--- Finding #1995 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 320
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: args=[self.local.token, additional_time, replace_ttl and "1" or "0"],

--- Finding #1996 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 341
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: keys=[self.name], args=[self.local.token, timeout], client=self.redis

--- Finding #1997 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\multidb\healthcheck.py
Line: 407
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: client_key_password: Optional[str] = None,

--- Finding #1998 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\multidb\healthcheck.py
Line: 440
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: client_key_password=client_key_password,

--- Finding #1999 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\idp.py
Line: 17
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def request_token(self, force_refresh=False) -> TokenInterface:

--- Finding #2000 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token.py
Line: 35
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._token = token

--- Finding #2001 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token.py
Line: 88
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._value = token

--- Finding #2002 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 74
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._token_request_execution_timeout_in_ms = (

--- Finding #2003 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 214
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def acquire_token(self, force_refresh=False) -> TokenResponse:

--- Finding #2004 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 216
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = self._idp.request_token(force_refresh)

--- Finding #2005 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 228
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: async def acquire_token_async(self, force_refresh=False) -> TokenResponse:

--- Finding #2006 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 230
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = self._idp.request_token(force_refresh)

--- Finding #2007 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 259
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_ttl = expire_date - issue_date

--- Finding #2008 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 260
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: refresh_before = token_ttl - (

--- Finding #2009 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 270
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def _renew_token(self, skip_initial: bool = False):

--- Finding #2010 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 277
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_res = self.acquire_token(force_refresh=True)

--- Finding #2011 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 302
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._next_timer = loop.call_later(delay, self._renew_token)

--- Finding #2012 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 320
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_res = await self.acquire_token_async(force_refresh=True)

--- Finding #2013 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\auth\token_manager.py
Line: 345
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: wrapped = _async_to_sync_wrapper(loop, self._renew_token_async)

--- Finding #2014 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\commands\core.py
Line: 214
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: passwords: Optional[Union[str, Iterable[str]]] = None,

--- Finding #2015 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\commands\core.py
Line: 215
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: hashed_passwords: Optional[Union[str, Iterable[str]]] = None,

--- Finding #2016 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\commands\core.py
Line: 224
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: reset_passwords: bool = False,

--- Finding #2017 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\commands\core.py
Line: 312
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: passwords = list_or_args(passwords, [])

--- Finding #2018 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\commands\core.py
Line: 314
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = encoder.encode(password)

--- Finding #2019 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\commands\core.py
Line: 328
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: hashed_passwords = list_or_args(hashed_passwords, [])

--- Finding #2020 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\commands\core.py
Line: 330
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: hashed_password = encoder.encode(hashed_password)

--- Finding #2021 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\commands\core.py
Line: 428
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def auth(self, password: str, username: Optional[str] = None, **kwargs):

--- Finding #2022 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\http\http_client.py
Line: 79
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: client_key_password: Optional[str] = None,

--- Finding #2023 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\http\http_client.py
Line: 80
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: auth_basic: Optional[Tuple[str, str]] = None,  # (username, password)

--- Finding #2024 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\http\http_client.py
Line: 123
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.client_key_password = client_key_password

--- Finding #2025 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\http\http_client.py
Line: 267
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=self.client_key_password,

--- Finding #2026 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\http\http_client.py
Line: 394
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = base64.b64encode(f"{user}:{pwd}".encode("utf-8")).decode("ascii")

--- Finding #2027 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\http\http_client.py
Line: 395
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: prepared["authorization"] = f"Basic {token}"

--- Finding #2028 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\_parsers\helpers.py
Line: 391
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = c.split(" ")

--- Finding #2029 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\_parsers\helpers.py
Line: 394
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if "=" in token:

--- Finding #2030 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\_parsers\helpers.py
Line: 396
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: key, value = token.split("=", 1)

--- Finding #2031 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\_parsers\helpers.py
Line: 402
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: client_dict[last_key] += " " + token

--- Finding #2032 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\redis\_parsers\helpers.py
Line: 653
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: data["passwords"] = list(map(str_if_bytes, data["passwords"]))

--- Finding #2033 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\rsa\cli.py
Line: 254
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: usage = "usage: %%prog [options] private_key hash_method"

--- Finding #2034 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\launch.py
Line: 27
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: open_ = getattr(tokenize, 'open', open)

--- Finding #2035 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\package_index.py
Line: 853
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: creds = " --username=%s --password=%s" % (user, pw)

--- Finding #2036 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\package_index.py
Line: 939
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ...     '?tokena=A&amp;tokenb=B">package_name-0.1.2.tar.gz')

--- Finding #2037 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\package_index.py
Line: 940
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: 'https://../package_name-0.1.2.tar.gz?tokena=A&tokenb=B">package_name-0.1.2.tar.gz'

--- Finding #2038 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\package_index.py
Line: 967
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: >>> long_auth = 'username:' + 'password'*10

--- Finding #2039 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\package_index.py
Line: 988
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = password

--- Finding #2040 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\upload_docs.py
Line: 163
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: credentials = _encode(self.username + ':' + self.password)

--- Finding #2041 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\dist.py
Line: 207
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = ''

--- Finding #2042 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\build_scripts.py
Line: 91
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: f = tokenize.open(script)

--- Finding #2043 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 84
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = config['password']

--- Finding #2044 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 140
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = self.password

--- Finding #2045 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 143
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username = password = ''

--- Finding #2046 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 169
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = getpass.getpass('Password: ')

--- Finding #2047 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 172
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: auth = urllib.request.HTTPPasswordMgr()

--- Finding #2048 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 184
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.distribution.password = password

--- Finding #2049 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 207
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: data['name'] = data['password'] = data['email'] = ''

--- Finding #2050 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 211
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: while data['password'] != data['confirm']:

--- Finding #2051 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 213
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: data['password'] = getpass.getpass('Password: ')

--- Finding #2052 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 216
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: if data['password'] != data['confirm']:

--- Finding #2053 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 217
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: data['password'] = ''

--- Finding #2054 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 229
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: data = {':action': 'password_reset'}

--- Finding #2055 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\register.py
Line: 301
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: urllib.request.HTTPBasicAuthHandler(password_mgr=auth)

--- Finding #2056 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\upload.py
Line: 43
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = ''

--- Finding #2057 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\upload.py
Line: 55
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = config['password']

--- Finding #2058 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\upload.py
Line: 62
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.password = self.distribution.password

--- Finding #2059 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_distutils\command\upload.py
Line: 145
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: user_pass = (self.username + ":" + self.password).encode('ascii')

--- Finding #2060 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\actions.py
Line: 147
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if attrValue != with_attribute.ANY_VALUE and tokens[attrName] != attrValue:

--- Finding #2061 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\common.py
Line: 154
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: convert_to_integer = token_map(int)

--- Finding #2062 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\common.py
Line: 159
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: convert_to_float = token_map(float)

--- Finding #2063 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\common.py
Line: 356
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: upcase_tokens = staticmethod(token_map(lambda t: t.upper()))

--- Finding #2064 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\common.py
Line: 359
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: downcase_tokens = staticmethod(token_map(lambda t: t.lower()))

--- Finding #2065 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\common.py
Line: 418
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: upcaseTokens = upcase_tokens

--- Finding #2066 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\common.py
Line: 419
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: downcaseTokens = downcase_tokens

--- Finding #2067 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 104
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: collect_all_And_tokens = True

--- Finding #2068 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 115
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_multiple_tokens_in_named_alternation = False

--- Finding #2069 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 116
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_ungrouped_named_tokens_in_collection = False

--- Finding #2070 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 157
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_multiple_tokens_in_named_alternation = 0

--- Finding #2071 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 158
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: warn_ungrouped_named_tokens_in_collection = 1

--- Finding #2072 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 606
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: - toks = a list of the matched tokens, packaged as a :class:`ParseResults` object

--- Finding #2073 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 790
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens_start = pre_loc

--- Finding #2074 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 795
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #2075 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 799
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #2076 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 814
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens_start = pre_loc

--- Finding #2077 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 817
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #2078 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 821
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.parseImpl(instring, pre_loc, doActions)

--- Finding #2079 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 823
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = self.postParse(instring, loc, tokens)

--- Finding #2080 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 825
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults(

--- Finding #2081 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 826
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens, self.resultsName, asList=self.saveAsList, modal=self.modalResults

--- Finding #2082 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 833
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = fn(instring, tokens_start, ret_tokens)

--- Finding #2083 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 839
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults(

--- Finding #2084 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 856
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = fn(instring, tokens_start, ret_tokens)

--- Finding #2085 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 862
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults(

--- Finding #2086 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 1131
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self._parse(instring, 0)

--- Finding #2087 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 1202
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: nextLoc, tokens = parseFn(instring, preloc, callPreParse=False)

--- Finding #2088 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 2293
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.errmsg = "Unmatchable token"

--- Finding #2089 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 3875
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, exprtokens = e._parse(instring, loc, doActions)

--- Finding #2090 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 3886
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, exprtokens = e._parse(instring, loc, doActions)

--- Finding #2091 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 3888
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: resultlist += exprtokens

--- Finding #2092 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4702
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self.expr._parse(instring, start, doActions, callPreParse=False)

--- Finding #2093 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4703
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens = ParseResults([start, tokens, loc])

--- Finding #2094 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4704
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens["locn_start"] = start

--- Finding #2095 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4705
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens["value"] = tokens

--- Finding #2096 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4706
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ret_tokens["locn_end"] = loc

--- Finding #2097 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4746
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.errmsg = "Found unwanted token, " + str(self.expr)

--- Finding #2098 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4790
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self_expr_parse(instring, loc, doActions)

--- Finding #2099 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4800
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tmptokens = self_expr_parse(instring, preloc, doActions)

--- Finding #2100 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4802
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens += tmptokens

--- Finding #2101 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4946
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: __optionalNotMatched = _NullToken()

--- Finding #2102 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4959
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loc, tokens = self_expr._parse(instring, loc, doActions, callPreParse=False)

--- Finding #2103 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 4969
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = []

--- Finding #2104 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 5418
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: retToks = tokenlist.copy()

--- Finding #2105 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 5421
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ["".join(tokenlist._asStringList(self.joinString))], modal=self.modalResults

--- Finding #2106 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 5524
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset("", i)

--- Finding #2107 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 5527
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset(tok[1], i)

--- Finding #2108 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 5544
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset(dictvalue, i)

--- Finding #2109 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 5546
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenlist[ikey] = _ParseResultsWithOffset(dictvalue[0], i)

--- Finding #2110 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 5726
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ``hex_integer = Word(hexnums).set_parse_action(token_map(int, 16))``,

--- Finding #2111 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 5731
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: hex_ints = Word(hexnums)[1, ...].set_parse_action(token_map(int, 16))

--- Finding #2112 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 5736
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: upperword = Word(alphas).set_parse_action(token_map(str.upper))

--- Finding #2113 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 5741
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: wd = Word(alphas).set_parse_action(token_map(str.title))

--- Finding #2114 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\core.py
Line: 5803
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokenMap = token_map

--- Finding #2115 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\helpers.py
Line: 159
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expr.add_parse_action(copy_token_to_repeater, callDuringTry=True)

--- Finding #2116 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\helpers.py
Line: 184
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: matchTokens = _flatten(t.as_list())

--- Finding #2117 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\helpers.py
Line: 187
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: theseTokens = _flatten(t.as_list())

--- Finding #2118 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\helpers.py
Line: 188
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if theseTokens != matchTokens:

--- Finding #2119 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\helpers.py
Line: 193
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: rep.set_parse_action(must_match_these_tokens, callDuringTry=True)

--- Finding #2120 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\pyparsing\helpers.py
Line: 195
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expr.add_parse_action(copy_token_to_repeater, callDuringTry=True)

--- Finding #2121 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\exc.py
Line: 40
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _version_token = None

--- Finding #2122 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\__init__.py
Line: 280
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: exc._version_token = "".join(__version__.split(".")[0:2])

--- Finding #2123 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\connectors\pyodbc.py
Line: 81
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = "{%s}" % token.replace("}", "}}")

--- Finding #2124 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\connectors\pyodbc.py
Line: 120
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: pwd = keys.pop("password", "")

--- Finding #2125 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\base.py
Line: 2973
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if token == "[":

--- Finding #2126 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\base.py
Line: 2976
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: elif token == "]":

--- Finding #2127 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\base.py
Line: 2978
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: elif not bracket and token == ".":

--- Finding #2128 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\base.py
Line: 2986
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: symbol += token

--- Finding #2129 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\base.py
Line: 3656
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: object_id_tokens = [self.identifier_preparer.quote(tablename)]

--- Finding #2130 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\base.py
Line: 3663
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: object_id = func.object_id(".".join(object_id_tokens))

--- Finding #2131 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\pymssql.py
Line: 14
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: :connectstring: mssql+pymssql://<username>:<password>@<freetds_name>/?charset=utf8

--- Finding #2132 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\pyodbc.py
Line: 80
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password="tiger",

--- Finding #2133 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\pyodbc.py
Line: 102
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: connection_string = "DRIVER={SQL Server Native Client 10.0};SERVER=dagger;DATABASE=test;UID=user;PWD

--- Finding #2134 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\pyodbc.py
Line: 138
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: SQL_COPT_SS_ACCESS_TOKEN = 1256

--- Finding #2135 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\pyodbc.py
Line: 139
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: TOKEN_URL = "https://database.windows.net/"  # The token URL for any Azure SQL database

--- Finding #2136 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\pyodbc.py
Line: 154
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: raw_token = azure_credentials.get_token(TOKEN_URL).token.encode(

--- Finding #2137 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\pyodbc.py
Line: 157
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_struct = struct.pack(

--- Finding #2138 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\pyodbc.py
Line: 162
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: cparams["attrs_before"] = {SQL_COPT_SS_ACCESS_TOKEN: token_struct}

--- Finding #2139 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\pyodbc.py
Line: 215
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password="tiger",

--- Finding #2140 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\pyodbc.py
Line: 245
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password="tiger",

--- Finding #2141 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\aiomysql.py
Line: 12
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: :connectstring: mysql+aiomysql://user:password@host:port/dbname[?key=value&key=value...]

--- Finding #2142 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\asyncmy.py
Line: 12
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: :connectstring: mysql+asyncmy://user:password@host:port/dbname[?key=value&key=value...]

--- Finding #2143 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\base.py
Line: 497
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: table.select(table.c.password == func.md5("plaintext"))

--- Finding #2144 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\base.py
Line: 2879
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = r.split(val)

--- Finding #2145 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\base.py
Line: 2881
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parsed_token = re.match(

--- Finding #2146 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\base.py
Line: 2890
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: digit = int(parsed_token.group(1))

--- Finding #2147 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\mysqldb.py
Line: 205
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: database="db", username="user", password="passwd"

--- Finding #2148 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\cx_oracle.py
Line: 198
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password="tiger",

--- Finding #2149 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\cx_oracle.py
Line: 242
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password="tiger",

--- Finding #2150 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\cx_oracle.py
Line: 1432
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: opts["password"] = url.password

--- Finding #2151 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\oracledb.py
Line: 267
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password="tiger",

--- Finding #2152 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\oracledb.py
Line: 309
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password="tiger",

--- Finding #2153 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\oracledb.py
Line: 341
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password="tiger",

--- Finding #2154 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\provision.py
Line: 270
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: return url.set(username=ident, password="xe")

--- Finding #2155 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py
Line: 13
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: :connectstring: postgresql+asyncpg://user:password@host:port/dbname[?key=value&key=value...]

--- Finding #2156 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py
Line: 55
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: "postgresql+asyncpg://user:password@/dbname?host=HostA:5432&host=HostB:5432&host=HostC:5432"

--- Finding #2157 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py
Line: 311
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = [str(elem) for elem in value]

--- Finding #2158 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\base.py
Line: 4058
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: enum_or_domain_key = tuple(util.quoted_token_parser(attype))

--- Finding #2159 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\base.py
Line: 4510
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: qtoken = r'(?:"(?:[^"]|"")+"|[\w]+?)'

--- Finding #2160 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\pg8000.py
Line: 13
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: :connectstring: postgresql+pg8000://user:password@host:port/dbname[?key=value&key=value...]

--- Finding #2161 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\psycopg.py
Line: 13
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: :connectstring: postgresql+psycopg://user:password@host:port/dbname[?key=value&key=value...]

--- Finding #2162 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\psycopg2.py
Line: 13
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: :connectstring: postgresql+psycopg2://user:password@host:port/dbname[?key=value&key=value...]

--- Finding #2163 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\psycopg2.py
Line: 106
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: "postgresql+psycopg2://user:password@/dbname?host=/var/lib/postgresql"

--- Finding #2164 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\psycopg2.py
Line: 114
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: "postgresql+psycopg2://user:password@myhost1/dbname?host=myhost2"

--- Finding #2165 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\psycopg2.py
Line: 144
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: "postgresql+psycopg2://user:password@/dbname?host=HostA:PortA&host=HostB&host=HostC:PortC"

--- Finding #2166 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\psycopg2.py
Line: 153
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: "postgresql+psycopg2://user:password@/dbname?host=HostA,HostB,HostC&port=PortA,,PortC"

--- Finding #2167 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\psycopg2.py
Line: 167
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: "postgresql+psycopg2://user:password@/dbname?host=HostA:PortA&host=HostB&host=HostC:PortC&target_ses

--- Finding #2168 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\psycopg2cffi.py
Line: 13
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: :connectstring: postgresql+psycopg2cffi://user:password@host:port/dbname[?key=value&key=value...]

--- Finding #2169 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\base.py
Line: 2695
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ondelete = token[6:].strip()

--- Finding #2170 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\base.py
Line: 2699
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: onupdate = token[6:].strip()

--- Finding #2171 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\provision.py
Line: 51
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: name_token = None

--- Finding #2172 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\provision.py
Line: 55
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = re.split(r"[_\.]", filename)

--- Finding #2173 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\provision.py
Line: 60
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: driver = token

--- Finding #2174 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\provision.py
Line: 65
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: name_token = token.strip("_")

--- Finding #2175 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\provision.py
Line: 69
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: new_filename = f"{name_token}_{driver}"

--- Finding #2176 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\provision.py
Line: 78
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: url = url.set(password="test")

--- Finding #2177 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\pysqlcipher.py
Line: 134
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: passphrase = url.password or ""

--- Finding #2178 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\pysqlcipher.py
Line: 152
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: plain_url = url._replace(password=None)

--- Finding #2179 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\base.py
Line: 239
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: logging_token: str = ...,

--- Finding #2180 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\base.py
Line: 3048
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: logging_token: str = ...,

--- Finding #2181 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\create.py
Line: 143
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ``dialect[+driver]://user:password@host/dbname[?key=value..]``, where

--- Finding #2182 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\events.py
Line: 853
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: cparams["password"] = "some_password"

--- Finding #2183 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\url.py
Line: 157
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: Optional[str] = None,

--- Finding #2184 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\url.py
Line: 302
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: Optional[str] = None,

--- Finding #2185 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\url.py
Line: 339
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: kw["password"] = password

--- Finding #2186 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\url.py
Line: 621
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def __to_string__(self, hide_password: bool = True) -> str:

--- Finding #2187 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\url.py
Line: 628
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: return self.render_as_string(hide_password=hide_password)

--- Finding #2188 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\url.py
Line: 630
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: def render_as_string(self, hide_password: bool = True) -> str:

--- Finding #2189 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\url.py
Line: 647
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: else quote(str(self.password), safe=" +")

--- Finding #2190 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\url.py
Line: 696
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: and self.password == other.password

--- Finding #2191 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\url.py
Line: 822
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: attribute_names = ["host", "database", "username", "password", "port"]

--- Finding #2192 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\url.py
Line: 831
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: if sname == "password":

--- Finding #2193 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\url.py
Line: 909
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: components["password"] = unquote(components["password"])

--- Finding #2194 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\automap.py
Line: 1337
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: by_module_properties[token] = util.Properties({})

--- Finding #2195 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\automap.py
Line: 1339
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: props = by_module_properties[token]

--- Finding #2196 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\horizontal_shard.py
Line: 255
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2197 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\horizontal_shard.py
Line: 275
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2198 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\horizontal_shard.py
Line: 291
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=shard_id,

--- Finding #2199 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\horizontal_shard.py
Line: 309
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = state.key[2]

--- Finding #2200 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\horizontal_shard.py
Line: 318
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: state.identity_token = shard_id

--- Finding #2201 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\horizontal_shard.py
Line: 451
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: orm_context.update_execution_options(identity_token=shard_id)

--- Finding #2202 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\horizontal_shard.py
Line: 463
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: shard_id = active_options._identity_token

--- Finding #2203 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\engine.py
Line: 414
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: logging_token: str = ...,

--- Finding #2204 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\engine.py
Line: 1105
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: logging_token: str = ...,

--- Finding #2205 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\scoping.py
Line: 1115
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2206 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\scoping.py
Line: 1140
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2207 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\scoping.py
Line: 1153
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2208 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\scoping.py
Line: 1181
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2209 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\scoping.py
Line: 1571
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2210 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\scoping.py
Line: 1596
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2211 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py
Line: 579
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2212 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py
Line: 599
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2213 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py
Line: 611
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2214 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py
Line: 634
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2215 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py
Line: 1583
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2216 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\asyncio\session.py
Line: 1602
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2217 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\mypy\names.py
Line: 313
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = fullname.split(".")

--- Finding #2218 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\mypy\names.py
Line: 314
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: immediate = tokens[-1]

--- Finding #2219 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 802
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: __slots__ = "impl", "op", "parent_token"

--- Finding #2220 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 807
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.parent_token = self.impl.parent_token

--- Finding #2221 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 824
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: AttributeEvent = AttributeEventToken  # legacy

--- Finding #2222 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 825
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: Event = AttributeEventToken  # legacy

--- Finding #2223 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 852
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parent_token: Optional[AttributeEventToken] = None,

--- Finding #2224 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 907
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.parent_token = parent_token or self

--- Finding #2225 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 926
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._modified_token = AttributeEventToken(self, OP_MODIFIED)

--- Finding #2226 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 995
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: id_ = id(self.parent_token)

--- Finding #2227 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1180
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: initiator: Optional[AttributeEventToken] = None,

--- Finding #2228 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1224
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: __slots__ = "_replace_token", "_append_token", "_remove_token"

--- Finding #2229 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1228
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._replace_token = self._append_token = AttributeEventToken(

--- Finding #2230 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1231
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._remove_token = AttributeEventToken(self, OP_REMOVE)

--- Finding #2231 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1276
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: initiator: Optional[AttributeEventToken] = None,

--- Finding #2232 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1440
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: initiator: Optional[AttributeEventToken] = None,

--- Finding #2233 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1589
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: initiator: Optional[AttributeEventToken] = None,

--- Finding #2234 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1663
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._append_token = AttributeEventToken(self, OP_APPEND)

--- Finding #2235 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1664
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._remove_token = AttributeEventToken(self, OP_REMOVE)

--- Finding #2236 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1665
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self._bulk_replace_token = AttributeEventToken(self, OP_BULK_REPLACE)

--- Finding #2237 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1762
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: value = fn(state, value, initiator or self._append_token, key=key)

--- Finding #2238 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1780
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: value = fn(state, value, initiator or self._append_token, key=key)

--- Finding #2239 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1813
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: fn(state, value, initiator or self._remove_token, key=key)

--- Finding #2240 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1925
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: initiator: Optional[AttributeEventToken] = None,

--- Finding #2241 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1970
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: evt = self._bulk_replace_token

--- Finding #2242 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2119
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parent_token = attribute.impl.parent_token

--- Finding #2243 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2156
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: check_recursive_token = impl._replace_token

--- Finding #2244 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2158
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: check_recursive_token = impl._remove_token

--- Finding #2245 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2183
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: check_append_token = child_impl._append_token

--- Finding #2246 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2184
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: check_bulk_replace_token = (

--- Finding #2247 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2219
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: check_append_token = child_impl._append_token

--- Finding #2248 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2220
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: check_bulk_replace_token = (

--- Finding #2249 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2257
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: check_remove_token = child_impl._remove_token

--- Finding #2250 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2258
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: check_replace_token = child_impl._replace_token

--- Finding #2251 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2261
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: check_remove_token = child_impl._remove_token

--- Finding #2252 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2262
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: check_replace_token = (

--- Finding #2253 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2743
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: initiator: Optional[AttributeEventToken] = None,

--- Finding #2254 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\bulk_persistence.py
Line: 658
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _identity_token = None

--- Finding #2255 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\bulk_persistence.py
Line: 922
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token = update_options._identity_token

--- Finding #2256 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\bulk_persistence.py
Line: 927
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if state.identity_token == identity_token

--- Finding #2257 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\bulk_persistence.py
Line: 1791
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2258 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\bulk_persistence.py
Line: 1797
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: or identity_token == update_options._identity_token

--- Finding #2259 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\bulk_persistence.py
Line: 2120
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token = row[-1]

--- Finding #2260 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\bulk_persistence.py
Line: 2126
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2261 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 55
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _ClsRegistryType = MutableMapping[str, Union[type, "ClsRegistryToken"]]

--- Finding #2262 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 61
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _registries: Set[ClsRegistryToken] = set()

--- Finding #2263 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 90
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = cls.__module__.split(".")

--- Finding #2264 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 101
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = tokens.pop(0)

--- Finding #2265 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 102
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: module = root_module.get_module(token)

--- Finding #2266 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 104
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: module = module.get_module(token)

--- Finding #2267 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 135
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = cls.__module__.split(".")

--- Finding #2268 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 138
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = tokens.pop(0)

--- Finding #2269 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 139
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: module = root_module.get_module(token)

--- Finding #2270 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 141
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: module = module.get_module(token)

--- Finding #2271 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 516
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: rval = d[token]

--- Finding #2272 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\clsregistry.py
Line: 518
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: rval = getattr(rval, token)

--- Finding #2273 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\collections.py
Line: 541
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self, item: Any, initiator: Optional[AttributeEventToken] = None

--- Finding #2274 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\collections.py
Line: 588
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self, item: Any, initiator: Optional[AttributeEventToken] = None

--- Finding #2275 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\collections.py
Line: 600
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self, initiator: Optional[AttributeEventToken] = None

--- Finding #2276 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\context.py
Line: 140
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _identity_token = None

--- Finding #2277 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\context.py
Line: 212
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.identity_token = load_options._identity_token

--- Finding #2278 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 506
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token = key[2]

--- Finding #2279 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 508
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ident = identity_token = None

--- Finding #2280 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 518
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2281 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 536
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2282 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 681
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2283 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 718
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=None,

--- Finding #2284 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 733
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: load_options["_identity_token"] = identity_token

--- Finding #2285 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 982
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token = context.identity_token

--- Finding #2286 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 1120
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: state.identity_token = identity_token

--- Finding #2287 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 1591
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: pl.loaders[token] = (

--- Finding #2288 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\mapped_collection.py
Line: 406
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: initiator: Union[AttributeEventToken, Literal[None, False]] = None,

--- Finding #2289 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\mapped_collection.py
Line: 451
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _sa_initiator: Union[AttributeEventToken, Literal[None, False]] = None,

--- Finding #2290 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\mapped_collection.py
Line: 480
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _sa_initiator: Union[AttributeEventToken, Literal[None, False]] = None,

--- Finding #2291 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\mapper.py
Line: 3455
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2292 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\mapper.py
Line: 3490
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2293 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 56
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _StrPathToken = str

--- Finding #2294 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 82
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _WILDCARD_TOKEN: _LiteralStar = "*"

--- Finding #2295 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 114
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: is_token = False

--- Finding #2296 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 411
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _intern: Dict[str, PathToken] = {}

--- Finding #2297 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 427
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: cls._intern[strvalue] = result = PathToken(strvalue)

--- Finding #2298 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 432
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: __slots__ = ("token", "parent", "path", "natural_path")

--- Finding #2299 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 440
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = PathToken.intern(token)

--- Finding #2300 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 442
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.token = token

--- Finding #2301 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 444
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.path = parent.path + (token,)

--- Finding #2302 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 445
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.natural_path = parent.natural_path + (token,)

--- Finding #2303 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 449
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: is_token = True

--- Finding #2304 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\properties.py
Line: 111
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: strategy_wildcard_key = strategy_options._COLUMN_TOKEN

--- Finding #2305 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 462
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2306 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 477
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: load_options["_identity_token"] = identity_token

--- Finding #2307 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 1133
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2308 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 1143
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2309 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 1708
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: logging_token: str = ...,

--- Finding #2310 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\relationships.py
Line: 324
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: strategy_wildcard_key = strategy_options._RELATIONSHIP_TOKEN

--- Finding #2311 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\scoping.py
Line: 934
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2312 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\scoping.py
Line: 1050
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2313 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\scoping.py
Line: 1063
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2314 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\scoping.py
Line: 1099
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2315 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\scoping.py
Line: 2122
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2316 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\scoping.py
Line: 2141
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2317 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 223
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2318 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 235
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2319 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 2947
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Any = None,

--- Finding #2320 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 2995
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: primary_key_identity, identity_token=identity_token

--- Finding #2321 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 3577
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2322 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 3687
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2323 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 3700
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2324 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 3730
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2325 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 3751
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2326 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 3828
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2327 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 3864
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=identity_token,

--- Finding #2328 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 4026
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token=key[2],

--- Finding #2329 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\state.py
Line: 163
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: object = None

--- Finding #2330 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\state.py
Line: 674
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.identity_token = self.key[2]

--- Finding #2331 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategies.py
Line: 129
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parent_token=prop,

--- Finding #2332 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 58
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _RELATIONSHIP_TOKEN: Final[Literal["relationship"]] = "relationship"

--- Finding #2333 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 59
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _COLUMN_TOKEN: Final[Literal["column"]] = "column"

--- Finding #2334 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 950
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: c_token != f"{_RELATIONSHIP_TOKEN}:{_WILDCARD_TOKEN}"

--- Finding #2335 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 951
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: and c_token != p_token.key  # type: ignore

--- Finding #2336 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1287
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: load_element = _TokenStrategyLoad.create(

--- Finding #2337 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1406
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: attr = f"{attr.split(':')[0]}:{_WILDCARD_TOKEN}"

--- Finding #2338 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1408
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: effective_path = cast(AbstractEntityRegistry, parent.path).token(attr)

--- Finding #2339 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1412
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loader = _TokenStrategyLoad.create(

--- Finding #2340 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1448
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = start_path[0]

--- Finding #2341 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1450
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: entity = self._find_entity_basestring(entities, token, raiseerr)

--- Finding #2342 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1463
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loader = _TokenStrategyLoad.create(

--- Finding #2343 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1670
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens_removed_from_start_path = len(effective_path) - len(

--- Finding #2344 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1674
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: loader_lead_path_element = self.path[tokens_removed_from_start_path]

--- Finding #2345 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1771
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: assert opt.is_token_strategy == path.is_token

--- Finding #2346 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1906
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: is_token_strategy = False

--- Finding #2347 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 2165
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: __visit_name__ = "token_strategy_load_element"

--- Finding #2348 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 2169
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: is_token_strategy = True

--- Finding #2349 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 2181
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: path = path.token(attr)

--- Finding #2350 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 2255
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: is_token_strategy = False

--- Finding #2351 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 2324
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if attr == _WILDCARD_TOKEN:

--- Finding #2352 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\util.py
Line: 406
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: identity_token: Optional[Any] = None,

--- Finding #2353 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\util.py
Line: 413
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: * ``identity_key(class, ident, identity_token=token)``

--- Finding #2354 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\util.py
Line: 450
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: * ``identity_key(class, row=row, identity_token=token)``

--- Finding #2355 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\util.py
Line: 475
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tuple(util.to_list(ident)), identity_token=identity_token

--- Finding #2356 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\util.py
Line: 479
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: row, identity_token=identity_token

--- Finding #2357 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\writeonly.py
Line: 260
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: value = fn(state, value, initiator or self._append_token)

--- Finding #2358 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\writeonly.py
Line: 304
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: initiator: Optional[AttributeEventToken] = None,

--- Finding #2359 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\base.py
Line: 1251
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: logging_token: str = ...,

--- Finding #2360 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\cache_key.py
Line: 584
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tup = tokens

--- Finding #2361 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\compiler.py
Line: 5640
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: statement = statement.replace(executemany_values, "__EXECMANY_TOKEN__")

--- Finding #2362 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\ddl.py
Line: 355
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: spow = DDL("ALTER TABLE %(table)s SET secretpowers TRUE")

--- Finding #2363 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\ddl.py
Line: 358
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: drop_spow = DDL("ALTER TABLE users SET secretpowers FALSE")

--- Finding #2364 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\functions.py
Line: 981
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = len(self.__names)

--- Finding #2365 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\functions.py
Line: 983
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: if tokens == 2:

--- Finding #2366 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\functions.py
Line: 985
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: elif tokens == 1:

--- Finding #2367 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\naming.py
Line: 113
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: tokens = []

--- Finding #2368 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 2996
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _schema, tname, colname = self._column_tokens

--- Finding #2369 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 3004
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: schema, tname, colname = self._column_tokens

--- Finding #2370 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 3037
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: schema, tname, colname = self._column_tokens

--- Finding #2371 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 3111
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: schema, tname, colname = self._column_tokens

--- Finding #2372 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 3127
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: schema, tname, colname = self._column_tokens

--- Finding #2373 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 3217
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parenttable, tablekey, colname = self._resolve_col_tokens()

--- Finding #2374 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 3261
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parenttable, _, colname = self._resolve_col_tokens()

--- Finding #2375 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 3268
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parenttable, table_key, colname = self._resolve_col_tokens()

--- Finding #2376 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 3299
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: parenttable, table_key, colname = self._resolve_col_tokens()

--- Finding #2377 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py
Line: 358
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: mod = getattr(mod, token)

--- Finding #2378 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\util\typing.py
Line: 537
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: pipe_tokens = re.split(r"\s*\|\s*", annotation)

--- Finding #2379 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\util\typing.py
Line: 538
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: has_none = "None" in pipe_tokens

--- Finding #2380 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\util\typing.py
Line: 542
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: anno_str = "|".join(p for p in pipe_tokens if p != "None")

--- Finding #2381 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\starlette\datastructures.py
Line: 122
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = kwargs.pop("password", self.password)

--- Finding #2382 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\starlette\datastructures.py
Line: 137
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: userpass += f":{password}"

--- Finding #2383 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\starlette\datastructures.py
Line: 173
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: url = str(self.replace(password="********"))

--- Finding #2384 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\starlette\responses.py
Line: 426
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: boundary = token_hex(13)

--- Finding #2385 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\starlette\middleware\sessions.py
Line: 29
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self.signer = itsdangerous.TimestampSigner(str(secret_key))

--- Finding #2386 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\uvicorn\config.py
Line: 115
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: get_password = (lambda: password) if password else None

--- Finding #2387 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\uvicorn\config.py
Line: 223
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ssl_keyfile_password: str | None = None,

--- Finding #2388 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\uvicorn\config.py
Line: 269
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: self.ssl_keyfile_password = ssl_keyfile_password

--- Finding #2389 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\uvicorn\config.py
Line: 410
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=self.ssl_keyfile_password,

--- Finding #2390 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\uvicorn\main.py
Line: 316
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: help="SSL keyfile password",

--- Finding #2391 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\uvicorn\main.py
Line: 473
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ssl_keyfile_password=ssl_keyfile_password,

--- Finding #2392 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\uvicorn\main.py
Line: 527
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ssl_keyfile_password: str | None = None,

--- Finding #2393 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\uvicorn\main.py
Line: 581
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: ssl_keyfile_password=ssl_keyfile_password,

--- Finding #2394 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\uvicorn\protocols\http\h11_impl.py
Line: 144
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: connection = [token.lower().strip() for token in value.split(b",")]

--- Finding #2395 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\uvicorn\protocols\http\httptools_impl.py
Line: 147
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: connection = [token.lower().strip() for token in value.split(b",")]

--- Finding #2396 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\frames.py
Line: 321
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: mask_bytes = secrets.token_bytes(4)

--- Finding #2397 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\frames.py
Line: 321
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: mask_bytes = secrets.token_bytes(4)

--- Finding #2398 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 103
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token_re = re.compile(r"[-!#$%&\'*+.^_`|~0-9a-zA-Z]+")

--- Finding #2399 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 116
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: match = _token_re.match(header, pos)

--- Finding #2400 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 243
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: item, pos = parse_token(header, pos, header_name)

--- Finding #2401 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 315
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: name, pos = parse_token(header, pos, header_name)

--- Finding #2402 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 332
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: value, pos = parse_token(header, pos, header_name)

--- Finding #2403 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 352
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: name, pos = parse_token(header, pos, header_name)

--- Finding #2404 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 438
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: item, pos = parse_token(header, pos, header_name)

--- Finding #2405 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 499
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token68_re = re.compile(r"[A-Za-z0-9-._~+/]+=*")

--- Finding #2406 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 512
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: match = _token68_re.match(header, pos)

--- Finding #2407 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 543
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: scheme, pos = parse_token(header, 0, "Authorization")

--- Finding #2408 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 554
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: basic_credentials, pos = parse_token68(header, pos, "Authorization")

--- Finding #2409 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 565
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = user_pass.split(":", 1)

--- Finding #2410 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\headers.py
Line: 584
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: user_pass = f"{username}:{password}"

--- Finding #2411 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\http11.py
Line: 62
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token_re = re.compile(rb"[-!#$%&\'*+.^_`|~0-9a-zA-Z]+")

--- Finding #2412 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\proxy.py
Line: 38
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: str | None = None

--- Finding #2413 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\proxy.py
Line: 78
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = parsed.password

--- Finding #2414 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\proxy.py
Line: 93
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = urllib.parse.quote(password, safe=DELIMS)

--- Finding #2415 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\uri.py
Line: 40
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password: str | None = None

--- Finding #2416 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\uri.py
Line: 88
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = parsed.password

--- Finding #2417 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\uri.py
Line: 105
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password = urllib.parse.quote(password, safe=DELIMS)

--- Finding #2418 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\utils.py
Line: 22
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: key = secrets.token_bytes(16)

--- Finding #2419 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\utils.py
Line: 22
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: key = secrets.token_bytes(16)

--- Finding #2420 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\asyncio\server.py
Line: 880
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = credentials

--- Finding #2421 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\asyncio\server.py
Line: 944
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: expected_password = credentials_dict[username]

--- Finding #2422 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\asyncio\server.py
Line: 973
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = parse_authorization_basic(authorization)

--- Finding #2423 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\asyncio\server.py
Line: 982
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: valid_credentials = check_credentials(username, password)

--- Finding #2424 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\legacy\auth.py
Line: 22
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = value

--- Finding #2425 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\legacy\auth.py
Line: 98
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = parse_authorization_basic(authorization)

--- Finding #2426 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\legacy\auth.py
Line: 173
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: expected_password = credentials_dict[username]

--- Finding #2427 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\legacy\http.py
Line: 29
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: _token_re = re.compile(rb"[-!#$%&\'*+.^_`|~0-9a-zA-Z]+")

--- Finding #2428 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\sync\server.py
Line: 652
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = credentials

--- Finding #2429 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\sync\server.py
Line: 716
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: expected_password = credentials_dict[username]

--- Finding #2430 ---
Severity: HIGH
Category: Security
File: core\native_extension\.venv\Lib\site-packages\websockets\sync\server.py
Line: 745
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: username, password = parse_authorization_basic(authorization)

--- Finding #2431 ---
Severity: HIGH
Category: Security
File: kernel\core_processor.py
Line: 59
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token="session-id"

--- Finding #2432 ---
Severity: HIGH
Category: Security
File: kernel\core_processor.py
Line: 120
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token: Optional[str] = None,

--- Finding #2433 ---
Severity: HIGH
Category: Security
File: kernel\license_orchestrator.py
Line: 136
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2434 ---
Severity: HIGH
Category: Security
File: kernel\license_orchestrator.py
Line: 217
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=validation_result.session_token,

--- Finding #2435 ---
Severity: HIGH
Category: Security
File: kernel\license_orchestrator.py
Line: 226
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2436 ---
Severity: HIGH
Category: Security
File: kernel\license_orchestrator.py
Line: 246
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2437 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 36
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: def __init__(self, jwt_secret: str, token_expiry_hours: int = 24):

--- Finding #2438 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 36
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: def __init__(self, jwt_secret: str, token_expiry_hours: int = 24):

--- Finding #2439 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 44
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self.jwt_secret = jwt_secret

--- Finding #2440 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 45
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: self.token_expiry_hours = token_expiry_hours

--- Finding #2441 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 46
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self.encryption_key = self._derive_encryption_key(jwt_secret)

--- Finding #2442 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 71
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: timedelta(hours=self.token_expiry_hours)

--- Finding #2443 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 78
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = jwt.encode(

--- Finding #2444 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 85
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: encrypted_token = self._encrypt_token(token)

--- Finding #2445 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 104
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = self._decrypt_token(encrypted_token)

--- Finding #2446 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 172
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: ciphertext = aesgcm.encrypt(nonce, token.encode(), None)

--- Finding #2447 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 189
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: encrypted = base64.b64decode(encrypted_token)

--- Finding #2448 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 196
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_bytes = aesgcm.decrypt(nonce, ciphertext, None)

--- Finding #2449 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 208
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: key = hashlib.sha256(secret.encode()).digest()

--- Finding #2450 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 317
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_data = authenticator.generate_session_token(license)

--- Finding #2451 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 325
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=token_data["token"],

--- Finding #2452 ---
Severity: HIGH
Category: Security
File: license_server\auth.py
Line: 326
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_expires_in=token_data["expires_in"],

--- Finding #2453 ---
Severity: HIGH
Category: Security
File: license_server\blockchain_registry.py
Line: 42
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key: Optional[str] = None,

--- Finding #2454 ---
Severity: HIGH
Category: Security
File: license_server\blockchain_registry.py
Line: 68
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.account = Account.from_key(self.private_key)

--- Finding #2455 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 49
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = rsa.generate_private_key(

--- Finding #2456 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 56
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: public_key = private_key.public_key()

--- Finding #2457 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 59
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_pem = private_key.private_bytes(

--- Finding #2458 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 118
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key = serialization.load_pem_private_key(

--- Finding #2459 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 120
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=None,

--- Finding #2460 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 125
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: signature = private_key.sign(

--- Finding #2461 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 267
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token = hmac.new(

--- Finding #2462 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 300
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: expected_token = self.generate_hmac_token(

--- Finding #2463 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 386
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: server_private_key=server_key_pair["private_key"]

--- Finding #2464 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 393
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: print("\n=== HMAC TOKEN ===")

--- Finding #2465 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 396
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret_key = "shared_secret_from_license"

--- Finding #2466 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 398
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: hmac_token = authenticator.generate_hmac_token(

--- Finding #2467 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 402
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret_key=secret_key

--- Finding #2468 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 407
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: verification = authenticator.verify_hmac_token(

--- Finding #2469 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 411
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token=hmac_token,

--- Finding #2470 ---
Severity: HIGH
Category: Security
File: license_server\challenge_response.py
Line: 412
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret_key=secret_key

--- Finding #2471 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 427
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: def __init__(self, private_key_pem: Optional[str] = None):

--- Finding #2472 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 435
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.private_key = serialization.load_pem_private_key(

--- Finding #2473 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 437
Issue: Potential hardcoded secret: password
Recommendation: Use environment variables or secure vault
Code: password=None

--- Finding #2474 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 441
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.private_key = rsa.generate_private_key(

--- Finding #2475 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 446
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.public_key = self.private_key.public_key()

--- Finding #2476 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 459
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: signature = self.private_key.sign(

--- Finding #2477 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 512
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: private_key_pem: Optional[str] = None

--- Finding #2478 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 536
Issue: Potential hardcoded secret: private_key
Recommendation: Use environment variables or secure vault
Code: self.challenge_client = ChallengeResponseClient(private_key_pem)

--- Finding #2479 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 575
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2480 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 612
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token="",

--- Finding #2481 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 632
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=result.session_token or "",

--- Finding #2482 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 649
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=result.session_token or "",

--- Finding #2483 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 730
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2484 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 753
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=data.get("session_token"),

--- Finding #2485 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 772
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2486 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 790
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2487 ---
Severity: HIGH
Category: Security
File: license_server\enhanced_client.py
Line: 814
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2488 ---
Severity: HIGH
Category: Security
File: license_server\main.py
Line: 55
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: "  JWT_SECRET=your_generated_key_here"

--- Finding #2489 ---
Severity: HIGH
Category: Security
File: license_server\models.py
Line: 154
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token: Optional[str] = None

--- Finding #2490 ---
Severity: HIGH
Category: Security
File: license_server\models.py
Line: 155
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_expires_in: Optional[int] = None  # seconds

--- Finding #2491 ---
Severity: HIGH
Category: Security
File: license_server\models.py
Line: 250
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: unique_id = secrets.token_hex(4).upper()

--- Finding #2492 ---
Severity: HIGH
Category: Security
File: license_server\models.py
Line: 250
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: unique_id = secrets.token_hex(4).upper()

--- Finding #2493 ---
Severity: HIGH
Category: Security
File: license_server\setup_local_db.py
Line: 322
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key_1 = str(uuid.uuid4())

--- Finding #2494 ---
Severity: HIGH
Category: Security
File: license_server\setup_local_db.py
Line: 385
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: api_key_count = cursor.fetchone()[0]

--- Finding #2495 ---
Severity: HIGH
Category: Security
File: license_server\threat_detector.py
Line: 142
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: token_key = f"token_usage:{license_key}"

--- Finding #2496 ---
Severity: HIGH
Category: Security
File: license_server\threat_detector.py
Line: 143
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: last_usage = await self.redis.hgetall(token_key)

--- Finding #2497 ---
Severity: HIGH
Category: Security
File: license_server\threat_detector.py
Line: 161
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: await self.redis.hset(token_key, mapping={

--- Finding #2498 ---
Severity: HIGH
Category: Security
File: license_server\two_factor_auth.py
Line: 61
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: self.totp_clients = {}  # Per-user TOTP secrets

--- Finding #2499 ---
Severity: HIGH
Category: Security
File: license_server\two_factor_auth.py
Line: 219
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = pyotp.random_base32()

--- Finding #2500 ---
Severity: HIGH
Category: Security
File: license_server\two_factor_auth.py
Line: 222
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: totp_uri = pyotp.totp.TOTP(secret).provisioning_uri(

--- Finding #2501 ---
Severity: HIGH
Category: Security
File: license_server\two_factor_auth.py
Line: 240
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: secret = await self.redis.get(f"totp_secret:{user_id}")

--- Finding #2502 ---
Severity: HIGH
Category: Security
File: license_server\two_factor_auth.py
Line: 245
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: totp = pyotp.TOTP(secret)

--- Finding #2503 ---
Severity: HIGH
Category: Security
File: license_server\validation_client.py
Line: 105
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2504 ---
Severity: HIGH
Category: Security
File: license_server\validation_client.py
Line: 241
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2505 ---
Severity: HIGH
Category: Security
File: license_server\validation_client.py
Line: 247
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token = data.get("session_token")

--- Finding #2506 ---
Severity: HIGH
Category: Security
File: license_server\validation_client.py
Line: 256
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=session_token,

--- Finding #2507 ---
Severity: HIGH
Category: Security
File: license_server\validation_client.py
Line: 275
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2508 ---
Severity: HIGH
Category: Security
File: license_server\validation_client.py
Line: 277
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: error="No cached validation token available"

--- Finding #2509 ---
Severity: HIGH
Category: Security
File: license_server\validation_client.py
Line: 288
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token=None,

--- Finding #2510 ---
Severity: HIGH
Category: Security
File: license_server\validation_client.py
Line: 290
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: error="Cached validation token expired"

--- Finding #2511 ---
Severity: HIGH
Category: Security
File: license_server\db_adapters\sqlite_adapter.py
Line: 469
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: session_token = session_data.get('session_token')

--- Finding #2512 ---
Severity: HIGH
Category: Security
File: license_server\db_adapters\sqlite_adapter.py
Line: 519
Issue: Potential hardcoded secret: token
Recommendation: Use environment variables or secure vault
Code: WHERE s.session_token = ? AND s.is_active = 1

--- Finding #2513 ---
Severity: HIGH
Category: Security
File: license_server\db_adapters\sqlite_adapter.py
Line: 535
Issue: Potential hardcoded secret: api_key
Recommendation: Use environment variables or secure vault
Code: SELECT * FROM api_keys WHERE key = ? AND is_active = 1

--- Finding #2514 ---
Severity: HIGH
Category: Security
File: license_server\security\input_validator.py
Line: 44
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: LICENSE_SECRET_KEY = os.environ.get('LICENSE_SECRET_KEY')

--- Finding #2515 ---
Severity: HIGH
Category: Security
File: license_server\security\input_validator.py
Line: 51
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: "  LICENSE_SECRET_KEY=your_generated_key_here"

--- Finding #2516 ---
Severity: HIGH
Category: Security
File: license_server\security\input_validator.py
Line: 97
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: signature_input = f"{base_key}:{tier}:{cls.LICENSE_SECRET_KEY}"

--- Finding #2517 ---
Severity: HIGH
Category: Security
File: license_server\security\input_validator.py
Line: 134
Issue: Potential hardcoded secret: secret
Recommendation: Use environment variables or secure vault
Code: signature_input = f"{base_key}:{tier}:{cls.LICENSE_SECRET_KEY}"

--- Finding #2518 ---
Severity: MEDIUM
Category: Security
File: config/settings.py
Line: 0
Issue: Debug mode may be enabled by default
Recommendation: Ensure DEBUG defaults to False in production

--- Finding #2519 ---
Severity: MEDIUM
Category: Performance
File: empirical_codebase_investigation.py
Line: 313
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2520 ---
Severity: MEDIUM
Category: Performance
File: empirical_codebase_investigation.py
Line: 314
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2521 ---
Severity: MEDIUM
Category: Performance
File: empirical_codebase_investigation.py
Line: 321
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2522 ---
Severity: MEDIUM
Category: Performance
File: migrate_to_postgresql.py
Line: 120
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2523 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 3
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2524 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 6
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2525 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 9
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2526 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 26
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2527 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 43
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2528 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 58
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2529 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 60
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2530 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 86
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2531 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 89
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2532 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 91
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2533 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 96
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2534 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 99
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2535 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 101
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2536 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 106
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2537 ---
Severity: MEDIUM
Category: Performance
File: phase_a_select_star_audit.py
Line: 109
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2538 ---
Severity: MEDIUM
Category: Performance
File: business\db_handler.py
Line: 168
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2539 ---
Severity: MEDIUM
Category: Performance
File: business\db_handler.py
Line: 191
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2540 ---
Severity: MEDIUM
Category: Performance
File: business\db_handler.py
Line: 274
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2541 ---
Severity: MEDIUM
Category: Performance
File: core\local_database.py
Line: 279
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2542 ---
Severity: MEDIUM
Category: Performance
File: core\local_database.py
Line: 286
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2543 ---
Severity: MEDIUM
Category: Performance
File: core\local_database.py
Line: 388
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2544 ---
Severity: MEDIUM
Category: Performance
File: core\local_database.py
Line: 500
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2545 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\typing_extensions.py
Line: 2312
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2546 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\typing_extensions.py
Line: 2313
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2547 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\coverage\sqldata.py
Line: 384
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2548 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\typing_extensions.py
Line: 1989
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2549 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\typing_extensions.py
Line: 1990
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2550 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\base.py
Line: 323
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2551 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\base.py
Line: 131
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2552 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\base.py
Line: 2366
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2553 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\base.py
Line: 2367
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2554 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\base.py
Line: 3013
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2555 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\base.py
Line: 3014
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2556 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\cursor.py
Line: 621
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2557 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\cursor.py
Line: 631
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2558 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\cursor.py
Line: 1226
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2559 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\events.py
Line: 1928
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2560 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 2147
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2561 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 2148
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2562 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 2158
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2563 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 2159
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2564 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\relationships.py
Line: 890
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2565 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\relationships.py
Line: 908
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2566 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\relationships.py
Line: 944
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2567 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\relationships.py
Line: 1007
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2568 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\util.py
Line: 457
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2569 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\elements.py
Line: 2257
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2570 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\_elements_constructors.py
Line: 1613
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2571 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\_elements_constructors.py
Line: 1629
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2572 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\_elements_constructors.py
Line: 1635
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2573 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\_elements_constructors.py
Line: 1649
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2574 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\_selectable_constructors.py
Line: 70
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2575 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\requirements.py
Line: 99
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2576 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\requirements.py
Line: 1879
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2577 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\suite\test_reflection.py
Line: 150
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2578 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\suite\test_reflection.py
Line: 513
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2579 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\suite\test_reflection.py
Line: 846
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2580 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\suite\test_reflection.py
Line: 864
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2581 ---
Severity: MEDIUM
Category: Performance
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\suite\test_reflection.py
Line: 2674
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2582 ---
Severity: MEDIUM
Category: Performance
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_cve_2026_007_websocket_injection.py
Line: 120
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2583 ---
Severity: MEDIUM
Category: Performance
File: license_server\auth.py
Line: 246
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2584 ---
Severity: MEDIUM
Category: Performance
File: license_server\db_adapters\sqlite_adapter.py
Line: 73
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2585 ---
Severity: MEDIUM
Category: Performance
File: license_server\db_adapters\sqlite_adapter.py
Line: 292
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2586 ---
Severity: MEDIUM
Category: Performance
File: license_server\db_adapters\sqlite_adapter.py
Line: 297
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2587 ---
Severity: MEDIUM
Category: Performance
File: license_server\db_adapters\sqlite_adapter.py
Line: 386
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2588 ---
Severity: MEDIUM
Category: Performance
File: license_server\db_adapters\sqlite_adapter.py
Line: 535
Issue: SELECT * query (retrieves unnecessary columns)
Recommendation: Specify required columns explicitly

--- Finding #2589 ---
Severity: LOW
Category: Quality
File: core\backup_manager.py
Line: 534
Issue: Missing docstring for function '__repr__'
Recommendation: Add function docstring

--- Finding #2590 ---
Severity: LOW
Category: Quality
File: core\connection_pool.py
Line: 361
Issue: Missing docstring for function '__enter__'
Recommendation: Add function docstring

--- Finding #2591 ---
Severity: LOW
Category: Quality
File: core\connection_pool.py
Line: 364
Issue: Missing docstring for function '__exit__'
Recommendation: Add function docstring

--- Finding #2592 ---
Severity: LOW
Category: Quality
File: core\connection_pool.py
Line: 390
Issue: Missing docstring for function '__init__'
Recommendation: Add function docstring

--- Finding #2593 ---
Severity: LOW
Category: Quality
File: core\connection_pool.py
Line: 463
Issue: Missing docstring for function '__enter__'
Recommendation: Add function docstring

--- Finding #2594 ---
Severity: LOW
Category: Quality
File: core\connection_pool.py
Line: 466
Issue: Missing docstring for function '__exit__'
Recommendation: Add function docstring

--- Finding #2595 ---
Severity: INFO
Category: Quality
File: empirical_codebase_investigation.py
Line: 375
Issue: TODO/FIXME comment: # Check for TODO comments
Recommendation: Address or document TODO items

--- Finding #2596 ---
Severity: INFO
Category: Quality
File: empirical_codebase_investigation.py
Line: 382
Issue: TODO/FIXME comment: if 'TODO' in line or 'FIXME' in line or 'HACK' in line:
Recommendation: Address or document TODO items

--- Finding #2597 ---
Severity: INFO
Category: Quality
File: empirical_codebase_investigation.py
Line: 389
Issue: TODO/FIXME comment: finding=f"TODO/FIXME comment: {line.strip()[:80]}",
Recommendation: Address or document TODO items

--- Finding #2598 ---
Severity: INFO
Category: Quality
File: empirical_codebase_investigation.py
Line: 390
Issue: TODO/FIXME comment: recommendation="Address or document TODO items"
Recommendation: Address or document TODO items

--- Finding #2599 ---
Severity: INFO
Category: Quality
File: empirical_investigation.py
Line: 260
Issue: TODO/FIXME comment: # Check for TODO/FIXME
Recommendation: Address or document TODO items

--- Finding #2600 ---
Severity: INFO
Category: Quality
File: empirical_investigation.py
Line: 261
Issue: TODO/FIXME comment: print("\n[6.2] Scanning for TODO/FIXME markers...")
Recommendation: Address or document TODO items

--- Finding #2601 ---
Severity: INFO
Category: Quality
File: empirical_investigation.py
Line: 272
Issue: TODO/FIXME comment: if 'TODO' in line or 'FIXME' in line or 'BUG' in line:
Recommendation: Address or document TODO items

--- Finding #2602 ---
Severity: INFO
Category: Quality
File: empirical_investigation.py
Line: 275
Issue: TODO/FIXME comment: print(f"  Found {todo_count} TODO/FIXME markers")
Recommendation: Address or document TODO items

--- Finding #2603 ---
Severity: INFO
Category: Quality
File: api\websocket.py
Line: 103
Issue: TODO/FIXME comment: # TODO: Integrate with api/middleware/auth.py
Recommendation: Address or document TODO items

--- Finding #2604 ---
Severity: INFO
Category: Quality
File: api\middleware\auth_impl.py
Line: 77
Issue: TODO/FIXME comment: # TODO: Store hashed key in database for persistence
Recommendation: Address or document TODO items

--- Finding #2605 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\typing_extensions.py
Line: 3319
Issue: TODO/FIXME comment: # TODO: Use inspect.VALUE here, and make the annotations lazily evaluated
Recommendation: Address or document TODO items

--- Finding #2606 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\anyio\_core\_fileio.py
Line: 421
Issue: TODO/FIXME comment: def info(self) -> Any:  # TODO: add return type annotation when Typeshed gets it
Recommendation: Address or document TODO items

--- Finding #2607 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\cffi\cparser.py
Line: 209
Issue: TODO/FIXME comment: # BIG HACK: replace WINAPI or __stdcall with "volatile const".
Recommendation: Address or document TODO items

--- Finding #2608 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\cffi\cparser.py
Line: 737
Issue: TODO/FIXME comment: # the 'quals' on the result type are ignored.  HACK: we absure them
Recommendation: Address or document TODO items

--- Finding #2609 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\click\_termui_impl.py
Line: 535
Issue: TODO/FIXME comment: # TODO: This never terminates if the passed generator never terminates.
Recommendation: Address or document TODO items

--- Finding #2610 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\coverage\parser.py
Line: 574
Issue: TODO/FIXME comment: # TODO: Shouldn't the cause messages join with "and" instead of "or"?
Recommendation: Address or document TODO items

--- Finding #2611 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\coverage\sysmon.py
Line: 202
Issue: TODO/FIXME comment: # TODO: should_start_context and switch_context are unused!
Recommendation: Address or document TODO items

--- Finding #2612 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\coverage\sysmon.py
Line: 208
Issue: TODO/FIXME comment: # TODO: warn is unused.
Recommendation: Address or document TODO items

--- Finding #2613 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Math\Numbers.py
Line: 36
Issue: TODO/FIXME comment: if os.getenv("PYCRYPTODOME_DISABLE_GMP"):
Recommendation: Address or document TODO items

--- Finding #2614 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\SelfTest\Hash\test_keccak.py
Line: 141
Issue: TODO/FIXME comment: # TODO: add ExtremelyLong tests
Recommendation: Address or document TODO items

--- Finding #2615 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\SelfTest\PublicKey\test_RSA.py
Line: 45
Issue: TODO/FIXME comment: # TODO: PyCryptodome treats the message as starting *after* the leading "00"
Recommendation: Address or document TODO items

--- Finding #2616 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\SelfTest\PublicKey\test_RSA.py
Line: 46
Issue: TODO/FIXME comment: # TODO: That behaviour should probably be changed in the future.
Recommendation: Address or document TODO items

--- Finding #2617 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Util\number.py
Line: 360
Issue: TODO/FIXME comment: # TODO: maybe we shouldn't abort but rather start over.
Recommendation: Address or document TODO items

--- Finding #2618 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Util\RFC1751.py
Line: 276
Issue: TODO/FIXME comment: "GUST", "GWEN", "GWYN", "HAAG", "HAAS", "HACK", "HAIL", "HAIR",
Recommendation: Address or document TODO items

--- Finding #2619 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\Cryptodome\Util\_raw_api.py
Line: 102
Issue: TODO/FIXME comment: if hasattr(ffi, "RTLD_DEEPBIND") and not os.getenv('PYCRYPTODOME_DISABLE_DEEPBIN
Recommendation: Address or document TODO items

--- Finding #2620 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\cryptography\hazmat\primitives\asymmetric\rsa.py
Line: 227
Issue: TODO/FIXME comment: # TODO: Replace with lcm(p - 1, q - 1) once the minimum
Recommendation: Address or document TODO items

--- Finding #2621 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\cryptography\x509\name.py
Line: 356
Issue: TODO/FIXME comment: # TODO: this is relatively expensive, if this looks like a bottleneck
Recommendation: Address or document TODO items

--- Finding #2622 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 1079
Issue: TODO/FIXME comment: # TODO parse attributes or validate publickey
Recommendation: Address or document TODO items

--- Finding #2623 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\ecdsa\keys.py
Line: 1204
Issue: TODO/FIXME comment: # TODO: "BEGIN ECPARAMETERS"
Recommendation: Address or document TODO items

--- Finding #2624 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\applications.py
Line: 931
Issue: TODO/FIXME comment: # TODO: remove when discarding the openapi_prefix parameter
Recommendation: Address or document TODO items

--- Finding #2625 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\encoders.py
Line: 42
Issue: TODO/FIXME comment: # TODO: pv2 should this return strings instead?
Recommendation: Address or document TODO items

--- Finding #2626 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\routing.py
Line: 1296
Issue: TODO/FIXME comment: # TODO: deprecate this once the lifespan (or alternative) interface is improved
Recommendation: Address or document TODO items

--- Finding #2627 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\routing.py
Line: 4872
Issue: TODO/FIXME comment: # TODO: remove this once the lifespan (or alternative) interface is improved
Recommendation: Address or document TODO items

--- Finding #2628 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\routing.py
Line: 4888
Issue: TODO/FIXME comment: # TODO: remove this once the lifespan (or alternative) interface is improved
Recommendation: Address or document TODO items

--- Finding #2629 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\routing.py
Line: 4904
Issue: TODO/FIXME comment: # TODO: remove this once the lifespan (or alternative) interface is improved
Recommendation: Address or document TODO items

--- Finding #2630 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\dependencies\utils.py
Line: 607
Issue: TODO/FIXME comment: # TODO: remove this parameter later, no longer used, not removing it yet as some
Recommendation: Address or document TODO items

--- Finding #2631 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\openapi\utils.py
Line: 346
Issue: TODO/FIXME comment: # TODO: probably make status_code a default class attribute for all
Recommendation: Address or document TODO items

--- Finding #2632 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\_compat\shared.py
Line: 179
Issue: TODO/FIXME comment: # TODO: remove this function once the required version of Pydantic fully
Recommendation: Address or document TODO items

--- Finding #2633 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\_compat\shared.py
Line: 191
Issue: TODO/FIXME comment: # TODO: remove this function once the required version of Pydantic fully
Recommendation: Address or document TODO items

--- Finding #2634 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\_compat\v2.py
Line: 45
Issue: TODO/FIXME comment: # TODO: remove when this is merged (or equivalent): https://github.com/pydantic/
Recommendation: Address or document TODO items

--- Finding #2635 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\_compat\v2.py
Line: 60
Issue: TODO/FIXME comment: # TODO: remove when dropping support for Pydantic < v2.12.3
Recommendation: Address or document TODO items

--- Finding #2636 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\_compat\v2.py
Line: 86
Issue: TODO/FIXME comment: # TODO: remove when dropping support for Pydantic < v2.12.3
Recommendation: Address or document TODO items

--- Finding #2637 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\_compat\v2.py
Line: 140
Issue: TODO/FIXME comment: # TODO: remove after setting the min Pydantic to v2.12.3
Recommendation: Address or document TODO items

--- Finding #2638 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\fastapi\_compat\v2.py
Line: 264
Issue: TODO/FIXME comment: # TODO remove when deprecating Pydantic v1
Recommendation: Address or document TODO items

--- Finding #2639 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\greenlet\tests\test_greenlet.py
Line: 25
Issue: TODO/FIXME comment: # TODO: Refactor into separate test files. For example,
Recommendation: Address or document TODO items

--- Finding #2640 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\greenlet\tests\test_greenlet.py
Line: 293
Issue: TODO/FIXME comment: # TODO: FIXME Make that work.
Recommendation: Address or document TODO items

--- Finding #2641 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\greenlet\tests\test_greenlet.py
Line: 805
Issue: TODO/FIXME comment: # XXX: FIXME: Is there a better way?
Recommendation: Address or document TODO items

--- Finding #2642 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\greenlet\tests\test_greenlet_trash.py
Line: 65
Issue: TODO/FIXME comment: # deallocations have occurred. TODO: I wish we had a better way to do
Recommendation: Address or document TODO items

--- Finding #2643 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\greenlet\tests\test_leaks.py
Line: 246
Issue: TODO/FIXME comment: # TODO: Figure out how to make this work!
Recommendation: Address or document TODO items

--- Finding #2644 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\greenlet\tests\__init__.py
Line: 91
Issue: TODO/FIXME comment: # TODO: We could add an API that calls us back when a particular main greenlet i
Recommendation: Address or document TODO items

--- Finding #2645 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\h11\_events.py
Line: 310
Issue: TODO/FIXME comment: # XX FIXME: "A recipient MUST ignore (or consider as an error) any fields that
Recommendation: Address or document TODO items

--- Finding #2646 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\h11\_readers.py
Line: 186
Issue: TODO/FIXME comment: # XX FIXME: we discard chunk extensions. Does anyone care?
Recommendation: Address or document TODO items

--- Finding #2647 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\h11\_writers.py
Line: 54
Issue: TODO/FIXME comment: # XX FIXME: could at least make an effort to pull out the status message
Recommendation: Address or document TODO items

--- Finding #2648 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\iniconfig\__init__.py
Line: 64
Issue: TODO/FIXME comment: # TODO: investigate possible mypy bug wrt matching the passed over data
Recommendation: Address or document TODO items

--- Finding #2649 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\multivolumefile\__init__.py
Line: 300
Issue: TODO/FIXME comment: # FIXME
Recommendation: Address or document TODO items

--- Finding #2650 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\conftest.py
Line: 119
Issue: TODO/FIXME comment: # FIXME when yield tests are gone.
Recommendation: Address or document TODO items

--- Finding #2651 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\__init__.py
Line: 941
Issue: TODO/FIXME comment: # TODO: Remove the environment variable entirely now that it is "weak"
Recommendation: Address or document TODO items

--- Finding #2652 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 568
Issue: TODO/FIXME comment: # TODO: ARM MSVC
Recommendation: Address or document TODO items

--- Finding #2653 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 863
Issue: TODO/FIXME comment: # TODO: don't write if the cache doesn't change
Recommendation: Address or document TODO items

--- Finding #2654 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 1342
Issue: TODO/FIXME comment: # FIXME: that's not a safe way to increase the rank for
Recommendation: Address or document TODO items

--- Finding #2655 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 2489
Issue: TODO/FIXME comment: # TODO:
Recommendation: Address or document TODO items

--- Finding #2656 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\ccompiler_opt.py
Line: 2530
Issue: TODO/FIXME comment: # TODO: add support for 'markdown' format
Recommendation: Address or document TODO items

--- Finding #2657 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\misc_util.py
Line: 1887
Issue: TODO/FIXME comment: if sys.platform=='win32' and os.environ.get('SVN_ASP_DOT_NET_HACK', None):
Recommendation: Address or document TODO items

--- Finding #2658 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\npy_pkg_config.py
Line: 306
Issue: TODO/FIXME comment: # FIXME: document this. If pkgname is defined in the variables section, and
Recommendation: Address or document TODO items

--- Finding #2659 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\npy_pkg_config.py
Line: 372
Issue: TODO/FIXME comment: # TODO:
Recommendation: Address or document TODO items

--- Finding #2660 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\command\build_ext.py
Line: 335
Issue: TODO/FIXME comment: # FIXME: In the case where there are more than two packages,
Recommendation: Address or document TODO items

--- Finding #2661 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\command\build_src.py
Line: 548
Issue: TODO/FIXME comment: #XXX TODO: --inplace support for sdist command
Recommendation: Address or document TODO items

--- Finding #2662 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\fcompiler\gnu.py
Line: 254
Issue: TODO/FIXME comment: # TODO: could use -Xlinker here, if it's supported
Recommendation: Address or document TODO items

--- Finding #2663 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\fcompiler\intel.py
Line: 24
Issue: TODO/FIXME comment: # TODO: could use -Xlinker here, if it's supported
Recommendation: Address or document TODO items

--- Finding #2664 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\distutils\fcompiler\__init__.py
Line: 1032
Issue: TODO/FIXME comment: # TODO: implement get_f90flags and use it in _compile similarly to get_f77flags
Recommendation: Address or document TODO items

--- Finding #2665 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\capi_maps.py
Line: 249
Issue: TODO/FIXME comment: # TODO: support Fortran `len` function with optional kind parameter
Recommendation: Address or document TODO items

--- Finding #2666 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\capi_maps.py
Line: 501
Issue: TODO/FIXME comment: # TODO: Evaluate intent_flags here.
Recommendation: Address or document TODO items

--- Finding #2667 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\cfuncs.py
Line: 745
Issue: TODO/FIXME comment: /* TODO: change the type of `len` so that we can remove this */
Recommendation: Address or document TODO items

--- Finding #2668 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\cfuncs.py
Line: 805
Issue: TODO/FIXME comment: // TODO: update when numpy will support 1-byte and
Recommendation: Address or document TODO items

--- Finding #2669 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\cfuncs.py
Line: 830
Issue: TODO/FIXME comment: /* TODO: This error (and most other) error handling needs cleaning. */
Recommendation: Address or document TODO items

--- Finding #2670 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\cfuncs.py
Line: 852
Issue: TODO/FIXME comment: # TODO: These should be dynamically generated, too many mapped to int things,
Recommendation: Address or document TODO items

--- Finding #2671 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\crackfortran.py
Line: 133
Issue: TODO/FIXME comment: TODO:
Recommendation: Address or document TODO items

--- Finding #2672 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\crackfortran.py
Line: 2036
Issue: TODO/FIXME comment: TODO:
Recommendation: Address or document TODO items

--- Finding #2673 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\crackfortran.py
Line: 2469
Issue: TODO/FIXME comment: # TODO: test .eq., .neq., etc replacements.
Recommendation: Address or document TODO items

--- Finding #2674 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\crackfortran.py
Line: 2515
Issue: TODO/FIXME comment: outmess(f'get_parameters[TODO]: '
Recommendation: Address or document TODO items

--- Finding #2675 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\crackfortran.py
Line: 2558
Issue: TODO/FIXME comment: # TODO: use symbolic from PR #19805
Recommendation: Address or document TODO items

--- Finding #2676 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\f2py2e.py
Line: 463
Issue: TODO/FIXME comment: # TODO: Remove all this when scaninputline is replaced
Recommendation: Address or document TODO items

--- Finding #2677 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\f2py2e.py
Line: 655
Issue: TODO/FIXME comment: # TODO: Once distutils is dropped completely, i.e. min_ver >= 3.12, unify into -
Recommendation: Address or document TODO items

--- Finding #2678 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\symbolic.py
Line: 23
Issue: TODO/FIXME comment: # TODO: support logical constants (Op.BOOLEAN)
Recommendation: Address or document TODO items

--- Finding #2679 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\symbolic.py
Line: 24
Issue: TODO/FIXME comment: # TODO: support logical operators (.AND., ...)
Recommendation: Address or document TODO items

--- Finding #2680 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\symbolic.py
Line: 25
Issue: TODO/FIXME comment: # TODO: support defined operators (.MYOP., ...)
Recommendation: Address or document TODO items

--- Finding #2681 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\symbolic.py
Line: 519
Issue: TODO/FIXME comment: # TODO: other kind not used
Recommendation: Address or document TODO items

--- Finding #2682 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\symbolic.py
Line: 569
Issue: TODO/FIXME comment: # TODO: implement a method for deciding when __call__ should
Recommendation: Address or document TODO items

--- Finding #2683 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\symbolic.py
Line: 810
Issue: TODO/FIXME comment: # TODO: determine correct kind
Recommendation: Address or document TODO items

--- Finding #2684 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\symbolic.py
Line: 845
Issue: TODO/FIXME comment: # TODO: determine correct kind
Recommendation: Address or document TODO items

--- Finding #2685 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\symbolic.py
Line: 895
Issue: TODO/FIXME comment: # TODO: denom kind not used
Recommendation: Address or document TODO items

--- Finding #2686 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\symbolic.py
Line: 1107
Issue: TODO/FIXME comment: # TODO: find common divisor of coefficients
Recommendation: Address or document TODO items

--- Finding #2687 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\_isocbind.py
Line: 55
Issue: TODO/FIXME comment: # TODO: See gh-25229
Recommendation: Address or document TODO items

--- Finding #2688 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_docs.py
Line: 66
Issue: TODO/FIXME comment: # TODO: implement test methods for other example Fortran codes
Recommendation: Address or document TODO items

--- Finding #2689 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 415
Issue: TODO/FIXME comment: # TODO: Clean up to prevent passing --overwrite-signature
Recommendation: Address or document TODO items

--- Finding #2690 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 514
Issue: TODO/FIXME comment: TODO: Test to ensure this has no effect without --latex-doc
Recommendation: Address or document TODO items

--- Finding #2691 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 658
Issue: TODO/FIXME comment: TODO: Document this in the help string
Recommendation: Address or document TODO items

--- Finding #2692 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 701
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2693 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 710
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2694 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 766
Issue: TODO/FIXME comment: # TODO: f2py2e should not call sys.exit() after printing the version
Recommendation: Address or document TODO items

--- Finding #2695 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 840
Issue: TODO/FIXME comment: # TODO: These should be tested separately
Recommendation: Address or document TODO items

--- Finding #2696 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 846
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2697 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 854
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2698 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 862
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2699 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 870
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2700 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 878
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2701 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 886
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2702 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 894
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2703 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 902
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2704 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 910
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2705 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 918
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2706 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 926
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2707 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 934
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2708 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 942
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2709 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 950
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2710 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 958
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2711 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 966
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2712 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 974
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2713 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\f2py\tests\test_f2py2e.py
Line: 982
Issue: TODO/FIXME comment: # TODO: populate
Recommendation: Address or document TODO items

--- Finding #2714 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\mixins.py
Line: 166
Issue: TODO/FIXME comment: # TODO: handle the optional third argument for __pow__?
Recommendation: Address or document TODO items

--- Finding #2715 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_datasource.py
Line: 71
Issue: TODO/FIXME comment: # TODO: .zip support, .tar support?
Recommendation: Address or document TODO items

--- Finding #2716 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_datasource.py
Line: 331
Issue: TODO/FIXME comment: # TODO: Doesn't handle compressed files!
Recommendation: Address or document TODO items

--- Finding #2717 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_datasource.py
Line: 397
Issue: TODO/FIXME comment: # TODO:  This should be more robust.  Handles case where path includes
Recommendation: Address or document TODO items

--- Finding #2718 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_datasource.py
Line: 511
Issue: TODO/FIXME comment: # TODO: There is no support for opening a file for writing which
Recommendation: Address or document TODO items

--- Finding #2719 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_datasource.py
Line: 514
Issue: TODO/FIXME comment: # TODO: Add a ``subdir`` parameter for specifying the subdirectory
Recommendation: Address or document TODO items

--- Finding #2720 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_function_base_impl.py
Line: 874
Issue: TODO/FIXME comment: # TODO: This preserves the Python int, float, complex manually to get the
Recommendation: Address or document TODO items

--- Finding #2721 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_nanfunctions_impl.py
Line: 1670
Issue: TODO/FIXME comment: # TODO: What to do when arr1d = [1, np.nan] and weights = [0, 1]?
Recommendation: Address or document TODO items

--- Finding #2722 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\_npyio_impl.py
Line: 249
Issue: TODO/FIXME comment: # FIXME: This seems like it will copy strings around
Recommendation: Address or document TODO items

--- Finding #2723 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\tests\test_function_base.py
Line: 3880
Issue: TODO/FIXME comment: # TODO: Note that times have dubious rounding as of fixing NaTs!
Recommendation: Address or document TODO items

--- Finding #2724 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\tests\test_function_base.py
Line: 4715
Issue: TODO/FIXME comment: # TODO: Median does not support Datetime, due to `mean`.
Recommendation: Address or document TODO items

--- Finding #2725 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\lib\tests\test_io.py
Line: 339
Issue: TODO/FIXME comment: # TODO: specify exact message
Recommendation: Address or document TODO items

--- Finding #2726 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\linalg\tests\test_linalg.py
Line: 1072
Issue: TODO/FIXME comment: # FIXME the 'e' dtype might work in future
Recommendation: Address or document TODO items

--- Finding #2727 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\ma\core.py
Line: 225
Issue: TODO/FIXME comment: # TODO: This is probably a mess, but should best preserve behavior?
Recommendation: Address or document TODO items

--- Finding #2728 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\ma\core.py
Line: 469
Issue: TODO/FIXME comment: # TODO: It seems better to always store a valid fill_value, the oddity
Recommendation: Address or document TODO items

--- Finding #2729 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\ma\core.py
Line: 2904
Issue: TODO/FIXME comment: # FIXME: should we set `_data._sharedmask = True`?
Recommendation: Address or document TODO items

--- Finding #2730 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\ma\core.py
Line: 4739
Issue: TODO/FIXME comment: # TODO: We don't actually support K, so use A instead.  We could
Recommendation: Address or document TODO items

--- Finding #2731 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\ma\core.py
Line: 7072
Issue: TODO/FIXME comment: # TODO: For methods with a docstring "Parameters" section, that do not already
Recommendation: Address or document TODO items

--- Finding #2732 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\ma\tests\test_core.py
Line: 5641
Issue: TODO/FIXME comment: # TODO: Test masked_object, masked_equal, ...
Recommendation: Address or document TODO items

--- Finding #2733 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\ma\tests\test_old_ma.py
Line: 716
Issue: TODO/FIXME comment: # TODO FIXME: Find out what the following raises a warning in r8247
Recommendation: Address or document TODO items

--- Finding #2734 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\polynomial\chebyshev.py
Line: 796
Issue: TODO/FIXME comment: raise ZeroDivisionError  # FIXME: add message with details to exception
Recommendation: Address or document TODO items

--- Finding #2735 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\polynomial\polynomial.py
Line: 404
Issue: TODO/FIXME comment: raise ZeroDivisionError  # FIXME: add message with details to exception
Recommendation: Address or document TODO items

--- Finding #2736 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\polynomial\polyutils.py
Line: 536
Issue: TODO/FIXME comment: raise ZeroDivisionError  # FIXME: add message with details to exception
Recommendation: Address or document TODO items

--- Finding #2737 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\polynomial\_polybase.py
Line: 432
Issue: TODO/FIXME comment: # TODO: we're stuck with disabling math formatting until we handle
Recommendation: Address or document TODO items

--- Finding #2738 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\random\tests\test_random.py
Line: 1065
Issue: TODO/FIXME comment: # TODO: Include test for randint once it can broadcast
Recommendation: Address or document TODO items

--- Finding #2739 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\arrayprint.py
Line: 1571
Issue: TODO/FIXME comment: # TODO: Custom repr for user DTypes, logic should likely move.
Recommendation: Address or document TODO items

--- Finding #2740 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\fromnumeric.py
Line: 41
Issue: TODO/FIXME comment: # but this follows what was done before. TODO: revisit this.
Recommendation: Address or document TODO items

--- Finding #2741 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\numeric.py
Line: 544
Issue: TODO/FIXME comment: # TODO: this works around .astype(bool) not working properly (gh-9847)
Recommendation: Address or document TODO items

--- Finding #2742 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\_add_newdocs.py
Line: 2424
Issue: TODO/FIXME comment: assignment examples; TODO).
Recommendation: Address or document TODO items

--- Finding #2743 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\_add_newdocs_scalars.py
Line: 131
Issue: TODO/FIXME comment: # TODO: These docs probably need an if to highlight the default rather than
Recommendation: Address or document TODO items

--- Finding #2744 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\_add_newdocs_scalars.py
Line: 319
Issue: TODO/FIXME comment: # TODO: work out how to put this on the base class, np.floating
Recommendation: Address or document TODO items

--- Finding #2745 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\_dtype.py
Line: 174
Issue: TODO/FIXME comment: # TODO: this path can never be reached
Recommendation: Address or document TODO items

--- Finding #2746 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\_dtype.py
Line: 183
Issue: TODO/FIXME comment: # TODO: this duplicates the C metastr_to_unicode functionality
Recommendation: Address or document TODO items

--- Finding #2747 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\_methods.py
Line: 86
Issue: TODO/FIXME comment: # TODO: Optimize case when `where` is broadcast along a non-reduction
Recommendation: Address or document TODO items

--- Finding #2748 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_array_coercion.py
Line: 447
Issue: TODO/FIXME comment: # TODO: This discrepancy _should_ be resolved, either by relaxing the
Recommendation: Address or document TODO items

--- Finding #2749 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_array_coercion.py
Line: 901
Issue: TODO/FIXME comment: # TODO: This is arguably weird/wrong, but seems old:
Recommendation: Address or document TODO items

--- Finding #2750 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_casting_unittests.py
Line: 793
Issue: TODO/FIXME comment: # TODO: While this test is fairly thorough, right now, it does not
Recommendation: Address or document TODO items

--- Finding #2751 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_datetime.py
Line: 1615
Issue: TODO/FIXME comment: # TODO: Allowing unsafe casting by
Recommendation: Address or document TODO items

--- Finding #2752 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_datetime.py
Line: 2605
Issue: TODO/FIXME comment: # TODO: add absolute (gold standard) time span limit strings
Recommendation: Address or document TODO items

--- Finding #2753 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_multiarray.py
Line: 6655
Issue: TODO/FIXME comment: # FIXME:
Recommendation: Address or document TODO items

--- Finding #2754 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_multiarray.py
Line: 7995
Issue: TODO/FIXME comment: # TODO: test for multidimensional
Recommendation: Address or document TODO items

--- Finding #2755 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_scalarmath.py
Line: 102
Issue: TODO/FIXME comment: # TODO: It would be nice to resolve this issue.
Recommendation: Address or document TODO items

--- Finding #2756 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_scalarmath.py
Line: 1135
Issue: TODO/FIXME comment: # TODO: Power is a bit special, but here mostly bools seem to behave oddly
Recommendation: Address or document TODO items

--- Finding #2757 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_stringdtype.py
Line: 1599
Issue: TODO/FIXME comment: # TODO: generalize to more ufuncs
Recommendation: Address or document TODO items

--- Finding #2758 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath.py
Line: 1151
Issue: TODO/FIXME comment: # FIXME cinf not tested.
Recommendation: Address or document TODO items

--- Finding #2759 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath.py
Line: 1878
Issue: TODO/FIXME comment: # FIXME: NAN raises FP invalid exception:
Recommendation: Address or document TODO items

--- Finding #2760 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath.py
Line: 2944
Issue: TODO/FIXME comment: # FIXME: a not used
Recommendation: Address or document TODO items

--- Finding #2761 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath_complex.py
Line: 18
Issue: TODO/FIXME comment: # TODO: branch cuts (use Pauli code)
Recommendation: Address or document TODO items

--- Finding #2762 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath_complex.py
Line: 19
Issue: TODO/FIXME comment: # TODO: conj 'symmetry'
Recommendation: Address or document TODO items

--- Finding #2763 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath_complex.py
Line: 20
Issue: TODO/FIXME comment: # TODO: FPU exceptions
Recommendation: Address or document TODO items

--- Finding #2764 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath_complex.py
Line: 25
Issue: TODO/FIXME comment: # FIXME: this will probably change when we require full C99 compatibility
Recommendation: Address or document TODO items

--- Finding #2765 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath_complex.py
Line: 29
Issue: TODO/FIXME comment: # TODO: replace with a check on whether platform-provided C99 funcs are used
Recommendation: Address or document TODO items

--- Finding #2766 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath_complex.py
Line: 32
Issue: TODO/FIXME comment: # TODO This can be xfail when the generator functions are got rid of.
Recommendation: Address or document TODO items

--- Finding #2767 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath_complex.py
Line: 127
Issue: TODO/FIXME comment: # TODO This can be xfail when the generator functions are got rid of.
Recommendation: Address or document TODO items

--- Finding #2768 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath_complex.py
Line: 342
Issue: TODO/FIXME comment: # FIXME: ugly workaround for isinf bug.
Recommendation: Address or document TODO items

--- Finding #2769 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_core\tests\test_umath_complex.py
Line: 484
Issue: TODO/FIXME comment: # TODO This can be xfail when the generator functions are got rid of.
Recommendation: Address or document TODO items

--- Finding #2770 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_typing\_array_like.py
Line: 48
Issue: TODO/FIXME comment: # TODO: Wait until mypy supports recursive objects in combination with typevars
Recommendation: Address or document TODO items

--- Finding #2771 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_typing\_char_codes.py
Line: 211
Issue: TODO/FIXME comment: # TODO: add `_StringCodes` once it has a scalar type
Recommendation: Address or document TODO items

--- Finding #2772 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\numpy\_typing\_dtype_like.py
Line: 25
Issue: TODO/FIXME comment: _DTypeLikeNested: TypeAlias = Any  # TODO: wait for support for recursive types
Recommendation: Address or document TODO items

--- Finding #2773 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\packaging\metadata.py
Line: 213
Issue: TODO/FIXME comment: # TODO: The spec doesn't say anything about if the keys should be
Recommendation: Address or document TODO items

--- Finding #2774 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\packaging\metadata.py
Line: 883
Issue: TODO/FIXME comment: description: _Validator[str | None] = _Validator()  # TODO 2.1: can be in body
Recommendation: Address or document TODO items

--- Finding #2775 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\packaging\requirements.py
Line: 29
Issue: TODO/FIXME comment: # TODO: Can we test whether something is contained within a requirement?
Recommendation: Address or document TODO items

--- Finding #2776 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\packaging\requirements.py
Line: 32
Issue: TODO/FIXME comment: # TODO: Can we normalize the name and extra name?
Recommendation: Address or document TODO items

--- Finding #2777 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\packaging\tags.py
Line: 380
Issue: TODO/FIXME comment: # TODO: Need to care about 32-bit PPC for ppc64 through 10.2?
Recommendation: Address or document TODO items

--- Finding #2778 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\build_env.py
Line: 201
Issue: TODO/FIXME comment: # FIXME: Consider direct URL?
Recommendation: Address or document TODO items

--- Finding #2779 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\cache.py
Line: 279
Issue: TODO/FIXME comment: # TODO: use DirectUrl.equivalent when
Recommendation: Address or document TODO items

--- Finding #2780 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\cli\base_command.py
Line: 145
Issue: TODO/FIXME comment: # TODO: Try to get these passing down from the command?
Recommendation: Address or document TODO items

--- Finding #2781 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\commands\inspect.py
Line: 60
Issue: TODO/FIXME comment: # TODO tags? scheme?
Recommendation: Address or document TODO items

--- Finding #2782 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\index\collector.py
Line: 356
Issue: TODO/FIXME comment: # TODO: In the future, it would be nice if pip supported PEP 691
Recommendation: Address or document TODO items

--- Finding #2783 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\locations\base.py
Line: 15
Issue: TODO/FIXME comment: # FIXME doesn't account for venv linked to global site-packages
Recommendation: Address or document TODO items

--- Finding #2784 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\locations\base.py
Line: 59
Issue: TODO/FIXME comment: # FIXME: keep src in cwd for now (it is not a temporary folder)
Recommendation: Address or document TODO items

--- Finding #2785 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\metadata\base.py
Line: 37
Issue: TODO/FIXME comment: from pip._internal.utils.compat import stdlib_pkgs  # TODO: Move definition here
Recommendation: Address or document TODO items

--- Finding #2786 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\metadata\base.py
Line: 174
Issue: TODO/FIXME comment: # TODO: this property is relatively costly to compute, memoize it ?
Recommendation: Address or document TODO items

--- Finding #2787 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\metadata\base.py
Line: 184
Issue: TODO/FIXME comment: # TODO: get project location from second line of egg_link file
Recommendation: Address or document TODO items

--- Finding #2788 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\metadata\importlib\_compat.py
Line: 37
Issue: TODO/FIXME comment: HACK: This relies on importlib.metadata's private ``_path`` attribute. Not
Recommendation: Address or document TODO items

--- Finding #2789 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\models\installation_report.py
Line: 50
Issue: TODO/FIXME comment: # TODO: currently, the resolver uses the default environment to evaluate
Recommendation: Address or document TODO items

--- Finding #2790 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\network\lazy_wheel.py
Line: 174
Issue: TODO/FIXME comment: # TODO: Get range requests to be correctly cached
Recommendation: Address or document TODO items

--- Finding #2791 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\operations\prepare.py
Line: 550
Issue: TODO/FIXME comment: # TODO: separate this part out from RequirementPreparer when the v1
Recommendation: Address or document TODO items

--- Finding #2792 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\operations\prepare.py
Line: 624
Issue: TODO/FIXME comment: # FIXME: https://github.com/pypa/pip/issues/11943
Recommendation: Address or document TODO items

--- Finding #2793 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\req\constructors.py
Line: 290
Issue: TODO/FIXME comment: # TODO: The is_installable_dir test here might not be necessary
Recommendation: Address or document TODO items

--- Finding #2794 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\req\req_file.py
Line: 247
Issue: TODO/FIXME comment: # FIXME: it would be nice to keep track of the source
Recommendation: Address or document TODO items

--- Finding #2795 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\req\req_file.py
Line: 491
Issue: TODO/FIXME comment: # TODO: handle space after '\'.
Recommendation: Address or document TODO items

--- Finding #2796 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\req\req_install.py
Line: 287
Issue: TODO/FIXME comment: # TODO: Remove these two variants when packaging is upgraded to
Recommendation: Address or document TODO items

--- Finding #2797 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\req\req_install.py
Line: 375
Issue: TODO/FIXME comment: # FIXME: Is there a better place to create the build_dir? (hg and bzr
Recommendation: Address or document TODO items

--- Finding #2798 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\req\req_set.py
Line: 78
Issue: TODO/FIXME comment: TODO remove this property together with the legacy resolver, since the new
Recommendation: Address or document TODO items

--- Finding #2799 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\req\req_uninstall.py
Line: 490
Issue: TODO/FIXME comment: # FIXME: need a test for this elif block
Recommendation: Address or document TODO items

--- Finding #2800 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\resolution\resolvelib\candidates.py
Line: 346
Issue: TODO/FIXME comment: # TODO: Supply reason based on force_reinstall and upgrade_strategy.
Recommendation: Address or document TODO items

--- Finding #2801 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\resolution\resolvelib\candidates.py
Line: 442
Issue: TODO/FIXME comment: # TODO: Remove this attribute when packaging is upgraded to support the
Recommendation: Address or document TODO items

--- Finding #2802 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\resolution\resolvelib\factory.py
Line: 196
Issue: TODO/FIXME comment: # TODO: Check already installed candidate, and use it if the link and
Recommendation: Address or document TODO items

--- Finding #2803 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\resolution\resolvelib\factory.py
Line: 611
Issue: TODO/FIXME comment: # TODO: Are there more cases this needs to return True? Editable?
Recommendation: Address or document TODO items

--- Finding #2804 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\resolution\resolvelib\found_candidates.py
Line: 33
Issue: TODO/FIXME comment: # TODO: Remove this block after dropping Python 3.8 support.
Recommendation: Address or document TODO items

--- Finding #2805 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\resolution\resolvelib\provider.py
Line: 67
Issue: TODO/FIXME comment: # HACK: Theoretically we should check whether this identifier is a valid
Recommendation: Address or document TODO items

--- Finding #2806 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\utils\subprocess.py
Line: 26
Issue: TODO/FIXME comment: # TODO: Remove `if TYPE_CHECKING` when dropping support for Python 3.7.
Recommendation: Address or document TODO items

--- Finding #2807 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\utils\unpacking.py
Line: 248
Issue: TODO/FIXME comment: # FIXME: handle?
Recommendation: Address or document TODO items

--- Finding #2808 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\utils\unpacking.py
Line: 249
Issue: TODO/FIXME comment: # FIXME: magic signatures?
Recommendation: Address or document TODO items

--- Finding #2809 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\vcs\subversion.py
Line: 59
Issue: TODO/FIXME comment: # FIXME: should we warn?
Recommendation: Address or document TODO items

--- Finding #2810 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_internal\vcs\versioncontrol.py
Line: 45
Issue: TODO/FIXME comment: # TODO: Remove `if TYPE_CHECKING` when dropping support for Python 3.7.
Recommendation: Address or document TODO items

--- Finding #2811 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\cachecontrol\controller.py
Line: 220
Issue: TODO/FIXME comment: # TODO: There is an assumption that the result will be a
Recommendation: Address or document TODO items

--- Finding #2812 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\cachecontrol\filewrapper.py
Line: 67
Issue: TODO/FIXME comment: # TODO: Add some logging here...
Recommendation: Address or document TODO items

--- Finding #2813 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\chardet\codingstatemachinedict.py
Line: 6
Issue: TODO/FIXME comment: # TODO: Remove the else block and TYPE_CHECKING check when dropping support
Recommendation: Address or document TODO items

--- Finding #2814 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\chardet\resultdict.py
Line: 6
Issue: TODO/FIXME comment: # TODO: Remove the else block and TYPE_CHECKING check when dropping support
Recommendation: Address or document TODO items

--- Finding #2815 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\chardet\sbcharsetprober.py
Line: 95
Issue: TODO/FIXME comment: # TODO: Make filter_international_words keep things in self.alphabet
Recommendation: Address or document TODO items

--- Finding #2816 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\chardet\sbcsgroupprober.py
Line: 57
Issue: TODO/FIXME comment: # TODO: See if using ISO-8859-8 Hebrew model works better here, since
Recommendation: Address or document TODO items

--- Finding #2817 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\chardet\sbcsgroupprober.py
Line: 63
Issue: TODO/FIXME comment: # TODO: ORDER MATTERS HERE. I changed the order vs what was in master
Recommendation: Address or document TODO items

--- Finding #2818 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\chardet\sbcsgroupprober.py
Line: 78
Issue: TODO/FIXME comment: # TODO: Restore Hungarian encodings (iso-8859-2 and windows-1250)
Recommendation: Address or document TODO items

--- Finding #2819 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\chardet\universaldetector.py
Line: 194
Issue: TODO/FIXME comment: # TODO: This encoding is not supported by Python. Should remove?
Recommendation: Address or document TODO items

--- Finding #2820 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\chardet\universaldetector.py
Line: 202
Issue: TODO/FIXME comment: # TODO: This encoding is not supported by Python. Should remove?
Recommendation: Address or document TODO items

--- Finding #2821 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\chardet\metadata\languages.py
Line: 11
Issue: TODO/FIXME comment: # TODO: Add Ukrainian (KOI8-U)
Recommendation: Address or document TODO items

--- Finding #2822 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\database.py
Line: 955
Issue: TODO/FIXME comment: # FIXME handle the case where zipfile is not available
Recommendation: Address or document TODO items

--- Finding #2823 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\locators.py
Line: 766
Issue: TODO/FIXME comment: XXX TODO Note: this cache is never actually cleared. It's assumed that
Recommendation: Address or document TODO items

--- Finding #2824 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\locators.py
Line: 931
Issue: TODO/FIXME comment: # TODO SHA256 digest
Recommendation: Address or document TODO items

--- Finding #2825 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\metadata.py
Line: 255
Issue: TODO/FIXME comment: # TODO document the mapping API and UNKNOWN default key
Recommendation: Address or document TODO items

--- Finding #2826 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\metadata.py
Line: 464
Issue: TODO/FIXME comment: # FIXME this rejects UNKNOWN, is that right?
Recommendation: Address or document TODO items

--- Finding #2827 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\metadata.py
Line: 585
Issue: TODO/FIXME comment: # TODO could add iter* variants
Recommendation: Address or document TODO items

--- Finding #2828 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\metadata.py
Line: 1018
Issue: TODO/FIXME comment: # TODO: any other fields wanted
Recommendation: Address or document TODO items

--- Finding #2829 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\util.py
Line: 413
Issue: TODO/FIXME comment: # TODO check k, v for valid values
Recommendation: Address or document TODO items

--- Finding #2830 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\version.py
Line: 267
Issue: TODO/FIXME comment: TODO: fill this out
Recommendation: Address or document TODO items

--- Finding #2831 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\version.py
Line: 516
Issue: TODO/FIXME comment: # TODO: unintended side-effect on, e.g., "2003.05.09"
Recommendation: Address or document TODO items

--- Finding #2832 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\distlib\wheel.py
Line: 852
Issue: TODO/FIXME comment: # TODO version verification
Recommendation: Address or document TODO items

--- Finding #2833 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\msgpack\fallback.py
Line: 554
Issue: TODO/FIXME comment: # TODO should we eliminate the recursion?
Recommendation: Address or document TODO items

--- Finding #2834 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\msgpack\fallback.py
Line: 558
Issue: TODO/FIXME comment: # TODO check whether we need to call `list_hook`
Recommendation: Address or document TODO items

--- Finding #2835 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\msgpack\fallback.py
Line: 566
Issue: TODO/FIXME comment: # TODO is the interaction between `list_hook` and `use_list` ok?
Recommendation: Address or document TODO items

--- Finding #2836 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\msgpack\fallback.py
Line: 571
Issue: TODO/FIXME comment: # TODO check whether we need to call hooks
Recommendation: Address or document TODO items

--- Finding #2837 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\packaging\requirements.py
Line: 95
Issue: TODO/FIXME comment: # TODO: Can we test whether something is contained within a requirement?
Recommendation: Address or document TODO items

--- Finding #2838 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\packaging\requirements.py
Line: 98
Issue: TODO/FIXME comment: # TODO: Can we normalize the name and extra name?
Recommendation: Address or document TODO items

--- Finding #2839 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\packaging\tags.py
Line: 326
Issue: TODO/FIXME comment: # TODO: Need to care about 32-bit PPC for ppc64 through 10.2?
Recommendation: Address or document TODO items

--- Finding #2840 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pkg_resources\__init__.py
Line: 1866
Issue: TODO/FIXME comment: # FIXME: 'ZipProvider._extract_resource' is too complex (12)
Recommendation: Address or document TODO items

--- Finding #2841 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pkg_resources\__init__.py
Line: 2949
Issue: TODO/FIXME comment: # FIXME: 'Distribution.insert_on' is too complex (13)
Recommendation: Address or document TODO items

--- Finding #2842 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pkg_resources\__init__.py
Line: 3051
Issue: TODO/FIXME comment: # TODO: remove this except clause when python/cpython#103632 is fixed.
Recommendation: Address or document TODO items

--- Finding #2843 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexer.py
Line: 843
Issue: TODO/FIXME comment: TODO: clean up the code here.
Recommendation: Address or document TODO items

--- Finding #2844 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\filters\__init__.py
Line: 72
Issue: TODO/FIXME comment: highlight ``XXX``, ``TODO``, ``FIXME``, ``BUG`` and ``NOTE``.
Recommendation: Address or document TODO items

--- Finding #2845 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\filters\__init__.py
Line: 75
Issue: TODO/FIXME comment: Now recognizes ``FIXME`` by default.
Recommendation: Address or document TODO items

--- Finding #2846 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\filters\__init__.py
Line: 81
Issue: TODO/FIXME comment: ['XXX', 'TODO', 'FIXME', 'BUG', 'NOTE'])
Recommendation: Address or document TODO items

--- Finding #2847 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\img.py
Line: 511
Issue: TODO/FIXME comment: # TODO: make sure tab expansion happens earlier in the chain.  It
Recommendation: Address or document TODO items

--- Finding #2848 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\latex.py
Line: 337
Issue: TODO/FIXME comment: # TODO: add support for background colors
Recommendation: Address or document TODO items

--- Finding #2849 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\formatters\terminal256.py
Line: 17
Issue: TODO/FIXME comment: # TODO:
Recommendation: Address or document TODO items

--- Finding #2850 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\pygments\lexers\python.py
Line: 711
Issue: TODO/FIXME comment: # different tokens.  TODO: DelegatingLexer should support this
Recommendation: Address or document TODO items

--- Finding #2851 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\adapters.py
Line: 505
Issue: TODO/FIXME comment: # TODO: Remove this in 3.0.0: see #2811
Recommendation: Address or document TODO items

--- Finding #2852 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\requests\hooks.py
Line: 19
Issue: TODO/FIXME comment: # TODO: response is the only one
Recommendation: Address or document TODO items

--- Finding #2853 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\cells.py
Line: 122
Issue: TODO/FIXME comment: # TODO: This is inefficient
Recommendation: Address or document TODO items

--- Finding #2854 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\cells.py
Line: 123
Issue: TODO/FIXME comment: # TODO: This might not work with CWJ type characters
Recommendation: Address or document TODO items

--- Finding #2855 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\rich\text.py
Line: 542
Issue: TODO/FIXME comment: # TODO: This is a little inefficient, it is only used by full justify
Recommendation: Address or document TODO items

--- Finding #2856 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\truststore\_macos.py
Line: 482
Issue: TODO/FIXME comment: # TODO: Not sure if we need the SecTrustResultType for anything?
Recommendation: Address or document TODO items

--- Finding #2857 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\connection.py
Line: 199
Issue: TODO/FIXME comment: # TODO: Fix tunnel so it doesn't depend on self.sock state.
Recommendation: Address or document TODO items

--- Finding #2858 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\connectionpool.py
Line: 520
Issue: TODO/FIXME comment: # TODO: Add optional support for socket.gethostbyname checking.
Recommendation: Address or document TODO items

--- Finding #2859 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\exceptions.py
Line: 289
Issue: TODO/FIXME comment: # TODO(t-8ch): Stop inheriting from AssertionError in v2.0.
Recommendation: Address or document TODO items

--- Finding #2860 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\response.py
Line: 441
Issue: TODO/FIXME comment: # FIXME: Ideally we'd like to include the url in the ReadTimeoutError but
Recommendation: Address or document TODO items

--- Finding #2861 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\response.py
Line: 446
Issue: TODO/FIXME comment: # FIXME: Is there a better way to differentiate between SSLErrors?
Recommendation: Address or document TODO items

--- Finding #2862 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\response.py
Line: 798
Issue: TODO/FIXME comment: # FIXME: Rewrite this method and make it a class with a better structured logic.
Recommendation: Address or document TODO items

--- Finding #2863 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\pyopenssl.py
Line: 371
Issue: TODO/FIXME comment: # FIXME rethrow compatible exceptions should we ever use this
Recommendation: Address or document TODO items

--- Finding #2864 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\securetransport.py
Line: 660
Issue: TODO/FIXME comment: # TODO: should I do clean shutdown here? Do I have to?
Recommendation: Address or document TODO items

--- Finding #2865 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\securetransport.py
Line: 820
Issue: TODO/FIXME comment: # TODO: Well, crap.
Recommendation: Address or document TODO items

--- Finding #2866 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\contrib\securetransport.py
Line: 830
Issue: TODO/FIXME comment: # TODO: Update in line with above.
Recommendation: Address or document TODO items

--- Finding #2867 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\util\response.py
Line: 103
Issue: TODO/FIXME comment: # FIXME: Can we do this somehow without accessing private httplib _method?
Recommendation: Address or document TODO items

--- Finding #2868 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\util\retry.py
Line: 31
Issue: TODO/FIXME comment: # TODO: In v2 we can remove this sentinel and metaclass with deprecated options.
Recommendation: Address or document TODO items

--- Finding #2869 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\util\retry.py
Line: 259
Issue: TODO/FIXME comment: # TODO: Deprecated, remove in v2.0
Recommendation: Address or document TODO items

--- Finding #2870 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\util\retry.py
Line: 321
Issue: TODO/FIXME comment: # TODO: If already given in **kw we use what's given to us
Recommendation: Address or document TODO items

--- Finding #2871 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\util\retry.py
Line: 452
Issue: TODO/FIXME comment: # TODO: For now favor if the Retry implementation sets its own method_whitelist
Recommendation: Address or document TODO items

--- Finding #2872 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\util\retry.py
Line: 606
Issue: TODO/FIXME comment: # TODO: Remove this deprecated alias in v2.0
Recommendation: Address or document TODO items

--- Finding #2873 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pip\_vendor\urllib3\util\url.py
Line: 402
Issue: TODO/FIXME comment: # TODO: Remove this when we break backwards compatibility.
Recommendation: Address or document TODO items

--- Finding #2874 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\__init__.py
Line: 723
Issue: TODO/FIXME comment: # FIXME: 'WorkingSet.resolve' is too complex (11)
Recommendation: Address or document TODO items

--- Finding #2875 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\__init__.py
Line: 1774
Issue: TODO/FIXME comment: # FIXME: 'ZipProvider._extract_resource' is too complex (12)
Recommendation: Address or document TODO items

--- Finding #2876 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\__init__.py
Line: 2885
Issue: TODO/FIXME comment: # FIXME: 'Distribution.insert_on' is too complex (13)
Recommendation: Address or document TODO items

--- Finding #2877 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\packaging\requirements.py
Line: 95
Issue: TODO/FIXME comment: # TODO: Can we test whether something is contained within a requirement?
Recommendation: Address or document TODO items

--- Finding #2878 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\packaging\requirements.py
Line: 98
Issue: TODO/FIXME comment: # TODO: Can we normalize the name and extra name?
Recommendation: Address or document TODO items

--- Finding #2879 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pkg_resources\_vendor\packaging\tags.py
Line: 326
Issue: TODO/FIXME comment: # TODO: Need to care about 32-bit PPC for ppc64 through 10.2?
Recommendation: Address or document TODO items

--- Finding #2880 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pluggy\_hooks.py
Line: 411
Issue: TODO/FIXME comment: # TODO: Document, or make private.
Recommendation: Address or document TODO items

--- Finding #2881 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pluggy\_hooks.py
Line: 417
Issue: TODO/FIXME comment: # TODO: Document, or make private.
Recommendation: Address or document TODO items

--- Finding #2882 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pluggy\_hooks.py
Line: 421
Issue: TODO/FIXME comment: # TODO: Document, or make private.
Recommendation: Address or document TODO items

--- Finding #2883 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\psutil\_psaix.py
Line: 50
Issue: TODO/FIXME comment: cext.SSWAP: _common.STATUS_RUNNING,  # TODO what status is this?
Recommendation: Address or document TODO items

--- Finding #2884 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\psutil\_psaix.py
Line: 155
Issue: TODO/FIXME comment: # TODO - the filtering logic should be better checked so that
Recommendation: Address or document TODO items

--- Finding #2885 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\psutil\_psaix.py
Line: 222
Issue: TODO/FIXME comment: # TODO: rewrite this in C (entstat forks, so use truss -f to follow.
Recommendation: Address or document TODO items

--- Finding #2886 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\psutil\_psaix.py
Line: 496
Issue: TODO/FIXME comment: # TODO rewrite without using procfiles (stat /proc/pid/fd/* and then
Recommendation: Address or document TODO items

--- Finding #2887 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\psutil\_pssunos.py
Line: 197
Issue: TODO/FIXME comment: # TODO - the filtering logic should be better checked so that
Recommendation: Address or document TODO items

--- Finding #2888 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\psutil\_pssunos.py
Line: 244
Issue: TODO/FIXME comment: # TODO: refactor and use _common.conn_to_ntuple.
Recommendation: Address or document TODO items

--- Finding #2889 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\psutil\_pssunos.py
Line: 591
Issue: TODO/FIXME comment: # TODO: rewrite this in C (...but the damn netstat source code
Recommendation: Address or document TODO items

--- Finding #2890 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\psutil\_pswindows.py
Line: 794
Issue: TODO/FIXME comment: # TODO: the C ext can probably be refactored in order
Recommendation: Address or document TODO items

--- Finding #2891 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\psutil\__init__.py
Line: 603
Issue: TODO/FIXME comment: # was updated. TODO: use a monotonic ctime on platforms
Recommendation: Address or document TODO items

--- Finding #2892 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\psutil\__init__.py
Line: 980
Issue: TODO/FIXME comment: # updated. TODO: use a monotonic ctime on platforms where it's
Recommendation: Address or document TODO items

--- Finding #2893 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 540
Issue: TODO/FIXME comment: # FIXME: write CRCs here.
Recommendation: Address or document TODO items

--- Finding #2894 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\py7zr\archiveinfo.py
Line: 892
Issue: TODO/FIXME comment: # FIXME: TBD
Recommendation: Address or document TODO items

--- Finding #2895 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 609
Issue: TODO/FIXME comment: # TODO: provide option to select overwrite or skip.
Recommendation: Address or document TODO items

--- Finding #2896 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 634
Issue: TODO/FIXME comment: pass  # TODO: implement me.
Recommendation: Address or document TODO items

--- Finding #2897 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 868
Issue: TODO/FIXME comment: # TODO: handle junctions
Recommendation: Address or document TODO items

--- Finding #2898 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 1203
Issue: TODO/FIXME comment: )  # TODO: print progress
Recommendation: Address or document TODO items

--- Finding #2899 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\py7zr\py7zr.py
Line: 1534
Issue: TODO/FIXME comment: # FIXME: when API user specify arcname, it will break
Recommendation: Address or document TODO items

--- Finding #2900 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\codec\ber\decoder.py
Line: 56
Issue: TODO/FIXME comment: raise error.PyAsn1Error('SingleItemDecoder not implemented for %s' % (tagSet,)) 
Recommendation: Address or document TODO items

--- Finding #2901 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\codec\ber\decoder.py
Line: 66
Issue: TODO/FIXME comment: raise error.PyAsn1Error('Indefinite length mode decoder not implemented for %s' 
Recommendation: Address or document TODO items

--- Finding #2902 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\codec\ber\decoder.py
Line: 1372
Issue: TODO/FIXME comment: # TODO: Seems not to be tested
Recommendation: Address or document TODO items

--- Finding #2903 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\codec\ber\decoder.py
Line: 1421
Issue: TODO/FIXME comment: yield chunk  # TODO: Weird
Recommendation: Address or document TODO items

--- Finding #2904 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\codec\ber\encoder.py
Line: 189
Issue: TODO/FIXME comment: # TODO: try to avoid ASN.1 schema instantiation
Recommendation: Address or document TODO items

--- Finding #2905 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\codec\ber\encoder.py
Line: 557
Issue: TODO/FIXME comment: # TODO: handling three flavors of input is too much -- split over codecs
Recommendation: Address or document TODO items

--- Finding #2906 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\codec\cer\decoder.py
Line: 51
Issue: TODO/FIXME comment: # TODO: prohibit non-canonical encoding
Recommendation: Address or document TODO items

--- Finding #2907 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\codec\der\decoder.py
Line: 23
Issue: TODO/FIXME comment: # TODO: prohibit non-canonical encoding
Recommendation: Address or document TODO items

--- Finding #2908 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\codec\der\encoder.py
Line: 34
Issue: TODO/FIXME comment: # TODO: move out of sorting key function
Recommendation: Address or document TODO items

--- Finding #2909 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\codec\der\encoder.py
Line: 41
Issue: TODO/FIXME comment: # TODO: support nested CHOICE ordering
Recommendation: Address or document TODO items

--- Finding #2910 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\type\constraint.py
Line: 85
Issue: TODO/FIXME comment: # TODO: fix possible comparison of set vs scalars here
Recommendation: Address or document TODO items

--- Finding #2911 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\type\constraint.py
Line: 747
Issue: TODO/FIXME comment: # TODO:
Recommendation: Address or document TODO items

--- Finding #2912 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\type\univ.py
Line: 1724
Issue: TODO/FIXME comment: # TODO: remove when Py2.5 support is gone
Recommendation: Address or document TODO items

--- Finding #2913 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pyasn1\type\univ.py
Line: 1952
Issue: TODO/FIXME comment: # TODO: we should wrap componentType with UnnamedType to carry
Recommendation: Address or document TODO items

--- Finding #2914 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\alias_generators.py
Line: 7
Issue: TODO/FIXME comment: # TODO: in V3, change the argument names to be more descriptive
Recommendation: Address or document TODO items

--- Finding #2915 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\dataclasses.py
Line: 307
Issue: TODO/FIXME comment: # TODO `parent_namespace` is currently None, but we could do the same thing as P
Recommendation: Address or document TODO items

--- Finding #2916 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 53
Issue: TODO/FIXME comment: # TODO PEP 747: use TypeForm:
Recommendation: Address or document TODO items

--- Finding #2917 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 99
Issue: TODO/FIXME comment: # TODO PEP 747: use TypeForm:
Recommendation: Address or document TODO items

--- Finding #2918 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 151
Issue: TODO/FIXME comment: # TODO PEP 747: use TypeForm:
Recommendation: Address or document TODO items

--- Finding #2919 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 361
Issue: TODO/FIXME comment: # TODO check for classvar and error?
Recommendation: Address or document TODO items

--- Finding #2920 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 422
Issue: TODO/FIXME comment: # TODO check for classvar and error?
Recommendation: Address or document TODO items

--- Finding #2921 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 424
Issue: TODO/FIXME comment: # TODO infer from the default, this can be done in v3 once we treat final fields
Recommendation: Address or document TODO items

--- Finding #2922 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 430
Issue: TODO/FIXME comment: # HACK 1: the order in which the metadata is merged is inconsistent; we need to 
Recommendation: Address or document TODO items

--- Finding #2923 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 438
Issue: TODO/FIXME comment: # HACK 2: FastAPI is subclassing `FieldInfo` and historically expected the actua
Recommendation: Address or document TODO items

--- Finding #2924 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 449
Issue: TODO/FIXME comment: default_copy = default._copy()  # Copy unnecessary when we remove HACK 1.
Recommendation: Address or document TODO items

--- Finding #2925 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 455
Issue: TODO/FIXME comment: prepend_metadata = from_field.metadata  # Unnecessary when we remove HACK 1.
Recommendation: Address or document TODO items

--- Finding #2926 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 536
Issue: TODO/FIXME comment: # HACK: It is common for users to define "make model partial" (or similar) utili
Recommendation: Address or document TODO items

--- Finding #2927 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 839
Issue: TODO/FIXME comment: # TODO: properly make use of the protocol (https://rich.readthedocs.io/en/stable
Recommendation: Address or document TODO items

--- Finding #2928 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\fields.py
Line: 925
Issue: TODO/FIXME comment: default: ellipsis,  # noqa: F821  # TODO: use `_typing_extra.EllipsisType` when 
Recommendation: Address or document TODO items

--- Finding #2929 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\functional_serializers.py
Line: 234
Issue: TODO/FIXME comment: # TODO PEP 747 (grep for 'return_type' on the whole code base):
Recommendation: Address or document TODO items

--- Finding #2930 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\functional_validators.py
Line: 218
Issue: TODO/FIXME comment: # TODO if `schema['serialization']` is one of `'include-exclude-dict/sequence',
Recommendation: Address or document TODO items

--- Finding #2931 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\functional_validators.py
Line: 883
Issue: TODO/FIXME comment: # TODO: make use of PEP 747
Recommendation: Address or document TODO items

--- Finding #2932 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\json_schema.py
Line: 452
Issue: TODO/FIXME comment: TODO: the nested function definitions here seem like bad practice, I'd like to u
Recommendation: Address or document TODO items

--- Finding #2933 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\json_schema.py
Line: 520
Issue: TODO/FIXME comment: # TODO: I dislike that we have to wrap these basic dict updates in callables, is
Recommendation: Address or document TODO items

--- Finding #2934 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\json_schema.py
Line: 768
Issue: TODO/FIXME comment: # TODO: should we add regex flags to the pattern?
Recommendation: Address or document TODO items

--- Finding #2935 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\json_schema.py
Line: 1183
Issue: TODO/FIXME comment: # TODO: improvements along with https://github.com/pydantic/pydantic/issues/8208
Recommendation: Address or document TODO items

--- Finding #2936 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\json_schema.py
Line: 1340
Issue: TODO/FIXME comment: # This reflects the v1 behavior; TODO: we should make it possible to exclude Ope
Recommendation: Address or document TODO items

--- Finding #2937 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\json_schema.py
Line: 1381
Issue: TODO/FIXME comment: # TODO: fixme - this is a workaround for the fact that we can't always resolve r
Recommendation: Address or document TODO items

--- Finding #2938 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\json_schema.py
Line: 1420
Issue: TODO/FIXME comment: # TODO: Need to read the default value off of model config or whatever
Recommendation: Address or document TODO items

--- Finding #2939 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\json_schema.py
Line: 1421
Issue: TODO/FIXME comment: use_strict = schema.get('strict', False)  # TODO: replace this default False
Recommendation: Address or document TODO items

--- Finding #2940 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\json_schema.py
Line: 1668
Issue: TODO/FIXME comment: # FIXME: why are there type ignores here? We support two signatures for json_sch
Recommendation: Address or document TODO items

--- Finding #2941 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\main.py
Line: 4
Issue: TODO/FIXME comment: # TODO v3 fallback to `dict` when the deprecated `dict` method gets removed.
Recommendation: Address or document TODO items

--- Finding #2942 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\main.py
Line: 1078
Issue: TODO/FIXME comment: # TODO - matching error
Recommendation: Address or document TODO items

--- Finding #2943 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\main.py
Line: 1727
Issue: TODO/FIXME comment: # TODO PEP 747: replace `Any` by the TypeForm:
Recommendation: Address or document TODO items

--- Finding #2944 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\mypy.py
Line: 513
Issue: TODO/FIXME comment: # TODO: Only do this if the first argument of the decorated function is `cls`
Recommendation: Address or document TODO items

--- Finding #2945 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\mypy.py
Line: 622
Issue: TODO/FIXME comment: # TODO: We shouldn't be performing type operations during the main
Recommendation: Address or document TODO items

--- Finding #2946 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\mypy.py
Line: 785
Issue: TODO/FIXME comment: # TODO this path should be removed (see https://github.com/pydantic/pydantic/iss
Recommendation: Address or document TODO items

--- Finding #2947 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\type_adapter.py
Line: 291
Issue: TODO/FIXME comment: # TODO: we don't go through the rebuild logic here directly because we don't wan
Recommendation: Address or document TODO items

--- Finding #2948 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\deprecated\json.py
Line: 112
Issue: TODO/FIXME comment: # TODO: Add a suggested migration path once there is a way to use custom encoder
Recommendation: Address or document TODO items

--- Finding #2949 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\experimental\pipeline.py
Line: 126
Issue: TODO/FIXME comment: # TODO: ultimately, make this public, see https://github.com/pydantic/pydantic/p
Recommendation: Address or document TODO items

--- Finding #2950 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\networks.py
Line: 535
Issue: TODO/FIXME comment: # TODO: Needed to generic "Parts" for "Replica Set", "Sharded Cluster", and othe
Recommendation: Address or document TODO items

--- Finding #2951 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\v1\utils.py
Line: 270
Issue: TODO/FIXME comment: # TODO: replace annotation with actual expected types once #1055 solved
Recommendation: Address or document TODO items

--- Finding #2952 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_core_metadata.py
Line: 29
Issue: TODO/FIXME comment: TODO: Perhaps we should move this structure to pydantic-core. At the moment, tho
Recommendation: Address or document TODO items

--- Finding #2953 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_core_metadata.py
Line: 32
Issue: TODO/FIXME comment: TODO: It's unfortunate how functionally oriented JSON schema generation is, espe
Recommendation: Address or document TODO items

--- Finding #2954 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_docs_extraction.py
Line: 103
Issue: TODO/FIXME comment: # TODO remove this implementation when we drop support for Python 3.12:
Recommendation: Address or document TODO items

--- Finding #2955 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_fields.py
Line: 512
Issue: TODO/FIXME comment: # TODO: We should probably do something with this so that validate_assignment be
Recommendation: Address or document TODO items

--- Finding #2956 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_fields.py
Line: 524
Issue: TODO/FIXME comment: # TODO: same note as above re validate_assignment
Recommendation: Address or document TODO items

--- Finding #2957 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_fields.py
Line: 552
Issue: TODO/FIXME comment: # was already evaluated. TODO: is this method relevant?
Recommendation: Address or document TODO items

--- Finding #2958 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generate_schema.py
Line: 324
Issue: TODO/FIXME comment: # TODO: in theory we should check that the schema accepts a serialization key
Recommendation: Address or document TODO items

--- Finding #2959 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generate_schema.py
Line: 419
Issue: TODO/FIXME comment: # TODO this is an ugly hack, how do we trigger an Any schema for serialization?
Recommendation: Address or document TODO items

--- Finding #2960 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generate_schema.py
Line: 633
Issue: TODO/FIXME comment: # TODO: note, this is a fairly common pattern, re lax / strict for attempted typ
Recommendation: Address or document TODO items

--- Finding #2961 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generate_schema.py
Line: 841
Issue: TODO/FIXME comment: # FIXME: should the common field metadata be used here?
Recommendation: Address or document TODO items

--- Finding #2962 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generate_schema.py
Line: 1657
Issue: TODO/FIXME comment: # TODO: do we really need to resolve type vars here?
Recommendation: Address or document TODO items

--- Finding #2963 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generate_schema.py
Line: 1676
Issue: TODO/FIXME comment: # TODO: something like https://github.com/pydantic/pydantic/issues/5952
Recommendation: Address or document TODO items

--- Finding #2964 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generate_schema.py
Line: 1941
Issue: TODO/FIXME comment: TODO support functional validators once we support them in Config
Recommendation: Address or document TODO items

--- Finding #2965 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generate_schema.py
Line: 2244
Issue: TODO/FIXME comment: # HACK: we don't want to emit the warning for `FieldInfo` subclasses, because Fa
Recommendation: Address or document TODO items

--- Finding #2966 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generate_schema.py
Line: 2492
Issue: TODO/FIXME comment: # TODO V3: this function is only used for deprecated decorators. It should
Recommendation: Address or document TODO items

--- Finding #2967 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generics.py
Line: 234
Issue: TODO/FIXME comment: # TODO: This could be unified with `get_standard_typevars_map` if we stored the 
Recommendation: Address or document TODO items

--- Finding #2968 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_generics.py
Line: 275
Issue: TODO/FIXME comment: # TODO remove parentheses when we drop support for Python 3.10:
Recommendation: Address or document TODO items

--- Finding #2969 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_known_annotated_metadata.py
Line: 83
Issue: TODO/FIXME comment: # TODO: this is a bit redundant, we could probably avoid some of these
Recommendation: Address or document TODO items

--- Finding #2970 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_namespace_utils.py
Line: 236
Issue: TODO/FIXME comment: # TODO: should we merge the parent namespace here?
Recommendation: Address or document TODO items

--- Finding #2971 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_namespace_utils.py
Line: 263
Issue: TODO/FIXME comment: # TODO `typ.__type_params__` when we drop support for Python 3.11:
Recommendation: Address or document TODO items

--- Finding #2972 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_repr.py
Line: 17
Issue: TODO/FIXME comment: # TODO remove type error comments when we drop support for Python 3.9
Recommendation: Address or document TODO items

--- Finding #2973 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_schema_gather.py
Line: 91
Issue: TODO/FIXME comment: # TODO When we drop 3.9, use a match statement to get better type checking and r
Recommendation: Address or document TODO items

--- Finding #2974 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_schema_gather.py
Line: 170
Issue: TODO/FIXME comment: # TODO duplicate schema types for serializers and validators, needs to be dedupl
Recommendation: Address or document TODO items

--- Finding #2975 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_schema_gather.py
Line: 176
Issue: TODO/FIXME comment: # TODO duplicate schema types for serializers and validators, needs to be dedupl
Recommendation: Address or document TODO items

--- Finding #2976 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_typing_extra.py
Line: 142
Issue: TODO/FIXME comment: # TODO implement `is_finalvar_annotation` as Final can be wrapped with other spe
Recommendation: Address or document TODO items

--- Finding #2977 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_typing_extra.py
Line: 189
Issue: TODO/FIXME comment: # TODO In 2.12, delete this export. It is currently defined only to not break
Recommendation: Address or document TODO items

--- Finding #2978 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_typing_extra.py
Line: 198
Issue: TODO/FIXME comment: # TODO: Ideally, we should avoid relying on the private `typing` constructs:
Recommendation: Address or document TODO items

--- Finding #2979 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_typing_extra.py
Line: 471
Issue: TODO/FIXME comment: # TODO ideally recursion errors should be checked in `eval_type` above, but `eva
Recommendation: Address or document TODO items

--- Finding #2980 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_typing_extra.py
Line: 601
Issue: TODO/FIXME comment: # TODO use typing.ForwardRef directly when we stop supporting 3.9:
Recommendation: Address or document TODO items

--- Finding #2981 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_utils.py
Line: 32
Issue: TODO/FIXME comment: # TODO remove type error comments when we drop support for Python 3.9
Recommendation: Address or document TODO items

--- Finding #2982 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic\_internal\_validators.py
Line: 45
Issue: TODO/FIXME comment: # TODO: refactor sequence validation to validate with either a list or a tuple
Recommendation: Address or document TODO items

--- Finding #2983 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pydantic_core\core_schema.py
Line: 1172
Issue: TODO/FIXME comment: TODO: use of a tzinfo where offset changes based on the datetime is not yet supp
Recommendation: Address or document TODO items

--- Finding #2984 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexer.py
Line: 863
Issue: TODO/FIXME comment: TODO: clean up the code here.
Recommendation: Address or document TODO items

--- Finding #2985 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\filters\__init__.py
Line: 72
Issue: TODO/FIXME comment: highlight ``XXX``, ``TODO``, ``FIXME``, ``BUG`` and ``NOTE``.
Recommendation: Address or document TODO items

--- Finding #2986 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\filters\__init__.py
Line: 75
Issue: TODO/FIXME comment: Now recognizes ``FIXME`` by default.
Recommendation: Address or document TODO items

--- Finding #2987 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\filters\__init__.py
Line: 81
Issue: TODO/FIXME comment: ['XXX', 'TODO', 'FIXME', 'BUG', 'NOTE'])
Recommendation: Address or document TODO items

--- Finding #2988 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\img.py
Line: 548
Issue: TODO/FIXME comment: # TODO: make sure tab expansion happens earlier in the chain.  It
Recommendation: Address or document TODO items

--- Finding #2989 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\latex.py
Line: 334
Issue: TODO/FIXME comment: # TODO: add support for background colors
Recommendation: Address or document TODO items

--- Finding #2990 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\formatters\terminal256.py
Line: 17
Issue: TODO/FIXME comment: # TODO:
Recommendation: Address or document TODO items

--- Finding #2991 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\ada.py
Line: 116
Issue: TODO/FIXME comment: # TODO: use Name.Namespace if appropriate.  This needs
Recommendation: Address or document TODO items

--- Finding #2992 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\css.py
Line: 555
Issue: TODO/FIXME comment: # TODO: broken, and prone to infinite loops.
Recommendation: Address or document TODO items

--- Finding #2993 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\css.py
Line: 593
Issue: TODO/FIXME comment: # FIXME: It's not currently possible to simply do the following,
Recommendation: Address or document TODO items

--- Finding #2994 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\c_like.py
Line: 212
Issue: TODO/FIXME comment: # TODO: "correctly" parse complex code attributes
Recommendation: Address or document TODO items

--- Finding #2995 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dns.py
Line: 53
Issue: TODO/FIXME comment: # TODO, $GENERATE https://bind9.readthedocs.io/en/v9.18.14/chapter3.html#soa-rr
Recommendation: Address or document TODO items

--- Finding #2996 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\dotnet.py
Line: 558
Issue: TODO/FIXME comment: # TODO support multiple languages within the same source file
Recommendation: Address or document TODO items

--- Finding #2997 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\fantom.py
Line: 49
Issue: TODO/FIXME comment: # TODO: highlight references in fandocs
Recommendation: Address or document TODO items

--- Finding #2998 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\fantom.py
Line: 85
Issue: TODO/FIXME comment: 'insideUri': [  # TODO: remove copy/paste str/uri
Recommendation: Address or document TODO items

--- Finding #2999 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphics.py
Line: 41
Issue: TODO/FIXME comment: # FIXME when e is present, no decimal point needed
Recommendation: Address or document TODO items

--- Finding #3000 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\graphics.py
Line: 172
Issue: TODO/FIXME comment: # FIXME when e is present, no decimal point needed
Recommendation: Address or document TODO items

--- Finding #3001 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 121
Issue: TODO/FIXME comment: # (HACK, but it makes sense to push two instances, believe me)
Recommendation: Address or document TODO items

--- Finding #3002 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 253
Issue: TODO/FIXME comment: # (HACK, but it makes sense to push two instances, believe me)
Recommendation: Address or document TODO items

--- Finding #3003 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 364
Issue: TODO/FIXME comment: FIXME: A Cryptol2 lexer based on the lexemes defined in the Haskell 98 Report.
Recommendation: Address or document TODO items

--- Finding #3004 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 446
Issue: TODO/FIXME comment: # TODO: these don't match the comments in docs, remove.
Recommendation: Address or document TODO items

--- Finding #3005 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\haskell.py
Line: 451
Issue: TODO/FIXME comment: # (HACK, but it makes sense to push two instances, believe me)
Recommendation: Address or document TODO items

--- Finding #3006 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\inferno.py
Line: 24
Issue: TODO/FIXME comment: TODO:
Recommendation: Address or document TODO items

--- Finding #3007 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\inferno.py
Line: 85
Issue: TODO/FIXME comment: # TODO:
Recommendation: Address or document TODO items

--- Finding #3008 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\javascript.py
Line: 133
Issue: TODO/FIXME comment: # TODO: should this include single-line comments and allow nesting strings?
Recommendation: Address or document TODO items

--- Finding #3009 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\julia.py
Line: 195
Issue: TODO/FIXME comment: # FIXME: This escape pattern is not perfect.
Recommendation: Address or document TODO items

--- Finding #3010 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 891
Issue: TODO/FIXME comment: # TODO / should divide keywords/symbols into namespace/rest
Recommendation: Address or document TODO items

--- Finding #3011 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\jvm.py
Line: 1346
Issue: TODO/FIXME comment: (r'\S+\s+', Text)   # TODO: make tests pass without \s+
Recommendation: Address or document TODO items

--- Finding #3012 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 536
Issue: TODO/FIXME comment: # FIXME: aren't the offsets wrong?
Recommendation: Address or document TODO items

--- Finding #3013 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 648
Issue: TODO/FIXME comment: (r'^(\* )(TODO)( .*)',
Recommendation: Address or document TODO items

--- Finding #3014 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 650
Issue: TODO/FIXME comment: (r'^(\*\*+ )(TODO)( .*)',
Recommendation: Address or document TODO items

--- Finding #3015 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 656
Issue: TODO/FIXME comment: # Unordered lists items, including TODO items and description items
Recommendation: Address or document TODO items

--- Finding #3016 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 672
Issue: TODO/FIXME comment: # TODO: language-dependent syntax highlighting (see Markdown lexer)
Recommendation: Address or document TODO items

--- Finding #3017 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 698
Issue: TODO/FIXME comment: (_inline(r'=', r'='), String), # TODO token
Recommendation: Address or document TODO items

--- Finding #3018 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\markup.py
Line: 1003
Issue: TODO/FIXME comment: # FIXME: Use ABC lexer in the future
Recommendation: Address or document TODO items

--- Finding #3019 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\meson.py
Line: 27
Issue: TODO/FIXME comment: # TODO String interpolation @VARNAME@ inner matches
Recommendation: Address or document TODO items

--- Finding #3020 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\meson.py
Line: 28
Issue: TODO/FIXME comment: # TODO keyword_arg: value inner matches
Recommendation: Address or document TODO items

--- Finding #3021 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\mips.py
Line: 28
Issue: TODO/FIXME comment: # TODO: add '*.s' and '*.asm', which will require designing an analyse_text
Recommendation: Address or document TODO items

--- Finding #3022 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\modula2.py
Line: 474
Issue: TODO/FIXME comment: 'TODO', 'FFI', 'ADDR', 'VARGLIST', 'VARGC',
Recommendation: Address or document TODO items

--- Finding #3023 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\mojo.py
Line: 123
Issue: TODO/FIXME comment: "varname",  # TODO varname the right fit?
Recommendation: Address or document TODO items

--- Finding #3024 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\mojo.py
Line: 273
Issue: TODO/FIXME comment: "async for",  # TODO https://docs.modular.com/mojo/roadmap#no-async-for-or-async
Recommendation: Address or document TODO items

--- Finding #3025 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\mojo.py
Line: 274
Issue: TODO/FIXME comment: "async with",  # TODO https://docs.modular.com/mojo/roadmap#no-async-for-or-asyn
Recommendation: Address or document TODO items

--- Finding #3026 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\mojo.py
Line: 702
Issue: TODO/FIXME comment: # TODO supported?
Recommendation: Address or document TODO items

--- Finding #3027 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\nix.py
Line: 123
Issue: TODO/FIXME comment: # TODO: we should probably escape also here ''${ \${
Recommendation: Address or document TODO items

--- Finding #3028 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\nix.py
Line: 135
Issue: TODO/FIXME comment: # TODO: let/in
Recommendation: Address or document TODO items

--- Finding #3029 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\oberon.py
Line: 50
Issue: TODO/FIXME comment: # TODO: nested comments (* (* ... *) ... (* ... *) *) not supported!
Recommendation: Address or document TODO items

--- Finding #3030 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\objective.py
Line: 130
Issue: TODO/FIXME comment: # TODO unsure if ellipses are allowed elsewhere, see
Recommendation: Address or document TODO items

--- Finding #3031 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\objective.py
Line: 452
Issue: TODO/FIXME comment: (r':param: [a-zA-Z_]\w*|:returns?:|(FIXME|MARK|TODO):',
Recommendation: Address or document TODO items

--- Finding #3032 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\openscad.py
Line: 81
Issue: TODO/FIXME comment: (r':param: [a-zA-Z_]\w*|:returns?:|(FIXME|MARK|TODO):',
Recommendation: Address or document TODO items

--- Finding #3033 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\parsers.py
Line: 396
Issue: TODO/FIXME comment: # TODO finish implementing other possibilities for scope
Recommendation: Address or document TODO items

--- Finding #3034 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\perl.py
Line: 35
Issue: TODO/FIXME comment: # TODO: give this to a perl guy who knows how to parse perl...
Recommendation: Address or document TODO items

--- Finding #3035 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\python.py
Line: 717
Issue: TODO/FIXME comment: # different tokens.  TODO: DelegatingLexer should support this
Recommendation: Address or document TODO items

--- Finding #3036 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\rnc.py
Line: 36
Issue: TODO/FIXME comment: # TODO single quoted strings and escape sequences outside of
Recommendation: Address or document TODO items

--- Finding #3037 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\scripting.py
Line: 1524
Issue: TODO/FIXME comment: # TODO: JES3 statement
Recommendation: Address or document TODO items

--- Finding #3038 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 150
Issue: TODO/FIXME comment: # TODO: better logging
Recommendation: Address or document TODO items

--- Finding #3039 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 223
Issue: TODO/FIXME comment: # FIXME: use inheritance
Recommendation: Address or document TODO items

--- Finding #3040 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 347
Issue: TODO/FIXME comment: # TODO: better handle multiline comments at the end with
Recommendation: Address or document TODO items

--- Finding #3041 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\sql.py
Line: 590
Issue: TODO/FIXME comment: # TODO: Backslash escapes?
Recommendation: Address or document TODO items

--- Finding #3042 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\tcl.py
Line: 64
Issue: TODO/FIXME comment: (r'\}', Keyword),  # HACK: somehow we miscounted our braces
Recommendation: Address or document TODO items

--- Finding #3043 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 755
Issue: TODO/FIXME comment: # TODO support other Python syntax like $foo['bar']
Recommendation: Address or document TODO items

--- Finding #3044 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\templates.py
Line: 1403
Issue: TODO/FIXME comment: # FIXME: I want to make these keywords but still parse attributes.
Recommendation: Address or document TODO items

--- Finding #3045 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\testing.py
Line: 200
Issue: TODO/FIXME comment: (r'(?i)\bTODO\b', Comment.Preproc),
Recommendation: Address or document TODO items

--- Finding #3046 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textedit.py
Line: 140
Issue: TODO/FIXME comment: # TODO: regexes can have other delims
Recommendation: Address or document TODO items

--- Finding #3047 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textedit.py
Line: 191
Issue: TODO/FIXME comment: # TODO: builtins are only subsequent tokens on lines
Recommendation: Address or document TODO items

--- Finding #3048 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\textfmts.py
Line: 240
Issue: TODO/FIXME comment: # TODO: Make date regex more ISO 8601 compliant
Recommendation: Address or document TODO items

--- Finding #3049 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\typst.py
Line: 135
Issue: TODO/FIXME comment: # FIXME: make this work
Recommendation: Address or document TODO items

--- Finding #3050 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\urbi.py
Line: 34
Issue: TODO/FIXME comment: # TODO
Recommendation: Address or document TODO items

--- Finding #3051 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\wgsl.py
Line: 390
Issue: TODO/FIXME comment: # TODO: Treat context-depedendent names specially
Recommendation: Address or document TODO items

--- Finding #3052 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\wgsl.py
Line: 396
Issue: TODO/FIXME comment: # TODO: templates start and end tokens.
Recommendation: Address or document TODO items

--- Finding #3053 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\pygments\lexers\_asy_builtins.py
Line: 9
Issue: TODO/FIXME comment: TODO: perl/python script in Asymptote SVN similar to asy-list.pl but only
Recommendation: Address or document TODO items

--- Finding #3054 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\redis\connection.py
Line: 1637
Issue: TODO/FIXME comment: # TODO: Investigate if it's possible to unpack command
Recommendation: Address or document TODO items

--- Finding #3055 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\redis\event.py
Line: 74
Issue: TODO/FIXME comment: # TODO: Make dispatcher to accept external mappings.
Recommendation: Address or document TODO items

--- Finding #3056 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\redis\lock.py
Line: 259
Issue: TODO/FIXME comment: # TODO: this can be simplified when the context manager is finished
Recommendation: Address or document TODO items

--- Finding #3057 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\cluster.py
Line: 1677
Issue: TODO/FIXME comment: # TODO: Make this method async in the next major release to allow
Recommendation: Address or document TODO items

--- Finding #3058 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\redis\asyncio\lock.py
Line: 256
Issue: TODO/FIXME comment: # TODO: this can be simplified when the context manager is finished
Recommendation: Address or document TODO items

--- Finding #3059 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\dist.py
Line: 158
Issue: TODO/FIXME comment: # TODO: Replace with `raise ValueError("newlines not allowed")`
Recommendation: Address or document TODO items

--- Finding #3060 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\dist.py
Line: 166
Issue: TODO/FIXME comment: def write_pkg_file(self, file):  # noqa: C901  # is too complex (14)  # FIXME
Recommendation: Address or document TODO items

--- Finding #3061 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\dist.py
Line: 671
Issue: TODO/FIXME comment: # FIXME: 'Distribution._parse_config_files' is too complex (14)
Recommendation: Address or document TODO items

--- Finding #3062 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\dist.py
Line: 797
Issue: TODO/FIXME comment: # FIXME: 'Distribution._set_command_options' is too complex (14)
Recommendation: Address or document TODO items

--- Finding #3063 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\installer.py
Line: 23
Issue: TODO/FIXME comment: def fetch_build_egg(dist, req):  # noqa: C901  # is too complex (16)  # FIXME
Recommendation: Address or document TODO items

--- Finding #3064 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\msvc.py
Line: 826
Issue: TODO/FIXME comment: def WindowsSdkDir(self):  # noqa: C901  # is too complex (12)  # FIXME
Recommendation: Address or document TODO items

--- Finding #3065 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\package_index.py
Line: 305
Issue: TODO/FIXME comment: # FIXME: 'PackageIndex.process_url' is too complex (14)
Recommendation: Address or document TODO items

--- Finding #3066 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\package_index.py
Line: 581
Issue: TODO/FIXME comment: def fetch_distribution(  # noqa: C901  # is too complex (14)  # FIXME
Recommendation: Address or document TODO items

--- Finding #3067 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\package_index.py
Line: 751
Issue: TODO/FIXME comment: # FIXME:
Recommendation: Address or document TODO items

--- Finding #3068 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\__init__.py
Line: 179
Issue: TODO/FIXME comment: TODO: This method seems to be similar to the one in ``distutils.cmd``
Recommendation: Address or document TODO items

--- Finding #3069 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\bdist_egg.py
Line: 154
Issue: TODO/FIXME comment: def run(self):  # noqa: C901  # is too complex (14)  # FIXME
Recommendation: Address or document TODO items

--- Finding #3070 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\dist_info.py
Line: 103
Issue: TODO/FIXME comment: # TODO: if bdist_wheel if merged into setuptools, just add "keep_egg_info" there
Recommendation: Address or document TODO items

--- Finding #3071 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\easy_install.py
Line: 219
Issue: TODO/FIXME comment: def finalize_options(self):  # noqa: C901  # is too complex (25)  # FIXME
Recommendation: Address or document TODO items

--- Finding #3072 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\easy_install.py
Line: 452
Issue: TODO/FIXME comment: def check_site_dir(self):  # noqa: C901  # is too complex (12)  # FIXME
Recommendation: Address or document TODO items

--- Finding #3073 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\easy_install.py
Line: 726
Issue: TODO/FIXME comment: # FIXME: 'easy_install.process_distribution' is too complex (12)
Recommendation: Address or document TODO items

--- Finding #3074 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\easy_install.py
Line: 910
Issue: TODO/FIXME comment: # FIXME: 'easy_install.install_egg' is too complex (11)
Recommendation: Address or document TODO items

--- Finding #3075 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\easy_install.py
Line: 1012
Issue: TODO/FIXME comment: # FIXME: 'easy_install.exe_to_egg' is too complex (12)
Recommendation: Address or document TODO items

--- Finding #3076 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\easy_install.py
Line: 1123
Issue: TODO/FIXME comment: extras = ''  # TODO: self.report_extras(req, dist)
Recommendation: Address or document TODO items

--- Finding #3077 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\easy_install.py
Line: 1211
Issue: TODO/FIXME comment: def update_pth(self, dist):  # noqa: C901  # is too complex (11)  # FIXME
Recommendation: Address or document TODO items

--- Finding #3078 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\easy_install.py
Line: 1447
Issue: TODO/FIXME comment: def expand_paths(inputs):  # noqa: C901  # is too complex (11)  # FIXME
Recommendation: Address or document TODO items

--- Finding #3079 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\easy_install.py
Line: 1722
Issue: TODO/FIXME comment: # TODO: This code doesn't make sense. What is it trying to do?
Recommendation: Address or document TODO items

--- Finding #3080 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\editable_wheel.py
Line: 69
Issue: TODO/FIXME comment: COMPAT = "compat"  # TODO: Remove `compat` after Dec/2022.
Recommendation: Address or document TODO items

--- Finding #3081 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\editable_wheel.py
Line: 279
Issue: TODO/FIXME comment: # TODO: Once plugins/customisations had the chance to catch up, replace
Recommendation: Address or document TODO items

--- Finding #3082 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\egg_info.py
Line: 39
Issue: TODO/FIXME comment: def translate_pattern(glob):  # noqa: C901  # is too complex (14)  # FIXME
Recommendation: Address or document TODO items

--- Finding #3083 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\command\install_lib.py
Line: 54
Issue: TODO/FIXME comment: # TODO: is it necessary to short-circuit here? i.e. what's the cost
Recommendation: Address or document TODO items

--- Finding #3084 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\pyprojecttoml.py
Line: 106
Issue: TODO/FIXME comment: # TODO: Remove the following once the feature stabilizes:
Recommendation: Address or document TODO items

--- Finding #3085 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\pyprojecttoml.py
Line: 128
Issue: TODO/FIXME comment: # TODO: Remove the following once the feature stabilizes:
Recommendation: Address or document TODO items

--- Finding #3086 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\pyprojecttoml.py
Line: 131
Issue: TODO/FIXME comment: # TODO: After the previous statement is removed the try/except can be replaced
Recommendation: Address or document TODO items

--- Finding #3087 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\pyprojecttoml.py
Line: 369
Issue: TODO/FIXME comment: # TODO: Don't set field when support for pyproject.toml stabilizes
Recommendation: Address or document TODO items

--- Finding #3088 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_apply_pyprojecttoml.py
Line: 96
Issue: TODO/FIXME comment: # TODO: Set fields back to `None` once the feature stabilizes
Recommendation: Address or document TODO items

--- Finding #3089 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 33
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + " must be object",
Recommendation: Address or document TODO items

--- Finding #3090 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 41
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".build-system mus
Recommendation: Address or document TODO items

--- Finding #3091 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 46
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".build-system mus
Recommendation: Address or document TODO items

--- Finding #3092 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 71
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".build-system.bac
Recommendation: Address or document TODO items

--- Finding #3093 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 77
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".build-system.bac
Recommendation: Address or document TODO items

--- Finding #3094 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 79
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".build-system mus
Recommendation: Address or document TODO items

--- Finding #3095 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 88
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".tool must be obj
Recommendation: Address or document TODO items

--- Finding #3096 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 101
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + " must not contain
Recommendation: Address or document TODO items

--- Finding #3097 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 106
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + " must be object",
Recommendation: Address or document TODO items

--- Finding #3098 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 158
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".script-files mus
Recommendation: Address or document TODO items

--- Finding #3099 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 360
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".py-modules must 
Recommendation: Address or document TODO items

--- Finding #3100 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 411
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".license-files mu
Recommendation: Address or document TODO items

--- Finding #3101 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 517
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + " must not contain
Recommendation: Address or document TODO items

--- Finding #3102 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 635
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + " must be object",
Recommendation: Address or document TODO items

--- Finding #3103 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 654
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + " must be object",
Recommendation: Address or document TODO items

--- Finding #3104 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 659
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + " must contain ['n
Recommendation: Address or document TODO items

--- Finding #3105 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 695
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".readme must be o
Recommendation: Address or document TODO items

--- Finding #3106 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 733
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".readme must cont
Recommendation: Address or document TODO items

--- Finding #3107 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 739
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".readme.content-t
Recommendation: Address or document TODO items

--- Finding #3108 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 743
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + ".readme must be v
Recommendation: Address or document TODO items

--- Finding #3109 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\config\_validate_pyproject\fastjsonschema_validations.py
Line: 940
Issue: TODO/FIXME comment: raise JsonSchemaValueException("" + (name_prefix or "data") + " must not contain
Recommendation: Address or document TODO items

--- Finding #3110 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\packaging\requirements.py
Line: 95
Issue: TODO/FIXME comment: # TODO: Can we test whether something is contained within a requirement?
Recommendation: Address or document TODO items

--- Finding #3111 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\packaging\requirements.py
Line: 98
Issue: TODO/FIXME comment: # TODO: Can we normalize the name and extra name?
Recommendation: Address or document TODO items

--- Finding #3112 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\setuptools\_vendor\packaging\tags.py
Line: 326
Issue: TODO/FIXME comment: # TODO: Need to care about 32-bit PPC for ppc64 through 10.2?
Recommendation: Address or document TODO items

--- Finding #3113 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\base.py
Line: 2134
Issue: TODO/FIXME comment: # TODO: Why?  shouldn't we use TOP always ?
Recommendation: Address or document TODO items

--- Finding #3114 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\base.py
Line: 2511
Issue: TODO/FIXME comment: # TODO: does this comment (from mysql) apply to here, too?
Recommendation: Address or document TODO items

--- Finding #3115 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\base.py
Line: 3420
Issue: TODO/FIXME comment: # TODO: try to avoid having to run a separate query here
Recommendation: Address or document TODO items

--- Finding #3116 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\base.py
Line: 4073
Issue: TODO/FIXME comment: # TODO: we support match=<keyword> for foreign keys so
Recommendation: Address or document TODO items

--- Finding #3117 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\information_schema.py
Line: 177
Issue: TODO/FIXME comment: # TODO: is CATLOG misspelled ?
Recommendation: Address or document TODO items

--- Finding #3118 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mssql\pymssql.py
Line: 69
Issue: TODO/FIXME comment: # TODO: monkeypatching here is less than ideal
Recommendation: Address or document TODO items

--- Finding #3119 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\base.py
Line: 1499
Issue: TODO/FIXME comment: # TODO: this coercion should be up front.  we can't cache
Recommendation: Address or document TODO items

--- Finding #3120 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\base.py
Line: 1821
Issue: TODO/FIXME comment: # TODO: remove ??
Recommendation: Address or document TODO items

--- Finding #3121 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\enumerated.py
Line: 118
Issue: TODO/FIXME comment: # TODO: SET is a string as far as configuration but does not act like
Recommendation: Address or document TODO items

--- Finding #3122 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\mysql\types.py
Line: 120
Issue: TODO/FIXME comment: # TODO: float arguments?
Recommendation: Address or document TODO items

--- Finding #3123 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\cx_oracle.py
Line: 659
Issue: TODO/FIXME comment: # TODO: the names used across CHAR / VARCHAR / NCHAR / NVARCHAR
Recommendation: Address or document TODO items

--- Finding #3124 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\cx_oracle.py
Line: 803
Issue: TODO/FIXME comment: # TODO: we could likely do away with quoting altogether for
Recommendation: Address or document TODO items

--- Finding #3125 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\cx_oracle.py
Line: 1481
Issue: TODO/FIXME comment: # TODO: Others ?
Recommendation: Address or document TODO items

--- Finding #3126 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\cx_oracle.py
Line: 1490
Issue: TODO/FIXME comment: # TODO: others?
Recommendation: Address or document TODO items

--- Finding #3127 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\cx_oracle.py
Line: 1516
Issue: TODO/FIXME comment: # TODO: need to end XA state here
Recommendation: Address or document TODO items

--- Finding #3128 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\cx_oracle.py
Line: 1531
Issue: TODO/FIXME comment: # TODO: need to end XA state here
Recommendation: Address or document TODO items

--- Finding #3129 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\dictionary.py
Line: 445
Issue: TODO/FIXME comment: # TODO figure out if it's still relevant, since there is no mention from here
Recommendation: Address or document TODO items

--- Finding #3130 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\oracle\provision.py
Line: 221
Issue: TODO/FIXME comment: # TODO: oracledb claims to have this feature built in somehow,
Recommendation: Address or document TODO items

--- Finding #3131 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\asyncpg.py
Line: 682
Issue: TODO/FIXME comment: # TODO: looks like we have to hand-roll some kind of batching here.
Recommendation: Address or document TODO items

--- Finding #3132 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\base.py
Line: 2241
Issue: TODO/FIXME comment: # TODO: this coercion should be up front.  we can't cache
Recommendation: Address or document TODO items

--- Finding #3133 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\postgresql\base.py
Line: 3488
Issue: TODO/FIXME comment: # FIXME: ugly hack to get out of transaction
Recommendation: Address or document TODO items

--- Finding #3134 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\aiosqlite.py
Line: 121
Issue: TODO/FIXME comment: # TODO: base on connectors/asyncio.py
Recommendation: Address or document TODO items

--- Finding #3135 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\aiosqlite.py
Line: 226
Issue: TODO/FIXME comment: # TODO: base on connectors/asyncio.py
Recommendation: Address or document TODO items

--- Finding #3136 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\base.py
Line: 2060
Issue: TODO/FIXME comment: # TODO: detect SQLite version 3.10.0 or greater;
Recommendation: Address or document TODO items

--- Finding #3137 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\dialects\sqlite\provision.py
Line: 28
Issue: TODO/FIXME comment: # TODO: I can't get this to build dynamically with pytest-xdist procs
Recommendation: Address or document TODO items

--- Finding #3138 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\base.py
Line: 1672
Issue: TODO/FIXME comment: TODO: why do we have this?   likely deprecate or remove
Recommendation: Address or document TODO items

--- Finding #3139 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\base.py
Line: 2146
Issue: TODO/FIXME comment: # TODO: this will be fixed by #13018
Recommendation: Address or document TODO items

--- Finding #3140 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\cursor.py
Line: 277
Issue: TODO/FIXME comment: # TODO: need unit test for:
Recommendation: Address or document TODO items

--- Finding #3141 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\cursor.py
Line: 865
Issue: TODO/FIXME comment: # TODO: can consider pre-loading ints and negative ints
Recommendation: Address or document TODO items

--- Finding #3142 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\cursor.py
Line: 913
Issue: TODO/FIXME comment: # TODO: consider serializing this as SimpleResultMetaData
Recommendation: Address or document TODO items

--- Finding #3143 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\cursor.py
Line: 1985
Issue: TODO/FIXME comment: # TODO: if these are Row objects, can we save on not having to
Recommendation: Address or document TODO items

--- Finding #3144 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\default.py
Line: 272
Issue: TODO/FIXME comment: # TODO: this is not to be part of 2.0.  implement rudimentary binary
Recommendation: Address or document TODO items

--- Finding #3145 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\events.py
Line: 566
Issue: TODO/FIXME comment: # TODO: deprecate "context"
Recommendation: Address or document TODO items

--- Finding #3146 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\events.py
Line: 578
Issue: TODO/FIXME comment: # TODO: deprecate "context"
Recommendation: Address or document TODO items

--- Finding #3147 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\result.py
Line: 315
Issue: TODO/FIXME comment: # TODO: are we freezing the result with or without uniqueness
Recommendation: Address or document TODO items

--- Finding #3148 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\engine\result.py
Line: 2362
Issue: TODO/FIXME comment: # TODO: this throws away the iterator which may be holding
Recommendation: Address or document TODO items

--- Finding #3149 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\associationproxy.py
Line: 527
Issue: TODO/FIXME comment: return inst  # type: ignore  # TODO
Recommendation: Address or document TODO items

--- Finding #3150 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\associationproxy.py
Line: 1627
Issue: TODO/FIXME comment: # TODO: no idea how to do this without separate "stub"
Recommendation: Address or document TODO items

--- Finding #3151 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\associationproxy.py
Line: 1720
Issue: TODO/FIXME comment: # TODO: again, no idea how to create an actual MutableMapping.
Recommendation: Address or document TODO items

--- Finding #3152 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\baked.py
Line: 529
Issue: TODO/FIXME comment: # TODO: can mapper._get_clause be pre-adapted?
Recommendation: Address or document TODO items

--- Finding #3153 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\compiler.py
Line: 534
Issue: TODO/FIXME comment: # TODO: why is the lambda needed ?
Recommendation: Address or document TODO items

--- Finding #3154 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\compiler.py
Line: 569
Issue: TODO/FIXME comment: # TODO: yes, this could also switch off of DBAPI in use.
Recommendation: Address or document TODO items

--- Finding #3155 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\horizontal_shard.py
Line: 455
Issue: TODO/FIXME comment: # TODO: if we had an ORMOption that gets applied at ORM statement
Recommendation: Address or document TODO items

--- Finding #3156 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\instrumentation.py
Line: 56
Issue: TODO/FIXME comment: - An object implementing all or some of InstrumentationManager (TODO)
Recommendation: Address or document TODO items

--- Finding #3157 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\instrumentation.py
Line: 57
Issue: TODO/FIXME comment: - A dictionary of callables, implementing all or some of the above (TODO)
Recommendation: Address or document TODO items

--- Finding #3158 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\mypy\decl_class.py
Line: 135
Issue: TODO/FIXME comment: # TODO: this is nearly the same logic as that of
Recommendation: Address or document TODO items

--- Finding #3159 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\mypy\decl_class.py
Line: 429
Issue: TODO/FIXME comment: # TODO: do we need to convert from unbound for this case?
Recommendation: Address or document TODO items

--- Finding #3160 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\mypy\infer.py
Line: 181
Issue: TODO/FIXME comment: # TODO: handle mypy.types.Overloaded
Recommendation: Address or document TODO items

--- Finding #3161 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\mypy\infer.py
Line: 301
Issue: TODO/FIXME comment: # TODO: look at generic ref and either use that,
Recommendation: Address or document TODO items

--- Finding #3162 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\mypy\infer.py
Line: 571
Issue: TODO/FIXME comment: # TODO: support other pep-435 types here
Recommendation: Address or document TODO items

--- Finding #3163 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\ext\mypy\util.py
Line: 290
Issue: TODO/FIXME comment: # TODO: figure out a more robust way to check this.  The node is some
Recommendation: Address or document TODO items

--- Finding #3164 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 598
Issue: TODO/FIXME comment: # TODO: can move this to descriptor_props if the need for this
Recommendation: Address or document TODO items

--- Finding #3165 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1104
Issue: TODO/FIXME comment: # TODO: no test coverage here.
Recommendation: Address or document TODO items

--- Finding #3166 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 1913
Issue: TODO/FIXME comment: # TODO: better solution here would be to add
Recommendation: Address or document TODO items

--- Finding #3167 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2305
Issue: TODO/FIXME comment: # TODO: need coverage in test/orm/ of remove event
Recommendation: Address or document TODO items

--- Finding #3168 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2573
Issue: TODO/FIXME comment: """TODO"""
Recommendation: Address or document TODO items

--- Finding #3169 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\attributes.py
Line: 2621
Issue: TODO/FIXME comment: # TODO: this appears to be the WriteOnlyAttributeImpl /
Recommendation: Address or document TODO items

--- Finding #3170 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\bulk_persistence.py
Line: 896
Issue: TODO/FIXME comment: # TODO: dive more into how a local table PK is used for fetch
Recommendation: Address or document TODO items

--- Finding #3171 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\bulk_persistence.py
Line: 2122
Issue: TODO/FIXME comment: # TODO: inline this and call remove_newly_deleted
Recommendation: Address or document TODO items

--- Finding #3172 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\context.py
Line: 431
Issue: TODO/FIXME comment: # TODO: this structure is set up by JoinedLoader
Recommendation: Address or document TODO items

--- Finding #3173 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\context.py
Line: 1294
Issue: TODO/FIXME comment: # TODO: some complexity with order_by here was due to mapper.order_by.
Recommendation: Address or document TODO items

--- Finding #3174 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\context.py
Line: 1398
Issue: TODO/FIXME comment: # TODO: this goes away once we get rid of the deep entity
Recommendation: Address or document TODO items

--- Finding #3175 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\context.py
Line: 2195
Issue: TODO/FIXME comment: # TODO: should we be checking for multiple mapper entities
Recommendation: Address or document TODO items

--- Finding #3176 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\context.py
Line: 2272
Issue: TODO/FIXME comment: # TODO: we had orm_only=False here before, removing
Recommendation: Address or document TODO items

--- Finding #3177 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\context.py
Line: 2942
Issue: TODO/FIXME comment: # TODO: we might be able to implement this but for now
Recommendation: Address or document TODO items

--- Finding #3178 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\context.py
Line: 3259
Issue: TODO/FIXME comment: # TODO: polymorphic subclasses ?
Recommendation: Address or document TODO items

--- Finding #3179 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\decl_base.py
Line: 1527
Issue: TODO/FIXME comment: # TODO: should "registry" here be also?   might be too late
Recommendation: Address or document TODO items

--- Finding #3180 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\dependency.py
Line: 251
Issue: TODO/FIXME comment: # TODO: add a high speed method
Recommendation: Address or document TODO items

--- Finding #3181 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\dependency.py
Line: 393
Issue: TODO/FIXME comment: # TODO: this whole block is not covered
Recommendation: Address or document TODO items

--- Finding #3182 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\dependency.py
Line: 1037
Issue: TODO/FIXME comment: # TODO: no tests fail if this whole
Recommendation: Address or document TODO items

--- Finding #3183 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\descriptor_props.py
Line: 646
Issue: TODO/FIXME comment: # TODO: need a deserialize hook here
Recommendation: Address or document TODO items

--- Finding #3184 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\descriptor_props.py
Line: 988
Issue: TODO/FIXME comment: # TODO: when initialized, check _proxied_object,
Recommendation: Address or document TODO items

--- Finding #3185 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\events.py
Line: 1080
Issue: TODO/FIXME comment: # TODO: need coverage for this event
Recommendation: Address or document TODO items

--- Finding #3186 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\events.py
Line: 2520
Issue: TODO/FIXME comment: # TODO: coverage
Recommendation: Address or document TODO items

--- Finding #3187 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\instrumentation.py
Line: 558
Issue: TODO/FIXME comment: """TODO"""
Recommendation: Address or document TODO items

--- Finding #3188 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\instrumentation.py
Line: 716
Issue: TODO/FIXME comment: # TODO: we should use the ClassManager's notion of the
Recommendation: Address or document TODO items

--- Finding #3189 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\instrumentation.py
Line: 726
Issue: TODO/FIXME comment: # FIXME: need to juggle local names to avoid constructor argument
Recommendation: Address or document TODO items

--- Finding #3190 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\interfaces.py
Line: 142
Issue: TODO/FIXME comment: # TODO: add python_type and sql_type here; combining them
Recommendation: Address or document TODO items

--- Finding #3191 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 385
Issue: TODO/FIXME comment: # TODO: need test coverage and documentation for the FrozenResult
Recommendation: Address or document TODO items

--- Finding #3192 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 470
Issue: TODO/FIXME comment: # TODO: no coverage here
Recommendation: Address or document TODO items

--- Finding #3193 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 1262
Issue: TODO/FIXME comment: # TODO: polymorphic_from seems to be a Mapper in all cases.
Recommendation: Address or document TODO items

--- Finding #3194 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 1281
Issue: TODO/FIXME comment: # TODO: we are currently ignoring the case where the
Recommendation: Address or document TODO items

--- Finding #3195 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 1373
Issue: TODO/FIXME comment: # TODO:  allow "existing" populator to know this is
Recommendation: Address or document TODO items

--- Finding #3196 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\loading.py
Line: 1382
Issue: TODO/FIXME comment: # TODO: same path
Recommendation: Address or document TODO items

--- Finding #3197 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\mapper.py
Line: 1988
Issue: TODO/FIXME comment: # TODO: what happens if polymorphic_on column attribute name
Recommendation: Address or document TODO items

--- Finding #3198 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\mapper.py
Line: 4430
Issue: TODO/FIXME comment: # TODO: weakref would be a good idea here
Recommendation: Address or document TODO items

--- Finding #3199 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\path_registry.py
Line: 220
Issue: TODO/FIXME comment: # TODO: what are we using this for?
Recommendation: Address or document TODO items

--- Finding #3200 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\persistence.py
Line: 460
Issue: TODO/FIXME comment: # TODO: ordered values, etc
Recommendation: Address or document TODO items

--- Finding #3201 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\persistence.py
Line: 515
Issue: TODO/FIXME comment: # HACK: check for history in other tables, in case the
Recommendation: Address or document TODO items

--- Finding #3202 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\persistence.py
Line: 889
Issue: TODO/FIXME comment: # TODO: why with bookkeeping=False?
Recommendation: Address or document TODO items

--- Finding #3203 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\persistence.py
Line: 1489
Issue: TODO/FIXME comment: # TODO: why does this "only warn" if versioning is turned off,
Recommendation: Address or document TODO items

--- Finding #3204 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\persistence.py
Line: 1726
Issue: TODO/FIXME comment: # TODO: this still goes a little too often.  would be nice to
Recommendation: Address or document TODO items

--- Finding #3205 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 560
Issue: TODO/FIXME comment: # TODO: this event needs to be deprecated, as it currently applies
Recommendation: Address or document TODO items

--- Finding #3206 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 1292
Issue: TODO/FIXME comment: # TODO: deprecate, property has to be supplied
Recommendation: Address or document TODO items

--- Finding #3207 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 1335
Issue: TODO/FIXME comment: # TODO: deprecate
Recommendation: Address or document TODO items

--- Finding #3208 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 2840
Issue: TODO/FIXME comment: # TODO: not sure why we can't use result.scalar() here
Recommendation: Address or document TODO items

--- Finding #3209 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\query.py
Line: 2994
Issue: TODO/FIXME comment: # TODO: isn't this supposed to be a list?
Recommendation: Address or document TODO items

--- Finding #3210 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\relationships.py
Line: 2527
Issue: TODO/FIXME comment: # TODO: coverage
Recommendation: Address or document TODO items

--- Finding #3211 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\relationships.py
Line: 3456
Issue: TODO/FIXME comment: TODO: does this need to be serializable anymore?  can we find what the
Recommendation: Address or document TODO items

--- Finding #3212 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 1196
Issue: TODO/FIXME comment: # TODO: shouldn't we only be here if not
Recommendation: Address or document TODO items

--- Finding #3213 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 1424
Issue: TODO/FIXME comment: # TODO: these two None sets were historically after the
Recommendation: Address or document TODO items

--- Finding #3214 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\session.py
Line: 3840
Issue: TODO/FIXME comment: # TODO: this was being tested before, but this is not possible
Recommendation: Address or document TODO items

--- Finding #3215 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategies.py
Line: 243
Issue: TODO/FIXME comment: # TODO: check all columns ?  check for foreign key as well?
Recommendation: Address or document TODO items

--- Finding #3216 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategies.py
Line: 743
Issue: TODO/FIXME comment: # TODO: the "not self.uselist" can be taken out entirely; a m2o
Recommendation: Address or document TODO items

--- Finding #3217 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 1435
Issue: TODO/FIXME comment: # TODO: no cases in test suite where we actually get
Recommendation: Address or document TODO items

--- Finding #3218 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 2373
Issue: TODO/FIXME comment: # TODO: need to figure out this None thing being returned by
Recommendation: Address or document TODO items

--- Finding #3219 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\strategy_options.py
Line: 2444
Issue: TODO/FIXME comment: # TODO: attrs against different classes.  we likely have to
Recommendation: Address or document TODO items

--- Finding #3220 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\orm\unitofwork.py
Line: 281
Issue: TODO/FIXME comment: # TODO: store the history as (state, object) tuples
Recommendation: Address or document TODO items

--- Finding #3221 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\pool\base.py
Line: 1504
Issue: TODO/FIXME comment: # TODO: should this be _return_conn?
Recommendation: Address or document TODO items

--- Finding #3222 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\base.py
Line: 334
Issue: TODO/FIXME comment: # TODO: cython candidate
Recommendation: Address or document TODO items

--- Finding #3223 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\base.py
Line: 936
Issue: TODO/FIXME comment: # TODO: very inefficient.  This is used only in test suites
Recommendation: Address or document TODO items

--- Finding #3224 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\base.py
Line: 944
Issue: TODO/FIXME comment: # TODO: fairly inefficient, used only in debugging right now.
Recommendation: Address or document TODO items

--- Finding #3225 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\base.py
Line: 1951
Issue: TODO/FIXME comment: # TODO: cython candidate
Recommendation: Address or document TODO items

--- Finding #3226 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\cache_key.py
Line: 176
Issue: TODO/FIXME comment: # TODO: wouldn't we instead get this from our superclass?
Recommendation: Address or document TODO items

--- Finding #3227 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\cache_key.py
Line: 276
Issue: TODO/FIXME comment: # TODO: see if C code can help here as Python lacks an
Recommendation: Address or document TODO items

--- Finding #3228 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\coercions.py
Line: 758
Issue: TODO/FIXME comment: # TODO: there's no test coverage now for the
Recommendation: Address or document TODO items

--- Finding #3229 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\coercions.py
Line: 1256
Issue: TODO/FIXME comment: # TODO: doing _implicit_subquery here causes tests to fail,
Recommendation: Address or document TODO items

--- Finding #3230 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\compiler.py
Line: 3146
Issue: TODO/FIXME comment: # TODO: would need a fast cast again here,
Recommendation: Address or document TODO items

--- Finding #3231 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\compiler.py
Line: 3790
Issue: TODO/FIXME comment: # TODO: this condition is not well understood.
Recommendation: Address or document TODO items

--- Finding #3232 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\compiler.py
Line: 3982
Issue: TODO/FIXME comment: # TODO: accumulate_bind_names is passed by crud.py to gather
Recommendation: Address or document TODO items

--- Finding #3233 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\compiler.py
Line: 4190
Issue: TODO/FIXME comment: # TODO: can we get at the .columns_plus_names collection
Recommendation: Address or document TODO items

--- Finding #3234 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\compiler.py
Line: 4194
Issue: TODO/FIXME comment: # TODO: proxy_name is not technically safe,
Recommendation: Address or document TODO items

--- Finding #3235 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\compiler.py
Line: 4599
Issue: TODO/FIXME comment: # TODO: this only seems to be tested indirectly
Recommendation: Address or document TODO items

--- Finding #3236 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\compiler.py
Line: 5418
Issue: TODO/FIXME comment: # TODO: likely need asfrom=True here?
Recommendation: Address or document TODO items

--- Finding #3237 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\compiler.py
Line: 5506
Issue: TODO/FIXME comment: # TODO: do we want non-primary key explicit sentinel cols
Recommendation: Address or document TODO items

--- Finding #3238 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\compiler.py
Line: 6548
Issue: TODO/FIXME comment: # TODO: remove in 2.1
Recommendation: Address or document TODO items

--- Finding #3239 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\compiler.py
Line: 7672
Issue: TODO/FIXME comment: # TODO: no coverage here
Recommendation: Address or document TODO items

--- Finding #3240 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\crud.py
Line: 699
Issue: TODO/FIXME comment: # TODO - see TODO(return_defaults_columns) below
Recommendation: Address or document TODO items

--- Finding #3241 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\crud.py
Line: 727
Issue: TODO/FIXME comment: # TODO - see TODO(return_defaults_columns) below
Recommendation: Address or document TODO items

--- Finding #3242 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\crud.py
Line: 822
Issue: TODO/FIXME comment: # TODO(return_defaults_columns): there can still be more columns in
Recommendation: Address or document TODO items

--- Finding #3243 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\crud.py
Line: 1451
Issue: TODO/FIXME comment: **kw,  # TODO: no test coverage for literal binds here
Recommendation: Address or document TODO items

--- Finding #3244 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\crud.py
Line: 1584
Issue: TODO/FIXME comment: # TODO: not sure if accumulated_bind_names applies here
Recommendation: Address or document TODO items

--- Finding #3245 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\crud.py
Line: 1711
Issue: TODO/FIXME comment: # TODO: this is weird.  See #9685 where we have to
Recommendation: Address or document TODO items

--- Finding #3246 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\elements.py
Line: 756
Issue: TODO/FIXME comment: # TODO: this code is uncovered and in all likelihood is not included
Recommendation: Address or document TODO items

--- Finding #3247 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\elements.py
Line: 2101
Issue: TODO/FIXME comment: # TODO: set up protocol for bind parameter callable
Recommendation: Address or document TODO items

--- Finding #3248 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\elements.py
Line: 2611
Issue: TODO/FIXME comment: # TODO: this seems wrong, it seems like we might not
Recommendation: Address or document TODO items

--- Finding #3249 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\elements.py
Line: 4756
Issue: TODO/FIXME comment: # TODO: this is only covered in test_text.py, but nothing
Recommendation: Address or document TODO items

--- Finding #3250 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\elements.py
Line: 4767
Issue: TODO/FIXME comment: # TODO: no coverage for this block, again would be in
Recommendation: Address or document TODO items

--- Finding #3251 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\functions.py
Line: 424
Issue: TODO/FIXME comment: # TODO: this might not be fully accurate
Recommendation: Address or document TODO items

--- Finding #3252 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\lambdas.py
Line: 379
Issue: TODO/FIXME comment: # TODO: this needs A LOT of tests
Recommendation: Address or document TODO items

--- Finding #3253 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\lambdas.py
Line: 480
Issue: TODO/FIXME comment: # TODO: TEST TEST TEST, this is very out there
Recommendation: Address or document TODO items

--- Finding #3254 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\lambdas.py
Line: 495
Issue: TODO/FIXME comment: # TODO: A LOT A LOT of tests.   for _resolve_with_args, we don't know
Recommendation: Address or document TODO items

--- Finding #3255 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\lambdas.py
Line: 741
Issue: TODO/FIXME comment: # TODO: validate kw haven't changed?
Recommendation: Address or document TODO items

--- Finding #3256 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\lambdas.py
Line: 898
Issue: TODO/FIXME comment: # TODO: should we coerce consts None/True/False here?
Recommendation: Address or document TODO items

--- Finding #3257 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\lambdas.py
Line: 1322
Issue: TODO/FIXME comment: # TODO: coverage where an ORM option or similar is here
Recommendation: Address or document TODO items

--- Finding #3258 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\lambdas.py
Line: 1412
Issue: TODO/FIXME comment: # TODO: coverage
Recommendation: Address or document TODO items

--- Finding #3259 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\roles.py
Line: 283
Issue: TODO/FIXME comment: # TODO: are we using this?
Recommendation: Address or document TODO items

--- Finding #3260 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 2490
Issue: TODO/FIXME comment: # TODO: likely should be copied in all cases
Recommendation: Address or document TODO items

--- Finding #3261 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 2491
Issue: TODO/FIXME comment: # TODO: if a Sequence, we would need to transfer the Sequence
Recommendation: Address or document TODO items

--- Finding #3262 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 2500
Issue: TODO/FIXME comment: # TODO: DefaultGenerator is not copied here!  it's just used again
Recommendation: Address or document TODO items

--- Finding #3263 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 3272
Issue: TODO/FIXME comment: # TODO: no test coverage for self not in memos
Recommendation: Address or document TODO items

--- Finding #3264 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\schema.py
Line: 5277
Issue: TODO/FIXME comment: # TODO: consider "table" argument being public, but for
Recommendation: Address or document TODO items

--- Finding #3265 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\selectable.py
Line: 20
Issue: TODO/FIXME comment: from typing import Any as TODO_Any
Recommendation: Address or document TODO items

--- Finding #3266 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\selectable.py
Line: 1617
Issue: TODO/FIXME comment: ) -> TODO_Any:
Recommendation: Address or document TODO items

--- Finding #3267 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\selectable.py
Line: 4496
Issue: TODO/FIXME comment: # TODO: this is hacky and slow
Recommendation: Address or document TODO items

--- Finding #3268 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\selectable.py
Line: 5325
Issue: TODO/FIXME comment: _memoized_select_entities: Tuple[TODO_Any, ...] = ()
Recommendation: Address or document TODO items

--- Finding #3269 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\selectable.py
Line: 6929
Issue: TODO/FIXME comment: # TODO: this seems like we should be using coercions for this
Recommendation: Address or document TODO items

--- Finding #3270 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\sqltypes.py
Line: 895
Issue: TODO/FIXME comment: # TODO: this is useless for real world scenarios; implement
Recommendation: Address or document TODO items

--- Finding #3271 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\traversals.py
Line: 359
Issue: TODO/FIXME comment: # TODO: use abc classes
Recommendation: Address or document TODO items

--- Finding #3272 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\traversals.py
Line: 834
Issue: TODO/FIXME comment: # TODO: look at attrname for "legacy_join" and use different structure
Recommendation: Address or document TODO items

--- Finding #3273 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\type_api.py
Line: 725
Issue: TODO/FIXME comment: TODO: this should be part of public API
Recommendation: Address or document TODO items

--- Finding #3274 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\type_api.py
Line: 771
Issue: TODO/FIXME comment: TODO: this should be part of public API
Recommendation: Address or document TODO items

--- Finding #3275 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\util.py
Line: 928
Issue: TODO/FIXME comment: # TODO: add specific coverage here
Recommendation: Address or document TODO items

--- Finding #3276 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\util.py
Line: 935
Issue: TODO/FIXME comment: # TODO: add specific coverage here
Recommendation: Address or document TODO items

--- Finding #3277 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\util.py
Line: 1146
Issue: TODO/FIXME comment: # TODO: cython candidate
Recommendation: Address or document TODO items

--- Finding #3278 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\util.py
Line: 1447
Issue: TODO/FIXME comment: # TODO: typing is finding a few gaps in here, see if they can be
Recommendation: Address or document TODO items

--- Finding #3279 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\sql\_selectable_constructors.py
Line: 107
Issue: TODO/FIXME comment: # TODO: mypy requires the _TypedSelectable overloads in all compound select
Recommendation: Address or document TODO items

--- Finding #3280 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\assertsql.py
Line: 276
Issue: TODO/FIXME comment: # TODO: why do we need this part?
Recommendation: Address or document TODO items

--- Finding #3281 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\engines.py
Line: 271
Issue: TODO/FIXME comment: # TODO: this doesn't cover all cases
Recommendation: Address or document TODO items

--- Finding #3282 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\pickleable.py
Line: 41
Issue: TODO/FIXME comment: # TODO: these are kind of arbitrary....
Recommendation: Address or document TODO items

--- Finding #3283 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\requirements.py
Line: 146
Issue: TODO/FIXME comment: # TODO: exclusions should be composable,
Recommendation: Address or document TODO items

--- Finding #3284 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\util.py
Line: 225
Issue: TODO/FIXME comment: # TODO: this warning can be used to find all the places
Recommendation: Address or document TODO items

--- Finding #3285 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\util.py
Line: 331
Issue: TODO/FIXME comment: # TODO:
Recommendation: Address or document TODO items

--- Finding #3286 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\suite\test_reflection.py
Line: 62
Issue: TODO/FIXME comment: # TODO: when temp tables are subject to server reset,
Recommendation: Address or document TODO items

--- Finding #3287 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\suite\test_results.py
Line: 257
Issue: TODO/FIXME comment: # TODO: this is a huge issue as it prevents these tests from being
Recommendation: Address or document TODO items

--- Finding #3288 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\testing\suite\test_results.py
Line: 334
Issue: TODO/FIXME comment: # TODO: need a real requirement for this, or dont use this test
Recommendation: Address or document TODO items

--- Finding #3289 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py
Line: 85
Issue: TODO/FIXME comment: TODO: we should at some point evaluate current behaviors in this regard
Recommendation: Address or document TODO items

--- Finding #3290 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py
Line: 2133
Issue: TODO/FIXME comment: # TODO: this is not working for params like ":param case_sensitive=True:"
Recommendation: Address or document TODO items

--- Finding #3291 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\sqlalchemy\util\langhelpers.py
Line: 2163
Issue: TODO/FIXME comment: # TODO: this still won't cover if the code example itself has
Recommendation: Address or document TODO items

--- Finding #3292 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\starlette\middleware\exceptions.py
Line: 26
Issue: TODO/FIXME comment: self.debug = debug  # TODO: We ought to handle 404 cases if debug is set.
Recommendation: Address or document TODO items

--- Finding #3293 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\typing_inspection\introspection.py
Line: 221
Issue: TODO/FIXME comment: # TODO at some point, we could switch to an enum flag, so that multiple sources
Recommendation: Address or document TODO items

--- Finding #3294 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\typing_inspection\introspection.py
Line: 224
Issue: TODO/FIXME comment: # TODO if/when https://peps.python.org/pep-0767/ is accepted, add 'read_only'
Recommendation: Address or document TODO items

--- Finding #3295 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\typing_inspection\introspection.py
Line: 319
Issue: TODO/FIXME comment: # TODO use a match statement when Python 3.9 support is dropped.
Recommendation: Address or document TODO items

--- Finding #3296 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\uvicorn\protocols\websockets\wsproto_impl.py
Line: 115
Issue: TODO/FIXME comment: # TODO: Remove `type: ignore` when wsproto fixes the type annotation.
Recommendation: Address or document TODO items

--- Finding #3297 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\wasmtime\_module.py
Line: 28
Issue: TODO/FIXME comment: # TODO: can the copy be avoided here? I can't for the life of me
Recommendation: Address or document TODO items

--- Finding #3298 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\wasmtime\_module.py
Line: 64
Issue: TODO/FIXME comment: # TODO: can the copy be avoided here? I can't for the life of me
Recommendation: Address or document TODO items

--- Finding #3299 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\wasmtime\_module.py
Line: 106
Issue: TODO/FIXME comment: # TODO: can the copy be avoided here? I can't for the life of me
Recommendation: Address or document TODO items

--- Finding #3300 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\wasmtime\_store.py
Line: 41
Issue: TODO/FIXME comment: TODO
Recommendation: Address or document TODO items

--- Finding #3301 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\wasmtime\_store.py
Line: 45
Issue: TODO/FIXME comment: # FIXME https://github.com/bytecodealliance/wasmtime-py/issues/303
Recommendation: Address or document TODO items

--- Finding #3302 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\wasmtime\_store.py
Line: 94
Issue: TODO/FIXME comment: TODO
Recommendation: Address or document TODO items

--- Finding #3303 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\wasmtime\_value.py
Line: 172
Issue: TODO/FIXME comment: # FIXME https://github.com/bytecodealliance/wasmtime-py/issues/303
Recommendation: Address or document TODO items

--- Finding #3304 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\wasmtime\component\_component.py
Line: 46
Issue: TODO/FIXME comment: # TODO: can the copy be avoided here? I can't for the life of me
Recommendation: Address or document TODO items

--- Finding #3305 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\wasmtime\component\_component.py
Line: 82
Issue: TODO/FIXME comment: # TODO: can the copy be avoided here? I can't for the life of me
Recommendation: Address or document TODO items

--- Finding #3306 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\cacheprovider.py
Line: 242
Issue: TODO/FIXME comment: # TODO: pass ignore_cleanup_errors=True when we no longer support python < 3.10.
Recommendation: Address or document TODO items

--- Finding #3307 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\cacheprovider.py
Line: 586
Issue: TODO/FIXME comment: # TODO: evaluate generating upward relative paths
Recommendation: Address or document TODO items

--- Finding #3308 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\capture.py
Line: 708
Issue: TODO/FIXME comment: # TODO: This type error is real, need to fix.
Recommendation: Address or document TODO items

--- Finding #3309 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\compat.py
Line: 126
Issue: TODO/FIXME comment: # TODO(RonnyPfannschmidt): This function should be refactored when we
Recommendation: Address or document TODO items

--- Finding #3310 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\doctest.py
Line: 316
Issue: TODO/FIXME comment: # TODO: Type ignored -- breaks Liskov Substitution.
Recommendation: Address or document TODO items

--- Finding #3311 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\doctest.py
Line: 346
Issue: TODO/FIXME comment: # TODO: ReprFileLocation doesn't expect a None lineno.
Recommendation: Address or document TODO items

--- Finding #3312 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\fixtures.py
Line: 150
Issue: TODO/FIXME comment: # TODO: Try to use FixtureFunctionDefinition instead of the marker
Recommendation: Address or document TODO items

--- Finding #3313 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\fixtures.py
Line: 1256
Issue: TODO/FIXME comment: # TODO: paramspec/return type annotation tracking and storing
Recommendation: Address or document TODO items

--- Finding #3314 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\fixtures.py
Line: 1542
Issue: TODO/FIXME comment: # TODO: The order of the FixtureDefs list of each arg is significant,
Recommendation: Address or document TODO items

--- Finding #3315 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\fixtures.py
Line: 1968
Issue: TODO/FIXME comment: # TODO: Fix this type ignore.
Recommendation: Address or document TODO items

--- Finding #3316 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\junitxml.py
Line: 512
Issue: TODO/FIXME comment: # TODO: breaks for --dist=each
Recommendation: Address or document TODO items

--- Finding #3317 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\legacypath.py
Line: 389
Issue: TODO/FIXME comment: # TODO: This assert is probably not valid in all cases.
Recommendation: Address or document TODO items

--- Finding #3318 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\main.py
Line: 993
Issue: TODO/FIXME comment: # TODO: Remove the hacky split once the collection structure
Recommendation: Address or document TODO items

--- Finding #3319 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\nodes.py
Line: 514
Issue: TODO/FIXME comment: # TODO: This omits the style= parameter which breaks Liskov Substitution.
Recommendation: Address or document TODO items

--- Finding #3320 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\python.py
Line: 305
Issue: TODO/FIXME comment: # TODO: Improve the type of `parent` such that assert/ignore aren't needed.
Recommendation: Address or document TODO items

--- Finding #3321 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\python.py
Line: 1581
Issue: TODO/FIXME comment: # TODO: If escaping is turned off and the user passes bytes,
Recommendation: Address or document TODO items

--- Finding #3322 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\python.py
Line: 1754
Issue: TODO/FIXME comment: # TODO: Type ignored -- breaks Liskov Substitution.
Recommendation: Address or document TODO items

--- Finding #3323 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\raises.py
Line: 495
Issue: TODO/FIXME comment: # TODO: harmonize with ExceptionInfo.match
Recommendation: Address or document TODO items

--- Finding #3324 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\raises.py
Line: 513
Issue: TODO/FIXME comment: # TODO: it instructs to use `-v` to print leading text, but that doesn't work
Recommendation: Address or document TODO items

--- Finding #3325 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\raises.py
Line: 696
Issue: TODO/FIXME comment: # TODO: move common code into superclass
Recommendation: Address or document TODO items

--- Finding #3326 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\reports.py
Line: 523
Issue: TODO/FIXME comment: # TODO: Check if this is actually reachable.
Recommendation: Address or document TODO items

--- Finding #3327 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\reports.py
Line: 575
Issue: TODO/FIXME comment: # TODO: Investigate whether the duck typing is really necessary here.
Recommendation: Address or document TODO items

--- Finding #3328 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\terminal.py
Line: 1570
Issue: TODO/FIXME comment: # TODO: Revisit after marks scope would be fixed.
Recommendation: Address or document TODO items

--- Finding #3329 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\assertion\rewrite.py
Line: 867
Issue: TODO/FIXME comment: # TODO: This assert should not be needed.
Recommendation: Address or document TODO items

--- Finding #3330 ---
Severity: INFO
Category: Quality
File: core\native_extension\.venv\Lib\site-packages\_pytest\mark\structures.py
Line: 157
Issue: TODO/FIXME comment: # TODO: Refactor to fix this type-ignore. Currently the following
Recommendation: Address or document TODO items

--- Finding #3331 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase2_security_audit.py
Line: 372
Issue: TODO/FIXME comment: # Read and check for TODOs
Recommendation: Address or document TODO items

--- Finding #3332 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase2_security_audit.py
Line: 379
Issue: TODO/FIXME comment: if 'TODO' in line or 'FIXME' in line:
Recommendation: Address or document TODO items

--- Finding #3333 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase2_security_audit.py
Line: 383
Issue: TODO/FIXME comment: print(f"\n  Found {len(todo_lines)} TODO/FIXME markers:")
Recommendation: Address or document TODO items

--- Finding #3334 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase2_security_audit.py
Line: 388
Issue: TODO/FIXME comment: print("  These TODOs should be resolved before production")
Recommendation: Address or document TODO items

--- Finding #3335 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase2_security_audit.py
Line: 390
Issue: TODO/FIXME comment: print("✅ PASS: No TODO markers in auth middleware")
Recommendation: Address or document TODO items

--- Finding #3336 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase2_security_audit.py
Line: 402
Issue: TODO/FIXME comment: todo_count = content.count('TODO')
Recommendation: Address or document TODO items

--- Finding #3337 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase2_security_audit.py
Line: 404
Issue: TODO/FIXME comment: print(f"\n  auth_manager.py: {todo_count} TODO markers found")
Recommendation: Address or document TODO items

--- Finding #3338 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase2_security_audit.py
Line: 407
Issue: TODO/FIXME comment: print("  auth_manager.py: ✅ No TODOs")
Recommendation: Address or document TODO items

--- Finding #3339 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase5_optimization.py
Line: 3
Issue: TODO/FIXME comment: PHASE 5: TODO Resolution & Performance Optimization
Recommendation: Address or document TODO items

--- Finding #3340 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase5_optimization.py
Line: 4
Issue: TODO/FIXME comment: Fix license cache performance and resolve TODOs
Recommendation: Address or document TODO items

--- Finding #3341 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase5_optimization.py
Line: 201
Issue: TODO/FIXME comment: """Test 2: Document Authentication TODOs"""
Recommendation: Address or document TODO items

--- Finding #3342 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase5_optimization.py
Line: 203
Issue: TODO/FIXME comment: print("TEST 2: Authentication TODO Documentation")
Recommendation: Address or document TODO items

--- Finding #3343 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase5_optimization.py
Line: 206
Issue: TODO/FIXME comment: print("\nTODO Items Found:")
Recommendation: Address or document TODO items

--- Finding #3344 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase5_optimization.py
Line: 211
Issue: TODO/FIXME comment: print("✅ PASS: TODOs documented")
Recommendation: Address or document TODO items

--- Finding #3345 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase5_optimization.py
Line: 218
Issue: TODO/FIXME comment: print("PHASE 5: TODO RESOLUTION & PERFORMANCE OPTIMIZATION\n")
Recommendation: Address or document TODO items

--- Finding #3346 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase5_optimization.py
Line: 229
Issue: TODO/FIXME comment: # Test 2: Auth TODOs
Recommendation: Address or document TODO items

--- Finding #3347 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_phase5_optimization.py
Line: 239
Issue: TODO/FIXME comment: print("✅ TODOs documented")
Recommendation: Address or document TODO items

--- Finding #3348 ---
Severity: INFO
Category: Quality
File: docs\ARHIV\TESTS_ARCHIVE_2026_04_15\test_zero_copy_verification.py
Line: 110
Issue: TODO/FIXME comment: # TODO: Phase 3 Performance Optimization - Target >10M ops/sec
Recommendation: Address or document TODO items
