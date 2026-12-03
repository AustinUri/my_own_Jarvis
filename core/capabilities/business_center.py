"""Local EspoCRM adapter for Website Factory and synthetic WhatsApp leads."""

from datetime import datetime, timedelta, timezone
import json
import re
import secrets
import subprocess
import threading
from urllib.parse import urlencode

from .lead_simulation import handle_event, signature
from .reel_factory import read, write


CONTAINER = 'jarvis-espocrm-local-app-1'
TRANSPORT = r'''
$r = json_decode(stream_get_contents(STDIN), true, 8, JSON_THROW_ON_ERROR);
$c = curl_init('http://127.0.0.1/api/v1/' . $r['path']);
$body = '';
curl_setopt_array($c, [CURLOPT_CUSTOMREQUEST => $r['method'], CURLOPT_HTTPHEADER => $r['headers'],
    CURLOPT_FOLLOWLOCATION => false, CURLOPT_TIMEOUT => 10, CURLOPT_PROXY => '',
    CURLOPT_WRITEFUNCTION => function ($c, $chunk) use (&$body) {
        if (strlen($body) + strlen($chunk) > 512000) return 0;
        $body .= $chunk; return strlen($chunk);
    }]);
if ($r['body'] !== null) curl_setopt($c, CURLOPT_POSTFIELDS, json_encode($r['body']));
if (!curl_exec($c)) exit(2);
echo curl_getinfo($c, CURLINFO_RESPONSE_CODE), "\n", $body;
'''
TENANTS = ('alpha', 'beta')
RECORD = r'[A-Za-z0-9]{12,28}'
RUN = r'\d{8}-\d{6}-[a-f0-9]{8}'
STAMP = r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z'
WEB_CONTACT = re.compile(rf'^Website Factory contact ({RUN})\n')
WEBSITE_SOURCE = 'Web Site'
OP_LOCK = threading.Lock()


class CRMError(RuntimeError):
    def __init__(self, status):
        self.status = status
        super().__init__(f'Local EspoCRM returned HTTP {status}. Check the test account scope and CRM availability.')


def request(method, path, key, body=None, *, authorization=None, distinct_inquiry=False):
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9/]*(?:\?[A-Za-z0-9%+&=._-]+)?', path):
        raise ValueError('Invalid local EspoCRM path.')
    headers = ['Accept: application/json', 'Content-Type: application/json']
    if key:
        headers.append('X-Api-Key: ' + key)
    if authorization:
        headers.append('Authorization: ' + authorization)
    if distinct_inquiry and (method, path) == ('POST', 'Lead'):
        headers.append('X-Skip-Duplicate-Check: true')
    wire = json.dumps({'method': method, 'path': path, 'headers': headers, 'body': body}).encode()
    try:
        proc = subprocess.run(['docker', 'exec', '-i', CONTAINER, 'php', '-r', TRANSPORT], input=wire,
                              capture_output=True, timeout=15, check=False)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError('The isolated EspoCRM container is unavailable.') from None
    status, _, raw = proc.stdout.partition(b'\n')
    if proc.returncode or not status.isdigit():
        raise RuntimeError('The isolated EspoCRM request did not complete.')
    if not 200 <= int(status) < 300:
        raise CRMError(int(status))
    return json.loads(raw) if raw else {}


def _profile(root, tenant):
    file = root / 'var/business-crm/profiles.json'
    if tenant not in TENANTS or file.resolve() != file or not file.is_file() or file.stat().st_size > 5000:
        raise ValueError('Configure the isolated Business Center API profiles before proceeding.')
    value = read(file).get(tenant, {})
    if not re.fullmatch(RECORD, str(value.get('team', ''))) or not re.fullmatch(r'[A-Za-z0-9+/=_-]{20,128}', str(value.get('api_key', ''))):
        raise ValueError('The selected Business Center profile is incomplete.')
    return value


def _query(entity, *filters):
    fields = {'maxSize': 40, 'orderBy': 'createdAt', 'order': 'desc'}
    for index, (kind, name, value) in enumerate(filters):
        fields.update({f'where[{index}][type]': kind, f'where[{index}][attribute]': name, f'where[{index}][value]': value})
    return entity + '?' + urlencode(fields)


def _lead_name(tenant, ident):
    return f'Synthetic JARVIS {tenant} {ident}'


def _member(row, profile):
    if profile['team'] not in row.get('teamsIds', []):
        raise ValueError('The CRM record is outside this local business profile.')
    return row


def _find(crm, entity, *filters):
    rows = crm('GET', _query(entity, *filters))['list']
    if len(rows) > 1:
        raise ValueError('The CRM has conflicting records for the same synthetic workflow key.')
    return rows[0] if rows else None


def _website(root, ident):
    from .orchestration import _run_dir, artifact

    trace = read(_run_dir(root, ident) / 'trace.json')
    if trace.get('workflow') != 'website-factory' or trace.get('status') != 'passed':
        raise ValueError('Select a passed Website Factory run.')
    artifact(root, ident, 'site', 'index.html')
    return trace


def _intake(root, tenant, ident, crm, profile):
    _website(root, ident)
    key = secrets.token_bytes(32)
    body = json.dumps({'id': f'synthetic-{ident}', 'kind': 'inquiry', 'consent': True}).encode()
    if handle_event(body, signature(body, key), key, set())[0] != 'planned-for-review':
        raise ValueError('Synthetic intake did not pass the consent and signature check.')
    name = _lead_name(tenant, ident)
    found = _find(crm, 'Lead', ('equals', 'lastName', name))
    if found:
        return _member(crm('GET', 'Lead/' + found['id']), profile), True
    row = crm('POST', 'Lead', {'lastName': name, 'status': 'New', 'teamsIds': [profile['team']],
               'description': f'Synthetic WhatsApp inquiry attached to Website Factory run {ident}. No outbound message.'})
    return _member(crm('GET', 'Lead/' + row['id']), profile), False


def _load_lead(crm, tenant, profile, ident):
    row = _member(crm('GET', 'Lead/' + ident), profile)
    if not (_contact_run(row) or re.fullmatch(re.escape(f'Synthetic JARVIS {tenant} ') + RUN, row.get('lastName', ''))):
        raise ValueError('Only website inquiries and synthetic Business Center records can be changed here.')
    return row


def _contact_run(row):
    match = WEB_CONTACT.match(row.get('description') or '')
    return match[1] if row.get('source') == WEBSITE_SOURCE and match else None


def _schedule(crm, profile, lead, kind, stamp):
    when = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
    if not datetime.now(timezone.utc) - timedelta(minutes=1) <= when <= datetime.now(timezone.utc) + timedelta(days=365):
        raise ValueError('Use a UTC time within the next year.')
    entity = 'Meeting' if kind == 'book' else 'Task'
    name = f'JARVIS {kind} {lead["id"]} {stamp}'
    existing = _find(crm, entity, ('equals', 'name', name), ('equals', 'parentId', lead['id']))
    if existing:
        return _member(crm('GET', entity + '/' + existing['id']), profile)
    operator = crm('GET', 'App/user')['user']['id']
    row = {'name': name, 'parentType': 'Lead', 'parentId': lead['id'], 'teamsIds': [profile['team']],
           'assignedUserId': operator,
           'dateStart': when.strftime('%Y-%m-%d %H:%M:%S'),
           'dateEnd': (when + timedelta(minutes=30)).strftime('%Y-%m-%d %H:%M:%S'),
           'status': 'Planned' if kind == 'book' else 'Not Started'}
    created = crm('POST', entity, row)
    return _member(crm('GET', entity + '/' + created['id']), profile)


def _business_name(root, ident):
    from .orchestration import _run_dir
    from .verified_facts import BusinessFacts, strict_json

    try:
        job = _run_dir(root, ident)
        trace = read(job / 'trace.json')
        path = (root / trace['facts']).resolve()
        if (trace['workflow'] != 'website-factory' or trace['status'] != 'passed'
                or not path.is_relative_to(job) or path.stat().st_size > 32_000):
            return None
        return BusinessFacts.parse(strict_json(path.read_text(encoding='utf-8'))).render_data()['name']
    except (KeyError, OSError, TypeError, ValueError):
        return None


def _quote(row):
    line = (row.get('description') or '').split('\n', 3)
    if len(line) < 3 or not line[2].startswith('Quote request: '):
        return None
    try:
        quote = json.loads(line[2].removeprefix('Quote request: '))
        if (quote['type'] not in ('CUSTOM', 'catalog') or quote['currency'] not in ('ILS', 'USD', 'EUR')
                or quote['infrastructure'] not in ('client-owned', 'managed')
                or any(type(quote[key]) is not int or not 0 <= quote[key] <= 20_000_000
                       for key in ('listed_one_time', 'listed_monthly'))):
            return None
        return {key: quote[key] for key in ('type', 'currency', 'listed_one_time', 'listed_monthly', 'infrastructure')}
    except (KeyError, TypeError, ValueError):
        return None


def _view(root, crm, tenant, profile):
    prefix = f'Synthetic JARVIS {tenant} '
    recent = crm('GET', _query('Lead', ('startsWith', 'lastName', prefix)))['list']
    leads = []
    for row in recent:
        name = row.get('lastName', '')
        if not name.startswith(prefix) or not re.fullmatch(RUN, name[len(prefix):]):
            continue
        leads.append({'id': row['id'], 'website_run': name[len(prefix):], 'status': row.get('status')})
    for row in crm('GET', _query('Lead', ('equals', 'source', WEBSITE_SOURCE)))['list']:
        if ident := _contact_run(row):
            lead = {'id': row['id'], 'website_run': ident, 'status': row.get('status'), 'source': 'website'}
            if quote := _quote(row):
                lead['quote'] = quote
            leads.append(lead)
    names = {ident: _business_name(root, ident) for ident in {lead['website_run'] for lead in leads}}
    for lead in leads:
        if name := names[lead['website_run']]:
            lead['business_name'] = name
    ids = {lead['id'] for lead in leads}
    events = []
    for entity, kind in (('Meeting', 'booking'), ('Task', 'follow-up')):
        for row in crm('GET', _query(entity))['list']:
            if row.get('parentId') in ids and row.get('parentType') == 'Lead' and row.get('name', '').startswith('JARVIS '):
                events.append({'lead': row['parentId'], 'id': row['id'], 'kind': kind,
                               'utc': row.get('dateStart'), 'status': row.get('status')})
    return {'tenant': tenant, 'profiles': list(TENANTS), 'leads': leads, 'events': events, 'transport': 'none'}


def run(root, job, text):
    text = text.strip()
    command_patterns = (
        ('view', r'open business center for (alpha|beta)'),
        ('intake', rf'create synthetic business lead for website run ({RUN}) in (alpha|beta)'),
        ('track', rf'track business lead ({RECORD}) in (alpha|beta) as (new|contacted)'),
        ('book', rf'book business lead ({RECORD}) in (alpha|beta) at ({STAMP})'),
        ('follow-up', rf'plan business follow-up for lead ({RECORD}) in (alpha|beta) at ({STAMP})'),
    )
    operation, match = next(((op, found) for op, pattern in command_patterns
                             if (found := re.fullmatch(pattern, text, re.I))), ('', None))
    if not match:
        raise ValueError('Use a Business Center action with the local profile and exact run, record or UTC time.')
    tenant = match[1 if operation == 'view' else 2].lower()
    profile = _profile(root, tenant)

    def crm(method, path, data=None):
        return request(method, path, profile['api_key'], data)

    changed, replay = None, False
    with OP_LOCK:
        if operation == 'intake':
            changed, replay = _intake(root, tenant, match[1].lower(), crm, profile)
        elif operation in ('track', 'book', 'follow-up'):
            lead = _load_lead(crm, tenant, profile, match[1])
            if operation == 'track':
                status = 'New' if match[3].lower() == 'new' else 'In Process'
                crm('PUT', 'Lead/' + lead['id'], {'status': status})
                changed = _load_lead(crm, tenant, profile, lead['id'])
            else:
                changed = _schedule(crm, profile, lead, operation, match[3].upper())
        board = _view(root, crm, tenant, profile)
    return write(job / 'business-center.json', {**board, 'operation': operation, 'record_id': (changed or {}).get('id'),
                  'duplicate_suppressed': replay, 'synthetic': not (changed and _contact_run(changed)),
                  'delivery_verified': False})
