CREATE TABLE IF NOT EXISTS cot__session (
    id serial PRIMARY KEY,
    key text NOT NULL UNIQUE,
    data text NOT NULL,
    expiry timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS cot__migrations (
    id serial PRIMARY KEY,
    app text NOT NULL,
    name text NOT NULL,
    applied timestamp with time zone NOT NULL
);
