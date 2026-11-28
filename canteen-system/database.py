"""MySQL runtime with explicit SQLite support for isolated legacy regression tests."""
import os
import sqlite3
from decimal import Decimal
from pathlib import Path
import pymysql
from pymysql.constants import CLIENT

ROOT = Path(__file__).resolve().parent

def load_env():
    path = ROOT / '.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if line.strip() and not line.lstrip().startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ.setdefault(key.strip(), value.strip())
load_env()

def backend(): return os.environ.get('DB_BACKEND', 'mysql').lower()
def settings():
    return dict(host=os.environ.get('MYSQL_HOST', '127.0.0.1'), port=int(os.environ.get('MYSQL_PORT', '3306')),
                user=os.environ.get('MYSQL_USER', 'canteen_app'), password=os.environ.get('MYSQL_PASSWORD', ''),
                database=os.environ.get('MYSQL_DATABASE', 'canteen'), charset='utf8mb4',
                autocommit=False, connect_timeout=5, read_timeout=15, write_timeout=15,
                client_flag=CLIENT.FOUND_ROWS)

class Row(dict):
    def __getitem__(self, key):
        return list(self.values())[key] if isinstance(key, int) else super().__getitem__(key)

class Result:
    def __init__(self, cursor):
        self.lastrowid, self.rowcount = cursor.lastrowid, cursor.rowcount
        self.data = [Row((k, (int(v) if v == v.to_integral_value() else float(v)) if isinstance(v, Decimal) else v) for k,v in row.items()) for row in cursor.fetchall()] if cursor.description else []
        self.index = 0
    def fetchone(self):
        if self.index >= len(self.data): return None
        row = self.data[self.index]; self.index += 1; return row
    def fetchall(self):
        data = self.data[self.index:]; self.index = len(self.data); return data
    def __iter__(self): return iter(self.fetchall())

class MySQLConnection:
    def __init__(self):
        self.raw = pymysql.connect(**settings())
        with self.raw.cursor() as cur:
            cur.execute('SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED')
    def execute(self, sql, params=()):
        if sql in ('BEGIN', 'BEGIN IMMEDIATE'):
            self.raw.begin()
            # Serialize short writes in this course-scale system. InnoDB holds this
            # row lock until commit/rollback, including across multiple API processes.
            if sql == 'BEGIN IMMEDIATE':
                with self.raw.cursor() as cur: cur.execute('SELECT id FROM transaction_guard WHERE id=1 FOR UPDATE')
            return None
        sql = sql.replace('INSERT OR IGNORE INTO', 'INSERT IGNORE INTO')
        sql = sql.replace('ON CONFLICT(stall_id)\n                DO UPDATE SET location=excluded.location,hours=excluded.hours,instructions=excluded.instructions',
                          'ON DUPLICATE KEY UPDATE location=VALUES(location),hours=VALUES(hours),instructions=VALUES(instructions)')
        sql = sql.replace('?', '%s')
        with self.raw.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(sql, params)
            return Result(cur)
    def executescript(self, sql):
        for statement in sql.split(';'):
            if statement.strip(): self.execute(statement.strip())
    def columns(self, table):
        return {row['Field'] for row in self.execute('SHOW COLUMNS FROM `' + table + '`')}
    def commit(self): self.raw.commit()
    def rollback(self): self.raw.rollback()
    def close(self): self.raw.close()
    def __enter__(self): return self
    def __exit__(self, typ, value, tb):
        self.rollback() if typ else self.commit()

INTEGRITY_ERRORS = (sqlite3.IntegrityError, pymysql.err.IntegrityError)
OPERATIONAL_ERRORS = (sqlite3.OperationalError, pymysql.err.OperationalError, pymysql.err.InternalError)

def connect(path):
    if backend() == 'mysql': return MySQLConnection()
    if backend() != 'sqlite': raise ValueError('DB_BACKEND must be mysql or sqlite')
    db = sqlite3.connect(path, timeout=8)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db

def columns(db, table):
    return db.columns(table) if backend() == 'mysql' else {row[1] for row in db.execute('PRAGMA table_info(' + table + ')')}
