"""Team-bound EspoCRM records for the shared management API."""

import base64
import binascii
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field


RECORD = r'[A-Za-z0-9]{12,28}'
KINDS = {'leads': ('Lead', 'lastName'), 'clients': ('Contact', 'lastName'),
         'meetings': ('Meeting', 'name'), 'services': ('Task', 'name'), 'quotes': ('Task', 'name')}
PREFIX = {'services': 'JARVIS service: ', 'quotes': 'JARVIS quote: '}
LEAD_STAGES = {'New', 'Assigned', 'In Process', 'Converted', 'Recycled', 'Dead'}
WEBSITE_BRIEF = 'JARVIS website request'
VISITOR_MESSAGE = '\n\nVisitor message:\n'


def website_request(row):
    header, separator, _ = (row.get('description') or '').partition(VISITOR_MESSAGE)
    return bool(separator and (header == WEBSITE_BRIEF or header.startswith('Website Factory contact ')))


class Change(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    id: str | None = Field(default=None, pattern='^' + RECORD + '$')
    name: str = Field(min_length=1, max_length=100)
    notes: str = Field(default='', max_length=1500)
    status: str | None = Field(default=None, max_length=24)
    date_start: str | None = Field(default=None, pattern=r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$')
    date_end: str | None = Field(default=None, pattern=r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$')
    amount: int | None = Field(default=None, ge=0, le=20_000_000)
    email: str | None = Field(default=None, max_length=150, pattern=r'^(?:[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+)?$')
    phone: str | None = Field(default=None, max_length=35, pattern=r'^(?:\+?[0-9][0-9 .()\-]{1,32})?$')


class Brand(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    # Omit to preserve, empty to clear. Images travel through the authenticated API.
    logo: str | None = Field(default=None, max_length=64_000)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def transport(method, path, key, body=None):
    origin = os.getenv('JARVIS_MANAGEMENT_CRM_ORIGIN', 'http://jarvis-espo')
    if origin == 'local-docker' and os.getenv('JARVIS_MANAGEMENT_COMMERCE') == 'local-synthetic':
        from core.capabilities.business_center import CRMError, request as local_request

        try:
            return local_request(method, path, key, body)
        except CRMError as error:
            if error.status in (403, 404):
                raise HTTPException(404, 'CRM record or operation unavailable in this workspace.') from None
            if error.status in (400, 409, 422):
                raise HTTPException(422, 'EspoCRM rejected the record fields or found a duplicate.') from None
        except (OSError, RuntimeError, ValueError):
            pass
        raise HTTPException(503, 'The private CRM service is unavailable.')
    if origin not in {'http://jarvis-espo', 'http://127.0.0.1:18724'}:
        raise HTTPException(503, 'The private CRM endpoint is invalid.')
    request = Request(origin + '/api/v1/' + path, method=method,
                      data=None if body is None else json.dumps(body).encode(),
                      headers={'X-Api-Key': key, 'Accept': 'application/json',
                               'Content-Type': 'application/json'})
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=10) as result:
            return json.loads(result.read(512_001))
    except HTTPError as error:
        if error.code in (400, 409, 422):
            raise HTTPException(422, 'EspoCRM rejected the record fields or found a duplicate.') from None
        if error.code in (403, 404):
            raise HTTPException(404, 'CRM record or operation unavailable in this workspace.') from None
    except (OSError, URLError, ValueError):
        pass
    raise HTTPException(503, 'The private CRM service is unavailable.')


def profile_for(business):
    filename = os.getenv('JARVIS_MANAGEMENT_CRM_PROFILES')
    if not filename:
        raise HTTPException(503, 'Shared CRM is disabled.')
    try:
        path = Path(filename)
        if path.stat().st_size > 64_000:
            raise ValueError()
        profiles = json.loads(path.read_text(encoding='utf-8'))
        profile = profiles[business]
        team, key = profile['team'], profile['api_key']
        if (not re.fullmatch(RECORD, team) or not re.fullmatch(r'[A-Za-z0-9+/=_-]{20,128}', key)
                or any(peer['team'] == team or peer['api_key'] == key
                       for bid, peer in profiles.items() if bid != business)):
            raise ValueError()
        return profile
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(503, 'CRM access is unavailable for this business.') from None


def call(profile, method, path, body=None):
    return transport(method, path, profile['api_key'], body)


def belongs(profile, row):
    if profile['team'] not in row.get('teamsIds', []):
        raise HTTPException(404, 'CRM record is outside this workspace.')
    return row


def lookup(profile, entity, ident):
    if not re.fullmatch(RECORD, ident):
        raise HTTPException(404, 'CRM record unavailable.')
    return belongs(profile, call(profile, 'GET', entity + '/' + ident))


def rows(profile, entity, prefix=''):
    query = {'maxSize': 50, 'orderBy': 'createdAt', 'order': 'desc',
             'select': 'id,name,lastName,status,dateStart,dateEnd,description,teamsIds,emailAddress,phoneNumber'}
    if prefix:
        query.update({'where[0][type]': 'startsWith', 'where[0][attribute]': 'name', 'where[0][value]': prefix})
    result = call(profile, 'GET', entity + '?' + urlencode(query))['list']
    return [row for row in result if profile['team'] in row.get('teamsIds', [])
            and (not prefix or str(row.get('name', '')).startswith(prefix))]


def project(kind, row):
    prefix = PREFIX.get(kind, '')
    name = row.get('name') or row.get('lastName') or ''
    notes = row.get('description') or ''
    if kind in ('leads', 'website-requests') and website_request(row):
        notes = notes.split(VISITOR_MESSAGE, 1)[1]
    record = {'id': row['id'], 'name': name.removeprefix(prefix), 'notes': notes,
              'status': row.get('status'), 'date_start': row.get('dateStart'), 'date_end': row.get('dateEnd')}
    if kind in ('leads', 'clients', 'website-requests'):
        record.update(email=row.get('emailAddress'), phone=row.get('phoneNumber'))
    if prefix:
        try:
            fields = json.loads(notes)
            record.update(notes=fields['notes'], amount=fields['amount'])
        except (ValueError, KeyError, TypeError):
            pass
    return record


def list_records(business, kind):
    if kind == 'website-requests':
        profile = profile_for(business)
        return {'records': [project(kind, row) for row in rows(profile, 'Lead') if website_request(row)]}
    if kind not in KINDS:
        raise HTTPException(404, 'Unsupported CRM collection.')
    profile = profile_for(business)
    records = [project(kind, row) for row in rows(profile, KINDS[kind][0], PREFIX.get(kind, ''))]
    if kind == 'quotes':
        for lead in rows(profile, 'Lead'):
            header = (lead.get('description') or '').split('\n\nVisitor message:\n', 1)[0].split('\n')
            if not header[0].startswith('Website Factory contact '):
                continue
            try:
                line = next((item for item in header[1:4] if item.startswith('Quote request: ')), '')
                quote = json.loads(line.removeprefix('Quote request: '))
                if quote['currency'] not in ('ILS','USD','EUR') or type(quote['listed_one_time']) is not int or type(quote['listed_monthly']) is not int:
                    continue
                records.append({'id': lead['id'], 'name': 'Website quote request',
                                'notes': f"{quote['listed_one_time']} {quote['currency']} one-time · "
                                         f"{quote['listed_monthly']} {quote['currency']} monthly",
                                'status': 'Requested', 'editable': False})
            except (ValueError, KeyError, TypeError):
                continue
    return {'records': records}


def save_record(business, kind, change):
    from datetime import datetime

    brief = kind == 'website-requests'
    if brief:
        kind = 'leads'
    if kind not in KINDS:
        raise HTTPException(404, 'Unsupported CRM collection.')
    profile = profile_for(business)
    entity, name_field = KINDS[kind]
    prefix = PREFIX.get(kind, '')
    current = lookup(profile, entity, change.id) if change.id else {}
    if brief and current and not website_request(current):
        raise HTTPException(404, 'CRM record is outside this collection.')
    if prefix and current and not str(current.get('name', '')).startswith(prefix):
        raise HTTPException(404, 'CRM record is outside this collection.')
    payload = {name_field: prefix + change.name, 'description': change.notes}
    if name_field == 'lastName' and current.get('firstName') and not str(current.get('lastName') or '').startswith('Synthetic JARVIS '):
        opening = current['firstName'] + ' '
        if change.name.startswith(opening):
            payload['lastName'] = change.name[len(opening):]
        else:
            payload['firstName'] = ''
    if not current:
        payload['teamsIds'] = [profile['team']]
    if kind in ('leads', 'clients'):
        if change.email is not None:
            payload['emailAddress'] = change.email
        if change.phone is not None:
            payload['phoneNumber'] = change.phone
    if kind == 'leads':
        if change.status is not None and change.status not in LEAD_STAGES:
            raise HTTPException(422, 'Unsupported lead stage.')
        payload['status'] = change.status or current.get('status') or 'New'
        old_notes = current.get('description') or ''
        if website_request(current):
            payload['description'] = old_notes.split(VISITOR_MESSAGE, 1)[0] + VISITOR_MESSAGE + change.notes
        elif brief:
            payload['description'] = WEBSITE_BRIEF + VISITOR_MESSAGE + change.notes
        elif website_request(payload):
            raise HTTPException(422, 'Use Website requests to create a website brief.')
        if str(current.get('lastName') or '').startswith('Synthetic JARVIS '):
            payload.pop('lastName', None)
    if kind == 'meetings':
        begin = change.date_start or current.get('dateStart')
        end = change.date_end or current.get('dateEnd')
        try:
            if not begin or not end or datetime.fromisoformat(begin) >= datetime.fromisoformat(end):
                raise ValueError()
        except ValueError:
            raise HTTPException(422, 'Use UTC meeting times with a start before the end.') from None
        payload.update(dateStart=begin, dateEnd=end)
        if not current:
            payload.update(status='Planned', assignedUserId=call(profile, 'GET', 'App/user')['user']['id'])
    if prefix:
        payload['description'] = json.dumps({'notes': change.notes, 'amount': change.amount}, ensure_ascii=False)
        if not current:
            payload.update(status='Not Started', assignedUserId=call(profile, 'GET', 'App/user')['user']['id'])
    path = entity + '/' + change.id if current else entity
    result = call(profile, 'PUT' if current else 'POST', path, payload)
    return project(kind, lookup(profile, entity, result['id']))


def checked_logo(value):
    if not value:
        return ''
    try:
        raw = base64.b64decode(value, validate=True)
        if not raw.startswith(b'\x89PNG\r\n\x1a\n') or len(raw) < 33 or raw[12:16] != b'IHDR':
            raise ValueError()
        if any(not 1 <= int.from_bytes(raw[offset:offset + 4], 'big') <= 512 for offset in (16, 20)):
            raise ValueError()
        return base64.b64encode(raw).decode('ascii')
    except (ValueError, binascii.Error):
        raise HTTPException(422, 'Choose a PNG logo up to 512 × 512 and 48 KB.') from None
