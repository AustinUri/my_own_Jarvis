"""Exercise the lead decision path with synthetic events and no external transport."""

import hashlib
import hmac
import json
import re
import secrets

from .reel_factory import write


def signature(body, key):
    return 'sha256=' + hmac.new(key, body, hashlib.sha256).hexdigest()


def handle_event(body, signed, key, seen):
    if (len(body) > 4096 or not re.fullmatch(r'sha256=[a-f0-9]{64}', signed)
            or not hmac.compare_digest(signature(body, key), signed)):
        return 'invalid-signature-or-size', []
    try:
        event = json.loads(body)
    except (ValueError, UnicodeError):
        return 'invalid-event', []
    if (not isinstance(event, dict) or set(event) != {'id', 'kind', 'consent'}
            or not isinstance(event['id'], str) or not re.fullmatch(r'synthetic-[a-z0-9-]{1,40}', event['id'])
            or event['kind'] not in ('inquiry', 'follow-up', 'booking', 'handoff')
            or type(event['consent']) is not bool):
        return 'invalid-event', []
    ident = event['id']
    if ident in seen:
        return 'duplicate', []
    seen.add(ident)
    if not event['consent']:
        return 'held-for-consent', []
    actions = {
        'inquiry': ['first-response-draft'], 'follow-up': ['follow-up-draft'],
        'booking': ['booking-proposal', 'human-handoff'], 'handoff': ['human-handoff'],
    }
    return 'planned-for-review', actions[event['kind']]


def demo(job):
    key = secrets.token_bytes(32)
    cases = (
        ('inquiry', 'synthetic-new', 'inquiry', True, False, 'planned-for-review', ['first-response-draft']),
        ('replayed inquiry', 'synthetic-new', 'inquiry', True, False, 'duplicate', []),
        ('altered payload', 'synthetic-altered', 'inquiry', True, True, 'invalid-signature-or-size', []),
        ('missing consent', 'synthetic-held', 'inquiry', False, False, 'held-for-consent', []),
        ('follow-up', 'synthetic-follow', 'follow-up', True, False, 'planned-for-review', ['follow-up-draft']),
        ('booking', 'synthetic-booking', 'booking', True, False, 'planned-for-review', ['booking-proposal', 'human-handoff']),
        ('owner escalation', 'synthetic-escalate', 'handoff', True, False, 'planned-for-review', ['human-handoff']),
    )
    seen, checks = set(), []
    for name, ident, kind, consent, altered, expected, expected_actions in cases:
        body = json.dumps({'id': ident, 'kind': kind, 'consent': consent}, separators=(',', ':')).encode()
        signed = signature(body, key)
        status, actions = handle_event(body + (b' ' if altered else b''), signed, key, seen)
        checks.append({'case': name, 'expected': {'outcome': expected, 'actions': expected_actions},
                       'actual': {'outcome': status, 'actions': actions},
                       'status': 'pass' if (status, actions) == (expected, expected_actions) else 'fail'})
    report = write(job / 'lead-simulation.json', {'scope': 'in-memory synthetic lead simulation', 'synthetic': True,
                  'external_transport': False, 'delivery_verified': False, 'checks': checks,
                  'missing': ['Meta transport and real consent records', 'CRM persistence', 'Calendar availability and delivery']})
    if any(row['status'] == 'fail' for row in checks):
        raise ValueError('The synthetic lead simulation failed. See lead-simulation.json in the run folder.')
    return report
