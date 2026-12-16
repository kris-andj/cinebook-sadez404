CREATE TABLE IF NOT EXISTS logs (
    id SERIAL PRIMARY KEY,
    line TEXT NOT NULL,
    logged_at TIMESTAMPTZ,
    level VARCHAR(10),
    url TEXT,
    correlation_id VARCHAR(64),
    service VARCHAR(100),
    message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_logs_created_at ON logs (created_at);
CREATE INDEX IF NOT EXISTS idx_logs_correlation_id ON logs (correlation_id);
