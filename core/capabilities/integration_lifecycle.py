"""Track reviewed integrations and trace usage separately from harvested instructions."""

from functools import lru_cache
import json
import re
from urllib.parse import parse_qs, urlsplit


STAGES = ('received', 'reviewed', 'approved', 'integrated', 'registered', 'runtime-tested', 'verified', 'rejected')
KINDS = {'instruction', 'concept', 'executable', 'candidate', 'planned'}
RUN = re.compile(r'\d{8}-\d{6}-[a-f0-9]{8}')


@lru_cache(maxsize=96)
def _json(path, _mtime):
    return json.loads(path.read_text(encoding='utf-8'))


def _read(path):
    return _json(path, path.stat().st_mtime_ns)


def _source(value):
    url = urlsplit(value)
    return value if url.scheme == 'https' and url.hostname and not url.username and not url.password else ''


def source_intake(root):
    """Return source records independently of the callable capability count."""
    path = root / 'skills/integration-sources.json'
    if not path.is_file():
        return {}
    data = _read(path)
    seen_urls, seen_ids = set(), set()
    for row in data['sources']:
        url, ident = row['url'], row['id']
        if (url == '' and row.get('access') == 'blocked'
                and row.get('visibility') == 'private-link-withheld'):
            if ident in seen_ids:
                raise ValueError('Invalid or duplicate source intake entry.')
            seen_ids.add(ident)
            continue
        split = urlsplit(url)
        query = parse_qs(split.query)
        if (not _source(url) or ident in seen_ids or url in seen_urls or split.fragment
                or (split.query and (split.hostname != 'www.youtube.com' or set(query) != {'v'}
                                     or not re.fullmatch(r'[\w-]{11}', query['v'][0], re.ASCII)))
                or row['access'] not in {'blocked', 'pending', 'prior-review', 'reviewed'}):
            raise ValueError('Invalid or duplicate source intake entry.')
        seen_urls.add(url)
        seen_ids.add(ident)
    return {'sources': data['sources'], 'blocked': sum(row['access'] == 'blocked' for row in data['sources']),
            'requirements': sum(len(group['requirements']) for group in data['growth_groups'].values()),
            'named_count': len(data['named_sources_without_urls'])}


def load_rows(root):
    manifest = _read(root / 'skills/integration-lifecycle.json')
    lock = _read(root / 'skills/harvest-lock.json')
    upstream = {row['id']: 'https://github.com/' + row['repo']
                for row in lock['historical']['sources'] + lock['supplements']}
    rows = {}
    for row in manifest:
        ident, stages = row['id'], row['stages']
        if (ident in rows or row['kind'] not in KINDS or not set(stages) <= set(STAGES)
                or 'received' not in stages or ('verified' in stages and (
                    row['kind'] != 'executable' or not row.get('evidence')
                    or not {'approved', 'integrated', 'registered', 'runtime-tested'} <= set(stages)
                    or 'rejected' in stages))):
            raise ValueError(f'Invalid lifecycle declaration for {ident}')
        if row.get('evidence') and not RUN.fullmatch(row['evidence']):
            raise ValueError(f'Invalid evidence run for {ident}')
        rows[ident] = {**row, 'source': _source(row.get('source', upstream.get(ident, '')))}
    for ident, source in upstream.items():
        rows.setdefault(ident, {'id': ident, 'name': ident, 'kind': 'instruction', 'stages': ['received'],
                                'source': _source(source), 'priority': 4, 'capability': 'Pinned upstream instructions',
                                'dependencies': 'Skill harvest manifest',
                                'missing': 'No JARVIS integration or runtime proof recorded'})
    return sorted(rows.values(), key=lambda row: (row['priority'], row['name'].casefold()))


def _evidence(root, row):
    ident = row.get('evidence')
    if not ident:
        return 'none'
    path = root / 'var/skill-runs' / ident / 'trace.json'
    try:
        if path.resolve() != path or not path.is_file():
            return 'recorded; local trace unavailable'
        trace = _read(path)
        if trace.get('id') != ident or (row.get('workflow') and trace.get('workflow') != row['workflow']):
            return 'trace mismatch'
        if 'verified' in row['stages'] and trace.get('status') != 'passed':
            return 'trace mismatch'
        if 'verified' in row['stages']:
            output = (root / trace.get('output', '')).resolve()
            if not output.is_relative_to(root) or not output.is_file():
                return 'recorded; local deliverable unavailable'
        if row.get('adapter') and not any(step.get('adapter') == row['adapter'] and step.get('status') == 'passed'
                                         for step in trace.get('steps', ())):
            return 'trace mismatch'
    except (ValueError, OSError, TypeError, AttributeError):
        return 'trace unreadable'
    return 'local trace available'


def activity(root, runs):
    rows = []
    mode_names = {'runtime': 'runtime', 'instruction': 'instruction', 'reviewed method reference': 'method'}
    for row in load_rows(root):
        key = row.get('trace_id', row['id'])
        usage = dict.fromkeys(('workflow', 'runtime', 'instruction', 'method'), 0)
        for run in runs:
            if row.get('workflow') == run.get('workflow'):
                usage['workflow'] += 1
            modes = set()
            for step in run.get('steps', ()):
                if step.get('status') != 'passed':
                    continue
                if row.get('adapter') and row['adapter'] == step.get('adapter'):
                    modes.add('runtime')
                for skill in step.get('skills', ()):
                    ident = skill.get('id', '')
                    if ident == key or ident.partition('/')[0] == key:
                        modes.add(mode_names.get(skill.get('mode')))
            for mode in modes & usage.keys():
                usage[mode] += 1
        state = _evidence(root, row)
        stages = [stage for stage in row['stages'] if stage != 'verified' or state == 'local trace available']
        rows.append({**row, 'stages': stages, 'recorded_verified': 'verified' in row['stages'],
                     'evidence_state': state, 'usage': usage})
    return {'rows': rows, 'usage_window': len(runs), 'stages': STAGES,
            'verified_runtime': sum('verified' in row['stages'] for row in rows)}
