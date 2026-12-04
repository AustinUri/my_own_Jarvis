"""Synthetic business operations on the existing tenant management database."""

from contextlib import closing, contextmanager
from datetime import date
from hashlib import sha256
import json
import os
import re
from typing import Annotated
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

from . import management_crm as crm


MODE = 'local-synthetic'
STATES = ('draft', 'pending', 'approved', 'rejected')
LEDGER = ('revenue', 'expense', 'royalty', 'fee')
ID = r'^[a-f0-9]{32}$'
LINK_ID = Annotated[str, Field(pattern=r'^[A-Za-z0-9]{12,32}$')]

# A relationship is mandatory unless its role name starts with '?'.
KINDS = {
    'opportunity': ('Sales opportunities', ('qualified', 'proposal', 'negotiation', 'won', 'lost'),
                    {'?lead': 'Lead', '?customer': 'Contact', '?research': 'research', '?product': 'product'}),
    'channel': ('Marketplace channels', (), {}),
    'supplier': ('Suppliers', (), {}),
    'product': ('Products', (), {'?supplier': 'supplier', '?asset': 'asset'}),
    'listing': ('Listings', (), {'channel': 'channel', 'product': 'product'}),
    'order': ('Orders', (), {'listing': 'listing', '?customer': 'Contact', '?opportunity': 'opportunity'}),
    'fulfillment': ('Fulfillment', ('planned', 'dispatched', 'delivered'), {'order': 'order', '?supplier': 'supplier'}),
    'return': ('Returns', ('requested', 'received', 'closed'), {'order': 'order'}),
    'refund': ('Refunds', (), {'order': 'order', 'return': 'return'}),
    'financial': ('Financial entries', LEDGER, {'product': 'product', '?order': 'order'}),
    'contract': ('Contracts', (), {'?supplier': 'supplier', '?customer': 'Contact', '?product': 'product'}),
    'ip': ('Intellectual property', (), {'?project': 'project'}),
    'license': ('Licenses', (), {'ip': 'ip', '?contract': 'contract'}),
    'compliance': ('Compliance obligations', ('open', 'reviewed', 'resolved'), {'?contract': 'contract', '?license': 'license'}),
    'project': ('Creative projects', ('brief', 'production', 'review', 'complete'), {}),
    'asset': ('Creative assets', (), {'project': 'project', 'license': 'license'}),
    'research': ('Competitor intelligence', (), {}),
}


class RecordInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    notes: str = Field(default='', max_length=1500)
    reference: str = Field(default='', max_length=300)
    stage: str = Field(default='', max_length=24)
    due: date | None = None
    amount_minor: StrictInt | None = Field(default=None, ge=1, le=100_000_000)
    links: dict[str, LINK_ID] = Field(default_factory=dict, max_length=5)

    @field_validator('due')
    @classmethod
    def valid_due(cls, value):
        if value and not 2000 <= value.year <= 2100:
            raise ValueError('Use a due date between 2000 and 2100.')
        return value


class Change(RecordInput):
    id: str | None = Field(default=None, pattern=ID)
    version: StrictInt | None = Field(default=None, ge=1)
    request_id: str | None = Field(default=None, pattern=ID)


class Transition(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: str = Field(pattern=r'^(submit|approve|reject|advance)$')
    version: StrictInt = Field(ge=1)
    stage: str | None = Field(default=None, max_length=24)


def enabled(profile):
    return os.getenv('JARVIS_MANAGEMENT_COMMERCE') == MODE and profile.get('synthetic') is True


def schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS management_commerce (
        business TEXT NOT NULL, id TEXT NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL,
        version INTEGER NOT NULL, payload TEXT NOT NULL, submitted_by TEXT,
        product TEXT, amount_minor INTEGER, PRIMARY KEY (business, id))''')
    db.execute('''CREATE INDEX IF NOT EXISTS management_commerce_search
        ON management_commerce (business, kind, state)''')
    db.execute('''CREATE TABLE IF NOT EXISTS management_commerce_audit (
        seq INTEGER PRIMARY KEY, business TEXT NOT NULL, record TEXT NOT NULL,
        device TEXT NOT NULL, action TEXT NOT NULL, version INTEGER NOT NULL,
        at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')
    db.execute('''CREATE INDEX IF NOT EXISTS management_commerce_history
        ON management_commerce_audit (business, record, seq)''')
    db.execute('''CREATE TABLE IF NOT EXISTS management_commerce_requests (
        business TEXT NOT NULL, request_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
        record TEXT NOT NULL, PRIMARY KEY (business, request_id))''')
    from .marketplace_listing import schema as listing_schema
    listing_schema(db)


@contextmanager
def transaction(connection, database):
    with closing(connection(database)) as db, db:
        schema(db)
        db.execute('BEGIN IMMEDIATE')
        yield db


def record(db, business, ident):
    row = db.execute('SELECT * FROM management_commerce WHERE business=? AND id=?', (business, ident)).fetchone()
    if row is None:
        raise HTTPException(404, 'Record unavailable in this workspace.')
    return row


def output(row):
    return {**json.loads(row['payload']), **{key: row[key] for key in ('id', 'kind', 'state', 'version')}}


def definition(kind):
    if kind not in KINDS:
        raise HTTPException(404, 'Unknown business collection.')
    return KINDS[kind]


def verified_links(db, business, kind, data, *, check_crm):
    _, stages, link_types = definition(kind)
    required = {key for key in link_types if not key.startswith('?')}
    declared = {key.lstrip('?'): value for key, value in link_types.items()}
    if (set(data.links) - declared.keys() or required - data.links.keys()
            or (stages and data.stage not in stages) or (not stages and data.stage)
            or ((kind in ('financial', 'refund')) != (data.amount_minor is not None))):
        raise HTTPException(422, 'Check the stage, related records and amount for this collection.')
    if kind == 'opportunity' and not {'customer', 'lead'} & data.links.keys():
        raise HTTPException(422, 'An opportunity requires a CRM customer or lead.')
    resolved = {}
    for name, ident in data.links.items():
        expected = declared[name]
        if expected in ('Lead', 'Contact'):
            if not re.fullmatch(crm.RECORD, ident):
                raise HTTPException(422, 'Invalid CRM record ID.')
            if check_crm:
                crm.lookup(crm.profile_for(business), expected, ident)
        else:
            row = record(db, business, ident)
            if row['kind'] != expected:
                raise HTTPException(422, 'A related record is the wrong type.')
            resolved[name] = row
    return resolved


def financial_product(db, business, row, data, links):
    kind = row['kind']
    if kind not in ('financial', 'refund'):
        return None
    if kind == 'financial' and 'order' not in links:
        if data.stage == 'revenue':
            raise HTTPException(422, 'Revenue must reference an approved order.')
        return data.links['product']
    order = output(links['order'])
    listing = output(record(db, business, order['links']['listing']))
    product = listing['links']['product']
    if kind == 'financial':
        if product != data.links['product']:
            raise HTTPException(422, 'Product does not match the order.')
        return product
    returned = output(links['return'])
    if returned['links']['order'] != data.links['order']:
        raise HTTPException(422, 'Return does not match the order.')
    if returned['stage'] not in ('received', 'closed'):
        raise HTTPException(409, 'The return must be received before recording its refund.')
    totals = db.execute('''SELECT kind, amount_minor, payload FROM management_commerce
        WHERE business=? AND product=? AND state='approved' AND kind IN ('financial','refund')''',
                        (business, product))
    available = 0
    for entry in totals:
        saved = json.loads(entry['payload'])
        if saved['links'].get('order') == data.links['order']:
            if entry['kind'] == 'refund':
                available -= entry['amount_minor']
            elif saved['stage'] == 'revenue':
                available += entry['amount_minor']
    if data.amount_minor > available:
        raise HTTPException(409, 'The refund exceeds the recorded revenue remaining on this order.')
    return product


def audit(db, business, ident, device, action, version):
    db.execute('INSERT INTO management_commerce_audit (business,record,device,action,version) VALUES (?,?,?,?,?)',
               (business, ident, device, action, version))


def save(db, business, device, kind, change):
    data = RecordInput.model_validate(change.model_dump(exclude={'id', 'version', 'request_id'}))
    if change.id and change.request_id:
        raise HTTPException(422, 'Create request IDs are not used for edits.')
    if change.request_id:
        material = json.dumps(data.model_dump(mode='json'), sort_keys=True, ensure_ascii=False)
        fingerprint = sha256((device + '\n' + kind + '\n' + material).encode()).hexdigest()
        previous = db.execute('''SELECT fingerprint,record FROM management_commerce_requests
            WHERE business=? AND request_id=?''', (business, change.request_id)).fetchone()
        if previous:
            if previous['fingerprint'] != fingerprint:
                raise HTTPException(409, 'This create request ID is already in use.')
            return output(record(db, business, previous['record']))
    verified_links(db, business, kind, data, check_crm=True)
    if change.id:
        current = record(db, business, change.id)
        if current['kind'] == 'listing':
            from .marketplace_listing import saved
            if saved(db, business, change.id):
                raise HTTPException(409, 'Generate a revised Listing Factory draft instead of editing the approval snapshot.')
        if (current['kind'] != kind or current['state'] not in ('draft', 'rejected')
                or current['version'] != change.version):
            raise HTTPException(409, 'This record changed or is locked for review. Reload it.')
        ident, version = change.id, current['version'] + 1
        db.execute('''UPDATE management_commerce SET state='draft', version=?, payload=?, submitted_by=NULL
            WHERE business=? AND id=?''', (version, data.model_dump_json(), business, ident))
    else:
        if change.version is not None:
            raise HTTPException(422, 'A new record must not specify a version.')
        ident, version = uuid4().hex, 1
        db.execute('''INSERT INTO management_commerce (business,id,kind,state,version,payload)
            VALUES (?,?,?,'draft',?,?)''', (business, ident, kind, version, data.model_dump_json()))
        if change.request_id:
            db.execute('INSERT INTO management_commerce_requests VALUES (?,?,?,?)',
                       (business, change.request_id, fingerprint, ident))
    audit(db, business, ident, device, 'edited' if change.id else 'created', version)
    return output(record(db, business, ident))


def transition(db, business, device, role, ident, change):
    row = record(db, business, ident)
    if change.action == 'advance':
        data = RecordInput.model_validate_json(row['payload'])
        stages = definition(row['kind'])[1]
        if (row['state'] != 'approved' or row['version'] != change.version or row['kind'] == 'financial'
                or not stages or change.stage not in stages or data.stage not in stages):
            raise HTTPException(409, 'The record cannot advance. Reload it and select a valid stage.')
        current, target = stages.index(data.stage), stages.index(change.stage)
        lost = row['kind'] == 'opportunity' and change.stage == 'lost' and data.stage != 'won' and data.stage != 'lost'
        if not ((target == current + 1 and data.stage != 'won') or lost):
            raise HTTPException(422, 'Select the next stage in the pipeline.')
        version = row['version'] + 1
        db.execute('UPDATE management_commerce SET version=?,payload=? WHERE business=? AND id=?',
                   (version, data.model_copy(update={'stage': change.stage}).model_dump_json(), business, ident))
        audit(db, business, ident, device, 'stage:' + change.stage, version)
        return output(record(db, business, ident))
    if change.stage is not None:
        raise HTTPException(422, 'Stage is only accepted for a pipeline update.')
    expected = 'draft' if change.action == 'submit' else 'pending'
    if row['state'] != expected or row['version'] != change.version:
        raise HTTPException(409, 'This record changed or is no longer in the expected state.')
    if change.action != 'submit' and (role != 'approver' or row['submitted_by'] == device):
        raise HTTPException(403, 'A different approver must make this decision.')
    product, amount = None, None
    if change.action != 'reject':
        data = RecordInput.model_validate_json(row['payload'])
        links = verified_links(db, business, row['kind'], data, check_crm=True)
        if change.action == 'approve':
            if any(item['state'] != 'approved' for item in links.values()):
                raise HTTPException(409, 'Approve related records first.')
            if row['kind'] == 'listing':
                from .marketplace_listing import saved, verified
                package = saved(db, business, ident)
                if package:
                    creator = db.execute('''SELECT device FROM management_commerce_audit
                        WHERE business=? AND record=? AND action='created' ORDER BY seq LIMIT 1''',
                                         (business, ident)).fetchone()
                    if not creator or creator['device'] == device:
                        raise HTTPException(403, 'A different reviewer must approve the listing draft.')
                    verified(db, business, package)
            if row['kind'] in {'license', 'ip', 'research', 'contract', 'asset', 'compliance'} and not data.reference:
                raise HTTPException(422, 'Add an evidence reference before approval.')
            if row['kind'] == 'compliance' and not data.due:
                raise HTTPException(422, 'Add the compliance due date before approval.')
            if 'license' in links:
                due = output(links['license']).get('due')
                if due and date.fromisoformat(due) < date.today():
                    raise HTTPException(409, 'The related license has expired.')
            product = financial_product(db, business, row, data, links)
            amount = data.amount_minor
    state = {'submit': 'pending', 'approve': 'approved', 'reject': 'rejected'}[change.action]
    version = row['version'] + 1
    db.execute('''UPDATE management_commerce SET state=?, version=?, submitted_by=?, product=?, amount_minor=?
        WHERE business=? AND id=?''', (state, version, device if state == 'pending' else row['submitted_by'],
                                      product, amount, business, ident))
    audit(db, business, ident, device, change.action, version)
    return output(record(db, business, ident))


def catalog(db, business):
    counts = db.execute('SELECT kind,state,count(*) AS count FROM management_commerce WHERE business=? GROUP BY kind,state',
                        (business,))
    ledger = db.execute('''SELECT product, COALESCE(json_extract(payload,'$.stage'),'') AS stage,
        kind, sum(amount_minor) AS total FROM management_commerce
        WHERE business=? AND state='approved' AND product IS NOT NULL GROUP BY product,stage,kind''', (business,))
    products = {}
    for row in ledger:
        item = products.setdefault(row['product'], {'id': row['product'], 'revenue': 0, 'expense': 0,
                                                     'royalty': 0, 'fee': 0, 'refund': 0})
        item['refund' if row['kind'] == 'refund' else row['stage']] += row['total']
    for item in products.values():
        item['name'] = output(record(db, business, item['id']))['name']
        item['net'] = item['revenue'] - sum(item[key] for key in ('expense', 'royalty', 'fee', 'refund'))
        item['advisory'] = ('Review costs and refunds before deciding whether to discontinue.'
                            if item['net'] < 0 else 'Review contribution after all attributable costs.')
    profitability = sorted(products.values(), key=lambda item: (-item['net'], item['name'].casefold(), item['id']))
    return {'mode': 'PRE_LAUNCH', 'currency': 'ILS', 'marketplace_enabled': False,
            'collections': {kind: {'label': label, 'stages': stages, 'links': links}
                            for kind, (label, stages, links) in KINDS.items()},
            'counts': [dict(row) for row in counts], 'profitability': profitability}


def listing(db, business, kind, query, state, stage, offset):
    _, stages, _ = definition(kind)
    if stage and stage not in stages:
        raise HTTPException(422, 'Select a stage from this collection.')
    rows = db.execute('''SELECT * FROM management_commerce WHERE business=? AND kind=?
        AND (?='' OR state=?) AND (?='' OR json_extract(payload,'$.stage')=?)
        AND (?='' OR instr(lower(json_extract(payload,'$.name')), lower(?))>0)
        ORDER BY rowid DESC LIMIT 41 OFFSET ?''', (business, kind, state, state, stage, stage, query, query, offset)).fetchall()
    records = [output(row) for row in rows[:40]]
    if kind == 'listing':
        from .marketplace_listing import saved
        for entry in records:
            entry['listing_factory'] = saved(db, business, entry['id']) is not None
    return {'records': records, 'next_offset': offset + 40 if len(rows) == 41 else None}


def history(db, business, ident):
    record(db, business, ident)
    return {'events': [dict(row) for row in db.execute('''SELECT device,action,version,at FROM management_commerce_audit
        WHERE business=? AND record=? ORDER BY seq DESC LIMIT 100''', (business, ident))]}
