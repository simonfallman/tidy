import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path.home() / '.tidy' / 'history.db'


def init_db():
    DB_PATH.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute('''
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            folder TEXT,
            files_moved INTEGER,
            files_skipped INTEGER,
            categories TEXT,
            tokens_used INTEGER,
            dry_run INTEGER
        )
    ''')
    con.commit()
    con.close()


def log_run(folder: str, moved: int, skipped: int, categories: list, tokens: int, dry_run: bool):
    init_db()
    con = sqlite3.connect(DB_PATH)
    con.execute(
        '''INSERT INTO runs
           (timestamp, folder, files_moved, files_skipped, categories, tokens_used, dry_run)
           VALUES (?, ?, ?, ?, ?, ?, ?)''',
        (datetime.now().isoformat(), folder, moved, skipped, json.dumps(categories), tokens, int(dry_run)),
    )
    con.commit()
    con.close()


def get_stats(days: int = 7) -> list:
    init_db()
    since = (datetime.now() - timedelta(days=days)).isoformat()
    con = sqlite3.connect(DB_PATH)
    rows = con.execute(
        'SELECT * FROM runs WHERE timestamp >= ? ORDER BY timestamp DESC',
        (since,),
    ).fetchall()
    con.close()
    return rows
