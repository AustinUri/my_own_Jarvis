"""Offline marketplace research and scenario math for the synthetic workspace."""

from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
import json
from pathlib import Path
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

Money = Annotated[Decimal, Field(ge=0, le=1_000_000, decimal_places=4)]
Rate = Annotated[Decimal, Field(ge=0, le=1, decimal_places=4)]
ZERO = Decimal(0)
CENT = Decimal('.01')


class Scenario(BaseModel):
    model_config = ConfigDict(extra='forbid')
    price: Money = Field(gt=0)
    fx_to_ils: Money = Field(gt=0)
    currency: Literal['USD', 'EUR', 'ILS'] = 'USD'
    monthly_units: int = Field(ge=1, le=100_000)
    platform_rate: Rate = ZERO
    platform_fixed: Money = ZERO
    royalty_rate: Rate | None = None
    royalty_cost: Money = ZERO
    product_cost: Money = ZERO
    fulfillment: Money = ZERO
    listing_and_other: Money = ZERO
    returns_reserve: Rate = ZERO
    vat_in_price: Rate = ZERO
    income_tax_reserve: Rate = ZERO
    withholding: Rate = ZERO
    monthly_fixed: Money = ZERO
    upfront: Money = ZERO
    initial_inventory: int = Field(default=0, ge=0, le=100_000)


class Estimate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    opportunity: str = Field(pattern=r'^[a-z0-9-]{2,50}$')
    scenario: Scenario


def data():
    return json.loads(Path(__file__).with_name('marketplace_evidence.json').read_text(encoding='utf-8'))


def money(value):
    return format(value.quantize(CENT, rounding=ROUND_HALF_UP), 'f')


def calculate(scenario):
    s = scenario
    if s.currency == 'ILS' and s.fx_to_ils != 1:
        raise HTTPException(422, 'ILS scenarios require an exchange rate of one.')
    price_ex_vat = s.price / (1 + s.vat_in_price)
    vat = s.price - price_ex_vat
    payout = price_ex_vat if s.royalty_rate is None else price_ex_vat * s.royalty_rate
    fee = s.price*s.platform_rate + s.platform_fixed
    direct = fee + s.royalty_cost + s.product_cost + s.fulfillment + s.listing_and_other
    contribution = payout - direct - payout*s.returns_reserve
    monthly = contribution*s.monthly_units - s.monthly_fixed
    income_reserve = max(monthly, ZERO)*s.income_tax_reserve
    withholding = max(payout-s.royalty_cost, ZERO)*s.monthly_units*s.withholding
    upfront = s.upfront + s.product_cost*s.initial_inventory
    month_cash = monthly - income_reserve - withholding
    break_even = int((s.monthly_fixed/contribution).to_integral_value(rounding=ROUND_CEILING)) if contribution > 0 else None
    values = {'vat_per_unit': vat, 'payout_per_unit': payout, 'fees_per_unit': fee,
              'contribution_per_unit': contribution, 'monthly_before_reserves': monthly,
              'income_reserve': income_reserve, 'withholding_reserve': withholding,
              'monthly_cash_after_reserves': month_cash, 'startup_cash': upfront,
              'monthly_half_volume_after_fixed': contribution*(s.monthly_units//2)-s.monthly_fixed}
    return {'currency': s.currency, 'scenario': s.model_dump(mode='json'), 'break_even_units': break_even,
            'amounts': {key: money(value) for key, value in values.items()},
            'ils': {key: money(value*s.fx_to_ils) for key, value in values.items()}}


def ranked():
    evidence = data()
    items = []
    for item in evidence['opportunities']:
        estimate = calculate(Scenario.model_validate(item['scenario']))
        net = Decimal(estimate['ils']['monthly_cash_after_reserves'])
        startup = Decimal(estimate['ils']['startup_cash'])
        # This is a documented research-priority heuristic, not a sales forecast.
        score = (item['evidence_points'] * 10 - item['risk'] * 6
                 + max(-12, min(12, int(net / 35))) - min(16, int(startup / 120)))
        items.append({**item, 'estimate': estimate, 'score': score})
    evidence['opportunities'] = sorted(items, key=lambda x: (-x['score'], x['id']))
    return evidence


def estimate(body):
    evidence = data()
    for item in evidence['opportunities']:
        if item['id'] == body.opportunity:
            result = calculate(body.scenario)
            first = evidence['sources'][item['sources'][0]]
            values = result['ils']
            result['research_draft'] = {
                'name': item['name'],
                'reference': first['url'],
                'notes': (
                    f"Marketplace research · {item['platform']} · {evidence['checked_on']}\n"
                    f"{item['signal']}\n"
                    f"Eligibility: {item['eligibility']}. Remaining check: {item['next_check']}\n"
                    f"Scenario only: {values['monthly_cash_after_reserves']} ILS/month after reserves, "
                    f"{values['startup_cash']} ILS startup at {body.scenario.monthly_units} units/month. "
                    "No seller account or observed sales assumed."
                ),
            }
            return result
    raise HTTPException(404, 'Marketplace idea not found.')
