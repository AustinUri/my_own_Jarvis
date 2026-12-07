# JARVIS Admin Center

The Admin Center binds to Oracle loopback. For private SSH access, open **System → Agent monitoring → Admin Center** on Windows once the tunnel is running. Keep port 18733 out of the cloud firewall. Android discovers a dedicated mutual TLS HTTPS origin through its scoped Oracle device API after the operator configures it.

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

1. Install the existing JARVIS companion on an ARM64 device running Android 9 or newer. An authorized operator can generate a one-time code in **Phone and devices → Create pairing code**. On Android, open **Settings → Register this device**. Each new installation receives its own device ID. Existing paired phones retain theirs.
2. Grant the new device only the required CRM workspace roles and monitoring access in the existing Oracle configuration. Pairing provides a device identity. Human administration still uses its separate account and MFA.
3. Import the per-device client certificate supplied privately by the operator. Open **Admin Center** in JARVIS. Check the HTTPS address shown in the dialog and select **Open browser**. Sign in to the enrolled human account with its authenticator. Only the Owner can approve learning versions.
4. Use the existing SSH tunnel on Windows while mobile HTTPS is being provisioned. The native companion continues using the normal Oracle APIs for chat, CRM and agent monitoring.
5. For cellular-only acceptance, turn on mobile data, turn off Wi-Fi, and verify a fresh chat response, a JARVIS voice turn, the foreground notification and permitted CRM access. For PC-off acceptance, repeat with Windows powered off. Work that needs local inference or desktop factories may wait for the Windows worker. Verify the actual Lenovo model in narrow and wide PC Mode windows with keyboard and mouse, including login, OTP entry and approval dialogs.

### Enroll the paired Samsung

From a private Windows terminal with the Samsung connected and authorized over ADB, run `.\scripts\enroll_android_admin_certificate.ps1 -SshIdentity <existing-private-key-path>`. The operator must have SSH access to the existing Oracle host. The script generates a separate device TLS key on Windows, sends only a public signing request to Oracle, and transfers an encrypted certificate package over USB. Choose a unique transfer passphrase at the prompt.

On Samsung, open **JARVIS → Admin Center → Import certificate**. Select **Downloads → JARVIS-Admin-Samsung.p12** and enter the transfer passphrase in the Android system installer. You can also use **Settings → Security and privacy → More security settings → Install from device storage → VPN and app user certificate**. In JARVIS, reopen **Admin Center → Open browser**, select the **JARVIS Samsung Admin** certificate if prompted, and sign in with the Owner account and its current authenticator code. Android reaches the dedicated [Oracle Admin HTTPS site](https://admin.uri-jarvis.duckdns.org/) directly. After a successful sign-in, remove the encrypted transfer package from Downloads. [Android KeyChain](https://developer.android.com/reference/android/security/KeyChain)

If Chrome refuses a certificate imported from the earlier package, keep the original encrypted file in Downloads and run the enrollment command with `-RepairPackage`. Enter the original transfer passphrase privately. Import **JARVIS-Admin-Samsung-Chain.p12**, then retry the HTTPS page in a new Chrome Incognito tab. The repair packages the same key and public leaf with its issuer chain. It does not issue a new certificate.

When deprovisioning the handset, remove its public leaf from Caddy’s allowlist, reload Caddy, revoke its JARVIS device grant, and revoke outstanding human sessions. The human MFA factor and the device TLS certificate serve separate roles.

## Controlled learning

Use a dedicated DNS hostname and the existing Caddy HTTPS listener for mobile Admin Center. Import [the Caddy site template](../ops/OracleAdmin.Caddyfile) only after supplying a private client CA and a directory of explicitly allowed leaf certificates. Set `JARVIS_ADMIN_HOST`, `JARVIS_ADMIN_CLIENT_CA` and `JARVIS_ADMIN_ALLOWED_CERTS` for Caddy. Set `JARVIS_ADMIN_HTTPS_ORIGIN` to the exact dedicated HTTPS origin in both Admin Center and cloud-core. Set `JARVIS_ADMIN_MOBILE_DEVICES` in cloud-core to the comma-separated paired IDs allowed to discover it. Verify that a browser with no client certificate is denied and that an enrolled device still needs human MFA. To revoke mobile administration, revoke the paired-device grant and remove its allowed leaf certificate from Caddy. [Caddy mutual TLS configuration](https://caddyserver.com/docs/caddyfile/directives/tls#client_auth)

On the Windows worker run `powershell -File scripts/install_harness2.ps1` with Python 3.12 available and the reviewed Pricing Strategy skill restored. Load the worker's configured model in LM Studio on loopback port 1234. Pair `uri-windows` through the existing Oracle pairing process, and store its token in `%LOCALAPPDATA%\Jarvis\cloud-worker.token`. The worker prefers this file, and the existing bootstrap and management credentials stay available to their current clients. Never place credentials in the repository or pass them on a command line.

After deployment approval, opt in with `JARVIS_CONTROLLED_LEARNING=1` for both cloud-core and Admin Center, using the same private `JARVIS_ADMIN_DB`. In **Controlled learning**, the Owner can queue a synthetic experiment, inspect results, approve a passing candidate with a fresh code, verify it on new tasks, or roll back to its parent. Jobs stay queued while the authorized PC is offline. Oracle stores format flags, revision, audit events, bounded usage and artifact digests in the private database. The experiment uses no customer records, private conversations or raw model-generated prompts as reusable memory.

Run the local end-to-end acceptance with the pinned archive, reviewed skill and loopback model available:

```powershell
$env:JARVIS_D02_LIVE = '1'
.\.venv\Scripts\python.exe -m unittest cloud_core.tests.test_admin.AdminTests.test_learning_queue_live_transport_owner_stepup_persistence_and_rollback
Remove-Item Env:JARVIS_D02_LIVE
```

## Permissions and controls

The Owner controls human account access, device revocation, sessions, queue approvals, stop and resume. Administrators see redacted operations data, revoke daily or their own sessions and stop automation. Daily identities have no admin scopes. Paired-device credentials, legacy bootstrap tokens and AI agents lack access to administration. Business Center retains its tenant/device grants.

For **Website requests**, configure the Admin service with the same private `JARVIS_MANAGEMENT_CONFIG`, `JARVIS_MANAGEMENT_CRM_PROFILES` and `JARVIS_MANAGEMENT_CRM_ORIGIN` as the Cloud service. The settings path selects the existing approval queue and the profile path selects the existing team-scoped EspoCRM connection. Keep both settings files private. In **Shared Business Center → Website requests**, create or edit a brief and select **Request approval**. The Owner reviews the brief under **Admin Center → Approvals** and confirms with a fresh authenticator code. Approval records the decision. A declined brief can be revised and resubmitted.

With the admin policy enabled, Factory QA decisions require Owner step-up. Raw Device Bus requests cannot run Claude or start Factory QA directly. Cloud-routed Claude uses the worker's read-only mode. Emergency stop blocks new Device Bus jobs and pauses Factory QA dispatch. Already delivered commands, ordinary chat and native phone actions can continue. Resuming requires Owner step-up. Revoked identities are blocked from authentication and new jobs, and existing sockets are rejected at their next message. Device re-enrollment requires operator review before changing an existing identity.

Budget shows the zero-additional-spend policy. Provider billing is unavailable in Admin Center. PhoneBox commands remain disabled. Audit rows contain action outcomes and account identifiers. Credentials stay in the private store.

## Authentication audit

- **JARVIS and Oracle code.** Legacy private APIs use a shared bootstrap bearer. The paired-device token store authorizes management grants separately. With the admin policy enabled, only the existing Windows worker can use bootstrap credentials for device authentication. Legacy cloud routes with explicit bootstrap requirements retain that transport. Pairing codes expire and are invalidated after repeated failures.
- **Local EspoCRM runtime.** Read-only queries found one active administrator, sixteen active API identities with role assignments and one system identity. The JARVIS adapter uses separate team/API-key profiles. Review the exact roles and MFA of the live EspoCRM administrator separately before cloud activation. [EspoCRM API roles](https://docs.espocrm.com/development/api/)
- **Oracle runtime.** The D02 release uses the existing cloud services and private SQLite state. The Owner signed in from the paired Samsung over cellular with the device certificate and MFA. The dedicated HTTPS origin accepted the top-level sign-in page from Android. Requests without a client certificate failed at TLS, and cross-site API and iframe requests were denied. The private SSH tunnel remains available for recovery.

## EspoCRM administrator

Open `http://localhost:18724/` through the private SSH forward `-L 127.0.0.1:18724:127.0.0.1:18724`. To set a new passphrase for the verified active administrator, run `sudo docker exec -it jarvis-espo-oracle-app-1 php command.php set-password <username>` in a private Oracle terminal. Log in, enable TOTP under **Administration → Authentication**, then enroll the account under **Profile → Security**. Preserve existing MFA if it is already configured. [EspoCRM password command](https://docs.espocrm.com/administration/commands/#changing-user-password) · [EspoCRM TOTP](https://docs.espocrm.com/administration/2fa/#totp)
