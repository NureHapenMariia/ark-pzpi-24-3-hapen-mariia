-- Ідемпотентна міграція бази даних Lada з Lab 2 до Lab 3

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE;

CREATE TABLE IF NOT EXISTS system_setting (
    key         VARCHAR(64) PRIMARY KEY,
    value       VARCHAR(100) NOT NULL,
    description TEXT,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by  UUID REFERENCES users(user_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS activity_log (
    log_id      BIGSERIAL PRIMARY KEY,
    user_id     UUID REFERENCES users(user_id) ON DELETE SET NULL,
    action      VARCHAR(64) NOT NULL,
    details     TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_activity_log_created_at ON activity_log(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_activity_log_action ON activity_log(action);
CREATE INDEX IF NOT EXISTS idx_notification_reminder_sent_at ON notification(reminder_id, sent_at);

INSERT INTO system_setting (key, value, description) VALUES
    ('max_batch_size', '100', 'Максимальна кількість вимірювань в одному пакеті'),
    ('temp_min', '-40', 'Мінімально допустима температура (°C)'),
    ('temp_max', '85', 'Максимально допустима температура (°C)'),
    ('reminder_window_minutes', '10', 'Вікно (хв) для розсилання нагадувань'),
    ('humidity_low_threshold', '35', 'Поріг низької вологості (%) для аналітичних підказок')
ON CONFLICT (key) DO NOTHING;
