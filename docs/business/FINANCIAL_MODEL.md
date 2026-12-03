# Financial Model

All inputs below are planning assumptions or blanks. No sales, invoices, customer acquisition, published prices or profit claims are evidenced.

Record one row per job attempt with tenant, work type, provider, time, billable units, currency, retries, machine time and disposition. Attach approved provider and hosting figures when available. Separate hosting/domain, fixed subscriptions, payment fees, human delivery/support hours, failed attempts and acquisition effort. Start with a spreadsheet or SQLite export and reconcile cash monthly to actual invoices. Treat working time and compute as costs even at zero provider spend.

| Product | Primary unit | Human time to measure | Recurring or follow-on cost |
| --- | --- | --- | --- |
| Website | Accepted site and separately each maintained site-month | Intake, verified facts, QA, revisions and handover | Hosting/domain, updates, form support |
| Creative | Approved asset by resolution/duration and revisions | Art direction, provenance, edit review | Render time and storage |
| WhatsApp | Approved workflow setup and managed tenant-month | Consent/template review, setup, escalation | Messaging/hosting, monitoring and maintenance |
| Intelligence | Accepted audit | Source verification and editorial review | Refresh cadence and authorized research |
| Conversation | Consented completed report | Support, privacy operations and review | Retention and optional inference |
| Digital assets | Accepted video or asset bundle | Script, rights check, render and creative review | Storage and re-edit/export time |

Let delivery cost be successful direct costs + unrecovered failed-attempt costs + hours × internal labor rate. Allocate fixed overhead separately and time-track it. For proportional payment fee rate f and fixed transaction fee k, break-even price before VAT = (delivery cost + allocated fixed cost + k)/(1−f). Revenue excludes VAT collected where applicable. Gross profit = net revenue less direct delivery cost. Operating profit = gross profit less overhead and acquisition. Cash flow uses dates paid/received and separately tracks taxes and VAT movements. Monthly recurring revenue is contracted active recurring fees, excluding one-time work. Estimate contribution LTV as paid months × monthly contribution plus setup contribution less CAC only once paid cohorts justify the assumptions. Gross margin = gross profit / net revenue, undefined at zero revenue.

Stress-test 0%, 25% and 50% rework cases as hypothetical scenarios. Track support minutes and failed attempts by cohort. Set regular pricing only after measuring completed internal rehearsals and accountant review.

## Sprint 02 observed internal website runs

| Metric | Tav Orven Studio | Velonit Spoke Workshop |
| --- | ---: | ---: |
| Facts stage, including local model request and validation | 10.026 s | 7.609 s |
| Design stage, including local model request | 5.404 s | 4.142 s |
| Local illustration generation | 0.592 s | 0.491 s |
| Combined build and packaging | 12.621 s | 12.430 s |
| Browser QA | 15.734 s | 14.772 s |
| Sum of recorded stage times | 44.377 s | 39.444 s |
| Independent clean build and extraction | 10.152 s | 10.156 s |
| Source ZIP / static export size | 162,094 / 82,290 bytes | 203,538 / 123,658 bytes |

Final run token receipts show two facts attempts for Tav Orven and one for Velonit. Earlier recorded retries include a Windows source reservation failure, two early browser QA cases, and one structured-output failure. Count those attempts as engineering rework when comparing accepted outcomes. No public business research was performed for either fictional concept. Separately isolated model inference time, GPU electricity, active human preparation/review/correction time and recurring host charges were not measured. Known paid provider spend was ILS 0. The four-test live CRM/security check took 15.385 seconds, including automated browser activity and independent management coverage. [Sprint evidence](BUSINESS_SPRINT_02_REPORT.md)

For a hypothetical case with a specified founder rate and a measured wall-plug price, define delivery cost as (active hours × hourly rate) + (compute kWh × tariff) + hosting/domain allocation + maintenance/rework allocation. Enter each variable explicitly. Keep unmeasured human time, failed attempt cost and customer support out of any claim of validated margin.

## Marketplace scenarios

The Business Operations research panel uses explicit currency, FX, included VAT, royalty basis, transaction and fulfillment costs, returns, setup and inventory assumptions. It models income-tax/social-contribution and foreign withholding as separate cash reserves. Reconcile credits and avoid double-counting after accountant review. Fees may have different assessable bases by channel. The calculator uses the listed price as its fee base and supports entering an equivalent fee or fixed amount. It estimates operating break-even and half-volume sensitivity. Monthly figures assume a user-supplied sales volume. Osek Murshe is a provisional structure with registration, bookkeeping and tax steps still subject to applicable review and founder authorization. [Dated sources and assumptions](../../cloud_core/app/marketplace_evidence.json)
