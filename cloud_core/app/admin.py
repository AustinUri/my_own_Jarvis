"""Private, loopback-only human administration for Oracle JARVIS."""

import argparse
from contextlib import closing
import getpass
import hmac
import os
from pathlib import Path
import re
import secrets
import sqlite3
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import admin_identity as identity, learning, management, phone_pairing


PORT = 18733
ORIGIN = f'http://localhost:{PORT}'
UI = Path(__file__).with_name('admin_ui')
app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)


def error(status, message):
    return JSONResponse({'error': message}, status_code=status, headers={'Cache-Control': 'no-store'})


@app.middleware('http')
async def private(request: Request, call_next):
    host = request.headers.getlist('host')
    https = identity.https_origin()
    proxied = bool(https and host == [https.removeprefix('https://')]
                   and request.headers.getlist('x-jarvis-admin-transport') == ['verified-client-tls']
                   and request.headers.getlist('x-forwarded-proto') == ['https'])
    # Android opens the HTTPS sign-in document from an external app.
    sign_in_navigation = (proxied and request.method == 'GET' and request.url.path == '/'
                          and request.headers.getlist('sec-fetch-mode') == ['navigate']
                          and request.headers.getlist('sec-fetch-dest') == ['document'])
    if (not request.client or request.client.host != '127.0.0.1'
            or not (host == [f'localhost:{PORT}'] or proxied)
            or ('cross-site' in request.headers.getlist('sec-fetch-site') and not sign_in_navigation)):
        return error(403, 'Use the authorized Admin Center connection.')
    if request.method == 'POST':
        if request.headers.getlist('origin') != [https if proxied else ORIGIN]:
            return error(403, 'Same-origin request required.')
        length = request.headers.get('content-length', '')
        if (not length.isascii() or not length.isdecimal() or len(length) > 4 or int(length) > 4096
                or request.headers.get('transfer-encoding')
                or request.headers.get('content-type') != 'application/json'):
            return error(400, 'Expected a small JSON request.')
    try:
        response = await call_next(request)
    except (OSError, ValueError, sqlite3.Error):
        return error(503, 'The private administration store is unavailable.')
    response.headers.update({
        'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY',
        'Referrer-Policy': 'no-referrer',
        'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                                   "frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    })
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request, error_detail):
    return error(422, 'Invalid administration request.')


class Login(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(pattern='^' + identity.ACCOUNT + '$')
    password: str = Field(min_length=1, max_length=128)
    code: str = Field(pattern=r'^[0-9]{6}$')


class Action(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: Literal['stop', 'resume', 'revoke-session', 'disable-user', 'enable-user',
                    'revoke-device', 'approve', 'decline', 'learning-train', 'learning-verify',
                    'learning-approve', 'learning-decline', 'learning-rollback']
    target: str = Field(default='', pattern=r'^[a-zA-Z0-9._-]{0,64}$')
    code: str = Field(pattern=r'^[0-9]{6}$')


@app.get('/')
def index():
    return FileResponse(UI / 'index.html')


@app.get('/admin.js')
def script():
    return FileResponse(UI / 'admin.js', media_type='text/javascript')


@app.get('/admin.css')
def style():
    return FileResponse(UI / 'admin.css', media_type='text/css')


@app.post('/api/login')
def login(body: Login):
    with identity.transaction(write=True) as db:
        if not identity.throttle(db, 'login-total', 24) or not identity.throttle(db, 'login:' + body.name, 5):
            return error(429, 'Too many attempts. Wait five minutes.')
        user = identity.authenticate(db, body.name, body.password, body.code)
        if not user:
            identity.audit(db, body.name, 'sign-in-denied')
            return error(401, 'Invalid credentials or authenticator code.')
        response = JSONResponse({'role': user['role']})
        response.set_cookie(identity.COOKIE, identity.new_session(db, user['name']), httponly=True,
                            secure=True, samesite='strict', max_age=identity.LIFETIME)
        return response


@app.post('/api/logout')
def logout(request: Request):
    with identity.transaction(write=True) as db:
        session = identity.session(db, request.cookies.get(identity.COOKIE))
        if session:
            db.execute('DELETE FROM sessions WHERE id=?', (session['id'],))
            identity.audit(db, session['name'], 'sign-out', session['id'])
    response = JSONResponse({'signed_out': True})
    response.delete_cookie(identity.COOKIE, secure=True, httponly=True, samesite='strict')
    return response


def approvals():
    if not os.getenv('JARVIS_MANAGEMENT_CONFIG'):
        return []
    businesses, _, path = management.settings()
    with closing(management.connection(path)) as db:
        return [dict(row) for row in db.execute("""SELECT id,business,website_run,
            CASE WHEN website_run=? THEN request_id END AS website_brief FROM management_jobs
            WHERE status='awaiting-approval' ORDER BY rowid LIMIT 50""", (management.WEBSITE_BRIEF,))
                if row['business'] in businesses]


@app.get('/api/website-brief/{target}')
def website_brief(request: Request, target: str):
    with identity.transaction() as db:
        session = identity.session(db, request.cookies.get(identity.COOKIE))
        if not session or session['role'] != 'owner':
            return error(403, 'Only the Owner can review website briefs.')
    if not re.fullmatch(r'[a-f0-9]{32}', target):
        return error(404, 'Website brief unavailable.')
    try:
        businesses, _, path = management.settings()
        with closing(management.connection(path)) as db:
            item = db.execute("""SELECT business,request_id FROM management_jobs
                WHERE id=? AND website_run=? AND status='awaiting-approval'""",
                              (target, management.WEBSITE_BRIEF)).fetchone()
        if not item or item['business'] not in businesses:
            return error(404, 'Website brief unavailable.')
        crm = management.crm
        row = crm.lookup(crm.profile_for(item['business']), 'Lead', item['request_id'])
        if not crm.website_request(row):
            return error(404, 'Website brief unavailable.')
        record = crm.project('website-requests', row)
        return {'name': record['name'], 'notes': record['notes']}
    except HTTPException as exc:
        return error(exc.status_code, exc.detail)


@app.get('/api/status')
def status(request: Request):
    with identity.transaction(write=True) as db:
        session = identity.session(db, request.cookies.get(identity.COOKIE))
        if not session:
            return error(401, 'Sign in to continue.')
        name, role = session['name'], session['role']
        db.execute('UPDATE sessions SET seen=? WHERE id=?', (identity.now(), session['id']))
        if 'read' not in identity.ROLES[role]:
            return {'name': name, 'role': role}
        query = '''SELECT s.id,s.name,s.created,s.seen FROM sessions s JOIN users u ON u.name=s.name
            WHERE s.created>? AND s.seen>? AND (u.role='daily' OR s.name=? OR ?='owner') ORDER BY s.seen DESC'''
        revoked = {row['id'] for row in db.execute('SELECT id FROM revoked_devices')}
        return {
            'name': name, 'role': role, 'session_id': session['id'],
            'stopped': bool(db.execute('SELECT stopped FROM controls WHERE id=1').fetchone()['stopped']),
            'users': [dict(row) for row in db.execute('SELECT name,role,disabled FROM users ORDER BY name')],
            'devices': [{'id': ident, 'revoked': ident in revoked} for ident in phone_pairing.load_devices()
                        if isinstance(ident, str) and len(ident) <= 64],
            'sessions': [dict(row) for row in db.execute(query, (
                identity.now()-identity.LIFETIME, identity.now()-identity.IDLE, name, role))],
            'budgets': {'additional_spending_ils': 0, 'paid_services': 'disabled by policy',
                        'provider_billing': 'unavailable'},
            'integrations': {'espocrm': 'configured' if os.getenv('JARVIS_MANAGEMENT_CRM_PROFILES') else 'unconfigured',
                             'factories': 'configured' if os.getenv('JARVIS_MANAGEMENT_CONFIG') else 'unconfigured',
                             'phonebox_remote_commands': 'disabled'},
            'approvals': approvals() if role == 'owner' else [],
            'learning': learning.summary(db),
            'audit': [dict(row) for row in db.execute('SELECT at,actor,event,target FROM audit ORDER BY id DESC LIMIT 70')],
        }


PERMISSION = {'stop': 'stop', 'resume': 'resume', 'revoke-session': 'sessions',
              'disable-user': 'users', 'enable-user': 'users', 'revoke-device': 'devices',
              'approve': 'approve', 'decline': 'approve'}
PERMISSION.update({name: 'learn' for name in ('learning-train', 'learning-verify', 'learning-approve',
                                              'learning-decline', 'learning-rollback')})


@app.post('/api/action')
def action(request: Request, body: Action):
    with identity.transaction(write=True) as db:
        session = identity.session(db, request.cookies.get(identity.COOKIE))
        if not session:
            return error(401, 'Sign in to continue.')
        name, role = session['name'], session['role']
        if PERMISSION[body.action] not in identity.ROLES[role]:
            identity.audit(db, name, 'action-denied', body.action)
            return error(403, 'This role cannot perform the action.')
        if not identity.throttle(db, 'step-up:' + name, 5):
            return error(429, 'Too many step-up attempts. Wait five minutes.')
        user = db.execute('SELECT * FROM users WHERE name=?', (name,)).fetchone()
        if not identity.consume_otp(db, user, body.code):
            identity.audit(db, name, 'step-up-denied', body.action)
            return error(401, 'Enter a fresh authenticator code.')
        target = body.target
        if body.action in ('stop', 'resume'):
            db.execute('UPDATE controls SET stopped=? WHERE id=1', (body.action == 'stop',))
        elif body.action == 'revoke-session':
            changed = db.execute('''DELETE FROM sessions WHERE id=? AND
                (?='owner' OR name=? OR name IN (SELECT name FROM users WHERE role='daily'))''',
                                 (target, role, name)).rowcount
            if not changed:
                return error(404, 'Session unavailable.')
        elif body.action in ('disable-user', 'enable-user'):
            disable = body.action == 'disable-user'
            if not db.execute("UPDATE users SET disabled=? WHERE name=? AND role!='owner'", (disable, target)).rowcount:
                return error(404, 'Account unavailable.')
            if disable:
                db.execute('DELETE FROM sessions WHERE name=?', (target,))
        elif body.action == 'revoke-device':
            if target not in phone_pairing.load_devices():
                return error(404, 'Device unavailable.')
            db.execute('INSERT OR IGNORE INTO revoked_devices VALUES(?)', (target,))
        elif body.action.startswith('learning-'):
            if body.action == 'learning-approve' and db.execute('SELECT stopped FROM controls').fetchone()[0]:
                return error(409, 'Resume automation before approving a candidate.')
            problem = learning.change(db, name, body.action, target)
            return error(409, problem) if problem else {'ok': True}
        else:
            if body.action == 'approve' and db.execute('SELECT stopped FROM controls').fetchone()[0]:
                return error(409, 'Resume automation before approving a job.')
            businesses, _, path = management.settings()
            with closing(management.connection(path)):
                pass
            db.execute('ATTACH DATABASE ? AS queue', (str(path),))
            match = db.execute("SELECT business,website_run FROM queue.management_jobs WHERE id=? AND status='awaiting-approval'",
                               (target,)).fetchone()
            if not match or match['business'] not in businesses:
                return error(404, 'Approval unavailable.')
            state = 'declined'
            if body.action == 'approve':
                state = 'approved' if match['website_run'] == management.WEBSITE_BRIEF else 'queued'
            db.execute('UPDATE queue.management_jobs SET status=? WHERE id=?', (state, target))
        identity.audit(db, name, body.action, target)
        return {'ok': True}


def enrollment(command, name, role):
    if not os.isatty(0) or not os.isatty(1):
        raise ValueError('Enrollment requires an interactive private host terminal.')
    if command == 'init':
        identity.initialize()
        with identity.transaction() as db:
            if db.execute("SELECT 1 FROM users WHERE role='owner'").fetchone():
                raise ValueError('Owner already enrolled.')
    if not re.fullmatch(identity.ACCOUNT, name):
        raise ValueError('Invalid account name.')
    existing_password = recovery_code = owner_name = owner_password = owner_code = None
    if command == 'recover':
        existing_password = getpass.getpass('Current passphrase: ')
        recovery_code = getpass.getpass('One-time recovery code: ')
    elif command == 'add-user':
        owner_name = input('Owner username: ').strip()
        owner_password = getpass.getpass('Owner passphrase: ')
        owner_code = input('Owner authenticator code: ').strip()
    password = getpass.getpass('New passphrase: ')
    if password != getpass.getpass('Confirm new passphrase: ') or not 15 <= len(password) <= 128:
        raise ValueError('Passphrases must match and contain 15–128 characters.')
    seed, step = identity.setup_factor(name)
    recovery = secrets.token_urlsafe(24)
    with identity.transaction(write=True) as db:
        if command == 'recover':
            user = db.execute('SELECT * FROM users WHERE name=? AND disabled=0', (name,)).fetchone()
            if (not user or not hmac.compare_digest(user['recovery'], identity.digest(recovery_code))
                    or not hmac.compare_digest(user['password'], identity.stretch(existing_password, user['salt']))):
                raise ValueError('Recovery denied.')
            salt = secrets.token_bytes(16)
            db.execute('UPDATE users SET salt=?,password=?,seed=?,recovery=?,last_step=? WHERE name=?',
                       (salt, identity.stretch(password, salt), seed, identity.digest(recovery), step, name))
            db.execute('DELETE FROM sessions WHERE name=?', (name,))
            identity.audit(db, name, 'recover')
        else:
            if command == 'add-user':
                actor = identity.authenticate(db, owner_name, owner_password, owner_code)
                if not actor or actor['role'] != 'owner':
                    raise ValueError('Owner authorization required.')
            identity.create_user(db, name, role, password, seed, recovery, step)
            identity.audit(db, owner_name or name, 'enroll', name)
    print('Store this one-time recovery code offline. It is shown once.')
    print(recovery)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('serve')
    commands.add_parser('init').add_argument('name')
    commands.add_parser('recover').add_argument('name')
    add = commands.add_parser('add-user')
    add.add_argument('name')
    add.add_argument('role', choices=['admin', 'daily'])
    args = parser.parse_args()
    if args.command == 'serve':
        import uvicorn
        with identity.transaction() as store:
            if not store.execute("SELECT 1 FROM users WHERE role='owner'").fetchone():
                parser.error('Enroll the Owner first.')
        uvicorn.run(app, host='127.0.0.1', port=PORT, proxy_headers=False, access_log=False)
    else:
        try:
            enrollment(args.command, args.name, getattr(args, 'role', 'owner'))
        except (OSError, ValueError, sqlite3.Error) as exc:
            parser.error(str(exc))
