"""Create Nexymor Scope products and recurring prices in Stripe (TEST mode first!).

    export STRIPE_SECRET_KEY=sk_test_...
    python scripts/stripe_setup.py            # all currencies
    python scripts/stripe_setup.py USD GBP    # only some

Prices get lookup keys like nxs_solo_month_usd, which the app uses to find them.
Running it again is safe: existing lookup keys are skipped.
"""
import os
import sys

import stripe

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nexymor_scope.billing import FOUNDER, INTERVALS, PLANS, PRICES, lookup_key, price  # noqa: E402

ZERO_DECIMAL = {"JPY"}


def main(currencies):
    stripe.api_key = os.environ["STRIPE_SECRET_KEY"]
    if not stripe.api_key.startswith("sk_test_"):
        sys.exit("Refusing to run with a live key. Use a test key (sk_test_...) first.")
    for plan in ["starter", "solo", "team", "agency"]:
        products = stripe.Product.search(query=f"metadata['nxs_plan']:'{plan}'").data
        product = products[0] if products else stripe.Product.create(
            name=f"Nexymor Scope {PLANS[plan]['label']}", metadata={"nxs_plan": plan})
        for cur in currencies:
            for interval in INTERVALS:
                key = lookup_key(plan, interval, cur)
                if stripe.Price.list(lookup_keys=[key], limit=1).data:
                    print("exists ", key)
                    continue
                amount = price(plan, cur, interval) * (1 if cur in ZERO_DECIMAL else 100)
                stripe.Price.create(product=product.id, currency=cur.lower(), unit_amount=amount,
                                    recurring={"interval": interval}, lookup_key=key, tax_behavior="exclusive")
                print("created", key)
    # founder offer: 50% off for life, first 20 customers (code entered at checkout)
    if not stripe.PromotionCode.list(code=FOUNDER["code"], limit=1).data:
        coupon = stripe.Coupon.create(percent_off=FOUNDER["percent_off"], duration="forever", name="Founder price")
        stripe.PromotionCode.create(coupon=coupon.id, code=FOUNDER["code"], max_redemptions=FOUNDER["max_customers"])
        print("created promotion code", FOUNDER["code"])


if __name__ == "__main__":
    main([c.upper() for c in sys.argv[1:]] or list(PRICES))
