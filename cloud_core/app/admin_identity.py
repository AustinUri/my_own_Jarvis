"""Human-only identities for the private JARVIS administration plane."""

import base64
from contextlib import closing, contextmanager
import hashlib
import hmac
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time


ACCOUNT = r'[a-z][a-z0-9._-]{2,39}'
COOKIE = 'jarvis_admin_session'
LIFETIME = 8 * 3600
IDLE = 20 * 60
ROLES = {'owner': {'read', 'users', 'devices', 'sessions', 'stop', 'resume', 'approve', 'learn'},
         'admin': {'read', 'sessions', 'stop'}, 'daily': set()}


def https_origin():
    origin = os.getenv('JARVIS_ADMIN_HTTPS_ORIGIN', '')
    cloud = os.getenv('JARVIS_CLOUD_PUBLIC_ORIGIN', 'https://uri-jarvis.duckdns.org')
    if origin != cloud and re.fullmatch(
        r'https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}', origin
    ):
        return origin
    return None


SCHEMA = """
CREATE TABLE users(name TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('owner','admin','daily')),
 salt BLOB NOT NULL, password BLOB NOT NULL, seed BLOB NOT NULL, recovery BLOB NOT NULL,
 last_step INTEGER NOT NULL, disabled INTEGER NOT NULL DEFAULT 0);
CREATE UNIQUE INDEX single_owner ON users(role) WHERE role='owner';
CREATE TABLE sessions(id TEXT PRIMARY KEY, token BLOB UNIQUE NOT NULL, name TEXT REFERENCES users,
 created INTEGER NOT NULL, seen INTEGER NOT NULL);
CREATE TABLE audit(id INTEGER PRIMARY KEY, at INTEGER NOT NULL, actor TEXT NOT NULL, event TEXT NOT NULL,
 target TEXT NOT NULL);
CREATE TABLE controls(id INTEGER PRIMARY KEY CHECK(id=1), stopped INTEGER NOT NULL);
INSERT INTO controls VALUES(1,0);
CREATE TABLE revoked_devices(id TEXT PRIMARY KEY);
CREATE TABLE throttle(scope TEXT PRIMARY KEY, until INTEGER NOT NULL, attempts INTEGER NOT NULL);
"""


def database_path():
    configured = os.getenv('JARVIS_ADMIN_DB')
    if not configured:
        raise ValueError('Set JARVIS_ADMIN_DB to an absolute path in a service-owned private directory.')
    path = Path(configured)
    if not path.is_absolute() or path.is_symlink():
        raise ValueError('Use an absolute regular file for the admin database.')
    return path


def initialize():
    path = database_path()
    if os.name == 'posix' and (path.parent.stat().st_mode & 0o077 or path.parent.stat().st_uid != os.geteuid()):
        raise ValueError('The service account must own the private database directory (mode 0700).')
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return
    os.close(fd)
    with closing(sqlite3.connect(path)) as db:
        db.executescript(SCHEMA)


@contextmanager
def transaction(write=False):
    path = database_path()
    stat = path.stat()
    if os.name == 'posix' and (stat.st_mode & 0o077 or stat.st_uid != os.geteuid()):
        raise ValueError('The admin database must be service-owned with private permissions.')
    with closing(sqlite3.connect(path.as_uri() + '?mode=rw', uri=True, timeout=8)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        if write:
            db.execute('BEGIN IMMEDIATE')
        yield db


def now():
    return int(time.time())


def digest(value):
    return hashlib.sha256(value.encode('utf-8')).digest()


def stretch(password, salt):
    return hashlib.scrypt(password.encode('utf-8'), salt=salt, n=2**16, r=8, p=1, maxmem=96 * 1024**2)


def otp(seed, step):
    result = hmac.digest(seed, step.to_bytes(8, 'big'), 'sha1')
    offset = result[-1] & 15
    return f'{(int.from_bytes(result[offset:offset + 4], "big") & 0x7fffffff) % 1000000:06d}'


def consume_otp(db, row, code):
    if not re.fullmatch(r'[0-9]{6}', code):
        return False
    step = now() // 30
    for candidate in (step, step - 1, step + 1):
        if candidate > row['last_step'] and hmac.compare_digest(otp(row['seed'], candidate), code):
            db.execute('UPDATE users SET last_step=? WHERE name=?', (candidate, row['name']))
            return True
    return False


def audit(db, actor, event, target=''):
    db.execute('INSERT INTO audit(at,actor,event,target) VALUES(?,?,?,?)', (now(), actor, event, target))


def throttle(db, scope, limit):
    db.execute('DELETE FROM throttle WHERE until<=?', (now(),))
    row = db.execute('SELECT attempts FROM throttle WHERE scope=?', (scope,)).fetchone()
    if row and row['attempts'] >= limit:
        return False
    db.execute('INSERT INTO throttle VALUES(?,?,1) ON CONFLICT(scope) DO UPDATE SET attempts=attempts+1',
               (scope, now()+300))
    return True


def authenticate(db, name, password, code):
    row = db.execute('SELECT * FROM users WHERE name=? AND disabled=0', (name,)).fetchone()
    calculated = stretch(password, row['salt'] if row else b'\0' * 16)
    if row and hmac.compare_digest(calculated, row['password']) and consume_otp(db, row, code):
        return row
    return None


def session(db, token):
    if not token or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        return None
    return db.execute('''SELECT s.id,s.name,u.role FROM sessions s JOIN users u ON s.name=u.name
        WHERE s.token=? AND u.disabled=0 AND s.created>? AND s.seen>?''',
                      (digest(token), now()-LIFETIME, now()-IDLE)).fetchone()


def new_session(db, name):
    db.execute('DELETE FROM sessions WHERE created<=? OR seen<=?', (now()-LIFETIME, now()-IDLE))
    token, ident = secrets.token_urlsafe(32), secrets.token_hex(16)
    when = now()
    db.execute('INSERT INTO sessions VALUES(?,?,?,?,?)', (ident, digest(token), name, when, when))
    audit(db, name, 'sign-in', ident)
    return token


def create_user(db, name, role, password, seed, recovery, verified_step):
    if not re.fullmatch(ACCOUNT, name) or role not in ROLES or not 15 <= len(password) <= 128:
        raise ValueError('Use a valid username, role and a 15–128 character passphrase.')
    salt = secrets.token_bytes(16)
    db.execute('INSERT INTO users VALUES(?,?,?,?,?,?,?,0)',
               (name, role, salt, stretch(password, salt), seed, digest(recovery), verified_step))


def setup_factor(name):
    seed = secrets.token_bytes(20)
    print(f"Add JARVIS:{name} to your authenticator using this TOTP setup key.")
    print(base64.b32encode(seed).decode('ascii'))
    code = input('Authenticator code: ').strip()
    if not re.fullmatch(r'[0-9]{6}', code):
        raise ValueError('Authenticator confirmation failed.')
    step = now() // 30
    for candidate in (step, step - 1, step + 1):
        if hmac.compare_digest(code, otp(seed, candidate)):
            return seed, candidate
    raise ValueError('Authenticator confirmation failed.')


def stopped():
    if not os.getenv('JARVIS_ADMIN_DB'):
        return False
    try:
        with transaction() as db:
            row = db.execute('SELECT stopped FROM controls WHERE id=1').fetchone()
            return not row or bool(row['stopped'])
    except (OSError, ValueError, sqlite3.Error):
        return True


def device_revoked(ident):
    if not os.getenv('JARVIS_ADMIN_DB'):
        return False
    try:
        with transaction() as db:
            return db.execute('SELECT 1 FROM revoked_devices WHERE id=?', (ident,)).fetchone() is not None
    except (OSError, ValueError, sqlite3.Error):
        return True
