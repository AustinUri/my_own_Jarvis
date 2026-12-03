"""Build and serve a Website Factory source ZIP in a separate temporary directory."""

import argparse
from functools import partial
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic
from urllib.request import ProxyHandler, build_opener
from zipfile import ZipFile

from core.capabilities.launch_proof import SECRET
from core.capabilities.website_review import QuietFiles


def verify(package, report, log):
    started = monotonic()
    with TemporaryDirectory(prefix='jarvis-website-handoff-') as temp:
        root = Path(temp)
        with ZipFile(package) as archive:
            for member in archive.infolist():
                path = root / member.filename
                if (not path.resolve().is_relative_to(root) or path.suffix in ('.pem', '.key', '.pfx')
                        or path.name == '.env' or SECRET.search(archive.read(member))):
                    raise ValueError('Unexpected or sensitive file in website source export.')
            archive.extractall(root)
        env = {key: os.environ[key] for key in ('PATH', 'SystemRoot', 'COMSPEC', 'USERPROFILE', 'APPDATA',
                                                'LOCALAPPDATA', 'TEMP', 'TMP', 'PATHEXT', 'HOME')
               if key in os.environ}
        with log.open('x', encoding='utf-8') as output:
            result = subprocess.run(['node', 'build.mjs'], cwd=root, env=env, stdout=output,
                                    stderr=subprocess.STDOUT, timeout=120, check=False)
        if result.returncode:
            raise RuntimeError('Clean source build failed. See the handoff build log.')
        build_s = round(monotonic()-started, 3)
        with ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietFiles, directory=root/'dist')) as http:
            listener = Thread(target=http.serve_forever, daemon=True)
            listener.start()
            requester = build_opener(ProxyHandler({}))
            origin = f'http://127.0.0.1:{http.server_port}/'
            checks = {}
            try:
                for page, language, direction, alternate in (
                    ('index.html', 'he', 'rtl', './alternate/index.html'),
                    ('alternate/index.html', 'en', 'ltr', '../index.html')
                ):
                    with requester.open(origin+page, timeout=5) as response:
                        data = response.read().decode('utf-8')
                    assert f'lang="{language}" dir="{direction}"' in data and alternate in data
                    urls = re.findall(r'(?:src|href)="(\./assets/[^"]+)"', data)
                    assert any(url.endswith('.css') for url in urls) and any(url.endswith('.webp') for url in urls)
                    for url in urls:
                        with requester.open(origin + page.rpartition('/')[0] + ('/' if '/' in page else '')
                                            + url.removeprefix('./'), timeout=5) as response:
                            assert response.status == 200 and response.read()
                    checks[language] = {'html': 200, 'direction': direction, 'assets_read': len(urls)}
            finally:
                http.shutdown()
                listener.join(timeout=5)
        inventory = json.loads((root / 'dependency-licenses.json').read_text(encoding='utf-8'))
        report.write_text(json.dumps({
            'package_sha256': sha256(package.read_bytes()).hexdigest(), 'build_seconds': build_s,
            'package_bytes': package.stat().st_size, 'static_bytes': sum(
                path.stat().st_size for path in (root/'dist').rglob('*') if path.is_file()),
            'served_pages': checks, 'dependencies': len(inventory),
            'unknown_license_count': sum(record['license'] is None for record in inventory.values()),
            'original_repo_required': False, 'requires_cached_dependencies': True,
        }, indent=2), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('report', type=Path)
    parser.add_argument('log', type=Path)
    args = parser.parse_args()
    verify(args.package, args.report, args.log)
