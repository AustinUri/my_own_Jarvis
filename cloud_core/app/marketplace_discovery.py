"""Bounded, read-only marketplace sourcing and evidence-ranked scenarios."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from functools import lru_cache
import json
import math
import os
import re
from threading import Lock
from time import monotonic
from typing import Literal
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .management_marketplace import Money, Scenario, calculate, data


Model = Literal['digital', 'pod', 'wholesale', 'dropshipping']
Channel = Literal['etsy', 'gumroad', 'amazon-kdp', 'amazon-merch', 'amazon-fba', 'amazon-merchant', 'ebay']
MODELS = {
    'digital': ('Original digital product', ('etsy', 'gumroad'), 2),
    'pod': ('Original print on demand', ('etsy', 'amazon-kdp', 'amazon-merch', 'ebay'), 3),
    'wholesale': ('Wholesale resale', ('ebay', 'amazon-fba', 'amazon-merchant'), 4),
    'dropshipping': ('Wholesale dropshipping', ('ebay', 'amazon-merchant'), 5),
}
CHANNELS = {
    'etsy': ('Etsy', 'https://www.etsy.com/search?', 'q', ('etsy', 'etsyRights')),
    'gumroad': ('Gumroad', 'https://gumroad.com/discover?', 'query', ('gumroad', 'gumroadFees')),
    'amazon-kdp': ('Amazon KDP', 'https://www.amazon.com/s?i=stripbooks&', 'k', ('kdp', 'kdpRights')),
    'amazon-merch': ('Amazon Merch on Demand', 'https://www.amazon.com/s?', 'k', ('merch',)),
    'amazon-fba': ('Amazon Seller Central / FBA', 'https://www.amazon.com/s?', 'k', ('seller', 'fba')),
    'amazon-merchant': ('Amazon Seller Central', 'https://www.amazon.com/s?', 'k', ('seller', 'amazonDrop')),
    'ebay': ('eBay', 'https://www.ebay.com/sch/i.html?', '_nkw', ('ebay', 'ebayDrop')),
}
OBSERVATION_HOSTS = {
    'etsy': {'etsy.com', 'www.etsy.com'}, 'gumroad': {'gumroad.com', 'www.gumroad.com'},
    'ebay': {'ebay.com', 'www.ebay.com', 'ebay.co.uk', 'www.ebay.co.uk'},
}
AMAZON_HOSTS = {'amazon.com', 'www.amazon.com', 'amazon.co.uk', 'www.amazon.co.uk'}
WIKI = 'https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia.org/all-access/user/'
BOOKS = 'https://openlibrary.org/search.json?'
APPLE_BOOKS = 'https://itunes.apple.com/search?'
PRINTFUL = 'https://api.printful.com/products'
EBAY = 'https://api.ebay.com/buy/browse/v1/item_summary/search?'
_books_lock = Lock()
_next_books_request = 0.0


def options():
    return [{'model': model, 'channel': channel, 'label': f'{label} · {CHANNELS[channel][0]}'}
            for model, (label, channels, _) in MODELS.items() for channel in channels]


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Offer(Strict):
    model: Model
    channel: Channel
    scenario: Scenario


class Observation(Strict):
    channel: Channel
    url: str = Field(max_length=260)
    observed_on: date
    metric: Literal['comparable-listings', 'reported-sales-30d']
    count: int = Field(ge=0, le=1_000_000)

    @field_validator('url')
    @classmethod
    def market_url(cls, value, info):
        host = urlsplit(value).hostname
        if host not in OBSERVATION_HOSTS.get(info.data.get('channel'), AMAZON_HOSTS):
            raise ValueError('Use the official marketplace URL for that channel.')
        return public_reference(value)


def public_reference(value):
    url = urlsplit(value)
    if url.scheme != 'https' or url.username or url.password or url.port or not url.hostname or not url.path:
        raise ValueError('Use a public HTTPS evidence link without credentials or custom ports.')
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,24}', url.hostname):
        raise ValueError('Use a public domain for evidence.')
    # Operator links are references only. Drop query strings/fragments so private parameters stay local.
    return f'https://{url.hostname}{url.path}'


class Supplier(Strict):
    name: str = Field(min_length=2, max_length=90)
    catalog: str = Field(max_length=260)
    reviewed_on: date
    product: str = Field(min_length=2, max_length=90)
    minimum_order: int | None = Field(default=None, ge=1, le=100_000)
    unit_quote: Money | None = None
    currency: Literal['USD', 'EUR', 'ILS'] = 'USD'
    wholesale_agreement_reviewed: bool = False

    @field_validator('catalog')
    @classmethod
    def safe_catalog(cls, value):
        return public_reference(value)


class Discovery(Strict):
    query: str = Field(min_length=3, max_length=90, pattern=r"^[\w][\w .,'’&()+/-]+$")
    wiki_article: str | None = Field(default=None, min_length=2, max_length=100, pattern=r"^[\w][\w .,'’&()+/-]+$")
    pod_format: str | None = Field(default=None, min_length=2, max_length=60, pattern=r"^[\w][\w .,'’&()+/-]+$")
    offers: list[Offer] = Field(default_factory=list, max_length=11)
    observations: list[Observation] = Field(default_factory=list, max_length=10)
    suppliers: list[Supplier] = Field(default_factory=list, max_length=5)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read(url, maximum, headers=None):
    request = Request(url, headers={'User-Agent': 'JARVIS Marketplace Research/1.0 (read-only)',
                                    'Accept': 'application/json', **(headers or {})})
    with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=6) as response:
        payload = response.read(maximum + 1)
    if len(payload) > maximum:
        raise ValueError('Public response exceeds the size limit.')
    return json.loads(payload)


@lru_cache(maxsize=2)
def printful_catalog(utc_hour):
    return read(PRINTFUL, 4_000_000)['result']


def terms(text):
    return set(re.findall(r'\w+', text.casefold()))


def printful(format_name, now):
    requested = terms(format_name)
    catalog = printful_catalog(now.strftime('%Y%m%d%H'))
    matches = sorted((row for row in catalog
                      if not row.get('is_discontinued')
                      and requested <= terms(f"{row.get('type_name', '')} {row.get('title', '')}")
                      and type(row.get('id')) is int and row['id'] > 0),
                     key=lambda row: (len(terms(row['title'])), row['id']))
    if not matches:
        return {'source': PRINTFUL, 'matches': [], 'status': 'no-catalog-match'}
    url = f"{PRINTFUL}/{matches[0]['id']}"
    detail = read(url, 2_000_000)['result']
    product = detail['product']
    if product.get('is_discontinued') or product.get('id') != matches[0]['id']:
        raise ValueError('Catalog identity or availability changed.')
    prices = []
    for variant in detail['variants']:
        price = str(variant.get('price', ''))
        if variant.get('in_stock') is True and re.fullmatch(r'[0-9]{1,7}(?:\.[0-9]{1,4})?', price):
            prices.append(Decimal(price))
    return {'source': url, 'status': 'verified-catalog', 'supplier': 'Printful',
            'product': product['title'][:150], 'observed_at': now.isoformat(), 'confidence': 'first-party catalog',
            'base_price_min': str(min(prices)) if prices else None, 'currency': product.get('currency'),
            'in_stock_priced_variants': len(prices),
            'limit': 'Catalog verification only. Check exact variant, destination, shipping, tax and production rights.'}


def wikimedia(article, now):
    newest = now.date() - timedelta(days=2)
    article = quote(article.replace(' ', '_'), safe='')
    url = f'{WIKI}{article}/daily/{newest-timedelta(days=29):%Y%m%d}00/{newest:%Y%m%d}00'
    raw = read(url, 100_000)
    buckets = {item['timestamp']: item['views'] for item in raw['items']
               if type(item['views']) is int and item['views'] >= 0}
    days = [(newest-timedelta(days=offset)).strftime('%Y%m%d00') for offset in range(30)]
    observed = [buckets[day] for day in days if day in buckets]
    return {'source': url, 'status': 'observed' if observed else 'unavailable', 'observed_at': now.isoformat(),
            'through': newest.isoformat(), 'days': len(observed), 'views_30d': sum(observed) if len(observed) == 30 else None,
            'confidence': 'primary for public article traffic, weak for product demand',
            'limit': 'Topic interest only. Marketplace demand and sales remain unverified.'}


@lru_cache(maxsize=128)
def book_response(query, utc_day):
    global _next_books_request
    url = BOOKS + urlencode({'q': query, 'fields': 'key,title,first_publish_year', 'limit': 6})
    with _books_lock:
        if monotonic() < _next_books_request:
            raise ValueError('Open Library request paused to respect its public API rate limit.')
        _next_books_request = monotonic() + 1
    return url, read(url, 100_000), datetime.now(timezone.utc).isoformat()


def books(query, now):
    url, results, observed_at = book_response(query, now.date())
    titles = [{'name': row['title'][:150], 'url': 'https://openlibrary.org' + row['key']}
              for row in results['docs'] if isinstance(row.get('title'), str)
              and re.fullmatch(r'/works/OL[0-9]+W', str(row.get('key', '')))]
    count = results.get('numFound')
    return {'source': url, 'status': 'observed', 'observed_at': observed_at, 'titles': titles,
            'count': count if type(count) is int and count >= 0 else None,
            'confidence': 'public bibliography; adjacent competition for publishing only'}


@lru_cache(maxsize=128)
def apple_catalog(query, utc_day):
    url = APPLE_BOOKS + urlencode({'term': query, 'country': 'us', 'entity': 'ebook', 'limit': 12})
    data = read(url, 240_000)
    return url, data['results'][:12], datetime.now(timezone.utc).isoformat()


def apple_books(query, now):
    url, rows, observed_at = apple_catalog(query, now.date())
    requested = terms(query)
    entries = []
    for item in rows:
        if not isinstance(item, dict) or item.get('kind') != 'ebook' or not isinstance(item.get('trackName'), str):
            continue
        if not requested <= terms(item['trackName']):
            continue
        try:
            reference = public_reference(str(item.get('trackViewUrl', '')))
        except ValueError:
            continue
        if urlsplit(reference).hostname != 'books.apple.com':
            continue
        price = item.get('price')
        entries.append({'name': item['trackName'][:150], 'url': reference,
                        'price': price if type(price) in (int, float) and math.isfinite(price) and price >= 0 else None,
                        'currency': item.get('currency')})
    return {'source': url, 'status': 'observed', 'observed_at': observed_at,
            'sample_count': len(entries), 'listings': entries,
            'confidence': 'first-party sample of title-matched US ebooks; asking prices, not sales or total supply'}


def ebay(query, token, now):
    url = EBAY + urlencode({'q': query, 'limit': 8})
    results = read(url, 350_000, {'Authorization': 'Bearer ' + token, 'X-EBAY-C-MARKETPLACE-ID': 'EBAY_US'})
    listings = []
    for row in results.get('itemSummaries', [])[:8]:
        try:
            item = public_reference(row['itemWebUrl'])
            if urlsplit(item).hostname not in OBSERVATION_HOSTS['ebay']:
                continue
            price = row.get('price', {})
            listings.append({'name': row['title'][:150], 'url': item, 'price': price.get('value'),
                             'currency': price.get('currency')})
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    total = results.get('total')
    return {'source': url, 'status': 'observed', 'observed_at': now.isoformat(),
            'count': total if type(total) is int and total >= 0 else None, 'listings': listings,
            'confidence': 'primary for active US listings and asking prices; sold units unavailable'}


def freshness(observed, today):
    age = (today - observed).days
    if age < 0:
        raise HTTPException(422, 'Evidence dates cannot be in the future.')
    return 'fresh' if age <= 30 else 'stale'


def discover(body, now=None):
    now = now or datetime.now(timezone.utc)
    offers = {(offer.model, offer.channel): offer.scenario for offer in body.offers}
    if len(offers) != len(body.offers) or any(channel not in MODELS[model][1] for model, channel in offers):
        raise HTTPException(422, 'Use one scenario per supported model and marketplace combination.')
    estimates = {key: calculate(scenario) for key, scenario in offers.items()}
    observations = [{**item.model_dump(mode='json'), 'freshness': freshness(item.observed_on, now.date()),
                     'confidence': 'operator-reported'} for item in body.observations]
    suppliers = [{**item.model_dump(mode='json'), 'freshness': freshness(item.reviewed_on, now.date()),
                  'confidence': 'operator-reported; supplier authorization independently unverified'}
                 for item in body.suppliers]
    token = os.getenv('JARVIS_EBAY_PUBLIC_BROWSE_TOKEN', '').strip()
    with ThreadPoolExecutor(max_workers=5) as pool:
        requests = {'topic': pool.submit(wikimedia, body.wiki_article or body.query, now),
                    'books': pool.submit(books, body.query, now),
                    'apple_books': pool.submit(apple_books, body.query, now)}
        if body.pod_format:
            requests['pod'] = pool.submit(printful, body.pod_format, now)
        if token:
            requests['ebay'] = pool.submit(ebay, body.query, token, now)
        evidence = {'pod': {'status': 'format-not-specified'}, 'ebay': {'status': 'not-configured'}}
        for source, future in requests.items():
            try:
                evidence[source] = future.result()
                result = evidence[source]
                if result.get('observed_at'):
                    result['freshness'] = 'fresh'
            except (OSError, ValueError, KeyError, AttributeError, TypeError, InvalidOperation):
                evidence[source] = {'status': 'unavailable'}
    references = data()['sources']
    items = []
    for model, (label, channels, legal_risk) in MODELS.items():
        for channel in channels:
            name, base, key, policies = CHANNELS[channel]
            search = base + urlencode({key: body.query})
            related = sorted((item for item in observations if item['channel'] == channel),
                             key=lambda item: item['observed_on'], reverse=True)
            fresh = [item for item in related if item['freshness'] == 'fresh']
            sales = next((item['count'] for item in fresh if item['metric'] == 'reported-sales-30d'), None)
            competition = evidence['ebay'].get('count') if channel == 'ebay' else None
            competition_source = 'eBay Browse'
            if competition is None:
                competition = next((item['count'] for item in fresh if item['metric'] == 'comparable-listings'), None)
                competition_source = 'operator-reported' if competition is not None else 'unavailable'
            candidate = {'model': model, 'channel': channel, 'name': f'{body.query} · {label}', 'marketplace': name,
                         'reference': search, 'observations': related, 'competition': competition,
                         'competition_source': competition_source, 'reported_sales_30d': sales,
                         'policies': [references[item] for item in policies], 'legal_risk': legal_risk,
                         'readiness': 'research-only'}
            if model == 'dropshipping':
                candidate['sourcing_gate'] = 'Verify a wholesale agreement and the marketplace fulfillment rules. Retail arbitrage stays excluded.'
            elif model == 'wholesale':
                candidate['sourcing_gate'] = 'Verify resale authorization, landed costs, minimum order and return terms.'
            estimate = estimates.get((model, channel))
            score = None
            if estimate:
                net = Decimal(estimate['ils']['monthly_cash_after_reserves'])
                startup = Decimal(estimate['ils']['startup_cash'])
                score = (max(-25, min(25, int(net / 75))) - min(20, int(startup / 200)) - legal_risk * 5
                         + (min(10, int(3*math.log1p(sales))) if sales is not None else 0)
                         - (min(12, int(2*math.log1p(competition))) if competition is not None else 6))
                if model == 'pod' and evidence['pod']['status'] == 'verified-catalog' and channel in {'etsy', 'ebay'}:
                    price = evidence['pod'].get('base_price_min')
                    scenario = offers[model, channel]
                    if (price and evidence['pod'].get('currency') == scenario.currency
                            and scenario.product_cost < Decimal(price)):
                        candidate['financial_warning'] = 'Product cost is below the observed supplier catalog minimum.'
                        score -= 15
                if model in {'wholesale', 'dropshipping'}:
                    current_quotes = [lead for lead in suppliers if lead['freshness'] == 'fresh'
                                      and lead['unit_quote'] is not None and lead['currency'] == offers[model, channel].currency]
                    if not current_quotes:
                        candidate['financial_warning'] = 'Supplier quote unavailable. The unit cost is unverified.'
                        score -= 8
                    elif offers[model, channel].product_cost < min(Decimal(lead['unit_quote']) for lead in current_quotes):
                        candidate['financial_warning'] = 'Product cost is below all supplied quotes in the scenario currency.'
                        score -= 15
            candidate.update(score=score, estimate=estimate)
            notes = [
                f'PRE_LAUNCH discovery · {name} · {now.date()}',
                f'Legal risk {legal_risk}/5 · Research score {score if score is not None else "unranked"}.',
                f'Reported 30-day sales: {sales if sales is not None else "unavailable"}. '
                f'Comparable listings: {competition if competition is not None else "unavailable"} ({competition_source}).',
            ]
            if estimate:
                scenario = offers[model, channel]
                notes.append(f"Scenario only: {estimate['ils']['monthly_cash_after_reserves']} ILS/month after reserves, "
                             f"{estimate['ils']['startup_cash']} ILS startup at {scenario.monthly_units} units/month. "
                             f"Unit price {scenario.price}, cost {scenario.product_cost}, fulfillment {scenario.fulfillment} "
                             f"{scenario.currency}; FX {scenario.fx_to_ils} ILS/{scenario.currency}.")
            if candidate.get('financial_warning'):
                notes.append(candidate['financial_warning'])
            if evidence['topic'].get('views_30d') is not None:
                notes.append(f"Wikipedia topic views only, through {evidence['topic']['through']}: "
                             f"{evidence['topic']['views_30d']} over 30 days. {evidence['topic']['source']}")
            if evidence['apple_books']['status'] == 'observed' and channel in {'amazon-kdp', 'gumroad', 'etsy'}:
                notes.append(f"Adjacent ebook listing sample (US): {evidence['apple_books']['sample_count']}. "
                             f"{evidence['apple_books']['source']}")
            if model == 'pod' and evidence['pod']['status'] == 'verified-catalog' and channel in {'etsy', 'ebay'}:
                notes.append('First-party POD catalog: ' + evidence['pod']['source'])
            for observation in related[:2]:
                notes.append(f"{observation['metric']} ({observation['freshness']}, operator-reported) "
                             f"{observation['observed_on']}: {observation['url']}")
            if candidate.get('sourcing_gate'):
                notes.append(candidate['sourcing_gate'])
            notes.append('Verify seller eligibility, licensing, delivered costs and supplier terms before activation.')
            candidate['research_draft'] = {'name': candidate['name'][:100], 'reference': search[:300],
                                           'notes': '\n'.join(notes)[:1500]}
            items.append(candidate)
    items.sort(key=lambda item: (item['score'] is None, -(item['score'] or 0), item['legal_risk'], item['channel']))
    return {'query': body.query, 'mode': 'PRE_LAUNCH', 'observed_at': now.isoformat(), 'evidence': evidence,
            'opportunities': items, 'supplier_leads': suppliers,
            'ranking': 'Scenario profit, startup cash, reported sales, competition and legal risk. '
                       'Article traffic and catalog matches never count as sales.'}
