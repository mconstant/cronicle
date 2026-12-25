CREATE TABLE water_jobs (
    request_id TEXT PRIMARY KEY NOT NULL,
    owner TEXT NOT NULL,
    payload_tag TEXT NOT NULL,
    amount_ml INTEGER CHECK (amount_ml BETWEEN 1 AND 5000),
    diary_date TEXT,
    state TEXT NOT NULL CHECK (state IN ('queued','leased','diary_recorded','failed','expired','needs_review')),
    expires_at INTEGER NOT NULL,
    purge_day TEXT NOT NULL,
    available_at INTEGER NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    lease_id TEXT,
    entry_id TEXT
);
