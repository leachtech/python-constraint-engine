-- MUST match the TypeScript engine schema exactly
CREATE TABLE IF NOT EXISTS signal_registry (
    id SERIAL PRIMARY KEY,
    signal_type VARCHAR(50) NOT NULL UNIQUE,
    description TEXT
);

INSERT INTO signal_registry (signal_type, description) VALUES
('TODO', 'Task to be done'),
('FIXME', 'Needs fixing'),
('HACK', 'Quick workaround'),
('NOTE', 'Important note'),
('XXX', 'Dangerous code')
ON CONFLICT (signal_type) DO NOTHING;

CREATE TABLE IF NOT EXISTS repositories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    url TEXT NOT NULL UNIQUE,
    stars INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS run_ledger (
    id SERIAL PRIMARY KEY,
    run_timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    repos_analyzed INTEGER NOT NULL DEFAULT 0,
    signals_found INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS signal_instances (
    id SERIAL PRIMARY KEY,
    repository_id INTEGER REFERENCES repositories(id) ON DELETE CASCADE,
    signal_type VARCHAR(50) REFERENCES signal_registry(signal_type),
    file_path TEXT NOT NULL,
    line_number INTEGER NOT NULL,
    context TEXT,
    language VARCHAR(20) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_signal_instances_repo ON signal_instances(repository_id);
CREATE INDEX IF NOT EXISTS idx_signal_instances_lang ON signal_instances(language);
