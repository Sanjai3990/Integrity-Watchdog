DROP TABLE IF EXISTS transactions;

CREATE TABLE transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    unique_id TEXT NOT NULL UNIQUE,
    filename TEXT NOT NULL,
    original_hash TEXT NOT NULL,
    received_hash TEXT,
    status TEXT NOT NULL,
    comparison_details TEXT, -- NEW COLUMN
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);