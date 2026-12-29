# Sell Nexymor Scope access through Shopify

Customers buy a plan in the Nexymor Shopify store, then sign in to the app with **email + order number**.
The app reads their paid orders from Shopify and unlocks the plan. Every monthly/yearly charge creates a new
paid order, so cancelled plans end by themselves.

## 1. Products (one per plan, digital, no shipping)

| Product | Variant SKU | Price (USD) |
|---|---|---:|
| Nexymor Scope Starter – monthly | `NXS-STARTER-M` | 19 |
| Nexymor Scope Solo – monthly | `NXS-SOLO-M` | 39 |
| Nexymor Scope Team – monthly | `NXS-TEAM-M` | 99 |
| Nexymor Scope Agency – monthly | `NXS-AGENCY-M` | 249 |
| Yearly versions | `NXS-<PLAN>-Y` | 10 × monthly |

The SKU is what the app reads – keep it exactly like this.

## 2. Recurring payments

Install a subscription app (e.g. Shopify Subscriptions) and add the products to a monthly / yearly plan.
Check that it supports products without shipping.

## 3. API access for the app

Shopify admin → Settings → Apps and sales channels → Develop apps → Create app "Nexymor Scope access"
→ Admin API scope **`read_orders`** → Install → copy the Admin API access token (`shpat_...`).
Shopify normally only returns the last 60 days of orders with `read_orders`; yearly plans need
`read_all_orders` as well – check whether your app can get it, or sell monthly plans first.

## 4. Streamlit secrets (Manage app → Settings → Secrets) – never in the code or chat

```toml
NEXYMOR_DEMO = "0"                        # lock paid features
SHOPIFY_STORE = "your-store.myshopify.com"
SHOPIFY_ADMIN_TOKEN = "shpat_..."
STORE_URL = "https://your-store.com/collections/nexymor-scope"
DATABASE_URL = "postgresql://..."         # Supabase, see DATABASE_SETUP.md – needed before selling
```

## 5. Order confirmation email

Add: "Open Nexymor Scope at https://nexymor-scope.streamlit.app and sign in with this email and order number {{ order.name }}."

## Test

Make a test order (Shopify Bogus Gateway or a 100 % discount), then sign in with that email and order number.
Sign-in shows the plan and the paid-until date.
