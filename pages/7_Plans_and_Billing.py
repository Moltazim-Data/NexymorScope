"""Plans and subscription (Stripe Checkout + customer portal)."""
import os

import pandas as pd
import streamlit as st

from nexymor_scope.billing import FOUNDER, INTERVALS, PLANS, PRICES, StripeBilling, pricing_table
from nexymor_scope.ui import db, market_sidebar, workspace

st.set_page_config(page_title="Nexymor Scope | Plans", page_icon="💳", layout="wide")
code, settings = market_sidebar()
ws = workspace()
st.title("💳 Plans")
st.caption("Monthly or yearly (2 months free). 14-day free trial. Cancel any time in the customer portal.")

currency = st.selectbox("Currency", list(PRICES), index=list(PRICES).index(settings["currency"])
                        if settings["currency"] in PRICES else 0)
st.dataframe(pd.DataFrame(pricing_table(currency)), hide_index=True, width="stretch")
st.success(f"🎁 Founder offer: code **{FOUNDER['code']}** = {FOUNDER['percent_off']}% off for life "
           f"for the first {FOUNDER['max_customers']} customers.")

base_url = os.environ.get("APP_BASE_URL", "http://localhost:8501")
from nexymor_scope.ui import store_link  # noqa: E402
if store_link():
    st.link_button("Buy a plan in the Nexymor store →", store_link(), type="primary")
    st.caption("After buying, sign in with your email and order number in the sidebar.")
    st.stop()
if not os.environ.get("STRIPE_SECRET_KEY"):
    st.info("Payments are off in this demo. Set STRIPE_SECRET_KEY (test key) and run scripts/stripe_setup.py "
            "to switch on subscriptions.")
    st.stop()

billing = StripeBilling()
c1, c2, c3 = st.columns(3)
plan = c1.selectbox("Plan", ["starter", "solo", "team", "agency"], format_func=lambda p: PLANS[p]["label"])
interval = c2.radio("Billing", INTERVALS, horizontal=True, format_func=lambda i: "Monthly" if i == "month" else "Yearly")
email = c3.text_input("Billing email")
if st.button("Start 14-day trial", type="primary"):
    url = billing.checkout_url(ws["id"], plan, interval, currency, f"{base_url}/?paid=1",
                               f"{base_url}/Plans_and_Billing", email or None)
    st.link_button("Continue to secure checkout →", url)
if ws.get("billing_customer_id"):
    st.link_button("Manage subscription", billing.portal_url(ws["billing_customer_id"], base_url))
