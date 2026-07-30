-- NOVA PROOF Admin Database Schema
-- 
-- UA: Схема бази даних адміністратора NOVA PROOF
-- UA: Відображає новий підхід до захисту та перевірки

-- UA: Таблиця клієнтів/користувачів системи
CREATE TABLE clients (
    id SERIAL PRIMARY KEY,
    client_uuid UUID UNIQUE NOT NULL,
    company_name VARCHAR(255) NOT NULL,
    contact_person VARCHAR(255),
    email VARCHAR(255) NOT NULL,
    api_key VARCHAR(255) UNIQUE NOT NULL, -- UA: Ключ API для автентифікації
    max_concurrent_agents INTEGER DEFAULT 12, -- UA: Максимальна кількість одночасних агентів
    subscription_type VARCHAR(50) DEFAULT 'basic',
    subscription_start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    subscription_end_date TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- UA: Дані для захисту від несанкціонованого доступу
    last_license_check TIMESTAMP,
    integrity_checksum VARCHAR(64), -- UA: Контрольна сума для перевірки цілісності
    threat_detection_enabled BOOLEAN DEFAULT TRUE
);

-- UA: Таблиця агентів, які працюють на клієнтах
CREATE TABLE agents (
    id SERIAL PRIMARY KEY,
    client_id INTEGER REFERENCES clients(id),
    agent_uuid UUID UNIQUE NOT NULL,
    agent_name VARCHAR(100) NOT NULL, -- UA: Наприклад, "agent_01", "mobile_api_checker", тощо
    status VARCHAR(20) DEFAULT 'idle', -- UA: idle, active, suspended, compromised
    ip_address INET,
    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_verification TIMESTAMP,
    verification_results JSONB, -- UA: Результати останньої перевірки
    threat_level SMALLINT DEFAULT 0, -- UA: 0-10 рівень загрози
    is_compromised BOOLEAN DEFAULT FALSE, -- UA: Чи було виявлено компрометацію
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- UA: Дані для механізму самозахисту
    integrity_monitored BOOLEAN DEFAULT TRUE,
    self_protection_enabled BOOLEAN DEFAULT TRUE,
    last_self_check TIMESTAMP
);

-- UA: Таблиця результатів перевірки (локальні на клієнтських машинах)
CREATE TABLE verification_results (
    id SERIAL PRIMARY KEY,
    agent_id INTEGER REFERENCES agents(id),
    client_id INTEGER REFERENCES clients(id),
    project_hash VARCHAR(64) NOT NULL, -- UA: SHA256 хеш проекту
    verification_status VARCHAR(20) NOT NULL, -- UA: success, failed, compromised, timeout
    proof_metadata JSONB, -- UA: Метадані математичного доведення (не сам код!)
    complexity_units DECIMAL(10,2), -- UA: Одиниці складності для розрахунку вартості
    verification_duration_ms BIGINT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- UA: Дані для виявлення аномалій
    anomaly_score DECIMAL(5,4) DEFAULT 0.0000, -- UA: 0.0000 до 1.0000
    threat_indicators JSONB -- UA: Індикатори потенційних загроз
);

-- UA: Таблиця подій безпеки для механізму самозахисту
CREATE TABLE security_events (
    id SERIAL PRIMARY KEY,
    agent_id INTEGER REFERENCES agents(id),
    client_id INTEGER REFERENCES clients(id),
    event_type VARCHAR(50) NOT NULL, -- UA: license_check, integrity_violation, threat_detected, etc.
    severity VARCHAR(10) NOT NULL, -- UA: info, warning, critical, emergency
    description TEXT,
    event_data JSONB, -- UA: Додаткові дані події
    resolved BOOLEAN DEFAULT FALSE,
    resolution_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- UA: Таблиця ліцензій та обмежень одночасного доступу
CREATE TABLE concurrency_limits (
    id SERIAL PRIMARY KEY,
    client_id INTEGER REFERENCES clients(id),
    max_concurrent_sessions INTEGER DEFAULT 12, -- UA: Максимум одночасних сесій
    current_sessions INTEGER DEFAULT 0, -- UA: Поточна кількість активних сесій
    session_window_minutes INTEGER DEFAULT 60, -- UA: Часове вікно для обліку сесій
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- UA: Таблиця перевірок ліцензій (для відстеження використання)
CREATE TABLE license_checks (
    id SERIAL PRIMARY KEY,
    agent_id INTEGER REFERENCES agents(id),
    client_id INTEGER REFERENCES clients(id),
    api_key_used VARCHAR(255),
    check_status VARCHAR(20) NOT NULL, -- UA: approved, denied, suspicious
    project_hash VARCHAR(64), -- UA: Хеш проекту для перевірки
    agent_fingerprint VARCHAR(255), -- UA: Відбиток агента для ідентифікації
    check_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- UA: Дані для виявлення підлогу
    integrity_passed BOOLEAN DEFAULT FALSE,
    threat_scan_result JSONB
);

-- UA: Таблиця користувачів системи (для керування доступом)
CREATE TABLE system_users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL, -- UA: Хеш пароля, ніколи не зберігати відкритим текстом
    role VARCHAR(50) NOT NULL DEFAULT 'user', -- UA: administrator, analyst, user, etc.
    status VARCHAR(20) NOT NULL DEFAULT 'active', -- UA: active, inactive, suspended
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP,
    two_factor_enabled BOOLEAN DEFAULT FALSE, -- UA: Для 2FA аутентифікації
    password_reset_token VARCHAR(255), -- UA: Для скидання пароля
    password_reset_expires TIMESTAMP -- UA: Термін дії токену скидання
);

-- UA: Таблиця ролей та дозволів для RBAC системи
CREATE TABLE roles (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE NOT NULL, -- UA: administrator, analyst, user, etc.
    description TEXT,
    permissions JSONB, -- UA: JSON об'єкт з дозволами
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- UA: Таблиця зв'язків користувачів та ролей
CREATE TABLE user_roles (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES system_users(id) ON DELETE CASCADE,
    role_id INTEGER REFERENCES roles(id) ON DELETE CASCADE,
    assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    assigned_by INTEGER REFERENCES system_users(id), -- UA: Ким призначено роль
    UNIQUE(user_id, role_id)
);

-- UA: Таблиця конфігураційних параметрів системи
CREATE TABLE system_config (
    id SERIAL PRIMARY KEY,
    config_key VARCHAR(255) UNIQUE NOT NULL, -- UA: Наприклад, 'site_name', 'max_concurrent_agents', тощо
    config_value TEXT, -- UA: Значення параметра конфігурації
    config_type VARCHAR(50) DEFAULT 'string', -- UA: string, integer, boolean, json, etc.
    description TEXT, -- UA: Опис параметра
    category VARCHAR(100) DEFAULT 'general', -- UA: server, website, security, etc.
    is_sensitive BOOLEAN DEFAULT FALSE, -- UA: Чи є параметр чутливим (наприклад, пароль)
    is_dynamic BOOLEAN DEFAULT TRUE, -- UA: Чи може параметр змінюватись через адмін-панель
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- UA: Таблиця налаштувань веб-сайту
CREATE TABLE website_settings (
    id SERIAL PRIMARY KEY,
    setting_key VARCHAR(255) NOT NULL, -- UA: Наприклад, 'theme', 'language', 'analytics_enabled'
    setting_value TEXT, -- UA: Значення налаштування
    setting_type VARCHAR(50) DEFAULT 'string', -- UA: string, integer, boolean, json, etc.
    description TEXT, -- UA: Опис налаштування
    client_id INTEGER REFERENCES clients(id), -- UA: Якщо налаштування специфічні для клієнта
    is_active BOOLEAN DEFAULT TRUE, -- UA: Чи активне налаштування
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(setting_key, client_id) -- UA: Унікальність налаштування для кожного клієнта
);

-- UA: Таблиця репозиторіїв/проектів системи
CREATE TABLE repositories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL, -- UA: Назва репозиторію
    type VARCHAR(100) NOT NULL, -- UA: linear_math_engine, agent_framework, etc.
    status VARCHAR(20) DEFAULT 'active', -- UA: active, archived, deleted
    description TEXT,
    client_id INTEGER REFERENCES clients(id), -- UA: Якому клієнту належить
    last_commit_hash VARCHAR(64), -- UA: Хеш останнього коміту
    last_commit_timestamp TIMESTAMP,
    branch VARCHAR(100) DEFAULT 'main', -- UA: Поточна гілка
    url VARCHAR(500), -- UA: URL репозиторію
    is_public BOOLEAN DEFAULT FALSE, -- UA: Чи є репозиторій публічним
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- UA: Таблиця сесій користувачів для аутентифікації
CREATE TABLE user_sessions (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES system_users(id) ON DELETE CASCADE,
    session_token VARCHAR(255) UNIQUE NOT NULL, -- UA: JWT токен або інший токен сесії
    expires_at TIMESTAMP NOT NULL, -- UA: Термін дії токену
    ip_address INET, -- UA: IP адреса з якої було створено сесію
    user_agent TEXT, -- UA: User agent браузера
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_accessed TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- UA: Таблиця історії аудиту для відстеження дій користувачів
CREATE TABLE audit_log (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES system_users(id), -- UA: Хто виконав дію
    action VARCHAR(100) NOT NULL, -- UA: Наприклад, 'login', 'config_update', 'agent_activate'
    resource_type VARCHAR(100), -- UA: Тип ресурсу (наприклад, 'config', 'agent', 'user')
    resource_id INTEGER, -- UA: ID ресурсу
    old_values JSONB, -- UA: Старі значення до зміни
    new_values JSONB, -- UA: Нові значення після зміни
    ip_address INET, -- UA: IP адреса
    user_agent TEXT, -- UA: User agent
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- UA: Таблиця для зберігання параметрів агентів Digital Specnaz (не їхні налаштування, а статистика та статус)
-- UA: Відповідає вимозі не зберігати налаштування агентів у базі, бо вони в ядрі системи
CREATE TABLE digital_specnaz_agents (
    id SERIAL PRIMARY KEY,
    agent_type VARCHAR(100) UNIQUE NOT NULL, -- UA: ScoutAgent, TracerAgent, тощо
    specialty VARCHAR(100) NOT NULL, -- UA: Спеціальність агента
    description TEXT, -- UA: Опис функціоналу агента
    is_core BOOLEAN DEFAULT TRUE, -- UA: Чи є агент частиною ядра системи
    status VARCHAR(20) DEFAULT 'standby', -- UA: active, standby, maintenance, etc. (керується через API)
    tasks_completed INTEGER DEFAULT 0, -- UA: Кількість виконаних завдань
    efficiency DECIMAL(5,4) DEFAULT 1.0000, -- UA: Ефективність агента (0.0000 - 1.0000)
    linear_math_certainty DECIMAL(5,4) DEFAULT 1.0000, -- UA: Впевненість у лінійній математиці (0.0000 - 1.0000)
    last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP, -- UA: Остання активність
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- UA: Таблиця операцій лінійної математики для аналітики
CREATE TABLE linear_math_operations (
    id SERIAL PRIMARY KEY,
    operation_type VARCHAR(100) NOT NULL, -- UA: Тип операції
    complexity_theoretical VARCHAR(20) DEFAULT 'O(√N)', -- UA: Теоретична складність
    complexity_actual DECIMAL(10,4), -- UA: Фактична складність (якщо виміряна)
    duration_ms DECIMAL(12,4), -- UA: Тривалість операції в мілісекундах
    success BOOLEAN DEFAULT TRUE, -- UA: Чи вдалась операція
    mathematical_certainty DECIMAL(5,4) DEFAULT 1.0000, -- UA: Математична впевненість (0.0000 - 1.0000)
    client_id INTEGER REFERENCES clients(id), -- UA: Якому клієнту належить операція
    agent_id INTEGER REFERENCES agents(id), -- UA: Яким агентом виконувалась
    metadata JSONB, -- UA: Додаткові метадані про операцію
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- UA: Таблиця для керування вмістом веб-сайту
CREATE TABLE website_content (
    id SERIAL PRIMARY KEY,
    content_type VARCHAR(100) NOT NULL, -- UA: page, post, menu, widget, etc.
    content_key VARCHAR(255) NOT NULL, -- UA: Унікальний ключ вмісту
    title VARCHAR(500), -- UA: Заголовок вмісту
    content TEXT, -- UA: Основний вміст
    metadata JSONB, -- UA: Додаткові метадані (SEO, теги, тощо)
    is_published BOOLEAN DEFAULT TRUE, -- UA: Чи опубліковано вміст
    published_at TIMESTAMP, -- UA: Коли опубліковано
    author_id INTEGER REFERENCES system_users(id), -- UA: Автор вмісту
    client_id INTEGER REFERENCES clients(id), -- UA: Якому клієнту належить вміст
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(content_key, client_id) -- UA: Унікальність ключа вмісту для кожного клієнта
);

-- UA: Таблиця для 7-Temper Security Hardening параметрів
CREATE TABLE security_hardening (
    id SERIAL PRIMARY KEY,
    temper_level INTEGER NOT NULL, -- UA: Рівень затвердження (1-7)
    parameter_name VARCHAR(255) NOT NULL, -- UA: Назва параметра безпеки
    parameter_value TEXT, -- UA: Значення параметра
    description TEXT, -- UA: Опис параметра безпеки
    is_active BOOLEAN DEFAULT TRUE, -- UA: Чи активний параметр
    compliance_standard VARCHAR(100), -- UA: Стандарт відповідності (NIST, ISO, тощо)
    pqc_compliant BOOLEAN DEFAULT FALSE, -- UA: Чи відповідає Post-Quantum Cryptography стандартам
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- UA: Таблиця для аудиту безпеки
CREATE TABLE security_audit (
    id SERIAL PRIMARY KEY,
    audit_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    temper_level INTEGER, -- UA: Поточний рівень затвердження
    pqc_compliance BOOLEAN DEFAULT FALSE, -- UA: Чи відповідає PQC стандартам
    vulnerabilities_found INTEGER DEFAULT 0, -- UA: Кількість знайдених вразливостей
    security_score INTEGER DEFAULT 100, -- UA: Оцінка безпеки (0-100)
    audit_results JSONB, -- UA: Детальні результати аудиту
    auditor_user_id INTEGER REFERENCES system_users(id), -- UA: Хто проводив аудит
    findings_description TEXT -- UA: Опис знайдених проблем
);

-- UA: Таблиця для системних метрик та аналітики
CREATE TABLE system_metrics (
    id SERIAL PRIMARY KEY,
    metric_type VARCHAR(100) NOT NULL, -- UA: cpu_usage, memory_usage, etc.
    metric_value DECIMAL(10,4) NOT NULL, -- UA: Значення метрики
    unit VARCHAR(20), -- UA: Одиниця виміру (%, MB, ms, etc.)
    client_id INTEGER REFERENCES clients(id), -- UA: Якому клієнту належать метрики
    agent_id INTEGER REFERENCES agents(id), -- UA: Якщо метрики від агента
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- UA: Індекси для оптимізації запитів
CREATE INDEX idx_clients_api_key ON clients(api_key);
CREATE INDEX idx_agents_client_id ON agents(client_id);
CREATE INDEX idx_agents_status ON agents(status);
CREATE INDEX idx_agents_last_seen ON agents(last_seen);
CREATE INDEX idx_verification_results_client_id ON verification_results(client_id);
CREATE INDEX idx_verification_results_created_at ON verification_results(created_at);
CREATE INDEX idx_security_events_agent_id ON security_events(agent_id);
CREATE INDEX idx_security_events_severity ON security_events(severity);
CREATE INDEX idx_security_events_created_at ON security_events(created_at);
CREATE INDEX idx_license_checks_client_id ON license_checks(client_id);
CREATE INDEX idx_license_checks_timestamp ON license_checks(check_timestamp);

-- UA: Індекси для нових таблиць
CREATE INDEX idx_system_users_username ON system_users(username);
CREATE INDEX idx_system_users_email ON system_users(email);
CREATE INDEX idx_system_users_role ON system_users(role);
CREATE INDEX idx_system_config_category ON system_config(category);
CREATE INDEX idx_system_config_is_dynamic ON system_config(is_dynamic);
CREATE INDEX idx_website_settings_client_id ON website_settings(client_id);
CREATE INDEX idx_repositories_client_id ON repositories(client_id);
CREATE INDEX idx_repositories_status ON repositories(status);
CREATE INDEX idx_user_sessions_user_id ON user_sessions(user_id);
CREATE INDEX idx_user_sessions_expires_at ON user_sessions(expires_at);
CREATE INDEX idx_audit_log_user_id ON audit_log(user_id);
CREATE INDEX idx_audit_log_timestamp ON audit_log(timestamp);
CREATE INDEX idx_linear_math_operations_client_id ON linear_math_operations(client_id);
CREATE INDEX idx_linear_math_operations_created_at ON linear_math_operations(created_at);
CREATE INDEX idx_system_metrics_client_id ON system_metrics(client_id);
CREATE INDEX idx_system_metrics_metric_type ON system_metrics(metric_type);
CREATE INDEX idx_system_metrics_recorded_at ON system_metrics(recorded_at);
CREATE INDEX idx_website_content_client_id ON website_content(client_id);
CREATE INDEX idx_website_content_content_type ON website_content(content_type);
CREATE INDEX idx_security_events_event_type ON security_events(event_type);

-- UA: Коментарі до схеми для документування нового підходу
COMMENT ON TABLE clients IS 'UA: Таблиця клієнтів системи NOVA PROOF. Включає параметри для нового підходу до захисту та контролю.';
COMMENT ON COLUMN clients.integrity_checksum IS 'UA: Контрольна сума для перевірки цілісності клієнтського бінарника.';
COMMENT ON COLUMN clients.threat_detection_enabled IS 'UA: Чи увімкнено виявлення загроз для цього клієнта.';
COMMENT ON TABLE agents IS 'UA: Таблиця агентів, що працюють на клієнтах. Включає поля для механізму самозахисту.';
COMMENT ON COLUMN agents.self_protection_enabled IS 'UA: Чи увімкнено механізм самозахисту для цього агента.';
COMMENT ON COLUMN agents.is_compromised IS 'UA: Чи було виявлено компрометацію цього агента.';
COMMENT ON TABLE verification_results IS 'UA: Результати перевірок, що виконуються локально. Містить лише метадані, не код!';
COMMENT ON COLUMN verification_results.proof_metadata IS 'UA: Метадані математичного доведення, без витоку коду.';
COMMENT ON COLUMN verification_results.threat_indicators IS 'UA: Індикатори, що можуть вказувати на спроби компрометації.';
COMMENT ON TABLE security_events IS 'UA: Події безпеки, що відстежуються механізмом самозахисту.';
COMMENT ON TABLE system_users IS 'UA: Таблиця користувачів системи для керування доступом та аутентифікації.';
COMMENT ON TABLE roles IS 'UA: Таблиця ролей для системи керування доступом на основі ролей (RBAC).';
COMMENT ON TABLE system_config IS 'UA: Таблиця системних параметрів конфігурації, що можуть змінюватись через адмін-панель.';
COMMENT ON TABLE website_settings IS 'UA: Таблиця налаштувань веб-сайту, що керуються через адмін-панель.';
COMMENT ON TABLE digital_specnaz_agents IS 'UA: Таблиця для відстеження статусу агентів Digital Specnaz. Налаштування агентів знаходяться в ядрі системи, а не в базі даних.';
COMMENT ON TABLE security_hardening IS 'UA: Таблиця параметрів для методології 7-Temper Security Hardening.';
