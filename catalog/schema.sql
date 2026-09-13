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
