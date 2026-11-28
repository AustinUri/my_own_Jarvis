"""Collect permitted public demand signals for a private, original media brief."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
from pathlib import Path
import re
import threading
import time
from unicodedata import combining, normalize
from urllib.parse import quote
from uuid import uuid4
from xml.etree import ElementTree

from .image_factory import _read
from . import social_trends


ROOT = Path(__file__).resolve().parents[2]
PROFILE_FILE = ROOT / 'skills/viral-trend-intelligence/profiles.json'
WIKI = 'https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia.org/all-access/user/'
GOOGLE = 'https://trends.google.com/trending/rss?geo='
LOCK = threading.Lock()
REPORT_VERSION = 2
TARGETS = {
    'video-factory': (('youtube', 'instagram', 'tiktok'), 'children and families', 'music'),
    'reel': (('instagram', 'tiktok', 'youtube'), 'short-form viewers of the selected niche', 'music'),
    'anime-edit': (('tiktok', 'instagram', 'youtube'), 'anime edit fans', 'anime'),
    'music': (('tiktok', 'youtube', 'instagram'), 'listeners of the selected music genre', 'music'),
}


def profile_name(request, workflow=None):
    match = re.search(r'\btrend profile ([a-z0-9-]+)\b', request, re.I)
    if match:
        return match[1].lower()
    if workflow != 'music' and re.search(r'\b(?:pok[eé]mon|dragon ball|naruto|anime)\b', request, re.I):
        return 'anime'
    return TARGETS.get(workflow, TARGETS['reel'])[2]


def requested_references(request):
    output = []
    for url in re.findall(r'https://[^\s<>\"]{1,200}', request):
        for platform in social_trends.PLATFORMS:
            try:
                item = (platform, social_trends.post_url(platform, url.rstrip('.,;!)')))
            except ValueError:
                continue
            if item not in output:
                output.append(item)
    return tuple(output[:8])


def _niche_matches(title, topics):
    def fold(value):
        return ''.join(c for c in normalize('NFKD', value.casefold()) if not combining(c))

    text = fold(title)
    return [{'topic': item['article'], 'terms': hits} for item in topics
            if (hits := [term for term in (item['article'], *item.get('aliases', []))
                         if re.search(r'(?<!\w)' + re.escape(fold(term)) + r'(?!\w)', text)])]


def _wikimedia(topic, newest, stamp):
    article = quote(topic['article'].replace(' ', '_'), safe='')
    url = f'{WIKI}{article}/daily/{newest - timedelta(days=31):%Y%m%d}00/{newest:%Y%m%d}00'
    payload = json.loads(_read(url, maximum=180_000))
    buckets = {}
    for item in payload['items']:
        day = datetime.strptime(item['timestamp'], '%Y%m%d00').date()
        count = item['views']
        if type(count) is int and count >= 0 and day <= newest:
            buckets[day] = count
    if not buckets:
        raise ValueError('Wikimedia returned no complete UTC daily buckets.')
    through = max(buckets)
    def window(days, offset=0):
        dates = [through - timedelta(days=offset+i) for i in range(days)]
        return sum(buckets[day] for day in dates) if all(day in buckets for day in dates) else None
    week, previous = window(7), window(7, 7)
    growth = round((week / previous - 1) * 100, 2) if week is not None and previous else None
    return {'topic': topic['article'], 'creative_angle': topic['creative_angle'], 'source': url,
            'observed_at': stamp, 'through_utc_day': through.isoformat(), 'unit': 'Wikipedia article views',
            'whole_utc_day': window(1), 'days_7': week, 'days_30': window(30),
            'week_over_week_pct': growth, 'confidence': 'direct measurement of article traffic',
            'daily': {day.isoformat(): count for day, count in sorted(buckets.items())}}


def _google(region, topics, now):
    url = GOOGLE + region
    raw = _read(url, maximum=500_000)
    if re.search(rb'<!\s*(?:DOCTYPE|ENTITY)', raw, re.I):
        raise ValueError('Unsupported RSS declaration.')
    keys = [item['article'].casefold() for item in topics]
    output = []
    for item in ElementTree.fromstring(raw).findall('./channel/item')[:100]:
        title = (item.findtext('title') or '').strip()
        if not any(re.search(r'(?<!\w)' + re.escape(key) + r'(?!\w)', title.casefold()) for key in keys):
            continue
        try:
            published = parsedate_to_datetime(item.findtext('pubDate', '')).astimezone(timezone.utc)
        except (ValueError, TypeError):
            continue
        if not timedelta() <= now - published <= timedelta(days=7):
            continue
        traffic = next((child.text for child in item if child.tag.endswith('}approx_traffic')), None)
        output.append({'title': title[:150], 'event_at': published.isoformat(), 'source': url,
                       'approx_search_traffic': traffic if re.fullmatch(r'[0-9,]+\+?', traffic or '') else None})
    return output


def _store(path, data):
    temporary = path.with_suffix(f'.{uuid4().hex}.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


def references(*ids):
    """Record the checked-in upstream instruction pins used by the local adapter."""
    from .activator import PACKS, catalog

    lock = json.loads((ROOT / 'skills/harvest-lock.json').read_text(encoding='utf-8'))
    pins = {row['id']: row for row in lock['historical']['sources'] + lock['supplements']}
    references = []
    for ident in ids or ('viral-scout', 'last30days'):
        pin = pins[ident]
        for entry in catalog(ident):
            rel = entry['path'].removeprefix(ident + '/')
            path = (PACKS / entry['path']).resolve()
            if not path.is_relative_to(PACKS.resolve() / ident) or not path.is_file():
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest == pin['sha256'].get(rel):
                references.append({'id': ident, 'revision': pin['commit'], 'sha256': digest,
                                   'mode': 'reviewed method reference'})
    return references


def refresh(root, profile='music', *, force=False, public_references=()):
    root = root.resolve()
    dest = root / 'var/viral-trends'
    config = dest / 'profiles.json'
    if dest.resolve() != dest or config.resolve() != config:
        raise ValueError('Trend storage or profiles resolve outside their expected workspace paths.')
    source = config if config.is_file() else PROFILE_FILE
    if source.stat().st_size > 32_000:
        raise ValueError('Trend profile configuration exceeds 32 KB.')
    settings = json.loads(source.read_text(encoding='utf-8'))
    if not isinstance(settings, dict) or not re.fullmatch(r'[a-z0-9-]{1,36}', profile) or profile not in settings:
        raise ValueError('Unknown trend profile. Choose one from the Viral Trend Intelligence profile file.')
    selected = settings[profile]
    if not isinstance(selected, dict):
        raise ValueError('Each trend profile must be an object.')
    region, topics = selected.get('region', ''), selected.get('topics')
    if not isinstance(region, str) or not re.fullmatch('[A-Z]{2}', region) or not isinstance(topics, list) or not 1 <= len(topics) <= 8:
        raise ValueError('A profile requires a two-letter region and one to eight public topics.')
    for topic in topics:
        if not isinstance(topic, dict) or not all(isinstance(topic.get(k), str) and 1 <= len(topic[k]) <= 120
                   for k in ('article', 'creative_angle')):
            raise ValueError('Each topic requires a short article name and original creative angle.')
        aliases = topic.get('aliases', [])
        if not isinstance(aliases, list) or len(aliases) > 12 or not all(isinstance(term, str) and 1 <= len(term) <= 40 for term in aliases):
            raise ValueError('Topic aliases must be a list of up to twelve short terms.')
    version = hashlib.sha256(json.dumps(selected, sort_keys=True).encode()).hexdigest()
    with LOCK:
        dest.mkdir(parents=True, exist_ok=True)
        latest = dest / f'latest-{profile}.json'
        now = datetime.now(timezone.utc)
        topic_map = {item['article']: item for item in topics}
        posts = social_trends.load(root, profile, topic_map, now)
        social_digest = hashlib.sha256(repr(posts).encode()).hexdigest()
        if not force and not public_references and latest.is_file() and latest.resolve() == latest:
            saved = json.loads(latest.read_text(encoding='utf-8'))
            if (saved.get('version') == REPORT_VERSION and saved.get('profile_digest') == version
                    and saved.get('social_digest') == social_digest
                    and (saved.get('ranked') or saved.get('social_rankings'))
                    and timedelta() <= now - datetime.fromisoformat(saved['observed_at']) < timedelta(hours=6)):
                return saved
        stamp = now.isoformat()
        newest = now.date() - timedelta(days=1)
        rows, sounds = social_trends.measure(posts, now)
        sources = {platform: 'no authorized metrics' for platform in social_trends.PLATFORMS}
        sources['reddit'] = 'not connected'
        errors, wiki = [], []
        references_checked = []
        with ThreadPoolExecutor(max_workers=4) as pool:
            search = pool.submit(_google, region, topics, now)
            measures = [pool.submit(_wikimedia, topic, newest, stamp) for topic in topics]
            embeds = [pool.submit(social_trends.reference, platform, source, _read)
                      for platform, source in public_references]
            for topic, measure in zip(topics, measures):
                try:
                    row = measure.result()
                    if (newest - datetime.fromisoformat(row['through_utc_day']).date()).days <= 2:
                        wiki.append(row)
                    else:
                        errors.append(topic['article'])
                except (OSError, ValueError, KeyError, TypeError):
                    errors.append(topic['article'])
            try:
                google = search.result()
                sources['google_trends'] = 'read' if google else 'read; no exact profile matches'
            except (OSError, ValueError, ElementTree.ParseError):
                sources['google_trends'] = 'unavailable'
                google = []
            for (platform, source), embed in zip(public_references, embeds):
                try:
                    row = embed.result()
                except (OSError, ValueError, AttributeError):
                    row = {'platform': platform, 'source': source, 'verification': 'public metadata unavailable'}
                row['observed_at'] = stamp
                row['title_matches'] = _niche_matches(row.get('title', ''), topics)
                references_checked.append(row)
                sources[platform] = row['verification'] + '; no authorized metrics'
        for platform in social_trends.PLATFORMS:
            count = sum(row['platform'] == platform for row in rows)
            if count:
                sources[platform] = f'{count} posts with fresh authorized snapshots'
        sources['wikimedia'] = 'partial' if wiki and len(wiki) < len(topics) else 'read' if wiki else 'unavailable'
        wiki.sort(key=lambda row: (row['week_over_week_pct'] is not None,
                                  row['week_over_week_pct'] or 0, row['days_7'] or 0), reverse=True)
        groups = {}
        for row in rows:
            key = (row['platform'], row['dataset'], row['view_definition'])
            row['creative_angle'] = topic_map[row['topic']]['creative_angle']
            row['niche_relevance'] = 'matches an operator-labeled profile topic'
            if row['windows']['24h'] is not None:
                groups.setdefault(key, []).append(row)
        for group in groups.values():
            group.sort(key=lambda row: (-row['windows']['24h']['views_per_hour'], row['source']))
        rankings = [{'platform': k[0], 'dataset': k[1], 'view_definition': k[2], 'opportunities': group}
                    for k, group in sorted(groups.items())]
        report = {'version': REPORT_VERSION, 'profile': profile, 'profile_digest': version,
                  'social_digest': social_digest, 'observed_at': stamp, 'sources': sources,
                  'unavailable_articles': errors, 'google_matches': google, 'ranked': wiki,
                  'ranking': 'Measured 24-hour view velocity within each authorized dataset; public attention is secondary',
                  'public_references': references_checked, 'social_rankings': rankings, 'social_posts': rows,
                  'emerging_sounds': sounds,
                  'method_references': references(),
                  'publication_approved': False}
        _store(dest / f'{profile}-{now:%Y%m%d-%H%M%S-%f}.json', report)
        _store(latest, report)
        return report


def opportunity(report, workflow, request=''):
    platforms, audience, _ = TARGETS.get(workflow, TARGETS['video-factory'])
    if workflow == 'reel' and report.get('profile') == 'anime':
        audience = 'short-form anime fans'
    match = re.search(r'\btrend platform (youtube|instagram|tiktok)\b', request, re.I)
    if match:
        platforms = (match[1].lower(),)
    for platform in platforms:
        groups = [group for group in report.get('social_rankings', []) if group['platform'] == platform]
        for group in sorted(groups, key=lambda item: (-len(item['opportunities']), item['dataset'], item['view_definition'])):
            row = group['opportunities'][0]
            if row['windows']['24h']['views_added'] > 0:
                sounds = sum(sound['platform'] == platform and sound['dataset'] == row['dataset']
                             and sound['topic'] == row['topic'] for sound in report.get('emerging_sounds', []))
                return {'topic': row['topic'], 'creative_angle': row['creative_angle'], 'source': row['source'],
                        'basis': 'authorized social snapshot velocity', 'platform': platform, 'audience': audience,
                        'workflow': workflow, 'views_per_hour': row['windows']['24h']['views_per_hour'],
                        'emerging_sounds_in_sample': sounds, 'engagement': row['engagement_per_100_views'],
                        'creator_outlier': row['creator_outlier'], 'view_definition': row['view_definition']}
    if report['ranked']:
        topic = report['ranked'][0]
        return {'topic': topic['topic'], 'creative_angle': topic['creative_angle'], 'source': topic.get('source'),
                'basis': 'secondary article attention only', 'platform': None, 'audience': audience, 'workflow': workflow}
    return None


def creative_brief(request, report, workflow='video-factory'):
    selected = report.get('selected_opportunity') or opportunity(report, workflow, request)
    if not selected:
        raise ValueError('No measured social evidence or secondary attention is available. Refresh Viral Radar or add authorized snapshots.')
    structure = 'Open with a clear visual beat, build to a payoff.' if workflow in ('video-factory', 'reel', 'anime-edit') else ''
    if selected.get('emerging_sounds_in_sample'):
        structure += ' Use an original rhythmic motif.'
    return (f"Original direction: {selected['creative_angle']}. Audience: {selected['audience']}. "
            f"{structure} Use only original or approved assets.\n{request}")


def dashboard_summary(root):
    summaries = []
    for path in sorted((root / 'var/viral-trends').glob('latest-*.json'))[:12]:
        try:
            if path.resolve() != path:
                continue
            report = json.loads(path.read_text(encoding='utf-8'))
            workflow = 'anime-edit' if report['profile'] == 'anime' else 'reel'
            selected = opportunity(report, workflow)
            first = next((row for row in report['ranked'] if row['source'].startswith(WIKI)), {})
            source = (social_trends.post_url(selected['platform'], selected['source'])
                      if selected and selected['platform'] else first.get('source'))
            summaries.append({'profile': report['profile'], 'topic': selected['topic'] if selected else None,
                              'source': source,
                              'basis': selected['basis'] if selected else 'no ranked opportunity',
                              'platform': selected.get('platform') if selected else None,
                              'views_per_hour': selected.get('views_per_hour') if selected else None,
                              'view_definition': selected.get('view_definition') if selected else None,
                              'engagement': selected.get('engagement') if selected else None,
                              'creator_outlier': selected.get('creator_outlier') if selected else None,
                              'observed_at': report['observed_at'], 'days_7': first.get('days_7'),
                              'reference_count': len(report.get('public_references', [])),
                              'sound_count': len(report.get('emerging_sounds', [])), 'sources': report['sources']})
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            continue
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', default='music')
    parser.add_argument('--reference', action='append', default=[], help='Check a public Short, Reel or TikTok post URL.')
    parser.add_argument('--watch', action='store_true', help='Refresh every six hours while this process is running.')
    args = parser.parse_args()
    while True:
        try:
            report = refresh(ROOT, args.profile, public_references=requested_references(' '.join(args.reference)))
            selected = opportunity(report, 'anime-edit' if args.profile == 'anime' else 'reel')
            print(f"{report['observed_at']} {args.profile}: {selected['topic'] if selected else 'no ranked opportunity'}", flush=True)
        except (OSError, ValueError) as exc:
            if not args.watch:
                parser.exit(1, f'{exc}\n')
            print(f'Trend refresh failed: {exc}', flush=True)
        if not args.watch:
            break
        time.sleep(6 * 60 * 60)


if __name__ == '__main__':
    main()
