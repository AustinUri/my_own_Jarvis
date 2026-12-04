# Marketplace Opportunity & Sourcing

In the local synthetic Business Operations workspace, open **Marketplace research → Discover opportunities**. Enter a public niche keyword. Optionally enter the exact English Wikipedia title and a physical format to look up in Printful, such as a tote bag. Discovery evaluates digital products, POD, wholesale resale and dropshipping across the channel combinations supported by Etsy, Gumroad, Amazon and eBay. The nine reference studies remain available.

Add a financial scenario for each combination you want ranked. Set likely sale price, monthly units, currency conversion, costs, fees, inventory, reserves, royalties and taxes as applicable. Scores use modeled monthly cash, startup cash, competition, separately labeled reported sales and structural legal risk. A missing scenario leaves the option unranked. A Printful catalog minimum can flag an implausible cost assumption. Owner-provided wholesale quotes can flag a lower assumed cost in the same currency. Check landed cost, supplier authorization, platform permission and product rights separately before any launch. These are research comparisons with assumed unit volumes.

## Evidence definitions

- [Wikimedia Pageviews](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/documentation/getting-started.html) measures public topic interest. The report includes the UTC end date and returns a 30-day figure only when all 30 daily buckets are available.
- [Apple Search API](https://developer.apple.com/library/archive/documentation/AudioVideo/Conceptual/iTuneSearchAPI/) supplies a small US Apple Books comparison sample with title matches and asking prices, without artwork or previews. [Open Library](https://openlibrary.org/developers/api) provides adjacent publishing bibliography when reachable.
- [Printful Catalog API](https://developers.printful.com/docs/edm/) verifies a first-party product, currency and minimum list price across observed in-stock variants for the requested format. Verify the exact variant, destination and delivered costs separately. Imported wholesale supplier leads are labeled operator-reported and require independent agreement and authorization checks.
- [eBay Browse](https://developer.ebay.com/develop/api/buy/browse_api) can read active US listings if the local service already has an authorized application token supplied privately as JARVIS_EBAY_PUBLIC_BROWSE_TOKEN. No token is provisioned by discovery. Other marketplace data can be supplied as dated observations acquired using authorized operator tools. Observations older than 30 days stay visible as stale and have no ranking weight.

The service sends the public query only to fixed official endpoints. It does not visit imported URLs. It strips URL query parameters and fragments from imported evidence. **Save as research draft** writes to the active synthetic business's existing Competitor Intelligence collection. Observation notes, source links and financial assumptions stay separate from approved records and live operations.

The eBay and Amazon dropshipping options remain research-only and require wholesale terms, seller responsibility for fulfillment and platform review. [eBay product sourcing policy](https://www.ebay.com/help/selling/listings/dropshipping?id=4176)

## Local acceptance on December 4, 2026

### Profit optimization checkpoint

Marketplace scenarios and Listing Factory share the existing calculator. At the supplied volume, it reports the first cent that breaks even and the first cent with positive monthly cash after income and withholding reserves. Startup costs stay separate. Sensitivity applies a one-percentage-point increase to fees and returns, or a one-currency-unit increase per sale to shipping and ad costs. Business Operations ranks synthetic ledger products by recorded net. These outputs are advisory. Future work can add editable stress increments and approval to import real cost evidence.

Each scope ran through the actual JARVIS management API using a synthetic tenant, produced eleven research candidates and saved a draft. No seller accounts, quotes or orders were created. Wikipedia counts cover complete UTC days through December 2, 2026.

| Niche | Wikipedia views over 30 days | Apple Books matches in sample | Verified Printful catalog match |
| --- | ---: | ---: | --- |
| Sourdough | 29,278 | 12 | [All-Over Print Apron](https://api.printful.com/products/894) |
| Birdwatching | 5,107 | 6 | [Spiral Notebook](https://api.printful.com/products/474) |
| Pickleball | 59,973 | 12 | [Clear Tote Bag](https://api.printful.com/products/888) |

Open Library timed out and no eBay token was configured during acceptance. Market sales and wholesale agreements remained unverified.
