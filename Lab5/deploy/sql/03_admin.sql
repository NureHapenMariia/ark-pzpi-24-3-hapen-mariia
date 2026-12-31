-- Демонстраційні облікові записи для розгортання та перевірки системи Lada
-- Паролі хешуються SHA-256 (відповідно до app/security.py::hash_secret)
--   admin@lada.app / admin12345  (роль: admin)
--   demo@lada.app  / demo12345   (роль: user)
-- Перед використанням у продакшені обов'язково змініть паролі!

INSERT INTO users (email, password_hash, display_name, role, is_active, consent_data_at, consent_photo)
VALUES
    ('admin@lada.app', encode(sha256('admin12345'::bytea), 'hex'), 'Адміністратор Lada', 'admin', TRUE, now(), FALSE),
    ('demo@lada.app',  encode(sha256('demo12345'::bytea),  'hex'), 'Демо-користувач',    'user',  TRUE, now(), FALSE)
ON CONFLICT (email) DO NOTHING;
