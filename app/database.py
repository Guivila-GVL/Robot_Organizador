import sqlite3
import os
import json
from datetime import datetime
from typing import List, Dict, Any, Optional

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "robot_organizador.db")

def get_db_path() -> str:
    override = os.environ.get("ROBOT_ORGANIZADOR_DB_PATH", "").strip()
    return override if override else DB_PATH

def get_db_connection():
    conn = sqlite3.connect(get_db_path(), timeout=15.0)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS projects (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        folder_name TEXT NOT NULL,
        folder_path TEXT NOT NULL,
        category TEXT DEFAULT 'Desarrollo',
        icon TEXT DEFAULT '📁',
        color TEXT DEFAULT '#3b82f6',
        port INTEGER DEFAULT NULL,
        url TEXT DEFAULT NULL,
        description TEXT DEFAULT '',
        order_index INTEGER DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """)

    # Ensure order_index, onenote_url, notebooklm and status_note columns exist in projects
    for col_def in [
        "order_index INTEGER DEFAULT 0",
        "onenote_url TEXT DEFAULT NULL",
        "notebooklm_id TEXT DEFAULT NULL",
        "notebooklm_url TEXT DEFAULT NULL",
        "notebooklm_synced_at TEXT DEFAULT NULL",
        "status_note TEXT DEFAULT ''",
    ]:
        try:
            cursor.execute(f"ALTER TABLE projects ADD COLUMN {col_def}")
        except sqlite3.OperationalError:
            pass

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS project_protocols (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id TEXT NOT NULL,
        item_key TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT DEFAULT '',
        is_enabled BOOLEAN DEFAULT 1,
        order_index INTEGER DEFAULT 0,
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT DEFAULT '',
        priority TEXT DEFAULT 'media',
        status TEXT DEFAULT 'pending',
        milestone_type TEXT DEFAULT 'manual',
        milestone_target TEXT DEFAULT '',
        milestone_description TEXT DEFAULT '',
        milestone_result TEXT DEFAULT '',
        result_image_url TEXT DEFAULT '',
        order_index INTEGER DEFAULT 0,
        queue_order INTEGER DEFAULT 0,
        progress_pct INTEGER DEFAULT 0,
        current_step TEXT DEFAULT '',
        launched_at TEXT DEFAULT NULL,
        created_at TEXT NOT NULL,
        completed_at TEXT DEFAULT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    );
    """)

    # Migraciones seguras para columnas nuevas en tasks
    for col_def in [
        "queue_order INTEGER DEFAULT 0",
        "progress_pct INTEGER DEFAULT 0",
        "current_step TEXT DEFAULT ''",
        "launched_at TEXT DEFAULT NULL",
        "notified_stages TEXT DEFAULT ''",
        "parent_task_id INTEGER DEFAULT NULL",
        "is_subtask BOOLEAN DEFAULT 0",
        "validation TEXT DEFAULT ''",
        "commit_hash TEXT DEFAULT ''",
        "commit_url TEXT DEFAULT ''",
        "user_confirmed INTEGER DEFAULT 0",
        "user_confirmed_at TEXT DEFAULT NULL",
        "ai_proposal TEXT DEFAULT ''",
        "final_summary TEXT DEFAULT ''",
        "agent_output TEXT DEFAULT ''",
        "proposed_model TEXT DEFAULT ''",
        "selected_model TEXT DEFAULT ''",
        "model_selection_reason TEXT DEFAULT ''",
        "engine_mode TEXT DEFAULT 'auto'"
    ]:
        try:
            cursor.execute(f"ALTER TABLE tasks ADD COLUMN {col_def}")
        except sqlite3.OperationalError:
            pass

    # Sincronizar campo validation con milestone_description para tareas existentes
    try:
        cursor.execute("""
            UPDATE tasks 
            SET validation = milestone_description 
            WHERE (validation IS NULL OR validation = '') 
              AND (milestone_description IS NOT NULL AND milestone_description != '')
        """)
    except sqlite3.OperationalError:
        pass

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id INTEGER NOT NULL,
        author TEXT DEFAULT 'Usuario',
        text TEXT NOT NULL,
        image_url TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS project_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id TEXT NOT NULL,
        title TEXT DEFAULT '',
        content TEXT NOT NULL,
        source TEXT DEFAULT 'text',
        status TEXT DEFAULT 'active',
        converted_task_id INTEGER DEFAULT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    """)

    # Seed default settings if not present
    cursor.execute("SELECT key FROM settings WHERE key = 'telegram_bot_token'")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO settings (key, value) VALUES ('telegram_bot_token', '8691202872:AAGolw9n9HOGSos7NTlYHZJg-AeW4cMNzgU')")
        cursor.execute("INSERT INTO settings (key, value) VALUES ('telegram_chat_id', '7156474626')")
        cursor.execute("INSERT INTO settings (key, value) VALUES ('n8n_webhook_url', 'http://localhost:5678/webhook/robot-task-completed')")
        cursor.execute("INSERT INTO settings (key, value) VALUES ('notify_telegram_enabled', 'true')")
        cursor.execute("INSERT INTO settings (key, value) VALUES ('notify_via_n8n', 'false')")

    conn.commit()
    try:
        from app.services.model_selector import backfill_missing_task_models
        backfill_missing_task_models(conn)
    except Exception:
        pass
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully at:", DB_PATH)
