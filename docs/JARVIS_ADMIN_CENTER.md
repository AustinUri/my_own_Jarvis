# JARVIS Admin Center

The Admin Center uses a private JARVIS origin. Start it on Oracle loopback and reach it over SSH. Keep port 18733 out of the public reverse proxy and cloud firewall. In Windows, open **System → Agent monitoring → Admin Center** once the tunnel is running.

## Enrollment after deployment approval

1. On Oracle, create a private directory with mode 0700, such as /opt/jarvis/admin-private. Use the same unprivileged Unix account as cloud_core and its existing Python environment. Set JARVIS_ADMIN_DB to the same absolute SQLite path in the enrollment shell, Admin Center service and cloud-core configuration. Keep the store outside Git.
2. In the deployed repository in a private SSH terminal, run `python -m cloud_core.app.admin init <owner-name>`. Choose a passphrase, add the displayed TOTP key to an authenticator, confirm its current code and store the one-time recovery code offline. Use a fresh code for sign-in. Only one Owner can enroll.
3. Run `python -m cloud_core.app.admin add-user <name> admin` or `python -m cloud_core.app.admin add-user <name> daily` with Owner authorization. Each identity uses its own passphrase and authenticator. Run `python -m cloud_core.app.admin serve` under the same service account with the same Oracle management paths. Apply cloud-core configuration through the approved deployment procedure.
4. On Windows, run `ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18733:127.0.0.1:18733 <oracle-ssh-host>`, then open `http://localhost:18733/`. Sensitive actions require a fresh authenticator code. Sign out and close the tunnel after use.

Run `python -m cloud_core.app.admin recover <name>` in the private host terminal to recover using the current passphrase and one-time recovery code. Recovery replaces both credentials, invalidates all sessions for the identity and issues a new offline code. Store passphrase and recovery code separately. If both are lost, follow the separately controlled host backup and incident recovery process.

There are no default JARVIS administration usernames or passphrases. With read-only access to the private Oracle service account and its configured database, list enrolled identities with:

```sh
python - <<'PY'
from cloud_core.app.admin_identity import transaction
with transaction() as db:
    for row in db.execute("SELECT name, role, disabled FROM users ORDER BY name"):
        print(*row)
PY
```

## Android and Lenovo PC Mode

1. Install the existing JARVIS companion on an ARM64 device running Android 9 or newer. The offline speech library in this APK is ARM64. For an unpaired device, an authorized operator can generate a one-time code in **Phone and devices → Create pairing code**. On Android, open **Chat → Settings → Register this device**. On a build that opens directly into chat, open **Settings** there. Each new installation receives its own device ID. Existing paired phones retain theirs.
2. Grant the new device only the required CRM workspace roles and monitoring access in the existing Oracle configuration. Pairing provides a device identity. Human administration still uses its separate account and MFA.
3. In Lenovo PC Mode or normal Android mode, start an authorized SSH client with forwarding from local `127.0.0.1:18733` to Oracle `127.0.0.1:18733`. Use a separate SSH identity for the tablet, verify the host key, and confirm that the client successfully bound the local port before entering credentials. Keep the SSH client running.
4. Open **Admin Center** in JARVIS or **Chat → Settings → Admin Center**. Choose **Open browser** to reach `http://localhost:18733/` on that Android device. Use the enrolled Owner, Administrator or daily account as appropriate. Only the Owner can approve learning versions. The native companion continues using the normal Oracle APIs for chat, CRM and agent monitoring.
5. For cellular-only acceptance, turn on mobile data, turn off Wi-Fi, and verify a fresh chat response, a JARVIS voice turn, the foreground notification and permitted CRM access. For PC-off acceptance, repeat with Windows powered off. Work that needs local inference or desktop factories may wait for the Windows worker. Verify the actual Lenovo model in narrow and wide PC Mode windows with keyboard and mouse, including login, OTP entry and approval dialogs.

## Controlled learning

On the Windows worker run `powershell -File scripts/install_harness2.ps1` with Python 3.12 available and the reviewed Pricing Strategy skill restored. Load the worker's configured model in LM Studio on loopback port 1234. D02 requires the existing Windows Device Bus identity to use a separately paired token. A legacy bootstrap session can continue handling its existing traffic, and the Admin Center shows when it lacks the paired credential required for learning. If the worker only has a bootstrap token, provision `uri-windows` through the existing pairing process in an approved maintenance session. Keep its previous credential available privately for rollback. Never place either token in the repository or pass it on a command line.

After deployment approval, opt in with `JARVIS_CONTROLLED_LEARNING=1` for both cloud-core and Admin Center, using the same private `JARVIS_ADMIN_DB`. In **Controlled learning**, the Owner can queue a synthetic experiment, inspect results, approve a passing candidate with a fresh code, verify it on new tasks, or roll back to its parent. Jobs stay queued while the authorized PC is offline. Oracle stores format flags, revision, audit events, bounded usage and artifact digests in the private database. The experiment uses no customer records, private conversations or raw model-generated prompts as reusable memory.

Run the local end-to-end acceptance with the pinned archive, reviewed skill and loopback model available:

```powershell
$env:JARVIS_D02_LIVE = '1'
.\.venv\Scripts\python.exe -m unittest cloud_core.tests.test_admin.AdminTests.test_learning_queue_live_transport_owner_stepup_persistence_and_rollback
Remove-Item Env:JARVIS_D02_LIVE
```

## Permissions and controls

The Owner controls human account access, device revocation, sessions, queue approvals, stop and resume. Administrators see redacted operations data, revoke daily or their own sessions and stop automation. Daily identities have no admin scopes. Paired-device credentials, legacy bootstrap tokens and AI agents lack access to administration. Business Center retains its tenant/device grants.

With the admin policy enabled, Factory QA decisions require Owner step-up. Raw Device Bus requests cannot run Claude or start Factory QA directly. Cloud-routed Claude uses the worker's read-only mode. Emergency stop blocks new Device Bus jobs and pauses Factory QA dispatch. Already delivered commands, ordinary chat and native phone actions can continue. Resuming requires Owner step-up. Revoked identities are blocked from authentication and new jobs, and existing sockets are rejected at their next message. Device re-enrollment requires operator review before changing an existing identity.

Budget shows the zero-additional-spend policy. Provider billing is unavailable in Admin Center. PhoneBox commands remain disabled. Audit rows contain action outcomes and account identifiers. Credentials stay in the private store.

## Authentication audit

- **JARVIS and Oracle code.** Legacy private APIs use a shared bootstrap bearer. The paired-device token store authorizes management grants separately. With the admin policy enabled, only the existing Windows worker can use bootstrap credentials for device authentication. Legacy cloud routes with explicit bootstrap requirements retain that transport. Pairing codes expire and are invalidated after repeated failures.
- **Local EspoCRM runtime.** Read-only queries found one active administrator, sixteen active API identities with role assignments and one system identity. The JARVIS adapter uses separate team/API-key profiles. Review the exact roles and MFA of the live EspoCRM administrator separately before cloud activation. [EspoCRM API roles](https://docs.espocrm.com/development/api/)
- **Oracle runtime.** SSH returned `Permission denied (publickey)`. Live service-account, EspoCRM role and administrator/MFA inventory await restored SSH access. No live account settings changed.
