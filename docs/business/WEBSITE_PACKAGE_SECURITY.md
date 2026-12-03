# Website Package Security and Isolation

Scope is the Windows loopback preview, temporary independent static host and isolated synthetic EspoCRM. Outcome labels apply to the observed evidence below. [Live intake evidence](../../var/business-crm/website-acceptance-78e97fad.json) · [Previous launch scope](../../core/capabilities/launch_proof.py)

| Original control | Outcome | Implementation, actual test and open risk |
| --- | --- | --- |
| authorization | PASS | Existing Host and Origin checks rejected a foreign POST with 403. Native CRM rejected no credential with 401. Paired management tests use separately scoped identities. Public website intake and customer sessions remain outside this test. |
| idor | BLOCKED | Opposite-team direct CRM record reads and writes returned 403. The trusted shared local dashboard still serves allowed artifacts by run ID without an independent tenant principal. Tenant artifact and export checks need an authenticated commercial workspace. |
| exposed-secrets | PASS | Pattern and filename check found no flagged files in either preview or source-export check. Scope excludes undisclosed secrets and other workspace files. |
| server-prices | PASS | Server chose scoped service catalogue prices and returned exact fixed and recurring values in the CRM records. These values are internal estimates. |
| quantity-validation | NOT_APPLICABLE | The lead form selects distinct allowed services and has no quantity or commerce path. Unknown and duplicate service values are invalid. |
| payment-webhook | NOT_APPLICABLE | Both packages lack payment routes and widgets. |
| coupon-replay | NOT_APPLICABLE | Neither site issues or redeems coupons. Inquiry replay was tested separately. |
| privilege-escalation | PASS | Scoped CRM and management regression tests verified team and role denial. Commercial SSO/admin roles remain pending. |
| login-2fa-limits | NOT_APPLICABLE | The static export and synthetic visitor endpoint have no visitor login or 2FA. Intake returned 429 under its per-site rate limit. |
| prompt-injection | NOT_TESTED | Fictional generation strictly parses structured local output. Hostile business source and agent-context isolation were outside the controlled inputs. |
| xss | PASS | Scoped static test verified no executable scripts, restrictive CSP and no raw input in confirmations. Persisted CRM views and broader hostile-input rendering still need coverage before public use. |
| upload-type | NOT_APPLICABLE | This package provides no file upload endpoint or field. |
| git-secrets | PASS | Scoped sprint source, tracked diffs and generated previews passed common credential-pattern scans. Files unrelated to the sprint were outside the scan. |
| sql-injection | NOT_TESTED | Conversion inserts use bound parameters and EspoCRM receives structured requests. SQL injection testing of the deployed database and third-party CRM internals remains open. |
| ssrf | PASS | Static previews made no external resource requests, the local CRM transport is fixed to the isolated container, and the native adapter rejected an unapproved origin. Public research transport remains outside this scoped finding. |
| mcp-permissions | NOT_APPLICABLE | The two tested website paths had no MCP execution. Hosted creative providers need a dedicated permission review. |
| dependency-risks | PASS | Commercial sources use patched Vite 6.4.6 instead of the affected 5.4.10. The official npm audit returned zero known findings for the generated lock in this run. This is not a whole-JARVIS dependency audit. |
| privacy-deletion | BLOCKED | Lead retention/deletion, downstream exports and signed customer-data handling have not been approved or rehearsed. Audit rows store IDs rather than contact values. |
| whatsapp-signature-idempotency | NOT_APPLICABLE | There is no live WhatsApp route in the website package. Separate simulator evidence cannot authorize one. |
| agent-actions | BLOCKED | The tested package offers no outbound actions, the rejected cartoon worker is blocked, and mock upload was never called. A platform-wide gateway for comms, payments, ads, deploys, paid providers and data ingestion remains a release blocker. |

**Additional tenant and resilience evidence:** Alpha and Beta use different server-owned site bindings and scoped native CRM identities. Both wrote one lead through the browser. Raw tenant overrides, malformed fields and non-synthetic domains were rejected. Concurrent exact replays returned 200 and left one lead and one event. The request returned 503 using a deliberately unavailable isolated Docker container target. CRM record scope and a redacted Business Center report were verified. Direct object manipulation used synthetic IDs only. Initial consent and default rates are process-local. Multi-process locking, multi-user artifact and export access, agent memory segregation, future commercial logs and real-data deletion require separate testing. No external scanning was performed.

**PRE_LAUNCH enforcement:** The fictional route requires a reserved .test email and uses a server-owned tenant mapping, consent, validated inputs and a private transport. The source ZIP has no external delivery, payment or advertising tools. No paid providers ran. Misspelled or foreign policy did not exercise a generalized commercial gate because it is still a design. Commercial outreach, payments, invoicing, ads, public deployments and real customer data were not attempted.
