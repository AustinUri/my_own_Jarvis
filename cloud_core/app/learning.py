"""Owner-controlled, durable Oracle learning queue and version store."""

import asyncio
import json
import os
import re
import sqlite3
from uuid import uuid4

from core.capabilities import learning_contract as contract
from . import admin_identity as identity
from .device_bus import device_manager
from .phone_pairing import validate_device_token


def enabled():
    return os.getenv('JARVIS_CONTROLLED_LEARNING') == '1' and bool(os.getenv('JARVIS_ADMIN_DB'))


def schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS learning_jobs (
        id TEXT PRIMARY KEY, mode TEXT NOT NULL, state TEXT NOT NULL, created INTEGER NOT NULL,
        base TEXT, flags TEXT NOT NULL, evidence TEXT, lease INTEGER, attempts INTEGER NOT NULL DEFAULT 0)''')
    db.execute('''CREATE TABLE IF NOT EXISTS learning_active (
        id INTEGER PRIMARY KEY CHECK (id=1), version TEXT REFERENCES learning_jobs(id))''')
    db.execute('INSERT OR IGNORE INTO learning_active VALUES(1, NULL)')


def active(db):
    return db.execute('SELECT version FROM learning_active WHERE id=1').fetchone()[0]


def worker_ready():
    socket = device_manager.connections.get(contract.WORKER)
    return socket is not None and validate_device_token(
        contract.WORKER, socket.headers.get('authorization'), allow_bootstrap=False)


def summary(db):
    if not enabled():
        return {'enabled': False}
    schema(db)
    return {'enabled': True, 'worker_online': device_manager.is_connected(contract.WORKER), 'active': active(db),
            'worker_authorized': worker_ready(),
            'jobs': [{**dict(row), 'evidence': json.loads(row['evidence'] or '{}')}
                     for row in db.execute('''SELECT id,mode,state,created,base,evidence
                                               FROM learning_jobs ORDER BY rowid DESC LIMIT 20''')]}


def change(db, actor, action, target):
    if not enabled():
        return 'Controlled learning is disabled.'
    schema(db)
    current = active(db)
    if action in ('learning-train', 'learning-verify'):
        mode = action.removeprefix('learning-')
        if target or (mode == 'verify' and current is None):
            return 'Verification requires an active learned version.'
        if db.execute("SELECT 1 FROM learning_jobs WHERE state IN ('queued','running','awaiting-owner')").fetchone():
            return 'Resolve the current experiment before requesting another.'
        flags = db.execute('SELECT flags FROM learning_jobs WHERE id=?', (current,)).fetchone()[0] if current else '[]'
        target = uuid4().hex
        db.execute('INSERT INTO learning_jobs(id,mode,state,created,base,flags) VALUES(?,?,?,?,?,?)',
                   (target, mode, 'queued', identity.now(), current, flags))
    elif action == 'learning-rollback':
        if not current or current != target:
            return 'The active version has changed.'
        previous = db.execute('SELECT base FROM learning_jobs WHERE id=?', (current,)).fetchone()[0]
        db.execute('UPDATE learning_active SET version=? WHERE id=1', (previous,))
        db.execute("UPDATE learning_jobs SET state='rolled-back' WHERE id=?", (current,))
    else:
        row = db.execute("SELECT base FROM learning_jobs WHERE id=? AND state='awaiting-owner'", (target,)).fetchone()
        if row is None:
            return 'Candidate is unavailable.'
        if action == 'learning-approve':
            if row['base'] != current:
                return 'Candidate is stale. Decline it and rerun against the active version.'
            db.execute('UPDATE learning_active SET version=? WHERE id=1', (target,))
        db.execute('UPDATE learning_jobs SET state=? WHERE id=?',
                   ('approved' if action == 'learning-approve' else 'declined', target))
    identity.audit(db, actor, action, target)
    return None


def evidence(result):
    if not isinstance(result, dict) or not result.get('ok'):
        reason = result.get('error') if isinstance(result, dict) else None
        return {'error': reason if isinstance(reason, str) and re.fullmatch(r'[a-z0-9-]{1,64}', reason)
                else 'worker-did-not-return-evidence'}
    fields = ('baseline', 'incumbent', 'candidate')
    if (result.get('revision') != contract.REVISION or not contract.valid_flags(result.get('flags'))
            or any(not contract.valid_scores(result.get(key)) for key in fields)
            or type(result.get('calls')) is not int or not 1 <= result['calls'] <= contract.MAX_CALLS
            or type(result.get('token_bound')) is not int or not 1 <= result['token_bound'] <= contract.TOKEN_BUDGET):
        return {'error': 'invalid-learning-evidence'}
    safe = {key: result[key] for key in (*fields, 'flags', 'revision', 'calls', 'token_bound')}
    tokens = result.get('tokens')
    safe['tokens'] = tokens if type(tokens) is int and 0 <= tokens <= result['token_bound'] else None
    artifacts = result.get('artifacts')
    safe['artifacts'] = {key: value for key, value in artifacts.items()
                         if isinstance(key, str) and re.fullmatch(r'[a-z0-9-]{1,32}', key)
                         and isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value)} if (
                             isinstance(artifacts, dict) and 1 <= len(artifacts) <= 14) else {}
    stages = result.get('stages', [])
    safe['stages'] = [entry['name'] for entry in stages if isinstance(entry, dict)
                      and entry.get('name') in ('inv1', 'dom1', 'c1') and entry.get('fallback') is False] if (
                          isinstance(stages, list) and len(stages) <= 3) else []
    skills = result.get('skills')
    item = skills[0] if isinstance(skills, list) and len(skills) == 1 else None
    if (not isinstance(item, dict) or item.get('id') != 'pricing-strategy/pricing-strategy'
            or not isinstance(item.get('sha256'), str) or not re.fullmatch(r'[0-9a-f]{64}', item['sha256'])
            or type(item.get('bytes_in_context')) is not int or not 1 <= item['bytes_in_context'] <= 500
            or not safe['artifacts']):
        return {'error': 'missing-learning-provenance'}
    safe['skill'] = {key: item[key] for key in ('id', 'sha256', 'bytes_in_context')}
    return safe


async def dispatch_one():
    if not enabled() or not worker_ready() or identity.stopped():
        return
    with identity.transaction(write=True) as db:
        schema(db)
        now = identity.now()
        db.execute("""UPDATE learning_jobs SET state=CASE WHEN attempts<2 THEN 'queued' ELSE 'interrupted' END
                      WHERE state='running' AND lease<=?""", (now,))
        row = db.execute("""UPDATE learning_jobs SET state='running', lease=?, attempts=attempts+1
                           WHERE id=(SELECT id FROM learning_jobs WHERE state='queued' ORDER BY rowid LIMIT 1)
                           RETURNING *""", (now + 240,)).fetchone()
        if row:
            identity.audit(db, 'windows-worker', 'learning-dispatch', row['id'])
    if row is None:
        return
    try:
        report = evidence(await device_manager.request(contract.WORKER, contract.JOB_TYPE,
                                                       {'mode': row['mode'], 'flags': json.loads(row['flags'])},
                                                       timeout=205))
    except (ConnectionError, OSError, RuntimeError, TimeoutError):
        state = 'queued' if row['attempts'] < 2 else 'interrupted'
        report = {'error': 'worker-disconnected-or-timed-out'}
    else:
        state = 'failed'
        if report.get('error') == 'learning-worker-busy' and row['attempts'] < 2:
            state = 'queued'
        elif 'error' not in report:
            if row['mode'] == 'verify':
                flags_match = report['flags'] == json.loads(row['flags'])
                state = 'verified' if flags_match and min(report['candidate']) == 3 else 'regression'
            elif report['stages'] == ['inv1', 'dom1', 'c1']:
                improves = any(after > before for before, after in zip(report['incumbent'], report['candidate']))
                state = 'awaiting-owner' if improves and min(report['candidate']) == 3 else 'no-gain'
            else:
                report = {'error': 'incomplete-harness2-stages'}
    with identity.transaction(write=True) as db:
        changed = db.execute("""UPDATE learning_jobs SET state=?, evidence=?, flags=?, lease=NULL
                               WHERE id=? AND state='running' AND attempts=?""",
                             (state, json.dumps(report), json.dumps(report['flags']) if state == 'awaiting-owner'
                              else row['flags'], row['id'], row['attempts'])).rowcount
        if changed:
            identity.audit(db, 'windows-worker', 'learning-' + state, row['id'])


async def dispatch():
    while True:
        await asyncio.sleep(5)
        try:
            await dispatch_one()
        except (OSError, ValueError, sqlite3.Error):
            continue
