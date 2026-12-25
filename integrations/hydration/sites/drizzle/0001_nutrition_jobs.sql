CREATE TABLE nutrition_jobs (
  owner TEXT NOT NULL,
  request_id TEXT NOT NULL,
  operation TEXT NOT NULL,
  payload_tag TEXT NOT NULL,
  payload TEXT,
  result TEXT,
  state TEXT NOT NULL DEFAULT 'queued',
  record_id TEXT,
  revision INTEGER,
  recorded_at INTEGER,
  verified_at INTEGER,
  lease_id TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  available_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL,
  purge_at INTEGER NOT NULL,
  PRIMARY KEY(owner, request_id)
);
