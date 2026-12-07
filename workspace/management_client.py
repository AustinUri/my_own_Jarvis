"""Loopback dashboard transport to the same scoped Oracle API as Android."""

import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from cloud_client.api import DEFAULT_CLOUD_BASE_URL, NoRedirect, load_cloud_token


def request(action=None):
    token_path = os.getenv('JARVIS_MANAGEMENT_DESKTOP_TOKEN_FILE')
    origin = DEFAULT_CLOUD_BASE_URL
    local_port = os.getenv('JARVIS_MANAGEMENT_LOCAL_PORT')
    if local_port is not None:
        if (not token_path or not re.fullmatch(r'[0-9]{4,5}', local_port)
                or not 1024 <= int(local_port) <= 65535):
            return 503, {'error': 'Local management requires a loopback port and a separate device token file.'}
        origin = 'http://127.0.0.1:' + local_port
    default_device = 'uri-windows'
    if not token_path:
        token_path = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'Jarvis' / 'management-token.txt'
        if not token_path.is_file():
            return 503, {'error': 'Set up a scoped Windows management credential to access Oracle jobs.'}
        default_device = 'uri-windows-management'
    device = os.getenv('JARVIS_MANAGEMENT_DESKTOP_DEVICE_ID', default_device)
    if device not in {'uri-windows', 'uri-windows-management'}:
        return 503, {'error': 'The Windows management device ID is invalid.'}
    path = '/api/v1/management/' + device + '/businesses'
    body = None
    listing_export = False
    if action is not None:
        business = action.get('business', '')
        if not isinstance(business, str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,39}', business):
            return 400, {'error': 'Select a business workspace.'}
        path += '/' + business
        collection = action.get('collection')
        if action.keys() == {'business', 'commerce'} and action['commerce'] == 'overview':
            path += '/commerce'
        elif action.keys() == {'business', 'marketplace'} and (
                action['marketplace'] is None or isinstance(action['marketplace'], dict)):
            path += '/commerce/marketplace'
            body = action['marketplace']
        elif action.keys() == {'business', 'marketplace_discovery'} and isinstance(action['marketplace_discovery'], dict):
            path += '/commerce/marketplace/discover'
            body = action['marketplace_discovery']
        elif action.keys() == {'business', 'listing_factory'} and isinstance(action['listing_factory'], dict):
            path += '/commerce/listing-factory'
            body = action['listing_factory']
        elif action.keys() in ({'business', 'listing_details'}, {'business', 'listing_export'}):
            listing_export = 'listing_export' in action
            ident = action.get('listing_export' if listing_export else 'listing_details')
            if not isinstance(ident, str) or not re.fullmatch(r'[a-f0-9]{32}', ident):
                return 400, {'error': 'Select a listing draft.'}
            if listing_export and local_port is None:
                return 403, {'error': 'Listing packages are available only in the synthetic local lab.'}
            path += '/commerce/listing-factory/' + ident + ('/export' if listing_export else '')
        elif ('commerce_kind' in action and isinstance(action['commerce_kind'], str)
              and re.fullmatch(r'[a-z]{2,20}', action['commerce_kind'])):
            path += '/commerce/records/' + action['commerce_kind']
            if action.keys() == {'business', 'commerce_kind', 'record'} and isinstance(action['record'], dict):
                body = action['record']
            elif action.keys() <= {'business', 'commerce_kind', 'q', 'state', 'stage', 'offset'}:
                path += '?' + urlencode({key: action[key] for key in ('q', 'state', 'stage', 'offset') if key in action})
            else:
                return 400, {'error': 'Select a business record action.'}
        elif (isinstance(action.get('commerce_id'), str) and re.fullmatch(r'[a-f0-9]{32}', action['commerce_id'])):
            if action.keys() == {'business', 'commerce_id'}:
                path += '/commerce/audit/' + action['commerce_id']
            elif action.keys() == {'business', 'commerce_id', 'transition'} and isinstance(action['transition'], dict):
                path += '/commerce/actions/' + action['commerce_id']
                body = action['transition']
            else:
                return 400, {'error': 'Select a business record action.'}
        elif action.keys() == {'business', 'website_brief_submit'}:
            lead = action['website_brief_submit']
            if not isinstance(lead, str) or not re.fullmatch(r'[A-Za-z0-9]{12,28}', lead):
                return 400, {'error': 'Select a website brief.'}
            path += '/crm/website-requests/' + lead + '/submit'
            body = {}
        elif action.keys() in ({'business', 'collection'}, {'business', 'collection', 'record'}) and collection in (
                'leads', 'clients', 'meetings', 'services', 'quotes', 'brand', 'website-requests'):
            path += '/brand' if collection == 'brand' else '/crm/' + collection
            body = action.get('record')
        elif action.keys() == {'business', 'artifact'} and isinstance(action['artifact'], str) and re.fullmatch(r'[a-f0-9]{32}', action['artifact']):
            path += '/jobs/' + action['artifact'] + '/artifact'
        elif action.keys() == {'business', 'website_run', 'request_id'}:
            path += '/jobs'
            body = {key: action[key] for key in ('website_run', 'request_id')}
        elif action.keys() == {'business', 'job', 'approved'} and isinstance(action['job'], str) and re.fullmatch(r'[a-f0-9]{32}', action['job']):
            path += '/jobs/' + action['job'] + '/decision'
            body = {'approved': action['approved']}
        else:
            return 400, {'error': 'Select an available queue action.'}
    try:
        token = load_cloud_token(Path(token_path))
        message = Request(origin + path, data=None if body is None else json.dumps(body).encode(),
                          headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json',
                                   'Accept': 'application/json'})
        timeout = 18 if path.endswith('/marketplace/discover') else 12
        with build_opener(ProxyHandler({}), NoRedirect()).open(message, timeout=timeout) as response:
            if listing_export:
                limit = 17 * 1024 * 1024
                payload = response.read(limit + 1)
                if response.headers.get_content_type() != 'application/zip' or len(payload) > limit:
                    return 502, {'error': 'The listing package has an unexpected format or size.'}
                return response.status, payload
            return response.status, json.loads(response.read(512_000))
    except HTTPError as error:
        if ('/commerce' in path or '/website-requests' in path) and error.code in (403, 404, 409, 422):
            try:
                detail = json.loads(error.read(8192)).get('detail')
                if isinstance(detail, str):
                    return error.code, {'error': detail[:300]}
            except (OSError, ValueError, AttributeError):
                pass
        return error.code, {'error': 'Oracle rejected or could not complete this management request.'}
    except (OSError, RuntimeError, URLError, ValueError):
        return 503, {'error': 'The scoped management connection is unavailable.'}
