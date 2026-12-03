# Commercial Activation Policy

Proposed configuration. Unset, unreadable, invalid or expired policy denies the action. The current mode is PRE_LAUNCH.

```yaml
business_operations:
  mode: PRE_LAUNCH
  commercial_activation_approved: false
  official_discharge_verified: false
  legal_review_completed: false
  external_customer_outreach: false
  public_commercial_deployment: false
  automated_sales_enabled: false
  payments_enabled: false
  invoicing_enabled: false
  paid_api_budget: 0
  paid_api_currency: ILS
  paid_generation_enabled: false
  automatic_content_publishing: false
  customer_data_processing_enabled: false
```

Human check of actual discharge and applicable permission is recorded as a restricted approval decision with date, reviewer and reference. Never derive it from time, conversation, inferred status or an uploaded document alone. Legal and privacy reviewers sign the applicable scope before the founder explicitly activates an environment. Avoid storing underlying service paperwork in JARVIS.

| Operation | Additional execution prerequisites |
| --- | --- |
| Email, WhatsApp, outreach and automated sales | Valid tenant, account, approved recipient/channel/use, consent where applicable, suppression check and binding message approval. |
| Payments and invoicing | Enabled individually with lawful entity and accounts, verified totals, idempotency, reconciliation and human approval. |
| Deployment and content publishing | Approved artifact digest, domain/account, target, rollback, content rights and human review. |
| Paid providers and ads | Explicit key, operation, currency, start/end and hard cap. Reserve spend atomically before requests and seek renewed approval for provider changes. |
| Customer data | Approved data purpose, minimization, contractual basis/DPA where applicable, consent and retention handling, scoped access and export/delete flows. |

Check in both API/tool gateway and worker immediately before effect. Revalidate delayed or retried work, affected credentials and policy generation. Use server-owned policy, audited approvals bound to request parameters and single use identifiers. Test denial under missing state, tampering, direct API calls, concurrency, fallback and revocation. Emergency disable stops new external effects and cancels queued authorizations. Synthetic dry runs and local drafts can continue under the internal scope.
