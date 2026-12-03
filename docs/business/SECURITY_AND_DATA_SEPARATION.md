# Security and Data Separation

| Boundary | Proposed control | Required evidence |
| --- | --- | --- |
| Databases and backups | Separate personal and commercial instances or independently credentialed databases. Commercial service identities use scoped roles and tenant filters. Use distinct backup keys, secrets and restore destinations. | Cross-environment denial, cross-tenant ID tampering, point-in-time test and recovery after host loss. |
| Memory | Explicit tenant/project retrieval with separate stores/indexes. Block default personal-memory fallback. | Canary only in personal memory never appears in commercial prompts, logs or results. |
| Credentials | Separate identities for human/admin, worker, each tenant and every provider. Use short-lived scoped capabilities, protected secret storage, rotation and revocation. | Revocation while jobs queue, denied bootstrap access, credential scan and auth audit. |
| Files and logs | Resolve authorized IDs beneath tenant roots, avoid user paths, keep artifacts private, redact raw prompts/PII and expire downloads. Maintain append-only approvals and minimize telemetry. | Traversal rejection, no cross-owner links, retention/deletion rehearsal and portable export. |
| Agent execution | Restrict tools and egress by policy. Treat fetched pages and documents as untrusted data. Read-only research cannot invoke write or spend tools. | Prompt-injection test, redacted structured errors and approval replay rejection. |
| Infrastructure cost | Separate commercial cost center, resource labels and caps. Deny missing estimates and paid egress until authorized. | Usage reconciliation including failures, spend guard and quota evidence. |

The Oracle pilot has scoped demo users, private CRM networking and paired-device grants. It shares a VM with personal reasoning and Device Bus. That is an internal setup, with a shared-host blast radius. Keep real client records out until service, storage, identity and recovery separation have independently passed. Verify both Windows and Samsung with the same server-side rules.
