"""Opt-in Oracle queue for approved, tenant-bound Website Factory QA."""

import asyncio
from contextlib import asynccontextmanager, closing, suppress
import json
import os
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Path as ApiPath, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from .device_bus import device_manager
from .phone_pairing import validate_device_token
from .admin_identity import stopped
from . import management_crm as crm
from . import management_commerce as commerce
from . import management_marketplace as marketplace
from . import marketplace_discovery
from . import marketplace_listing
from . import learning


def private_response(response: Response):
    response.headers['Cache-Control'] = 'no-store'


router = APIRouter(prefix='/api/v1/management', dependencies=[Depends(private_response)])
RUN = r'\d{8}-\d{6}-[a-f0-9]{8}'
SLUG = r'[a-z0-9][a-z0-9-]{0,39}'
WORKER = 'uri-windows'
WEBSITE_BRIEF = 'website-brief'


@asynccontextmanager
async def lifespan(_app):
    tasks = []
    if os.getenv('JARVIS_MANAGEMENT_CONFIG'):
        tasks.append(asyncio.create_task(dispatch()))
    if learning.enabled():
        tasks.append(asyncio.create_task(learning.dispatch()))
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError):
                await task


class WorkRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    website_run: str = Field(pattern='^' + RUN + '$')
    request_id: str = Field(pattern=r'^[a-f0-9]{32}$')


class Decision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    approved: bool


def settings():
    filename = os.getenv('JARVIS_MANAGEMENT_CONFIG')
    if not filename:
        raise HTTPException(503, 'Management is disabled.')
    path = Path(filename).resolve()
    try:
        if path.stat().st_size > 128_000:
            raise ValueError()
        data = json.loads(path.read_text(encoding='utf-8'))
        businesses, grants = data['businesses'], data['grants']
        assigned_runs = set()
        for bid, profile in businesses.items():
            name, runs = profile['name'], profile.get('website_runs', [])
            if (not re.fullmatch(SLUG, bid) or not isinstance(name, str) or not 1 <= len(name.strip()) <= 100
                    or not isinstance(runs, list) or len(runs) > 100
                    or any(not isinstance(run, str) or not re.fullmatch(RUN, run) or run in assigned_runs for run in runs)):
                raise ValueError()
            assigned_runs.update(runs)
        if not isinstance(grants, dict) or not all(isinstance(value, dict) for value in grants.values()):
            raise ValueError()
        return businesses, grants, path.with_suffix('.sqlite3')
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(503, 'Management settings are unavailable.') from None


def scoped(device, authorization):
    if not validate_device_token(device, authorization, allow_bootstrap=False):
        raise HTTPException(401, 'Paired device authentication required.')
    businesses, grants, database = settings()
    allowed = grants.get(device, {})
    return {bid: (businesses[bid], role) for bid, role in allowed.items()
            if re.fullmatch(SLUG, bid) and bid in businesses and role in ('viewer', 'operator', 'approver')}, database


def connection(path):
    db = sqlite3.connect(path, timeout=4)
    db.row_factory = sqlite3.Row
    db.execute('''CREATE TABLE IF NOT EXISTS management_jobs (
        id TEXT PRIMARY KEY, business TEXT NOT NULL, request_id TEXT NOT NULL, website_run TEXT NOT NULL,
        status TEXT NOT NULL, receipt TEXT, UNIQUE (business, request_id))''')
    db.execute('''CREATE TABLE IF NOT EXISTS management_brands (
        business TEXT PRIMARY KEY, account TEXT NOT NULL, name TEXT NOT NULL, logo TEXT NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS management_artifacts (
        job TEXT PRIMARY KEY, preview TEXT NOT NULL, report TEXT NOT NULL)''')
    return db


@router.get('/{device}/businesses')
def overview(device: str, authorization: str | None = Header(default=None)):
    scopes, database = scoped(device, authorization)
    with closing(connection(database)) as db:
        brands = {row['business']: dict(row) for row in db.execute('SELECT * FROM management_brands')}
        return {'businesses': [
            {'id': bid, 'name': brands.get(bid, {}).get('name', profile['name']), 'role': role,
             'logo': brands.get(bid, {}).get('logo', ''), 'website_runs': profile.get('website_runs', []),
             'crm_configured': bool(os.getenv('JARVIS_MANAGEMENT_CRM_PROFILES')),
             'commerce_configured': commerce.enabled(profile),
             'jobs': [dict(row) for row in db.execute(
                '''SELECT j.id,j.website_run,j.status,j.receipt,a.job IS NOT NULL AS has_artifact
                   FROM management_jobs j LEFT JOIN management_artifacts a ON a.job=j.id
                   WHERE j.business=? AND j.website_run<>? ORDER BY j.rowid DESC LIMIT 30''',
                (bid, WEBSITE_BRIEF))]}
            for bid, (profile, role) in scopes.items()
        ], 'worker_online': device_manager.is_connected(WORKER),
            'workflows': [{'name': 'Website launch check', 'supported': True},
                          {'name': 'Website generation and media production', 'supported': False}]}


def permit(device, authorization, business, write=False):
    scopes, database = scoped(device, authorization)
    role = scopes.get(business, ({}, None))[1]
    if role is None or (write and role not in ('operator', 'approver')):
        raise HTTPException(403, 'This device lacks access to this business.')
    return database


def commerce_scope(request, device, authorization, business, write=False):
    scopes, database = scoped(device, authorization)
    profile, role = scopes.get(business, ({}, None))
    if role is None or (write and role == 'viewer'):
        raise HTTPException(403, 'This device lacks access to this business.')
    if not request.client or request.client.host != '127.0.0.1' or not commerce.enabled(profile):
        raise HTTPException(404, 'Synthetic commerce is disabled for this workspace.')
    return database, role


@router.get('/{device}/businesses/{business}/commerce')
def commerce_catalog(request: Request, device: str, business: str, authorization: str | None = Header(default=None)):
    database, _ = commerce_scope(request, device, authorization, business)
    with closing(connection(database)) as db:
        commerce.schema(db)
        return commerce.catalog(db, business)


@router.get('/{device}/businesses/{business}/commerce/marketplace')
def marketplace_catalog(request: Request, device: str, business: str, authorization: str | None = Header(default=None)):
    commerce_scope(request, device, authorization, business)
    return {**marketplace.ranked(), 'discovery_options': marketplace_discovery.options()}


@router.post('/{device}/businesses/{business}/commerce/marketplace')
def marketplace_estimate(request: Request, device: str, business: str, body: marketplace.Estimate,
                         authorization: str | None = Header(default=None)):
    commerce_scope(request, device, authorization, business)
    return marketplace.estimate(body)


@router.post('/{device}/businesses/{business}/commerce/marketplace/discover')
def marketplace_discover(request: Request, device: str, business: str, body: marketplace_discovery.Discovery,
                         authorization: str | None = Header(default=None)):
    commerce_scope(request, device, authorization, business)
    return marketplace_discovery.discover(body)


@router.post('/{device}/businesses/{business}/commerce/listing-factory')
def listing_prepare(request: Request, device: str, business: str, body: marketplace_listing.Brief,
                    authorization: str | None = Header(default=None)):
    database, _ = commerce_scope(request, device, authorization, business, write=True)
    with commerce.transaction(connection, database) as db:
        return marketplace_listing.prepare(db, business, device, body)


@router.get('/{device}/businesses/{business}/commerce/listing-factory/{ident}')
def listing_details(request: Request, device: str, business: str, ident: str = ApiPath(pattern=commerce.ID),
                    authorization: str | None = Header(default=None)):
    database, _ = commerce_scope(request, device, authorization, business)
    with closing(connection(database)) as db:
        commerce.schema(db)
        return marketplace_listing.inspect(db, business, ident)


@router.get('/{device}/businesses/{business}/commerce/listing-factory/{ident}/export')
def listing_package(request: Request, device: str, business: str, ident: str = ApiPath(pattern=commerce.ID),
                    authorization: str | None = Header(default=None)):
    database, _ = commerce_scope(request, device, authorization, business, write=True)
    with commerce.transaction(connection, database) as db:
        package = marketplace_listing.export(db, business, ident)
        commerce.audit(db, business, ident, device, 'listing-export', commerce.record(db, business, ident)['version'])
    return Response(package, media_type='application/zip', headers={
        'Cache-Control': 'no-store', 'Content-Disposition': f'attachment; filename="listing-{ident}.zip"',
        'X-Content-Type-Options': 'nosniff',
    })


@router.get('/{device}/businesses/{business}/commerce/records/{kind}')
def commerce_records(request: Request, device: str, business: str, kind: str,
                     q: str = Query(default='', max_length=100),
                     state: str = Query(default='', pattern=r'^$|^(draft|pending|approved|rejected)$'),
                     stage: str = Query(default='', max_length=24),
                     offset: int = Query(default=0, ge=0, le=10000), authorization: str | None = Header(default=None)):
    database, _ = commerce_scope(request, device, authorization, business)
    with closing(connection(database)) as db:
        commerce.schema(db)
        return commerce.listing(db, business, kind, q.strip(), state, stage, offset)


@router.post('/{device}/businesses/{business}/commerce/records/{kind}')
def commerce_save(request: Request, device: str, business: str, kind: str, body: commerce.Change,
                  authorization: str | None = Header(default=None)):
    database, _ = commerce_scope(request, device, authorization, business, write=True)
    with commerce.transaction(connection, database) as db:
        return commerce.save(db, business, device, kind, body)


@router.get('/{device}/businesses/{business}/commerce/audit/{ident}')
def commerce_history(request: Request, device: str, business: str, ident: str = ApiPath(pattern=commerce.ID),
                     authorization: str | None = Header(default=None)):
    database, _ = commerce_scope(request, device, authorization, business)
    with closing(connection(database)) as db:
        commerce.schema(db)
        return commerce.history(db, business, ident)


@router.post('/{device}/businesses/{business}/commerce/actions/{ident}')
def commerce_action(request: Request, device: str, business: str, body: commerce.Transition,
                    ident: str = ApiPath(pattern=commerce.ID), authorization: str | None = Header(default=None)):
    database, role = commerce_scope(request, device, authorization, business, write=True)
    with commerce.transaction(connection, database) as db:
        return commerce.transition(db, business, device, role, ident, body)


@router.post('/{device}/businesses/{business}/brand')
def brand(device: str, business: str, body: crm.Brand, authorization: str | None = Header(default=None)):
    database = permit(device, authorization, business, write=True)
    profile = crm.profile_for(business)
    logo = crm.checked_logo(body.logo) if body.logo is not None else None
    with closing(connection(database)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        current = db.execute('SELECT account,logo FROM management_brands WHERE business=?', (business,)).fetchone()
        account = current['account'] if current else profile.get('account_id')
        if account:
            crm.lookup(profile, 'Account', account)
            record = crm.call(profile, 'PUT', 'Account/' + account, {'name': body.name})
        else:
            record = crm.call(profile, 'POST', 'Account', {'name': body.name, 'teamsIds': [profile['team']]})
        record = crm.lookup(profile, 'Account', record['id'])
        db.execute('INSERT OR REPLACE INTO management_brands VALUES (?,?,?,?)',
                   (business, record['id'], record['name'], (current['logo'] if current else '') if logo is None else logo))
    return {'id': business, 'name': record['name']}


@router.get('/{device}/businesses/{business}/crm/{kind}')
def records(device: str, business: str, kind: str, authorization: str | None = Header(default=None)):
    database = permit(device, authorization, business)
    result = crm.list_records(business, kind)
    if kind == 'website-requests':
        with closing(connection(database)) as db:
            states = dict(db.execute('SELECT request_id,status FROM management_jobs WHERE business=? AND website_run=?',
                                     (business, WEBSITE_BRIEF)).fetchall())
        for record in result['records']:
            approval = states.get(record['id'], 'draft')
            record.update(approval=approval, editable=approval in ('draft', 'declined'))
    return result


@router.post('/{device}/businesses/{business}/crm/{kind}')
def save_record(device: str, business: str, kind: str, body: crm.Change, authorization: str | None = Header(default=None)):
    database = permit(device, authorization, business, write=True)
    if body.id is None or kind not in ('leads', 'website-requests'):
        return crm.save_record(business, kind, body)
    with closing(connection(database)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute("""SELECT 1 FROM management_jobs WHERE business=? AND website_run=? AND request_id=?
                         AND status IN ('awaiting-approval','approved')""", (business, WEBSITE_BRIEF, body.id)).fetchone():
            raise HTTPException(409, 'Website brief is locked while under review or approved.')
        return crm.save_record(business, kind, body)


@router.post('/{device}/businesses/{business}/crm/website-requests/{lead}/submit', status_code=202)
def submit_website_brief(device: str, business: str, lead: str, authorization: str | None = Header(default=None)):
    database = permit(device, authorization, business, write=True)
    with closing(connection(database)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        item = crm.lookup(crm.profile_for(business), 'Lead', lead)
        if not crm.website_request(item):
            raise HTTPException(404, 'Website request unavailable.')
        if not crm.project('website-requests', item)['notes'].strip():
            raise HTTPException(422, 'Write a brief before requesting approval.')
        existing = db.execute('SELECT website_run,status FROM management_jobs WHERE business=? AND request_id=?',
                              (business, lead)).fetchone()
        if existing and existing['website_run'] != WEBSITE_BRIEF:
            raise HTTPException(409, 'The request ID is already in use.')
        if not existing or existing['status'] == 'declined':
            count = db.execute("SELECT count(*) FROM management_jobs WHERE business=? AND status='awaiting-approval'",
                               (business,)).fetchone()[0]
            if count >= 50:
                raise HTTPException(429, 'This business has too many requests awaiting approval.')
        if not existing:
            db.execute('INSERT INTO management_jobs VALUES (?,?,?,?,?,NULL)',
                       (uuid4().hex, business, lead, WEBSITE_BRIEF, 'awaiting-approval'))
        elif existing['status'] == 'declined':
            # Issue a new approval target so an earlier review cannot approve a revised brief.
            db.execute('UPDATE management_jobs SET id=?, status=? WHERE business=? AND request_id=?',
                       (uuid4().hex, 'awaiting-approval', business, lead))
        return {'status': 'awaiting-approval' if not existing or existing['status'] == 'declined' else existing['status']}


@router.get('/{device}/businesses/{business}/jobs/{job}/artifact')
def artifact(device: str, business: str, job: str, authorization: str | None = Header(default=None)):
    database = permit(device, authorization, business)
    with closing(connection(database)) as db:
        row = db.execute('''SELECT a.preview,a.report FROM management_artifacts a JOIN management_jobs j ON j.id=a.job
                            WHERE j.business=? AND j.id=? AND j.status='passed' ''', (business, job)).fetchone()
        if not row:
            raise HTTPException(404, 'No available artifact.')
        return {'preview': row['preview'], 'report': json.loads(row['report'])}


@router.post('/{device}/businesses/{business}/jobs', status_code=202)
def enqueue(device: str, business: str, body: WorkRequest, authorization: str | None = Header(default=None)):
    scopes, database = scoped(device, authorization)
    profile, role = scopes.get(business, ({}, None))
    if role not in ('operator', 'approver'):
        raise HTTPException(403, 'Job submission is forbidden.')
    if body.website_run not in profile.get('website_runs', []):
        raise HTTPException(404, 'Website is outside this business.')
    with closing(connection(database)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        existing = db.execute('SELECT id,website_run,status FROM management_jobs WHERE business=? AND request_id=?',
                              (business, body.request_id)).fetchone()
        if existing:
            if existing['website_run'] != body.website_run:
                raise HTTPException(409, 'This request ID is already in use.')
            return dict(existing)
        if db.execute('SELECT count(*) FROM management_jobs WHERE business=? AND status IN (?,?,?)',
                      (business, 'awaiting-approval', 'queued', 'running')).fetchone()[0] >= 50:
            raise HTTPException(429, 'This business has too many outstanding requests.')
        db.execute('INSERT OR IGNORE INTO management_jobs VALUES (?,?,?,?,?,NULL)',
                   (uuid4().hex, business, body.request_id, body.website_run, 'awaiting-approval'))
        row = db.execute('SELECT id,website_run,status FROM management_jobs WHERE business=? AND request_id=?',
                         (business, body.request_id)).fetchone()
        return dict(row)


@router.post('/{device}/businesses/{business}/jobs/{job}/decision')
def decide(device: str, business: str, job: str, body: Decision, authorization: str | None = Header(default=None)):
    scopes, database = scoped(device, authorization)
    if scopes.get(business, ({}, None))[1] != 'approver':
        raise HTTPException(403, 'Approval is forbidden.')
    if os.getenv('JARVIS_ADMIN_DB'):
        raise HTTPException(403, 'Open the private Admin Center for human approval and step-up authentication.')
    state = 'queued' if body.approved else 'declined'
    with closing(connection(database)) as db, db:
        updated = db.execute('UPDATE management_jobs SET status=? WHERE business=? AND id=? AND status=? AND website_run<>?',
                             (state, business, job, 'awaiting-approval', WEBSITE_BRIEF)).rowcount
        if updated != 1:
            raise HTTPException(409, 'This request is unavailable for review.')
    return {'id': job, 'status': state}


async def dispatch():
    while True:
        await asyncio.sleep(4)
        if not os.getenv('JARVIS_MANAGEMENT_CONFIG') or not device_manager.is_connected(WORKER):
            continue
        try:
            await dispatch_one()
        except (OSError, sqlite3.Error, HTTPException, KeyError, TypeError):
            # Configuration and database faults leave the queue available for operator inspection.
            continue


async def dispatch_one():
    if stopped():
        return
    businesses, _, database = settings()
    with closing(connection(database)) as db, db:
        row = db.execute('''UPDATE management_jobs SET status='running'
            WHERE id=(SELECT id FROM management_jobs WHERE status='queued' ORDER BY rowid LIMIT 1)
            RETURNING id,business,website_run''').fetchone()
    if row is None:
        return
    state, receipt = 'failed', None
    artifact_data = None
    try:
        if row['website_run'] in businesses.get(row['business'], {}).get('website_runs', []):
            result = await device_manager.request(WORKER, 'management_website_qa',
                                                  {'website_run': row['website_run']}, timeout=150)
            if result.get('ok') and re.fullmatch(RUN, str(result.get('receipt', ''))):
                state, receipt = 'passed', result['receipt']
                report = result.get('report')
                preview = result.get('preview')
                if (isinstance(report, dict) and report.get('source_run') == row['website_run']
                        and report.get('status') == 'pass' and isinstance(preview, str) and len(preview) <= 64_000):
                    try:
                        artifact_data = (crm.checked_logo(preview), json.dumps({
                            'source_run': row['website_run'], 'status': 'pass', 'production_authorized': False,
                            'receipt': receipt,
                        }))
                    except HTTPException:
                        pass
    except ConnectionError:
        state = 'interrupted'
    except (TimeoutError, RuntimeError):
        state = 'interrupted'
    finally:
        with closing(connection(database)) as db, db:
            db.execute('UPDATE management_jobs SET status=?,receipt=? WHERE id=?', (state, receipt, row['id']))
            if artifact_data and artifact_data[0]:
                db.execute('INSERT OR REPLACE INTO management_artifacts VALUES (?,?,?)', (row['id'], *artifact_data))
