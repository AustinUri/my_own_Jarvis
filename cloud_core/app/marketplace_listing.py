"""Synthetic listing drafts and offline, approval-gated marketplace handoffs."""

from collections import Counter
from datetime import date
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from typing import Literal
from zipfile import BadZipFile, ZIP_STORED, ZipFile, is_zipfile

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from core.capabilities.media_assets import authorized
from . import management_commerce as commerce
from .management_marketplace import Scenario, calculate


ROOT = Path(__file__).resolve().parents[2]
REVIEWED = date(2026, 12, 4)
MAX_FILE = 4 * 1024 * 1024
ID = commerce.ID
Platform = Literal['amazon-kdp', 'amazon-seller', 'ebay', 'etsy', 'gumroad']
FileRole = Literal['cover', 'manuscript', 'image', 'download']
POLICIES = {
    'amazon-kdp': ('Amazon KDP', 199, 7, 50, 'Manual KDP Bookshelf; no KDP listing write interface verified.',
        ('https://kdp.amazon.com/en_US/help/topic/G201097560', 'https://kdp.amazon.com/en_US/help/topic/G201298500',
         'https://kdp.amazon.com/en_US/help/topic/G200672390', 'https://kdp.amazon.com/en_US/help/topic/G202172740',
         'https://kdp.amazon.com/en_US/help/topic/G201857950', 'https://kdp.amazon.com/en_US/help/topic/G200645690')),
    'amazon-seller': ('Amazon Seller', 75, 8, 48, 'SP-API Listings Items and Product Type Definitions documented; connector disabled.',
        ('https://sellercentral.amazon.com/gp/help/external/YTR6SYGFA5E3EQC',
         'https://sellercentral.amazon.com/gp/help/external/help.html?itemID=201808410&language=en_US',
         'https://developer-docs.amazon.com/sp-api/lang-en_EN/docs/manage-product-listings-guide')),
    'ebay': ('eBay', 80, 8, 48, 'Inventory API and publishOffer documented; connector disabled.',
        ('https://www.ebay.com/sellercenter/listings/create-listings',
         'https://www.ebay.com/help/policies/protecting-intellectual-property/vero-program?id=4349',
         'https://www.ebay.com/help/selling/listings/dropshipping?id=4176',
         'https://developer.ebay.com/develop/api/sell/inventory_api/inventory_item/createorreplaceinventoryitem')),
    'etsy': ('Etsy', 140, 13, 20, 'Open API createDraftListing and updateListing documented; connector disabled.',
        ('https://help.etsy.com/hc/en-us/articles/115015628707-How-to-Create-a-Listing',
         'https://help.etsy.com/hc/en-us/articles/360000336307-How-to-Use-Tags-to-Get-Found-in-Search',
         'https://www.etsy.com/legal/creativity/', 'https://developers.etsy.com/documentation/tutorials/listings/')),
    'gumroad': ('Gumroad', 100, 8, 35, 'Official product MCP supports drafts and publishing; connector disabled.',
        ('https://gumroad.com/prohibited', 'https://gumroad.com/help/article/60-adding-a-cover-image',
         'https://gumroad.com/help/article/355-connect-ai-assistants-to-gumroad')),
}
FORMATS = {
    'amazon-kdp': {'ebook', 'paperback'}, 'amazon-seller': {'physical'}, 'ebay': {'physical'},
    'etsy': {'physical', 'digital'}, 'gumroad': {'digital'},
}
POLICY_REVIEW_DAYS = 90


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Asset(Strict):
    role: FileRole
    record: str = Field(pattern=ID)


class Brief(Strict):
    request_id: str = Field(pattern=ID)
    platform: Platform
    product: str = Field(pattern=ID)
    channel: str = Field(pattern=ID)
    commercial_license: str = Field(pattern=ID)
    research: str | None = Field(default=None, pattern=ID)
    supplier_contract: str | None = Field(default=None, pattern=ID)
    format: Literal['ebook', 'paperback', 'digital', 'physical']
    source: Literal['original', 'owned-stock', 'wholesale', 'dropshipping', 'production-partner']
    category: str = Field(min_length=2, max_length=90)
    summary: str = Field(min_length=24, max_length=1000)
    specifications: list[str] = Field(default_factory=list, max_length=8)
    keyword_seeds: list[str] = Field(default_factory=list, max_length=18)
    creator_or_brand: str = Field(default='', max_length=80)
    sku: str = Field(default='', pattern=r'^[A-Za-z0-9._-]{0,50}$')
    condition: Literal['new', 'used', 'not-applicable'] = 'not-applicable'
    dispatch_from: str = Field(default='', max_length=70)
    ai_generated: list[Literal['text', 'images', 'translations']] = Field(default_factory=list, max_length=3)
    ai_assisted: bool = False
    facts_and_rights_reviewed: bool = False
    assets: list[Asset] = Field(default_factory=list, max_length=4)
    scenario: Scenario


def schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS management_listing_packages (
        business TEXT NOT NULL, listing TEXT NOT NULL, request_id TEXT NOT NULL,
        fingerprint TEXT NOT NULL, brief TEXT NOT NULL, snapshot TEXT NOT NULL,
        PRIMARY KEY(business,listing), UNIQUE(business,request_id))''')


def saved(db, business, listing):
    return db.execute('SELECT * FROM management_listing_packages WHERE business=? AND listing=?',
                      (business, listing)).fetchone()


def linked(db, business, ident, kind, *, approved=True, evidence=False):
    entry = commerce.output(commerce.record(db, business, ident))
    if entry['kind'] != kind:
        raise HTTPException(422, f'Select a {kind} record in this business.')
    if (approved and entry['state'] != 'approved') or (evidence and not entry['reference']):
        raise HTTPException(409, f'Approve the {kind} record and attach required evidence first.')
    if entry['due'] and date.fromisoformat(entry['due']) < date.today():
        raise HTTPException(409, f'The {kind} record has expired.')
    return entry


def license_record(db, business, ident):
    license = linked(db, business, ident, 'license', evidence=True)
    linked(db, business, license['links']['ip'], 'ip', evidence=True)
    if contract := license['links'].get('contract'):
        linked(db, business, contract, 'contract', evidence=True)
    return license


def roles(brief):
    if brief.platform == 'amazon-kdp':
        return {'cover', 'manuscript'}
    if brief.format == 'digital':
        return {'cover' if brief.platform == 'gumroad' else 'image', 'download'}
    return {'image'}


def review_archive(raw, *, ebook):
    with ZipFile(BytesIO(raw)) as archive:
        rows = archive.infolist()
        names = {row.filename.casefold() for row in rows}
        if (not rows or len(rows) > (250 if ebook else 100) or len(names) != len(rows)
                or sum(row.file_size for row in rows) > 30*1024**2):
            raise ValueError('Archive exceeds local review limits.')
        for row in rows:
            filename = row.filename
            if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 /_.-]{0,120}', filename) or '..' in filename
                    or row.flag_bits & 1 or (row.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError('Archive has unsafe or encrypted members.')
            if not ebook and ('/' in filename or Path(filename).suffix.lower() not in
                              {'.pdf', '.txt', '.csv', '.jpg', '.jpeg', '.png', '.mp3', '.wav'}):
                raise ValueError('Digital ZIP format is outside the supported export profile.')
        if ebook:
            entry = archive.getinfo('mimetype')
            if (entry.file_size != 20 or archive.read(entry) != b'application/epub+zip'
                    or 'meta-inf/container.xml' not in names):
                raise ValueError('Invalid EPUB package.')
        if archive.testzip() is not None:
            raise ValueError('Archive checksum failed.')


def asset_file(db, business, pick, brief):
    try:
        from PIL import Image
    except ImportError:
        raise HTTPException(503, 'Install the repository image dependency to validate a listing asset.') from None

    item = linked(db, business, pick.record, 'asset', evidence=True)
    license_record(db, business, item['links']['license'])
    project = f'{business[:12]}-{pick.record}'
    prefix = f'media:{project}:'
    if not item['reference'].startswith(prefix):
        raise HTTPException(409, f'Bind the {pick.role} asset to its private media manifest.')
    filename = item['reference'][len(prefix):]
    try:
        manifests = authorized(ROOT, project, scope='export', extra_extensions={'.epub', '.pdf', '.zip'},
                               maximum=MAX_FILE)
        match = next(row for row in manifests if Path(row['path']).name == filename and 'commercial' in row['scope'])
        path = ROOT / match['path']
        if path.resolve() != path:
            raise ValueError('Asset moved.')
        with path.open('rb') as stream:
            raw = stream.read(MAX_FILE + 1)
        if len(raw) > MAX_FILE or sha256(raw).hexdigest() != match['sha256']:
            raise ValueError('Asset bytes changed.')
        suffix = path.suffix.lower()
        paperback_cover = pick.role == 'cover' and brief.format == 'paperback'
        if paperback_cover or (pick.role in {'download', 'manuscript'} and suffix == '.pdf' and brief.format != 'ebook'):
            if suffix != '.pdf' or not raw.startswith(b'%PDF-') or not raw.rstrip().endswith(b'%%EOF'):
                raise ValueError('A PDF file is required.')
        elif pick.role in {'image', 'cover'}:
            with Image.open(BytesIO(raw), formats=['JPEG', 'PNG']) as image:
                low = 1000 if brief.platform == 'amazon-seller' else 500
                ebook_cover = pick.role == 'cover' and brief.format == 'ebook'
                if (min(image.size) < low or max(image.size) > 10000 or (ebook_cover and
                        (image.format != 'JPEG' or image.width < 625 or image.height < 1000 or image.height <= image.width))):
                    raise ValueError('Image dimensions are outside this export profile.')
                if suffix not in {'.jpg', '.png'} or (image.format == 'JPEG') != (suffix == '.jpg'):
                    raise ValueError('Image extension disagrees with encoding.')
                image.verify()
        elif suffix == '.epub' and pick.role == 'manuscript' and brief.format == 'ebook' and is_zipfile(BytesIO(raw)):
            review_archive(raw, ebook=True)
        elif suffix == '.zip' and pick.role == 'download' and is_zipfile(BytesIO(raw)):
            review_archive(raw, ebook=False)
        else:
            raise ValueError('File type does not match the export role.')
    except (OSError, ValueError, KeyError, RuntimeError, StopIteration, BadZipFile, Image.DecompressionBombError):
        raise HTTPException(409, f'Check the {pick.role} file, checksum, format and commercial export scope.') from None
    return {'role': pick.role, 'record': item['id'], 'filename': pick.role + suffix, 'sha256': match['sha256'],
            'credit': match['credit'], 'evidence': match['evidence']}, raw


def proof(db, business, brief, *, complete):
    product = linked(db, business, brief.product, 'product')
    channel = linked(db, business, brief.channel, 'channel', evidence=True)
    if channel['reference'] != 'marketplace:' + brief.platform:
        raise HTTPException(422, 'The channel reference must match the selected marketplace.')
    license_record(db, business, brief.commercial_license)
    if brief.research:
        linked(db, business, brief.research, 'research', approved=False, evidence=True)
    supplier = product['links'].get('supplier')
    contract = None
    if brief.source in {'production-partner', 'wholesale', 'dropshipping'}:
        if not supplier or not brief.supplier_contract:
            raise HTTPException(422, 'Link an approved supplier and the applicable production or wholesale agreement.')
        linked(db, business, supplier, 'supplier', evidence=True)
        contract = linked(db, business, brief.supplier_contract, 'contract', evidence=True)
        if contract['links'].get('supplier') != supplier or contract['links'].get('product') != brief.product:
            raise HTTPException(422, 'The agreement must reference this supplier and product.')
    picked = {asset.role for asset in brief.assets}
    required = roles(brief)
    if (len(picked) != len(brief.assets) or len({asset.record for asset in brief.assets}) != len(brief.assets)
            or not picked <= required):
        raise HTTPException(422, 'Select one separate asset record per valid file role.')
    if product['links'].get('asset') and product['links']['asset'] not in {asset.record for asset in brief.assets}:
        raise HTTPException(422, 'Include the creative asset linked on the product.')
    missing = sorted(required - picked)
    if complete and (missing or not brief.facts_and_rights_reviewed or
                     not 0 <= (date.today()-REVIEWED).days <= POLICY_REVIEW_DAYS):
        raise HTTPException(409, 'Complete the asset and rights checklist and review the current policy pack before approval.')
    files = [asset_file(db, business, pick, brief) for pick in brief.assets]
    return product, contract, missing, files


def content(brief, product):
    label, max_title, count, length, interface, urls = POLICIES[brief.platform]
    if (brief.format not in FORMATS[brief.platform]
            or (brief.format != 'physical' and brief.source != 'original')
            or (brief.platform == 'etsy' and brief.source not in {'original', 'production-partner'})
            or (brief.source == 'production-partner' and not brief.dispatch_from)
            or (brief.platform == 'amazon-kdp' and (not brief.creator_or_brand or not brief.scenario.royalty_rate))
            or (brief.platform in {'amazon-seller', 'ebay'} and (not brief.sku or brief.condition == 'not-applicable'))):
        raise HTTPException(422, 'This platform, format, sourcing method or required seller field is unsupported.')
    if len(set(brief.ai_generated)) != len(brief.ai_generated):
        raise HTTPException(422, 'Select each AI-generated content type once.')
    title = product['name']
    if brief.platform == 'amazon-seller' and brief.creator_or_brand and not title.casefold().startswith(
            brief.creator_or_brand.casefold() + ' '):
        title = f'{brief.creator_or_brand} {title}'
    if brief.platform == 'ebay' and brief.condition == 'used':
        title += ' - Used'
    specs = [text.strip() for text in brief.specifications]
    combined = '\n'.join([title, brief.summary, *specs, *brief.keyword_seeds,
                          brief.category, brief.creator_or_brand, brief.dispatch_from])
    if (len(title) > max_title or any(not text or len(text) > 150 for text in specs)
            or any(re.search(r'[\r\n\t]', item) for item in (title, brief.creator_or_brand, brief.dispatch_from, brief.category))
            or re.search(r'[<>\x00-\x08\x0b-\x1f]|https?://|\bbest[ -]?seller\b|\bguaranteed\b|\bfree shipping\b',
                         combined, re.IGNORECASE)):
        raise HTTPException(422, 'Revise length, plain text, or unsupported promotional claims.')
    if brief.platform == 'amazon-seller':
        terms = re.findall(r'\w+', title.casefold())
        if re.search(r'[!$?_^{}¬¦]', title) or any(
                value > 2 and word not in {'a', 'an', 'the', 'with', 'and', 'for', 'of', 'in', 'on', 'or', 'to'}
                for word, value in Counter(terms).items()):
            raise HTTPException(422, 'Amazon product title has prohibited characters or repeated words.')
    suffix = {
        'amazon-kdp': 'Book details', 'amazon-seller': 'Product details', 'ebay': 'Item specifics',
        'etsy': 'What you will receive', 'gumroad': 'Included in the download',
    }[brief.platform]
    description = brief.summary + (f'\n\n{suffix}\n' + '\n'.join('- ' + text for text in specs) if specs else '')
    if brief.platform == 'etsy' and brief.ai_generated:
        description += '\n\nAI disclosure: This item contains seller-directed AI-generated ' + ', '.join(brief.ai_generated) + '.'
    if brief.platform == 'etsy' and brief.source == 'production-partner':
        description += '\n\nMade with a production partner. Dispatches from ' + brief.dispatch_from + '.'
    words = []
    for value in [*brief.keyword_seeds, *re.split(r'[^\w-]+', title)]:
        token = value.strip().casefold()
        if (2 <= len(token) <= length and token not in words and token not in {'the', 'and', 'for', 'of'}
                and re.fullmatch(r"[\w -]+", token) and '_' not in token):
            words.append(token)
    if not words or len(description) > 4000:
        raise HTTPException(422, 'Provide relevant keywords and a shorter description.')
    fields = {'category': brief.category, 'format': brief.format, 'creator_or_brand': brief.creator_or_brand,
              'sku': brief.sku, 'condition': brief.condition, 'dispatch_from': brief.dispatch_from}
    requirements = {role: {'image': 'JPEG or PNG product image', 'cover': 'JPEG or PNG cover',
                           'download': 'PDF or supported digital ZIP'}[role]
                    for role in sorted(roles(brief)) if role != 'manuscript'}
    if brief.platform == 'amazon-kdp':
        requirements.update(cover='Portrait JPEG, at least 625 × 1000 px' if brief.format == 'ebook'
                            else 'Print wrap PDF with front, spine and back',
                            manuscript='EPUB' if brief.format == 'ebook' else 'Print interior PDF')
    review = {
        'amazon-kdp': 'Use Bookshelf Previewer to confirm title, author, rights territory, and print sizing or EPUB layout.',
        'amazon-seller': 'Check the target store product-type schema, category permissions, GTIN and main image.',
        'ebay': 'Check category item specifics, condition, shipping and return policies, and VeRO.',
        'etsy': 'Check taxonomy, shop processing settings, creativity standards, partner and AI disclosures.',
        'gumroad': 'Check product restrictions, download fulfillment, pricing and cover display.',
    }[brief.platform]
    if brief.source == 'dropshipping':
        review += (' Verify wholesale fulfillment and no post-sale retail sourcing.' if brief.platform == 'ebay' else
                   ' Verify seller-of-record terms, unbranded supplier fulfillment and responsibility for returns.')
    return {'platform': brief.platform, 'platform_name': label, 'title': title,
            'description': description, 'keywords': words[:count], 'fields': fields,
            'asset_requirements': requirements,
            'policy_checked_on': REVIEWED.isoformat(), 'policy_sources': urls,
            'publishing': {'manual': 'Requires separate seller, policy and release approval.',
                           'manual_checklist': review, 'official_interface': interface, 'enabled': False},
            'ai': {'generated': brief.ai_generated, 'assisted': brief.ai_assisted,
                   'kdp_disclose_generated_content': brief.platform == 'amazon-kdp' and bool(brief.ai_generated),
                   'etsy_description_disclosure': brief.platform == 'etsy' and bool(brief.ai_generated)}}


def prepare(db, business, device, brief):
    encoded = json.dumps(brief.model_dump(mode='json', exclude={'request_id'}), sort_keys=True)
    fingerprint = sha256(encoded.encode()).hexdigest()
    prior = db.execute('''SELECT listing,fingerprint FROM management_listing_packages
        WHERE business=? AND request_id=?''', (business, brief.request_id)).fetchone()
    if prior:
        if prior['fingerprint'] != fingerprint:
            raise HTTPException(409, 'This listing request ID already belongs to different inputs.')
        return inspect(db, business, prior['listing'])
    product, contract, missing, files = proof(db, business, brief, complete=False)
    draft = content(brief, product)
    draft['pricing'] = calculate(brief.scenario)
    draft['quality'] = {'missing_assets': missing, 'manual_rights_and_claims_checked': brief.facts_and_rights_reviewed,
                        'positive_unit_contribution': Decimal(draft['pricing']['amounts']['contribution_per_unit']) > 0}
    draft['assets'] = [metadata for metadata, _ in files]
    draft['evidence'] = {'product': brief.product, 'channel': brief.channel, 'research': brief.research,
                         'commercial_license': brief.commercial_license,
                         'supplier_contract': contract['id'] if contract else None, 'sourcing': brief.source}
    row = commerce.save(db, business, device, 'listing', commerce.Change(
        name=draft['title'][:100], notes=f"Listing Factory · {draft['platform_name']} · PRE_LAUNCH",
        links={'product': brief.product, 'channel': brief.channel}))
    db.execute('INSERT INTO management_listing_packages VALUES(?,?,?,?,?,?)',
               (business, row['id'], brief.request_id, fingerprint, brief.model_dump_json(), json.dumps(draft)))
    return inspect(db, business, row['id'])


def inspect(db, business, listing):
    row = commerce.output(commerce.record(db, business, listing))
    package = saved(db, business, listing)
    if not package:
        raise HTTPException(404, 'This record has no Listing Factory draft.')
    return {'record': row, 'listing': json.loads(package['snapshot']), 'mode': 'PRE_LAUNCH'}


def verified(db, business, package):
    brief = Brief.model_validate_json(package['brief'])
    product, _, _, files = proof(db, business, brief, complete=True)
    snapshot = json.loads(package['snapshot'])
    current = content(brief, product)
    if (any(snapshot[key] != value for key, value in current.items() if key != 'policy_sources')
            or list(current['policy_sources']) != snapshot['policy_sources']
            or snapshot['assets'] != [metadata for metadata, _ in files]):
        raise HTTPException(409, 'Inputs or policy changed. Generate a new listing draft for review.')
    if not snapshot['quality']['positive_unit_contribution']:
        raise HTTPException(409, 'Review the pricing and costs. Unit contribution must be positive for export.')
    return snapshot, files


def export(db, business, listing):
    row = inspect(db, business, listing)['record']
    if row['state'] != 'approved':
        raise HTTPException(409, 'A different authorized reviewer must approve this draft before export.')
    snapshot, files = verified(db, business, saved(db, business, listing))
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_STORED) as archive:
        archive.writestr('listing.json', json.dumps({**snapshot, 'mode': 'PRE_LAUNCH',
                                                   'status': 'export-ready', 'publication_authorized': False},
                                                  ensure_ascii=False, indent=2))
        archive.writestr('copy.txt', snapshot['title'] + '\n\n' + snapshot['description'] + '\n\n'
                         + ', '.join(snapshot['keywords']))
        archive.writestr('handoff.txt', 'Internal approved offline package. Complete destination taxonomy, rights, '
                         'disclosure and seller checks in the platform. No publish permission.\n'
                         + snapshot['publishing']['manual_checklist'] + '\n'
                         + snapshot['publishing']['official_interface'])
        for metadata, raw in files:
            archive.writestr('assets/' + metadata['filename'], raw)
    return output.getvalue()
