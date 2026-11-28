"""Read public post references and measure explicitly authorized local snapshots."""

from collections import defaultdict
from datetime import datetime, timedelta
import json
import re
from statistics import median
from urllib.parse import urlencode


PLATFORMS = {
    'youtube': (r'https://(?:www\.)?youtube\.com/shorts/([\w-]{11})/?', 'https://www.youtube.com/shorts/{}'),
    'instagram': (r'https://(?:www\.)?instagram\.com/reel/([\w-]{5,30})/?', 'https://www.instagram.com/reel/{}/'),
    'tiktok': (r'https://(?:www\.)?tiktok\.com/(@[a-zA-Z0-9_.-]{1,24}/video/\d{10,24})/?', 'https://www.tiktok.com/{}'),
}
OEMBED = {
    'youtube': ('https://www.youtube.com/oembed', 'YouTube', {'format': 'json'}),
    'instagram': ('https://graph.facebook.com/v27.0/instagram_oembed', 'Instagram', {'omitscript': 'true', 'hidecaption': 'true'}),
    'tiktok': ('https://www.tiktok.com/oembed', 'TikTok', {}),
}
COUNTS = ('views', 'likes', 'comments', 'shares')
VIEW_DEFINITIONS = {'youtube': {'views', 'engaged_views'}, 'instagram': {'views'}, 'tiktok': {'video_views'}}


def post_url(platform, value):
    pattern, canonical = PLATFORMS[platform]
    match = re.fullmatch(pattern, value if isinstance(value, str) else '', re.ASCII)
    if not match:
        raise ValueError(f'Use a canonical {platform} short-form post URL without query parameters.')
    return canonical.format(match[1])


def reference(platform, source, read):
    source = post_url(platform, source)
    endpoint, provider, options = OEMBED[platform]
    url = endpoint + '?' + urlencode({'url': source, **options})
    value = json.loads(read(url, maximum=64_000))
    allowed_types = ('video', 'rich') if platform == 'instagram' else ('video',)
    if value.get('provider_name') != provider or value.get('type') not in allowed_types:
        raise ValueError('Unexpected public embed response.')
    return {'platform': platform, 'source': source, 'metadata_source': url,
            'verification': 'public embed metadata', 'title': str(value.get('title', ''))[:240],
            'creator': str(value.get('author_name', ''))[:120]}


def load(root, profile, topics, now):
    """Normalize one operator-supplied dataset for the selected niche."""
    path = root / 'var/viral-trends' / f'social-{profile}.json'
    if path.resolve() != path:
        raise ValueError('Social evidence must be stored directly in the local Viral Radar directory.')
    if not path.is_file():
        return []
    if path.stat().st_size > 256_000:
        raise ValueError('The local social evidence file exceeds 256 KB.')
    payload = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(payload, dict) or payload.get('permission') != 'owner-or-licensed-local-analysis':
        raise ValueError('Confirm that this creator export or licensed dataset allows local analysis.')
    posts = payload.get('posts')
    if not isinstance(posts, list) or len(posts) > 240:
        raise ValueError('Provide a posts list of at most 240 items.')

    observations = []
    seen = set()
    for post in posts:
        try:
            platform, topic = post['platform'], post['topic']
            source = post_url(platform, post['url'])
            dataset, creator, definition = (post[k] for k in ('dataset', 'creator', 'view_definition'))
            if not all(isinstance(v, str) and re.fullmatch(r'[\w.-]{1,80}', v) for v in (dataset, creator)):
                raise ValueError('Invalid dataset or creator ID.')
            if definition not in VIEW_DEFINITIONS[platform] or topic not in topics or source in seen:
                raise ValueError('Unknown view definition or niche topic, or duplicate post.')
            seen.add(source)
            if post['source_kind'] not in ('creator_export', 'creator_licensed'):
                raise ValueError('Only creator exports and creator-licensed data are supported.')
            published = datetime.fromisoformat(post['published_at'])
            if published.utcoffset() is None or published > now:
                raise ValueError('Invalid publication time.')
            sound = post.get('sound_id')
            if sound is not None and (not isinstance(sound, str) or not re.fullmatch(r'[\w.-]{1,120}', sound)):
                raise ValueError('Invalid sound ID.')
            snapshots = post['snapshots']
            if not isinstance(snapshots, list) or not 1 <= len(snapshots) <= 64:
                raise ValueError('Provide one to 64 snapshots per post.')
            series = []
            for snap in snapshots:
                when = datetime.fromisoformat(snap['at'])
                counts = {k: snap.get(k) for k in COUNTS}
                if when.utcoffset() is None or not published <= when <= now:
                    raise ValueError('Invalid snapshot time.')
                if any(n is not None and (type(n) is not int or not 0 <= n < 10**14) for n in counts.values()):
                    raise ValueError('Counts must be nonnegative integers or null.')
                series.append((when, counts))
            series.sort(key=lambda row: row[0])
            if len({stamp for stamp, _ in series}) != len(series):
                raise ValueError('Duplicate snapshot time.')
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f'Invalid social evidence at post {len(observations) + 1}. Check the documented schema.') from exc
        observations.append({'platform': platform, 'source': source, 'source_kind': post['source_kind'],
                             'topic': topic, 'dataset': dataset, 'creator': creator, 'view_definition': definition,
                             'published': published, 'sound_id': sound, 'series': series})
    return observations


def _delta(series, hours):
    end, newest = series[-1]
    target = end - timedelta(hours=hours)
    earlier = min(series[:-1], key=lambda row: abs(row[0] - target), default=None)
    if not earlier or abs((earlier[0] - target).total_seconds()) > hours * 360:
        return None
    start, oldest = earlier
    if None in (newest['views'], oldest['views']) or newest['views'] < oldest['views']:
        return None
    elapsed = (end - start).total_seconds() / 3600
    # Reset or corrected counters in the interval make this velocity unreliable.
    views = [counts['views'] for when, counts in series if when >= start and counts['views'] is not None]
    if any(a > b for a, b in zip(views, views[1:])):
        return None
    delta = newest['views'] - oldest['views']
    return {'views_added': delta, 'elapsed_hours': round(elapsed, 2), 'views_per_hour': round(delta / elapsed, 2),
            'from': start.isoformat(), 'through': end.isoformat()}


def measure(posts, now):
    by_creator, sounds = defaultdict(list), defaultdict(list)
    rows = []
    for post in posts:
        if not now - timedelta(hours=48) <= post['series'][-1][0] <= now:
            continue
        published = post['published']
        stamp, counts = post['series'][-1]
        windows = {label: _delta(post['series'], hours) for label, hours in (('24h', 24), ('7d', 168), ('30d', 720))}
        score = windows['24h']['views_per_hour'] if windows['24h'] else None
        engagement = {key: round(100 * counts[key] / counts['views'], 3) if counts['views'] and counts[key] is not None else None
                      for key in COUNTS[1:]}
        row = {**{k: v for k, v in post.items() if k not in ('published', 'series')},
               'published_at': published.isoformat(), 'observed_at': stamp.isoformat(), 'counts': counts,
               'windows': windows, 'engagement_per_100_views': engagement, 'creator_outlier': None}
        rows.append(row)
        if score is not None:
            # Match the source dataset, view definition and age cohort. Never compare creators across platforms.
            age = (stamp - published).days
            cohort = 0 if age < 7 else 1 if age < 30 else 2
            by_creator[(post['platform'], post['dataset'], post['creator'], post['view_definition'], cohort)].append((row, score))
        if post['sound_id'] and now - timedelta(days=14) <= published <= now:
            sounds[(post['platform'], post['dataset'], post['topic'], post['sound_id'])].append(post)

    for group in by_creator.values():
        for row, score in group:
            # Require three other posts. A low sample or zero baseline cannot establish an outlier.
            baseline = [value for candidate, value in group if candidate is not row]
            if len(baseline) >= 3 and (typical := median(baseline)) > 0:
                row['creator_outlier'] = {'comparison_posts': len(baseline), 'baseline_views_per_hour': typical,
                                          'multiple': round(score / typical, 2), 'is_outlier': score >= 2 * typical}

    emerging = []
    for (platform, dataset, topic, sound), group in sounds.items():
        recent = [post for post in group if post['published'] >= now - timedelta(days=7)]
        previous = len(group) - len(recent)
        creators = len({post['creator'] for post in recent})
        if len(recent) >= 3 and creators >= 2 and len(recent) > previous:
            emerging.append({'platform': platform, 'dataset': dataset, 'topic': topic, 'sound_id': sound,
                             'posts_7d': len(recent), 'previous_posts_7d': previous, 'creators_7d': creators,
                             'sources': [post['source'] for post in recent], 'scope': 'within supplied dataset'})
    return rows, emerging
