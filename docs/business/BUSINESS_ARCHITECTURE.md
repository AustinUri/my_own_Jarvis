# Business Operations Architecture

**Proposed.** Business Center is the commercial workspace and EspoCRM is the tenant-scoped record system. The existing Workspace dashboard and Android companion consume the same authenticated management routes. Oracle holds CRM, approvals, statuses and durable queue state. The Windows worker takes compute-bound jobs only when connected. Extend Agent Router and Skill Fabric for typed workflows and allowlisted tools. Keep platform-neutral services separate from device adapters. Retain the existing Android phone, device bus, reasoning and personal memory contracts.

| Domain | Primary execution | Required human decision |
| --- | --- | --- |
| Company strategy | Owner decision log with deterministic metrics | Product and budget choices |
| Competitor intelligence | Bounded research workflow with citations, date and evidence type | Review comparison and material claims |
| Product development | Existing Coding Engine and factory adapters with scoped repo access | Scope, release and rollback |
| Website Factory | Typed intake, source generation, build, QA and export | Facts, design and delivery |
| Creative Factory | Local render and model workers with asset provenance | Rights, brand and delivery |
| WhatsApp automation | Deterministic consent, webhook, idempotency and routing with scoped drafting | Handoffs, templates and send scope |
| Business intelligence | Verified Facts and deterministic dashboard calculations | Approve commercial interpretation |
| Sales and marketing | CRM stages, inquiry rules and plan drafts | Offer, campaign and individual send authorization |
| Customer management | EspoCRM records and role-scoped CRUD | Grants and sensitive retention |
| Finance and profitability | Ledger import, deterministic cost allocation and reconciliation | Accountant classification and price decisions |
| Legal and compliance | Policy checks and dated evidence register | Qualified review and activation |
| Quality assurance | Browser/build, security and proof checks with retained receipts | Visual and editorial acceptance |
| Security and privacy | Server policy, identity, data lifecycle and audit | Privilege changes and risk acceptance |
| Digital assets and content | Existing factory queue, licenses, export and approval records | Release and publishing |

Each job carries environment, tenant, principal, operation, input references, budget, approval ID and expiry. Resolve grants at dispatch and completion. Workers fetch narrowly scoped artifacts and return checksummed receipts. Use independent commercial execution roots and credentials before real customer use. The existing paired-device pilot provides a reusable adapter, while customer identity and production isolation remain separate work. Use deterministic tools for authorization, monetary maths, exports and publishing decisions.
