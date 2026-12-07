-- Alembic: base -> 0001_initial. Intended for a fresh database.
BEGIN;
SET LOCAL search_path TO public;
SELECT pg_advisory_xact_lock(17442026);

-- SQLAlchemy default= values are supplied by the ORM, not by PostgreSQL.
-- The seed statements below supply them explicitly, as does 0001_initial.
CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

CREATE TABLE players (
    id SERIAL PRIMARY KEY,
    name VARCHAR(60) NOT NULL,
    personal NUMERIC(18, 2) NOT NULL CHECK (personal >= 0)
);

CREATE TABLE game (
    id SERIAL PRIMARY KEY,
    player_id INTEGER NOT NULL UNIQUE REFERENCES players (id),
    day INTEGER NOT NULL,
    tick INTEGER NOT NULL,
    stage INTEGER NOT NULL,
    CHECK (stage BETWEEN 1 AND 3 AND day >= 1 AND tick >= 0)
);

CREATE TABLE shops (
    id SERIAL PRIMARY KEY,
    game_id INTEGER NOT NULL REFERENCES game (id),
    name VARCHAR(60) NOT NULL,
    balance NUMERIC(18, 2) NOT NULL,
    opening_balance NUMERIC(18, 2) NOT NULL,
    opened_day INTEGER NOT NULL,
    CHECK (balance >= 0 AND opening_balance >= 0 AND opened_day >= 1),
    UNIQUE (game_id, name)
);
CREATE INDEX ix_shops_game_id ON shops (game_id);

CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(60) NOT NULL UNIQUE,
    category VARCHAR(40) NOT NULL,
    icon VARCHAR(24) NOT NULL,
    cost NUMERIC(18, 2) NOT NULL,
    retail NUMERIC(18, 2) NOT NULL,
    base NUMERIC(7, 4) NOT NULL,
    tier INTEGER NOT NULL,
    CHECK (cost > 0 AND retail > 0 AND base > 0 AND tier BETWEEN 1 AND 3)
);

CREATE TABLE stocks (
    shop_id INTEGER NOT NULL REFERENCES shops (id),
    product_id INTEGER NOT NULL REFERENCES products (id),
    qty INTEGER NOT NULL,
    value NUMERIC(18, 2) NOT NULL,
    price NUMERIC(18, 2) NOT NULL,
    active BOOLEAN NOT NULL,
    PRIMARY KEY (shop_id, product_id),
    CHECK (qty >= 0 AND value >= 0 AND price > 0 AND (qty > 0 OR value = 0))
);

CREATE TABLE operations (
    id SERIAL PRIMARY KEY,
    shop_id INTEGER NOT NULL REFERENCES shops (id),
    created TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    day INTEGER NOT NULL,
    tick INTEGER NOT NULL,
    kind VARCHAR(20) NOT NULL,
    source VARCHAR(12) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    delta NUMERIC(18, 2) NOT NULL,
    UNIQUE (day, tick),
    CHECK (amount > 0 AND (delta = amount OR delta = -amount)),
    CHECK (day >= 1 AND tick >= 1),
    CHECK (kind IN ('buy', 'sell', 'expense', 'withdraw', 'expand', 'auto_buy', 'transfer')),
    CHECK (kind = 'transfer' OR (kind = 'sell' AND delta > 0) OR (kind <> 'sell' AND delta < 0)),
    CHECK (source IN ('manual', 'automatic'))
);
CREATE INDEX ix_ops_shop_id ON operations (shop_id, id);
CREATE INDEX ix_ops_kind_day ON operations (kind, day);

CREATE TABLE operation_lines (
    operation_id INTEGER NOT NULL REFERENCES operations (id),
    product_id INTEGER NOT NULL REFERENCES products (id),
    qty INTEGER NOT NULL,
    price NUMERIC(18, 2) NOT NULL,
    stock_delta INTEGER NOT NULL,
    value_delta NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (operation_id, product_id),
    CHECK (qty > 0 AND price > 0 AND (stock_delta = qty OR stock_delta = -qty))
);
CREATE INDEX ix_operation_lines_product_id ON operation_lines (product_id);

CREATE TABLE rules (
    id SERIAL PRIMARY KEY,
    shop_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    minimum INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    maximum NUMERIC(18, 2) NOT NULL,
    active BOOLEAN NOT NULL,
    last_day INTEGER,
    UNIQUE (shop_id, product_id),
    CHECK (minimum > 0 AND quantity > 0 AND maximum > 0),
    FOREIGN KEY (shop_id, product_id) REFERENCES stocks (shop_id, product_id)
);

CREATE TABLE rule_events (
    id SERIAL PRIMARY KEY,
    rule_id INTEGER NOT NULL REFERENCES rules (id),
    operation_id INTEGER REFERENCES operations (id),
    day INTEGER NOT NULL,
    reason VARCHAR(180) NOT NULL,
    stock_before INTEGER NOT NULL,
    stock_after INTEGER NOT NULL,
    balance_delta NUMERIC(18, 2) NOT NULL
);
CREATE INDEX ix_rule_events_rule_id ON rule_events (rule_id);

CREATE TABLE adaptation_config (
    id INTEGER PRIMARY KEY REFERENCES game (id),
    alpha NUMERIC(7, 4) NOT NULL,
    minimum NUMERIC(7, 4) NOT NULL,
    maximum NUMERIC(7, 4) NOT NULL,
    CHECK (alpha > 0 AND alpha <= 1 AND minimum BETWEEN 0.55 AND 1 AND maximum BETWEEN 1 AND 1.65)
);

CREATE TABLE demand (
    shop_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    factor NUMERIC(7, 4) NOT NULL,
    velocity NUMERIC(7, 4) NOT NULL,
    frequency NUMERIC(7, 4) NOT NULL,
    samples INTEGER NOT NULL,
    PRIMARY KEY (shop_id, product_id),
    CHECK (factor BETWEEN 0.55 AND 1.65 AND samples >= 0),
    FOREIGN KEY (shop_id, product_id) REFERENCES stocks (shop_id, product_id)
);

CREATE TABLE demand_events (
    id SERIAL PRIMARY KEY,
    shop_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    day INTEGER NOT NULL,
    previous NUMERIC(7, 4) NOT NULL,
    current NUMERIC(7, 4) NOT NULL,
    available INTEGER,
    sold INTEGER,
    expected NUMERIC(7, 4),
    samples INTEGER NOT NULL,
    explanation TEXT NOT NULL,
    FOREIGN KEY (shop_id, product_id) REFERENCES stocks (shop_id, product_id)
);
CREATE INDEX ix_demand_events_shop_id ON demand_events (shop_id, id);

CREATE TABLE days (
    shop_id INTEGER NOT NULL REFERENCES shops (id),
    day INTEGER NOT NULL,
    buyers INTEGER NOT NULL,
    revenue NUMERIC(18, 2) NOT NULL,
    cogs NUMERIC(18, 2) NOT NULL,
    operating NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (shop_id, day)
);

CREATE TABLE receipts (
    key VARCHAR(36) PRIMARY KEY,
    signature TEXT NOT NULL,
    day INTEGER NOT NULL
);

INSERT INTO players (id, name, personal) VALUES (1, 'Владелец', 0.00)
ON CONFLICT (id) DO NOTHING;

INSERT INTO game (id, player_id, day, tick, stage) VALUES (1, 1, 1, 0, 1)
ON CONFLICT (id) DO NOTHING;

INSERT INTO adaptation_config (id, alpha, minimum, maximum) VALUES (1, 0.25, 0.55, 1.65)
ON CONFLICT (id) DO NOTHING;

INSERT INTO shops (game_id, name, balance, opening_balance, opened_day)
VALUES (1, 'У дома', 18000.00, 18000.00, 1)
ON CONFLICT (game_id, name) DO NOTHING;

INSERT INTO products (name, category, icon, cost, retail, base, tier) VALUES
    ('Молоко', 'Молочные', 'milk', 55, 85, 1.25, 1),
    ('Хлеб', 'Пекарня', 'bread', 29, 49, 1.35, 1),
    ('Яйца', 'Молочные', 'egg', 75, 115, 0.95, 1),
    ('Яблоки', 'Овощи и фрукты', 'apple', 39, 68, 1.15, 1),
    ('Вода', 'Напитки', 'water', 19, 38, 1.30, 1),
    ('Чай', 'Бакалея', 'tea', 65, 110, 0.70, 1),
    ('Рис', 'Бакалея', 'rice', 58, 95, 0.85, 1),
    ('Шоколад', 'Сладости', 'candy', 46, 79, 1.05, 1),
    ('Печенье', 'Сладости', 'cookie', 40, 69, 1.00, 1),
    ('Картофель', 'Овощи и фрукты', 'potato', 25, 44, 1.10, 1),
    ('Сыр', 'Молочные', 'milk', 115, 179, 0.85, 2),
    ('Кофе', 'Бакалея', 'tea', 135, 215, 0.75, 2),
    ('Сок', 'Напитки', 'water', 60, 99, 0.95, 2),
    ('Орехи', 'Бакалея', 'potato', 95, 155, 0.70, 2),
    ('Круассан', 'Пекарня', 'bread', 45, 80, 1.05, 2),
    ('Мёд', 'Бакалея', 'rice', 110, 179, 0.65, 3),
    ('Гранола', 'Бакалея', 'rice', 90, 149, 0.80, 3),
    ('Джем', 'Сладости', 'candy', 83, 135, 0.75, 3)
ON CONFLICT (name) DO NOTHING;

INSERT INTO stocks (shop_id, product_id, qty, value, price, active)
SELECT shops.id, products.id, 0, 0, products.retail, TRUE
FROM shops CROSS JOIN products
ON CONFLICT DO NOTHING;

INSERT INTO demand (shop_id, product_id, factor, velocity, frequency, samples)
SELECT shop_id, product_id, 1, 1, 1, 0 FROM stocks
ON CONFLICT DO NOTHING;

CREATE FUNCTION protect_financial_history() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'financial history is append-only';
END;
$$;

CREATE TRIGGER protect_operations
BEFORE UPDATE OR DELETE OR TRUNCATE ON operations
FOR EACH STATEMENT EXECUTE FUNCTION protect_financial_history();

CREATE TRIGGER protect_operation_lines
BEFORE UPDATE OR DELETE OR TRUNCATE ON operation_lines
FOR EACH STATEMENT EXECUTE FUNCTION protect_financial_history();

INSERT INTO alembic_version (version_num) VALUES ('0001_initial');
COMMIT;
