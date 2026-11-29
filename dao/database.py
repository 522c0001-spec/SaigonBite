"""
Database Connection Helper for SaigonBite OFDH
Author: 522C0001 - Bui Vu Duy Khang (Team 10)
"""
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "saigonbite.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "sql", "schema.sql")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    if not os.path.exists(DB_PATH):
        conn = get_connection()
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()
        conn.close()