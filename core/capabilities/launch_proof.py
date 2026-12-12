"""Build a scoped launch proof from the existing local Website Factory browser audit."""

import hashlib
import re

from .reel_factory import read, write


SECURITY = (
    ('authorization', 'Account and tenant authorization'), ('idor', 'Object ownership and isolation'),
    ('exposed-secrets', 'Credential exposure in preview assets'), ('server-prices', 'Server-side price authority'),
    ('quantity-validation', 'Server-side quantity validation'), ('payment-webhook', 'Verified payment webhook'),
    ('coupon-replay', 'Coupon replay prevention'), ('privilege-escalation', 'Role boundaries'),
    ('login-2fa-limits', 'Login and two-factor rate limits'), ('prompt-injection', 'Untrusted prompt boundary'),
    ('xss', 'Cross-site scripting controls'), ('upload-type', 'Upload type validation'),
    ('git-secrets', 'Credentials in the Git change set'), ('sql-injection', 'Database parameterization'),
    ('ssrf', 'Outbound request restrictions'), ('mcp-permissions', 'Scoped MCP grants'),
    ('dependency-risks', 'Dependency advisories'), ('privacy-deletion', 'Privacy deletion workflow'),
    ('whatsapp-signature-idempotency', 'WhatsApp webhook signature and deduplication'),
    ('agent-actions', 'Permission-gated agent actions'),
)
TEXT = {'.html', '.css', '.js', '.mjs', '.json', '.txt', '.svg', '.map'}
SECRET = re.compile(rb'-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|(?:AKIA|ASIA)[A-Z0-9]{16}|'
                    rb'AIza[A-Za-z0-9_-]{35}|github_pat_[A-Za-z0-9_]{40,}|gh[pousr]_[A-Za-z0-9]{30,}|'
                    rb'sk-(?:proj-|ant-)?[A-Za-z0-9_-]{24,}|xox[baprs]-[A-Za-z0-9-]{20,}|'
                    rb'eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{12,}')


def preview_integrity(dist):
    digest = hashlib.sha256()
    flagged = []
    count = 0
    for path in sorted(dist.rglob('*')):
        if path.is_symlink() or path.resolve() != path:
            raise ValueError('The preview contains a linked asset. Rebuild in a self-contained directory.')
        if not path.is_file():
            continue
        rel = path.relative_to(dist).as_posix()
        count += 1
        if count > 400 or path.stat().st_size > 16 * 1024 * 1024:
            raise ValueError('The local preview exceeds the review scan limits.')
        raw = path.read_bytes()
        digest.update(rel.encode() + b'\0' + hashlib.sha256(raw).digest())
        if (path.name.casefold() == '.env' or path.name.casefold().startswith('.env.')
                or path.suffix.lower() in {'.pem', '.key', '.p12', '.pfx'} or path.name in {'id_rsa', 'id_ed25519'}
                or (path.suffix.lower() in TEXT and SECRET.search(raw))):
            flagged.append(rel)
    return {'sha256': digest.hexdigest(), 'files_checked': count, 'flagged_files': flagged}


def verify(root, job, request, browser_audit):
    from .orchestration import RUN_ID, _run_dir, artifact

    match = re.search(r'\bwebsite run ([a-z0-9-]+)\b', request, re.I)
    if not match or not RUN_ID.fullmatch(match[1].lower()):
        raise ValueError('Give a completed Website Factory run ID after “website run”.')
    ident = match[1].lower()
    source_job = _run_dir(root, ident)
    trace = read(source_job / 'trace.json')
    if trace.get('workflow') != 'website-factory' or trace.get('status') != 'passed':
        raise ValueError('Choose a passed Website Factory run for local launch proof.')
    dist = artifact(root, ident, 'site', 'index.html').parent
    facts = (root / trace.get('facts', '')).resolve()
    if not facts.is_relative_to(source_job) or not facts.is_file():
        raise ValueError('The source run does not have its local approved facts receipt.')
    assets = preview_integrity(dist)
    checks = [{'id': key, 'control': label, 'expected': label + ' verified within its stated scope',
               'status': 'not-tested', 'actual': 'Outside this local static preview check'} for key, label in SECURITY]
    by_id = {row['id']: row for row in checks}
    by_id['exposed-secrets'].update(status='fail' if assets['flagged_files'] else 'pass',
                                  expected='No listed credential pattern or secret file in the built assets',
                                  actual=assets['flagged_files'] or 'No matches in the scoped preview scan')
    browser_error, reports = None, []
    if not assets['flagged_files']:
        try:
            browser_audit(root, job, dist, facts)
        except (OSError, ValueError, RuntimeError) as exc:
            browser_error = str(exc)[:350]
        folders = ['website-qa']
        if (facts.parent / 'alternate-facts.json').is_file():
            folders.append('alternate-qa')
        for folder in folders:
            report = job / folder / 'report.json'
            viewports = read(report).get('viewports', {}) if report.is_file() else {}
            if not {'desktop', 'mobile', 'narrow'}.issubset(viewports):
                browser_error = browser_error or f'Missing required browser evidence in {folder}/report.json.'
                continue
            for view, evidence in viewports.items():
                observed = evidence.get('checks', {})
                image = job / folder / f'{view}.png'
                passed = (observed and all(observed.values()) and image.is_file()
                          and (len(folders) == 1 or observed.get('locale_switch') is True))
                reports.append({'locale': 'primary' if folder == 'website-qa' else 'alternate',
                               'viewport': view, 'expected': 'Browser checks and screenshot evidence pass',
                               'actual': observed, 'status': 'pass' if passed else 'fail',
                                'report': report.relative_to(job).as_posix(),
                                'screenshot': image.relative_to(job).as_posix() if image.is_file() else None})
    if not browser_error and reports:
        static_controls = all(row['actual'].get('static_security') for row in reports)
        by_id['xss'].update(status='pass' if static_controls else 'fail',
                           expected='Local preview has a restrictive CSP and no executable scripts',
                           actual='Browser checked static policy only; application-level XSS remains untested')
        for key in ('server-prices', 'quantity-validation', 'payment-webhook', 'coupon-replay', 'upload-type'):
            by_id[key].update(status='not-applicable', actual='The inspected static preview has no commerce or upload backend')
    overall = ('pass' if reports and not browser_error and not any(row['status'] == 'fail' for row in checks + reports)
               else 'fail')
    path = write(job / 'launch-proof.json', {'source_run': ident, 'scope': 'static local preview',
                 'status': overall, 'production_authorized': False, 'browser_error': browser_error,
                 'assets': assets, 'browser_checks': reports, 'security_checks': checks,
                 'gap': 'Production account, data handling, payments and delivery require separate scoped acceptance'})
    if overall != 'pass':
        raise ValueError('Local preview proof failed. Open the run folder and see launch-proof.json.')
    return path
