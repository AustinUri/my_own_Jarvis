# JARVIS Admin Center

The Admin Center uses a private JARVIS origin. Start it on Oracle loopback and reach it over SSH. Keep port 18733 out of the public reverse proxy and cloud firewall. In Windows, open **System → Agent monitoring → Admin Center** once the tunnel is running.

## Enrollment after deployment approval

1. On Oracle, create a private directory with mode 0700, such as /opt/jarvis/admin-private. Use the same unprivileged Unix account as cloud_core and its existing Python environment. Set JARVIS_ADMIN_DB to the same absolute SQLite path in the enrollment shell, Admin Center service and cloud-core configuration. Keep the store outside Git.
2. In the deployed repository in a private SSH terminal, run `python -m cloud_core.app.admin init <owner-name>`. Choose a passphrase, add the displayed TOTP key to an authenticator, confirm its current code and store the one-time recovery code offline. Use a fresh code for sign-in. Only one Owner can enroll.
3. Run `python -m cloud_core.app.admin add-user <name> admin` or `python -m cloud_core.app.admin add-user <name> daily` with Owner authorization. Each identity uses its own passphrase and authenticator. Run `python -m cloud_core.app.admin serve` under the same service account with the same Oracle management paths. Apply cloud-core configuration through the approved deployment procedure.
4. On Windows, run `ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18733:127.0.0.1:18733 <oracle-ssh-host>`, then open `http://localhost:18733/`. Sensitive actions require a fresh authenticator code. Sign out and close the tunnel after use.

Run `python -m cloud_core.app.admin recover <name>` in the private host terminal to recover using the current passphrase and one-time recovery code. Recovery replaces both credentials, invalidates all sessions for the identity and issues a new offline code. Store passphrase and recovery code separately. If both are lost, follow the separately controlled host backup and incident recovery process.

## Permissions and controls

The Owner controls human account access, device revocation, sessions, queue approvals, stop and resume. Administrators see redacted operations data, revoke daily or their own sessions and stop automation. Daily identities have no admin scopes. Paired-device credentials, legacy bootstrap tokens and AI agents lack access to administration. Business Center retains its tenant/device grants.

With the admin policy enabled, Factory QA decisions require Owner step-up. Raw Device Bus requests cannot run Claude or start Factory QA directly. Cloud-routed Claude uses the worker's read-only mode. Emergency stop blocks new Device Bus jobs and pauses Factory QA dispatch. Already delivered commands, ordinary chat and native phone actions can continue. Resuming requires Owner step-up. Revoked identities are blocked from authentication and new jobs, and existing sockets are rejected at their next message. Device re-enrollment requires operator review before changing an existing identity.

Budget shows the zero-additional-spend policy. Provider billing is unavailable in Admin Center. PhoneBox commands remain disabled. Audit rows contain action outcomes and account identifiers. Credentials stay in the private store.

## Authentication audit

- **JARVIS and Oracle code.** Legacy private APIs use a shared bootstrap bearer. The paired-device token store authorizes management grants separately. With the admin policy enabled, only the existing Windows worker can use bootstrap credentials for device authentication. Legacy cloud routes with explicit bootstrap requirements retain that transport. Pairing codes expire and are invalidated after repeated failures.
- **Local EspoCRM runtime.** Read-only queries found one active administrator, sixteen active API identities with role assignments and one system identity. The JARVIS adapter uses separate team/API-key profiles. Review the exact roles and MFA of the live EspoCRM administrator separately before cloud activation. [EspoCRM API roles](https://docs.espocrm.com/development/api/)
- **Oracle runtime.** SSH returned `Permission denied (publickey)`. Live service-account, EspoCRM role and administrator/MFA inventory await restored SSH access. No live account settings changed.
