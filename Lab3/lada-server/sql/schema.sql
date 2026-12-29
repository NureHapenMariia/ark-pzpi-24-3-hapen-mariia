-- Повна схема бази даних системи Lada (Lab 2 + Lab 3)
-- Для PostgreSQL 14+ (підтримується вбудована функція gen_random_uuid())

CREATE TABLE IF NOT EXISTS users (
    user_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           VARCHAR(255) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    display_name    VARCHAR(100) NOT NULL,
    role            VARCHAR(10) NOT NULL DEFAULT 'user'
                    CHECK (role IN ('user', 'admin')),
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    consent_data_at TIMESTAMPTZ NOT NULL,
    consent_photo   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS device (
    device_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    name            VARCHAR(100) NOT NULL,
    hw_id           VARCHAR(64) NOT NULL UNIQUE,
    kind            VARCHAR(10) NOT NULL CHECK (kind IN ('esp32', 'emulator')),
    api_key_hash    VARCHAR(255) NOT NULL,
    registered_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at    TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS measurement_session (
    session_id      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    device_id       UUID NOT NULL REFERENCES device(device_id) ON DELETE CASCADE,
    started_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at        TIMESTAMPTZ,
    status          VARCHAR(10) NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'closed')),
    CHECK (ended_at IS NULL OR ended_at >= started_at)
);

CREATE TABLE IF NOT EXISTS measurement (
    session_id      UUID NOT NULL REFERENCES measurement_session(session_id) ON DELETE CASCADE,
    measured_at     TIMESTAMPTZ NOT NULL,
    temperature_c   NUMERIC(4, 1) NOT NULL CHECK (temperature_c BETWEEN -40 AND 85),
    humidity_pct    NUMERIC(4, 1) NOT NULL CHECK (humidity_pct BETWEEN 0 AND 100),
    illuminance_lux NUMERIC(8, 1) NOT NULL CHECK (illuminance_lux >= 0),
    PRIMARY KEY (session_id, measured_at)
);

CREATE TABLE IF NOT EXISTS daily_aggregate (
    device_id           UUID NOT NULL REFERENCES device(device_id) ON DELETE CASCADE,
    day                 DATE NOT NULL,
    avg_temperature_c   NUMERIC(4, 1),
    min_temperature_c   NUMERIC(4, 1),
    max_temperature_c   NUMERIC(4, 1),
    avg_humidity_pct    NUMERIC(4, 1),
    avg_illuminance_lux NUMERIC(8, 1),
    samples_count       INTEGER NOT NULL,
    PRIMARY KEY (device_id, day)
);

CREATE TABLE IF NOT EXISTS care_product (
    product_id      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID REFERENCES users(user_id) ON DELETE CASCADE,
    name            VARCHAR(150) NOT NULL,
    category        VARCHAR(50)
);

CREATE TABLE IF NOT EXISTS care_entry (
    entry_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    performed_at    TIMESTAMPTZ NOT NULL,
    note            TEXT
);

CREATE TABLE IF NOT EXISTS care_entry_product (
    entry_id        UUID NOT NULL REFERENCES care_entry(entry_id) ON DELETE CASCADE,
    product_id      UUID NOT NULL REFERENCES care_product(product_id) ON DELETE CASCADE,
    PRIMARY KEY (entry_id, product_id)
);

CREATE TABLE IF NOT EXISTS observation (
    observation_id  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    observed_at     TIMESTAMPTZ NOT NULL,
    skin_rating     SMALLINT NOT NULL CHECK (skin_rating BETWEEN 1 AND 5),
    note            TEXT
);

CREATE TABLE IF NOT EXISTS photo (
    photo_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    observation_id  UUID NOT NULL REFERENCES observation(observation_id) ON DELETE CASCADE,
    storage_key     VARCHAR(255) NOT NULL UNIQUE,
    uploaded_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS reminder (
    reminder_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    title           VARCHAR(150) NOT NULL,
    remind_time     TIME NOT NULL,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS reminder_day (
    reminder_id     UUID NOT NULL REFERENCES reminder(reminder_id) ON DELETE CASCADE,
    weekday         SMALLINT NOT NULL CHECK (weekday BETWEEN 1 AND 7),
    PRIMARY KEY (reminder_id, weekday)
);

CREATE TABLE IF NOT EXISTS notification (
    notification_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reminder_id     UUID NOT NULL REFERENCES reminder(reminder_id) ON DELETE CASCADE,
    sent_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    status          VARCHAR(10) NOT NULL
);

CREATE TABLE IF NOT EXISTS care_document (
    document_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title           VARCHAR(200) NOT NULL,
    source          VARCHAR(255),
    language        VARCHAR(5) NOT NULL DEFAULT 'uk'
);

CREATE TABLE IF NOT EXISTS document_chunk (
    chunk_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id     UUID NOT NULL REFERENCES care_document(document_id) ON DELETE CASCADE,
    chunk_index     INTEGER NOT NULL,
    content         TEXT NOT NULL,
    embedding       TEXT,
    UNIQUE (document_id, chunk_index)
);

CREATE TABLE IF NOT EXISTS llm_request (
    request_id      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    kind            VARCHAR(10) NOT NULL,
    prompt          TEXT NOT NULL,
    response        TEXT,
    period_from     DATE,
    period_to       DATE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Таблиці лабораторної роботи №3: налаштування та журнал активності

CREATE TABLE IF NOT EXISTS system_setting (
    key             VARCHAR(64) PRIMARY KEY,
    value           VARCHAR(100) NOT NULL,
    description     TEXT,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by      UUID REFERENCES users(user_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS activity_log (
    log_id          BIGSERIAL PRIMARY KEY,
    user_id         UUID REFERENCES users(user_id) ON DELETE SET NULL,
    action          VARCHAR(64) NOT NULL,
    details         TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Індекси
CREATE INDEX IF NOT EXISTS idx_session_device ON measurement_session(device_id);
CREATE INDEX IF NOT EXISTS idx_care_entry_user_time ON care_entry(user_id, performed_at);
CREATE INDEX IF NOT EXISTS idx_observation_user_time ON observation(user_id, observed_at);
CREATE INDEX IF NOT EXISTS idx_activity_log_created_at ON activity_log(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_activity_log_action ON activity_log(action);
CREATE INDEX IF NOT EXISTS idx_notification_reminder_sent_at ON notification(reminder_id, sent_at);

-- Базові системні параметри
INSERT INTO system_setting (key, value, description) VALUES
    ('max_batch_size', '100', 'Максимальна кількість вимірювань в одному пакеті'),
    ('temp_min', '-40', 'Мінімально допустима температура (°C)'),
    ('temp_max', '85', 'Максимально допустима температура (°C)'),
    ('reminder_window_minutes', '10', 'Вікно (хв) для розсилання нагадувань'),
    ('humidity_low_threshold', '35', 'Поріг низької вологості (%) для аналітичних підказок')
ON CONFLICT (key) DO NOTHING;
