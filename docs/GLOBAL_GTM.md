# Nexymor Scope – worldwide go-to-market plan (v3)

Prepared for Abdelhamid Moltazim · December 2026. All prices and targets are proposals to validate.

## 1. Who pays, everywhere

| Segment | Pain | Plan | Why they stay |
|---|---|---|---|
| **Automation freelancers & consultants** (Power Platform, Zapier, Make, n8n experts) | Discovery and ROI reports take a day per client | Solo / Team | They track every client's automations monthly |
| **Small automation agencies** (2–20 people) | No standard method; clients ask "what did we get?" | Team / Agency | Client portal + monthly ROI report = retention for *their* clients |
| **SMEs with an ops / IT lead** (20–250 staff) | Don't know where to start with AI | Free → Solo | Governance register + tracking |

Start with **consultants and agencies**: one sale = many end clients, and they already buy tools.

## 2. Markets – order of attack

| # | Market | Why | First channel | Currency |
|---|---|---|---|---|
| 1 | **UK** | English, only 1 hour from Vienna (calls in normal hours), many Power Platform consultants, GDPR-like rules | LinkedIn, Microsoft partner community, Upwork UK | GBP |
| 1b | **US (online, async)** | Largest Zapier / Make / n8n consultant scene, highest willingness to pay | Zapier & Make partner directories, Make/n8n communities, Upwork, Product Hunt | USD |
| 2 | **EU / DACH** | Home market, German, AI Act literacy duty | LinkedIn DE, UBIT/WKO consultants | EUR |
| 3 | **Singapore / Australia** | English, strong SME digitalisation | LinkedIn, partner programmes | SGD / AUD |
| 4 | **India / UAE** | Many automation agencies serving global clients | Agency outreach, purchasing-power pricing | INR / AED |
| 5 | **Japan** | Big, but needs a Japanese UI and a local partner | Later | JPY |

Rule: **English-speaking first (UK calls + US online), until 20 paying customers**, then DACH.

## 3. Pricing logic (launch prices)

| Plan | USD / month | For |
|---|---:|---|
| Free | 0 | Try: 1 client |
| Starter | 19 | Freelancers, 5 clients |
| Solo | 39 | Consultants, ROI tracker |
| Team | 99 | 5 people |
| Agency | 249 | Agencies |
| SME one-off report | 99 once | SMEs that use it once |

- Founder offer: code `FOUNDER`, 50 % off for life, first 20 customers → reviews and case studies.
- Value anchor: 3 hours saved per client at USD 60/h = USD 180 per client; Solo (USD 39) pays for itself with one client.
- Raise prices for **new** customers after 20–50 customers; existing customers keep theirs.
- Ask every interviewee: too cheap to trust? too expensive? expensive but still buy?

## 4. Revenue model (illustrative, not a forecast, before founder discounts)

| Customers | Mix (Starter/Solo/Team/Agency) | MRR (USD) | ARR (USD) |
|---:|---|---:|---:|
| 20 | 8 / 9 / 2 / 1 | 950 | 11,400 |
| 100 | 40 / 45 / 12 / 3 | 4,450 | 53,400 |
| 300 | 100 / 150 / 40 / 10 | 14,200 | 170,400 |

Calculated: 8×19 + 9×39 + 2×99 + 1×249 = 950 · 40×19 + 45×39 + 12×99 + 3×249 = 4,450 · 100×19 + 150×39 + 40×99 + 10×249 = 14,200.

## 5. Payments and tax (worldwide)

| Option | Good | Watch out |
|---|---|---|
| **Stripe** (built in) | Low fees, full control, Checkout + portal + webhooks ready | **You** register and file VAT / sales tax where required (EU OSS, UK VAT, US states). Stripe Tax calculates, you file |
| **Merchant of Record** (Paddle, Lemon Squeezy) | They sell to the customer and handle global VAT / sales tax | Higher fee (~5% + fixed); add an adapter in `billing.py` |

Recommendation for a solo founder selling worldwide: start on **Stripe in test mode**, compare with a Merchant of Record before the first live sale, and confirm with an Austrian tax adviser (B2B reverse charge, Kleinunternehmer limit, foreign sales tax).

## 6. Privacy laws per market (know before selling)

| Market | Law |
|---|---|
| EU | GDPR (+ AI Act) |
| UK | UK GDPR + Data Protection Act 2018 |
| US | State laws, e.g. California CCPA/CPRA |
| Canada | PIPEDA |
| Australia | Privacy Act 1988 |
| Singapore | PDPA |
| India | Digital Personal Data Protection Act 2023 |
| UAE | Federal PDPL |
| Japan | APPI |

Product answer: redaction before AI, delete-client = delete-all, EU hosting option, DPA template. Not legal advice.

## 7. 90-day plan

| Weeks | Goal | Done when |
|---|---|---|
| 1–2 | Deploy v3 demo, landing page in English, Stripe test mode end-to-end | Test subscription goes free → solo → canceled |
| 3–6 | 20 interviews with UK (calls) and US (online) automation consultants | ≥ 5 say "I'd pay" + name the price |
| 7–10 | 5 paying founder customers (code FOUNDER) | 5 paying, ROI tracker used monthly |
| 11–13 | Product Hunt + content (ROI case studies) | 20 paying customers → next market |

## 8. KPIs to watch

Trial → paid conversion · monthly churn (target < 4%) · % of accounts that log ROI data monthly (the retention signal) · MRR · clients per account.
