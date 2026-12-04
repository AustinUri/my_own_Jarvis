"""Freshness and remote-control availability shared by the two monitoring views."""

from datetime import datetime, timezone


def present(sample, now=None):
    now = now or datetime.now(timezone.utc)
    controls = {'instructions': 'disabled', 'approvals': 'disabled', 'requires': 'verified-owner-or-admin'}
    if not sample:
        return {'status':'unavailable', 'controls':controls, 'sample':None}
    sample = dict(sample)
    for provider in ('codex', 'claude'):
        data = sample.get(provider)
        if not data:
            continue
        observed = datetime.fromisoformat(data['observed_at'])
        windows = []
        for item in data['windows']:
            reset = datetime.fromisoformat(item['resets_at']) if item.get('resets_at') else None
            stale = (now-observed).total_seconds() > 900 or bool(reset and reset <= now)
            windows.append({**item, 'status':'stale' if stale else 'fresh'})
        sample[provider] = {**data, 'windows':windows}
    age = (now-datetime.fromisoformat(sample['sampled_at'])).total_seconds()
    return {'status':'stale' if age > 150 else 'fresh', 'controls':controls, 'sample':sample}
