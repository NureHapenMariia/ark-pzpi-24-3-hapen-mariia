-- Початковий каталог засобів догляду (ідемпотентне заповнення)

INSERT INTO care_product (user_id, name, category)
SELECT NULL, v.name, v.category
FROM (VALUES
    ('SPF 50', 'захист'),
    ('Зволожувальний крем', 'зволоження'),
    ('Тонік', 'очищення')
) AS v(name, category)
WHERE NOT EXISTS (
    SELECT 1 FROM care_product p
    WHERE p.user_id IS NULL AND p.name = v.name
);
