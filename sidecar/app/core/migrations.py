"""Non-destructive v0.2 schema upgrade. Existing projects are authoritative."""
CREATE_SQL="""
CREATE TABLE IF NOT EXISTS products (project_id TEXT PRIMARY KEY REFERENCES projects(id),title TEXT,source_url TEXT,queries_json TEXT,updated_at TEXT);
CREATE TABLE IF NOT EXISTS scan_batches (id TEXT PRIMARY KEY,project_id TEXT,state TEXT,payload_json TEXT,created_at TEXT);
CREATE TABLE IF NOT EXISTS keyword_bundles (id TEXT PRIMARY KEY,project_id TEXT,queries_json TEXT,created_at TEXT);
CREATE TABLE IF NOT EXISTS board_sessions (id TEXT PRIMARY KEY,project_id TEXT NOT NULL REFERENCES projects(id),queries_json TEXT NOT NULL,state_json TEXT NOT NULL,created_at TEXT,updated_at TEXT);
CREATE TABLE IF NOT EXISTS source_item_details (source_item_id TEXT PRIMARY KEY REFERENCES source_items(id),detail_json TEXT,expires_at TEXT,updated_at TEXT);
CREATE TABLE IF NOT EXISTS media_assets (id TEXT PRIMARY KEY,project_id TEXT NOT NULL REFERENCES projects(id),local_path TEXT,origin_url_norm TEXT,sha256 TEXT,quality TEXT,status TEXT,size_bytes INTEGER,created_at TEXT);
CREATE TABLE IF NOT EXISTS draft_stages (project_id TEXT,stage TEXT,input_hash TEXT,output_json TEXT,PRIMARY KEY(project_id,stage,input_hash));
CREATE TABLE IF NOT EXISTS uploads (id TEXT PRIMARY KEY,project_id TEXT,platform TEXT,url TEXT,published_at TEXT,state TEXT);
CREATE TABLE IF NOT EXISTS api_keys (id TEXT PRIMARY KEY,provider TEXT,secret_enc BLOB,state TEXT,quota_reset_at TEXT,last_used_at TEXT);
CREATE TABLE IF NOT EXISTS sessions (platform TEXT PRIMARY KEY,state TEXT,updated_at TEXT);
"""
def migrate(c):
    c.executescript(CREATE_SQL)
    columns={r[1] for r in c.execute("PRAGMA table_info(source_items)")}
    for name,typ in {"url_norm":"TEXT","external_id":"TEXT","metadata_json":"TEXT","rights_confirmed":"INTEGER DEFAULT 0","sha256":"TEXT"}.items():
        if name not in columns:c.execute("ALTER TABLE source_items ADD COLUMN "+name+" "+typ)
    jobs={r[1] for r in c.execute("PRAGMA table_info(jobs)")}
    if "payload_json" not in jobs:c.execute("ALTER TABLE jobs ADD COLUMN payload_json TEXT")
    c.execute("CREATE INDEX IF NOT EXISTS idx_source_project_url ON source_items(project_id,url_norm)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_media_project_sha ON media_assets(project_id,sha256)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_board_project ON board_sessions(project_id,created_at)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_source_url ON source_items(url_norm)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_source_sha ON source_items(sha256)")
    c.execute("PRAGMA user_version=2")
