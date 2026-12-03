"""Package a reviewed static Website Factory build and its portable sources."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


BUILD = """import { spawnSync } from 'node:child_process'
import { cpSync, existsSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

if (existsSync('dist')) throw Error('Use a fresh export directory or move the prior dist aside.')
const locales = readdirSync('source').sort()
if (!locales.includes('primary') || locales.some(locale => !['primary', 'alternate'].includes(locale))) {
  throw Error('Invalid locale source layout.')
}
for (const locale of locales) {
  const cwd = join('source', locale)
  for (const args of [['ci', '--offline', '--ignore-scripts', '--no-audit', '--no-fund'],
                      ['run', 'build', '--ignore-scripts']]) {
    const result = process.platform === 'win32'
      ? spawnSync(process.env.ComSpec || 'cmd.exe', ['/d', '/s', '/c', ['npm', ...args].join(' ')],
          { cwd, stdio: 'inherit' })
      : spawnSync('npm', args, { cwd, stdio: 'inherit' })
    if (result.status !== 0) throw Error('Build failed for ' + locale)
  }
}
cpSync('source/primary/dist', 'dist', { recursive: true })
if (locales.includes('alternate')) cpSync('source/alternate/dist', 'dist/alternate', { recursive: true })
"""

README = """# Business Website Package

The two locale projects use pinned npm dependencies and render React to static HTML at build time. With Node.js and npm already installed, run `node build.mjs` here. The offline build requires the dependencies in your npm cache. For a fresh cache, review the lockfiles and run `npm ci --ignore-scripts --no-audit --no-fund` in each source directory from an approved npm registry before running the build.

Serve `dist/` with any static host. For an isolated local preview run `python -m http.server --bind 127.0.0.1 --directory dist 8080`. Open the root page, then follow the language link. Site copy is in each locale's `src/business.json`. No credentials, AI services or JARVIS install are used by the frontend.

This internal build is noindex. The loopback JARVIS preview can enable a contact form with a server-owned tenant mapping and EspoCRM. The ZIP has no submission endpoint and accepts no visitor data. Deploying intake elsewhere requires separate server configuration, security testing, privacy review and approval.

For a future approved deployment, stage the full dist on the chosen host, verify both locales and static files, then switch the served directory. Retain the previous build and restore its directory on rollback. Do not publish this fictional evaluation build.
"""


def package(job: Path, primary: Path, alternate: Path | None):
    roots = {'primary': primary}
    if alternate:
        roots['alternate'] = alternate
    with ZipFile(job / 'website-source.zip', 'x', ZIP_DEFLATED) as archive:
        archive.writestr('README.md', README)
        archive.writestr('build.mjs', BUILD)
        archive.writestr('.env.example', '# Static build. No environment variables or credentials required.\n')
        provenance = job / 'images/provenance.json'
        if provenance.is_file():
            data = json.loads(provenance.read_text(encoding='utf-8'))
            approved = ('mode', 'source', 'artist', 'license', 'license_url', 'derivatives', 'prompt', 'seed')
            archive.writestr('asset-provenance.json', json.dumps(
                {key: data[key] for key in approved if key in data}, ensure_ascii=False, indent=2))
        for locale, root in roots.items():
            prefix = 'source/' + locale
            for name in ('package.json', 'package-lock.json', 'tsconfig.json', 'index.html', 'vite.config.mjs'):
                archive.write(root / name, prefix + '/' + name)
            for name in ('src', 'public'):
                for path in sorted((root / name).rglob('*')):
                    if path.is_symlink():
                        raise ValueError('Website handoff cannot include symbolic links.')
                    if path.is_file():
                        archive.write(path, prefix + '/' + path.relative_to(root).as_posix())
        inventory = {}
        lock = json.loads((primary / 'package-lock.json').read_text(encoding='utf-8'))
        for path, record in lock['packages'].items():
            if not path.startswith('node_modules/'):
                continue
            folder = primary / path
            manifest = folder / 'package.json'
            license_id = json.loads(manifest.read_text(encoding='utf-8')).get('license') if manifest.is_file() else None
            inventory[path.removeprefix('node_modules/')] = {'version': record['version'],
                                                            'license': license_id or record.get('license'),
                                                            'installed_for_inventory': manifest.is_file()}
            for license_file in sorted(folder.glob('LICENSE*')):
                if license_file.is_file() and not license_file.is_symlink():
                    archive.write(license_file, f'licenses/{path}/{license_file.name}')
        archive.writestr('dependency-licenses.json', json.dumps(inventory, indent=2))
