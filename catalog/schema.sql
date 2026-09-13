CREATE TABLE IF NOT EXISTS vehicles (
    id              SERIAL PRIMARY KEY,
    slug            VARCHAR(50) UNIQUE NOT NULL,
    display_name    VARCHAR(200) NOT NULL
);

CREATE TABLE IF NOT EXISTS parts (
    id                  SERIAL PRIMARY KEY,
    vehicle_id          INTEGER NOT NULL REFERENCES vehicles(id),
    name                VARCHAR(200) NOT NULL,
    part_code           VARCHAR(100),
    weight_kg           NUMERIC(10, 3),
    size_description    VARCHAR(200),
    category            VARCHAR(100),
    notes               TEXT
);

CREATE TABLE IF NOT EXISTS tools (
    id                  SERIAL PRIMARY KEY,
    name                VARCHAR(200) NOT NULL,
    tool_code           VARCHAR(100),
    size_description    VARCHAR(200),
    tool_type           VARCHAR(100),
    notes               TEXT
);

CREATE TABLE IF NOT EXISTS part_tools (
    part_id     INTEGER NOT NULL REFERENCES parts(id),
    tool_id     INTEGER NOT NULL REFERENCES tools(id),
    PRIMARY KEY (part_id, tool_id)
);

-- ADD COLUMN IF NOT EXISTS mantem apply_schema() idempotente tanto pra
-- bancos novos (coluna ja nasce junto com CREATE TABLE acima, esta linha
-- e um no-op) quanto pra bancos existentes de antes desta mudanca.
ALTER TABLE parts ADD COLUMN IF NOT EXISTS avg_price_brl NUMERIC(10, 2);
ALTER TABLE tools ADD COLUMN IF NOT EXISTS avg_price_brl NUMERIC(10, 2);
