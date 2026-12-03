"""Run the existing Business Center against the private local EspoCRM lab."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep

from fastapi import FastAPI
import uvicorn

from cloud_core.app import management, phone_pairing
from core.config import AppConfig
from workspace.server import WorkspaceServer


ROOT = Path(__file__).resolve().parents[1]


def run(dashboard_port, management_port, reviewer):
    state = ROOT / 'var/business-crm'
    profiles = state / 'profiles.json'
    if not profiles.is_file():
        raise SystemExit('Start the existing private EspoCRM lab and configure its Alpha/Beta API profiles.')
    config = state / 'commerce-management.json'
    grants = {
        'businesses': {'alpha': {'name': 'Synthetic Alpha', 'synthetic': True},
                       'beta': {'name': 'Synthetic Beta', 'synthetic': True}},
        'grants': {'uri-windows': {'alpha': 'operator', 'beta': 'operator'},
                   'uri-windows-management': {'alpha': 'approver', 'beta': 'approver'}},
    }
    if config.is_file():
        if json.loads(config.read_text(encoding='utf-8')) != grants:
            raise SystemExit('Existing local commerce settings differ. Inspect them before starting.')
    else:
        with config.open('x', encoding='utf-8') as stream:
            json.dump(grants, stream, indent=2)
    identity = 'uri-windows-management' if reviewer else 'uri-windows'
    with TemporaryDirectory(prefix='jarvis-commerce-identity-') as folder:
        private = Path(folder)
        token = secrets.token_urlsafe(48)
        token_file = private / 'token.txt'
        token_file.write_text(token, encoding='ascii')
        phone_pairing.DEVICES_FILE = private / 'devices.json'
        phone_pairing.DEVICES_FILE.write_text(json.dumps({
            identity: {'token_sha256': hashlib.sha256(token.encode()).hexdigest()}
        }), encoding='utf-8')
        os.environ.update(JARVIS_MANAGEMENT_CONFIG=str(config),
                          JARVIS_MANAGEMENT_CRM_PROFILES=str(profiles),
                          JARVIS_MANAGEMENT_CRM_ORIGIN='local-docker',
                          JARVIS_MANAGEMENT_COMMERCE='local-synthetic',
                          JARVIS_MANAGEMENT_LOCAL_PORT=str(management_port),
                          JARVIS_MANAGEMENT_DESKTOP_DEVICE_ID=identity,
                          JARVIS_MANAGEMENT_DESKTOP_TOKEN_FILE=str(token_file))
        app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
        app.include_router(management.router)
        core = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=management_port,
                                            access_log=False, proxy_headers=False, log_level='warning'))
        worker = Thread(target=core.run, daemon=True)
        worker.start()
        end = monotonic() + 8
        try:
            while not core.started and worker.is_alive() and monotonic() < end:
                sleep(.05)
            if not core.started:
                raise SystemExit('The local management loopback port did not start.')
            dashboard = WorkspaceServer(ROOT, AppConfig(), lambda _: None, lambda: {}, port=dashboard_port)
            role = 'reviewer' if reviewer else 'operator'
            print(f'Business Center ({role}): http://127.0.0.1:{dashboard_port}', flush=True)
            uvicorn.run(dashboard.app, host='127.0.0.1', port=dashboard_port, access_log=False,
                        proxy_headers=False, log_level='warning')
        finally:
            core.should_exit = True
            worker.join(5)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dashboard-port', type=int, default=18765)
    parser.add_argument('--management-port', type=int, default=18766)
    parser.add_argument('--reviewer', action='store_true')
    args = parser.parse_args()
    if (any(not 1024 <= port <= 65535 for port in (args.dashboard_port, args.management_port))
            or args.dashboard_port == args.management_port):
        parser.error('Select two distinct unprivileged loopback ports.')
    run(args.dashboard_port, args.management_port, args.reviewer)
