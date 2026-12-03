"""Opt-in, loopback contact forms for passed Website Factory previews."""

from collections import defaultdict, deque
from contextlib import closing
from datetime import datetime, timezone
import hashlib
from html import escape
import json
import re
import sqlite3
import time
import unicodedata
from urllib.parse import parse_qs

from . import business_center as crm


MAX_BODY = 4096
RATE_WINDOW = 60
RATE_PER_SITE = 5
RATE_GLOBAL = 12
INFRASTRUCTURE = {'client-owned': ('Client-owned accounts', 'חשבונות בבעלות הלקוח'),
                  'managed': ('Provider-managed accounts', 'חשבונות בניהול הספק')}
FIELDS = {'name', 'email', 'message', 'consent', 'service', 'infrastructure', 'language'}
EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
MODULE_ID = re.compile(r'[a-z][a-z0-9-]{0,31}')
RUN_ID = re.compile(crm.RUN)


class RateLimit:
    def __init__(self):
        self.global_attempts = deque()
        self.by_site = defaultdict(deque)

    def allow(self, site):
        now = time.monotonic()
        for attempts in [self.global_attempts, *self.by_site.values()]:
            while attempts and attempts[0] <= now - RATE_WINDOW:
                attempts.popleft()
        self.by_site = defaultdict(deque, {key: attempts for key, attempts in self.by_site.items() if attempts})
        if len(self.global_attempts) >= RATE_GLOBAL or len(self.by_site[site]) >= RATE_PER_SITE:
            return False
        self.global_attempts.append(now)
        self.by_site[site].append(now)
        return True


def require_synthetic_address(root, trace, email):
    facts = (root / trace.get('facts', '')).resolve()
    if not (facts.is_relative_to(root / 'var/skill-runs') or
            facts.is_relative_to(root / 'skills/website-factory/examples')) or not facts.is_file():
        raise ValueError('The website intake facts are unavailable.')
    try:
        record = json.loads(facts.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise ValueError('The website intake facts are invalid.') from error
    if not isinstance(record, dict):
        raise ValueError('The website intake facts are invalid.')
    if record.get('fictional') and not email.lower().endswith('.test'):
        raise ValueError('Use a synthetic email address ending in .test for this fictional preview.')


def load(root, ident):
    path = root / 'var/business-crm/websites.json'
    if not RUN_ID.fullmatch(ident) or not path.is_file():
        return None
    if path.resolve() != path or path.stat().st_size > 100_000:
        raise ValueError('Invalid local website intake settings.')
    settings = json.loads(path.read_text(encoding='utf-8'))
    site = settings['sites'].get(ident)
    if site is None:
        return None
    modules = settings['catalog']
    if site['tenant'] not in crm.TENANTS or settings['currency'] not in ('ILS', 'USD', 'EUR'):
        raise ValueError('Invalid local website intake settings.')
    if not 1 <= len(modules) <= 20:
        raise ValueError('Configure between one and twenty catalog modules.')
    for key, module in modules.items():
        if (not MODULE_ID.fullmatch(key) or
                any(not isinstance(module[lang], str) or not 1 <= len(module[lang]) <= 80 for lang in ('en', 'he')) or
                any(type(module[fee]) is not int or not 0 <= module[fee] <= 1_000_000
                    for fee in ('one_time', 'monthly'))):
            raise ValueError('Invalid local service catalog module.')
    offered = site['modules']
    if (not isinstance(offered, list) or not offered or any(key not in modules for key in offered)
            or len(set(offered)) != len(offered)):
        raise ValueError('Invalid local website offer list.')
    return site['tenant'], settings['currency'], {key: modules[key] for key in offered}


def parse(body, modules):
    try:
        if re.search(rb'%(?![0-9a-fA-F]{2})', body):
            raise ValueError()
        form = parse_qs(body.decode('ascii'), keep_blank_values=True, strict_parsing=True,
                       max_num_fields=27, encoding='utf-8', errors='strict')
    except ValueError:
        raise ValueError('Invalid form encoding.') from None
    if form.keys() - FIELDS or any(len(values) != 1 for key, values in form.items() if key != 'service'):
        raise ValueError('Invalid form fields.')
    values = {key: values[0].strip() for key, values in form.items() if key != 'service'}
    for key, minimum, maximum in (('name', 2, 80), ('message', 5, 1000)):
        value = unicodedata.normalize('NFC', values.get(key, '')).replace('\r\n', '\n')
        if not minimum <= len(value) <= maximum or any(
                unicodedata.category(char).startswith('C') and not (key == 'message' and char == '\n')
                for char in value):
            raise ValueError('Enter a valid name and message.')
        values[key] = value
    email = values.get('email', '')
    if (len(email) > 150 or not EMAIL.fullmatch(email) or '..' in email or
            email.split('@')[0].startswith('.') or email.split('@')[0].endswith('.') or
            any(part.startswith('-') or part.endswith('-') for part in email.split('@')[1].split('.'))):
        raise ValueError('Enter a valid email address.')
    services = form.get('service', [])
    if (values.get('consent') != 'yes' or values.get('infrastructure') not in INFRASTRUCTURE or
            values.get('language') not in ('he', 'en') or not services or len(set(services)) != len(services) or
            set(services) - modules.keys() - {'CUSTOM'}):
        raise ValueError('Select services and infrastructure and agree to contact.')
    return {**values, 'service': services}


def submit(root, ident, config, form):
    tenant, currency, modules = config
    profile = crm._profile(root, tenant)
    selections = [modules[key] for key in form['service'] if key != 'CUSTOM']
    one_time = sum(module['one_time'] for module in selections)
    monthly = sum(module['monthly'] for module in selections)
    quote = {'type': 'CUSTOM' if 'CUSTOM' in form['service'] else 'catalog', 'currency': currency,
             'listed_one_time': one_time, 'listed_monthly': monthly, 'infrastructure': form['infrastructure'],
             'modules': [{'id': key, **modules[key]} for key in form['service'] if key != 'CUSTOM']}
    fingerprint = hashlib.sha256(json.dumps(
        {**form, 'email': form['email'].lower(), 'service': sorted(form['service'])},
        sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    marker = f'Website Factory contact {ident}\nInquiry fingerprint: {fingerprint}\n'
    description = (f'{marker}Consent recorded UTC: {datetime.now(timezone.utc).isoformat()}\n'
                   f'Quote request: {json.dumps(quote, ensure_ascii=False)}\n\nVisitor message:\n'
                   + form['message'])
    def request(method, path, body=None, **options):
        return crm.request(method, path, profile['api_key'], body, **options)

    with crm.OP_LOCK:
        record = crm._find(request, 'Lead', ('startsWith', 'description', marker.rstrip('\n')))
        reused = record is not None
        if not reused:
            record = request('POST', 'Lead', {
                'lastName': form['name'], 'emailAddress': form['email'], 'status': 'New', 'source': crm.WEBSITE_SOURCE,
                'teamsIds': [profile['team']], 'description': description,
            }, distinct_inquiry=True)
        record_id = record.get('id', '')
        if not re.fullmatch(crm.RECORD, record_id):
            raise RuntimeError('EspoCRM did not return a lead ID.')
        verified = crm._member(request('GET', 'Lead/' + record_id), profile)
        if not verified.get('description', '').startswith(marker):
            raise RuntimeError('EspoCRM did not confirm this inquiry.')
        audit_path = root / 'var/business-crm/website-events.sqlite3'
        if audit_path.resolve() != audit_path:
            raise RuntimeError('The local event store path is invalid.')
        with closing(sqlite3.connect(audit_path)) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS confirmed_inquiries (
                tenant TEXT NOT NULL, site TEXT NOT NULL, lead_id TEXT NOT NULL, confirmed_at TEXT NOT NULL,
                PRIMARY KEY (tenant, site, lead_id))''')
            db.execute('INSERT OR IGNORE INTO confirmed_inquiries VALUES (?, ?, ?, ?)',
                       (tenant, ident, record_id, datetime.now(timezone.utc).isoformat()))
        return reused


def form_html(ident, config, he):
    _, currency, modules = config
    language = 'he' if he else 'en'
    name, email, message, services, ownership, consent, send, heading, note = (
        ('שם', 'אימייל', 'הודעה', 'שירותים', 'בעלות על התשתית', 'אני מסכים שיחזרו אליי בנוגע לפנייה.',
         'שליחת פנייה', 'טופס יצירת קשר', 'תצוגה מקומית. מחירי הקטלוג להמחשה בלבד.')
        if he else ('Name', 'Email', 'Message', 'Services', 'Infrastructure ownership',
                    'I agree to be contacted about this request.', 'Send inquiry', 'Contact form',
                    'Local preview. Catalog prices are illustrative.')
    )
    options = ''.join(
        f'<label><input type="checkbox" name="service" value="{key}"> {escape(module[language])}'
        f' — {module["one_time"]} {currency} {"חד־פעמי" if he else "one-time"}, '
        f'{module["monthly"]} {currency} {"לחודש" if he else "per month"}</label><br>'
        for key, module in modules.items()
    )
    ownership_options = ''.join(f'<option value="{key}">{labels[he]}</option>' for key, labels in INFRASTRUCTURE.items())
    custom = 'הצעת מחיר מותאמת' if he else 'Custom quote, reviewed manually'
    return (
        f'<section id="website-inquiry" class="content-band"><h2>{heading}</h2><p>{note}</p>'
        f'<form method="post" action="/website-inquiry/{ident}">'
        f'<input type="hidden" name="language" value="{language}">'
        f'<p><label>{name} <input name="name" required minlength="2" maxlength="80" autocomplete="name"></label></p>'
        f'<p><label>{email} <input name="email" type="email" required maxlength="150" autocomplete="email"></label></p>'
        f'<p><label>{message}<br><textarea name="message" required minlength="5" maxlength="1000"></textarea></label></p>'
        f'<fieldset><legend>{services}</legend>{options}'
        f'<label><input type="checkbox" name="service" value="CUSTOM"> {custom}</label></fieldset>'
        f'<p><label>{ownership} <select name="infrastructure" required>{ownership_options}</select></label></p>'
        f'<p><label><input name="consent" type="checkbox" value="yes" required> {consent}</label></p>'
        f'<button type="submit">{send}</button></form></section>'
    )


def preview(path, ident, config):
    page = path.read_text(encoding='utf-8')
    if '</main>' not in page or 'name="referrer" content="no-referrer"' not in page:
        return None
    he = bool(re.search(r'<html\b[^>]*\blang="he"', page))
    return (page.replace('</main>', form_html(ident, config, he) + '</main>', 1)
            .replace("form-action 'none'", "form-action 'self'", 1)
            .replace('name="referrer" content="no-referrer"', 'name="referrer" content="same-origin"', 1))
