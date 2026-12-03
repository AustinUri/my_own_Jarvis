"""Provision least-privilege API users in the isolated local EspoCRM lab."""

import argparse
import base64
import json
from pathlib import Path
import sys
import secrets

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.capabilities.business_center import TENANTS, _find, request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--init', action='store_true', help='Create a new local Compose credential file and exit.')
    args = parser.parse_args()
    local = ROOT / 'var/business-crm'
    env_file = local / 'compose.env'
    if args.init:
        local.mkdir(parents=True, exist_ok=True)
        with env_file.open('x', encoding='ascii') as stream:
            for name in ('DB_PASSWORD', 'DB_ROOT_PASSWORD', 'ADMIN_PASSWORD'):
                stream.write(f'JARVIS_ESPO_{name}={secrets.token_hex(32)}\n')
        print('Local Compose credentials are ready.')
        return
    output = local / 'profiles.json'
    if output.exists():
        raise SystemExit('Local API profiles already exist. Preserve them and verify the current installation.')
    config = dict(line.split('=', 1) for line in env_file.read_text(encoding='ascii').splitlines())
    auth = 'Basic ' + base64.b64encode(('local-admin:' + config['JARVIS_ESPO_ADMIN_PASSWORD']).encode()).decode()

    def admin(method, path, body=None):
        return request(method, path, None, body, authorization=auth)

    def ensure(entity, field, value, data):
        current = _find(admin, entity, ('equals', field, value))
        return admin('GET', entity + '/' + current['id']) if current else admin('POST', entity, {field: value, **data})

    access = {'create': 'yes', 'read': 'team', 'edit': 'team', 'delete': 'no', 'stream': 'no'}
    role = ensure('Role', 'name', 'JARVIS local synthetic CRM', {
        'data': {entity: access for entity in ('Account', 'Contact', 'Lead', 'Meeting', 'Task')},
        'assignmentPermission': 'team', 'userPermission': 'no',
    })
    profiles = {}
    for tenant in TENANTS:
        team = ensure('Team', 'name', 'JARVIS local ' + tenant, {})
        user = ensure('User', 'userName', 'jarvis-local-' + tenant, {
            'type': 'api', 'lastName': 'Synthetic ' + tenant, 'isActive': True, 'authMethod': 'ApiKey',
            'teamsIds': [team['id']], 'defaultTeamId': team['id'], 'rolesIds': [role['id']],
        })
        user = admin('GET', 'User/' + user['id'])
        key = user.get('apiKey')
        if not key:
            raise SystemExit('The local EspoCRM API did not return the scoped API key.')
        request('GET', 'Lead', key)
        profiles[tenant] = {'team': team['id'], 'api_key': key}
    with output.open('x', encoding='utf-8') as stream:
        json.dump(profiles, stream)
    print('Two isolated local API profiles are ready.')


if __name__ == '__main__':
    main()
