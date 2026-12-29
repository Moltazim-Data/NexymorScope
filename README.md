<h1 align="center">Nexymor Scope</h1>
<p align="center"><b>Find, build and prove the automations worth doing – for consultants and SMEs worldwide.</b></p>

<p align="center">
<img src="https://img.shields.io/badge/version-3.0-2A7F8F?style=for-the-badge">
<img src="https://img.shields.io/badge/tests-88%20passed-2E7D4F?style=for-the-badge">
<img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white">
<img src="https://img.shields.io/badge/Streamlit-app-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white">
<img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge">
</p>

![Nexymor Scope](brand/logo_full.png)

**Live demo:** [nexymor-scope.streamlit.app](https://nexymor-scope.streamlit.app/)

## ✨ What's new in v3

| Module | What it does | Why customers pay monthly |
|---|---|---|
| 🌍 **9 markets** | US, UK, EU, Canada, Australia, Singapore, India, UAE, Japan – currency, cost defaults, popular platforms, AI framework | One tool for clients anywhere |
| 🔎 **AI process discovery** | Paste SOPs, notes or job descriptions → a scored process list. Personal data is removed **before** the AI sees it | Assessment in minutes, not a day |
| 🛠️ **Build blueprints** | Step-by-step build plan per process on **Power Automate, Zapier, Make, n8n, UiPath or Zoho Flow** | From advice to delivery |
| 📈 **ROI tracker** | Log each live automation monthly → real hours and money saved, ROI, payback month, % of plan realised | **Used every month** – the core of the subscription |
| 🛡️ **AI governance** | AI register + checklists for EU AI Act (Art. 4), NIST AI RMF, UK AI principles, Singapore Model Framework | Recurring compliance need |
| 💳 **Subscriptions** | Free · Solo · Team · Agency in 9 currencies, monthly/yearly, 14-day trial, Stripe Checkout + customer portal + webhooks | Recurring revenue |

## 🥊 Why not just ChatGPT?

| | ChatGPT / generic AI chat | Nexymor Scope |
|---|---|---|
| Numbers | Can invent or change numbers between answers | All money and time **calculated in Python**, reproducible, tested; the AI only writes text |
| Memory | A chat thread | A **workspace**: clients, assessments, automations, monthly results |
| After the advice | Stops | **Blueprints** for 6 platforms + **ROI tracking** for months |
| Proof for the client | Text | White-label PDF report + monthly ROI report |
| Privacy | You paste client data | Emails, phones, IBANs, card numbers redacted before AI; works fully offline with the rule engine |
| Governance | – | AI register + 4 frameworks |

## Why

Teams usually have many automation ideas but limited time. The loudest request often gets built
first, not the most valuable one. Nexymor Scope gives a simple, transparent first answer:

- How much manual time does each process cost today?
- How much could automation save per year, and when does it pay back?
- How easy is it to automate (clear rules, digital data, few exceptions, few systems)?
- Which processes are quick wins, and which need a redesign first?

## Features

- Upload a CSV, edit the table, or let **AI discovery** build it from free text
- Market selector: currency and editable default assumptions (hourly cost, build rate, running cost)
- KPI cards, priority matrix (value vs. feasibility), savings by department, ranked backlog with payback
- Designed **PDF report** (English or German) in the market's currency; CSV and Markdown export
- Consultant workspace (clients + saved assessments), guided interview, AI action plan per process
- Build blueprints (Markdown + JSON), ROI tracker with charts and CSV report
- AI register with 4 governance frameworks
- Plans and limits (feature gates), Stripe subscriptions, webhook server
- **88 automated tests** and CI with GitHub Actions

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
python -m pytest -q                # 88 tests
```

Optional AI: `export ANTHROPIC_API_KEY=...` (without a key the app uses the offline rule engine).

### Switch on subscriptions (Stripe, test mode first)

```bash
pip install -r requirements-billing.txt
export STRIPE_SECRET_KEY=sk_test_...          # never commit keys
python scripts/stripe_setup.py USD GBP EUR    # creates products + prices (lookup keys nxs_<plan>_<interval>_<cur>)
uvicorn api.webhooks:app --port 8001          # webhook endpoint: /stripe/webhook
stripe listen --forward-to localhost:8001/stripe/webhook   # local testing, gives STRIPE_WEBHOOK_SECRET
export NEXYMOR_DEMO=0                    # turn feature gates on
```

Set `STRIPE_AUTOMATIC_TAX=1` only after Stripe Tax is set up. Selling worldwide brings VAT / sales-tax duties –
see [docs/GLOBAL_GTM.md](docs/GLOBAL_GTM.md) (Merchant-of-Record option) and ask a tax adviser.

### Plans – launch prices (start cheap, validate, raise later)

| Plan | USD / month | GBP | EUR | INR | Includes |
|---|---:|---:|---:|---:|---|
| Free | 0 | 0 | 0 | 0 | 1 client, 10 processes, PDF report |
| Starter | 19 | 15 | 17 | 799 | 5 clients, AI discovery |
| Solo | 39 | 32 | 35 | 1,699 | 25 clients, blueprints, ROI tracker, governance, white-label |
| Team | 99 | 79 | 89 | 4,499 | 5 seats, shared workspace, client portal |
| Agency | 249 | 199 | 225 | 10,999 | 20 seats, unlimited clients, custom domain, API |

🎁 **Founder offer:** code `FOUNDER` = 50 % off for life for the first 20 customers. SME one-off report: USD 99.
Yearly = 10 × monthly (2 months free). All 9 currencies in `nexymor_scope/billing.py`.

## Input format

One row per process (see `data/sample_processes.csv`):

| Column | Meaning |
|---|---|
| `process_name`, `department` | What the process is and who owns it |
| `minutes_per_run` | Manual minutes for one run |
| `runs_per_month` | How often it happens per month |
| `error_rate_pct` | Share of runs with an error that must be fixed (0-100) |
| `rule_based` | 1 = needs human judgement, 5 = clear fixed rules |
| `data_digital` | 1 = paper or phone, 5 = all data already digital |
| `exceptions` | 1 = almost no special cases, 5 = many special cases |
| `systems_count` | Number of systems or tools the process touches |
| `input_type` | `form`, `email`, `document`, `spreadsheet`, `desktop_app` or `system` |

## How the scores work

| Output | Calculation |
|---|---|
| Hours per month | minutes per run × runs per month ÷ 60 |
| Savings per year | (manual hours + rework hours) × share automated × 12 × hourly cost |
| Value score (0-100) | 80% savings (relative to the largest process) + 20% error rate |
| Feasibility score (0-100) | clear rules 35% + digital data 30% + few exceptions 20% + few systems 15% |
| Priority score | 60% value + 40% feasibility |
| Priority group | Quick win, Big bet, Fill-in or Not now (cut-off 50 on both scores) |
| Build cost | rough hours by input type + extra hours per system and exception × hourly rate |
| Payback | build cost ÷ (monthly savings − running cost) |
| Suggested tool | based on input type; "Simplify the process first" if feasibility is below 35 |

## Project structure

```text
.
├── app.py                         # assessment: input, scores, charts, downloads
├── pages/                         # 1 Workspace · 2 Interview · 3 AI register · 4 AI discovery
│                                  # 5 Build blueprints · 6 ROI tracker · 7 Plans & billing
├── nexymor_scope/
│   ├── scoring.py                 # all calculations (no UI code, fully testable)
│   ├── regions.py                 # 9 markets: currency, defaults, platforms, framework
│   ├── discovery.py               # AI + rule-based process discovery, redaction
│   ├── blueprints.py              # build plans for 6 automation platforms
│   ├── tracker.py                 # ROI tracker (SQLite)
│   ├── billing.py                 # plans, prices, gates, Stripe subscriptions, webhook events
│   ├── compliance.py              # EU AI Act, NIST AI RMF, UK, Singapore checklists
│   ├── ai_plan.py · ai_register.py · interview.py · storage.py · report_pdf.py · labels.py · ui.py
├── api/webhooks.py                # FastAPI webhook endpoint for billing
├── scripts/stripe_setup.py        # create Stripe products and prices (test mode)
├── data/                          # synthetic example processes
├── docs/GLOBAL_GTM.md             # worldwide go-to-market plan
└── tests/                         # 88 tests
```

## Limitations

- Example data is **synthetic**. Market defaults are starting assumptions, not statistics.
- Results are **estimates** until the ROI tracker has real monthly data.
- Governance checklists are organisational helpers, **not legal advice**.
- Data is separated per customer (email); guests get a private, temporary space. Set `DATABASE_URL` (Supabase) for permanent storage – see [docs/DATABASE_SETUP.md](docs/DATABASE_SETUP.md).
- Sign-in uses email + Shopify order number, no password – see [docs/SHOPIFY_SETUP.md](docs/SHOPIFY_SETUP.md).

## Roadmap

- Login (OAuth / magic link), Postgres per tenant, client read-only portal
- Connectors: import run counts from Power Automate, Zapier and Make into the ROI tracker automatically
- White-label PDF with the consultant's logo and colours
- More languages in the interface (FR, ES, AR, JA)

---

## Kurzbeschreibung (Deutsch)

**Nexymor Scope** beantwortet die Frage: *Welche Prozesse automatisieren wir zuerst?*

Man erfasst manuelle Prozesse (Dauer, Häufigkeit, Fehlerquote, wie regelbasiert und digital sie sind).
Das Tool berechnet Zeit- und Kosteneinsparung, bewertet Nutzen und Umsetzbarkeit, erstellt ein
priorisiertes Automatisierungs-Backlog mit Amortisationszeit und schlägt ein passendes Low-Code-Tool vor
(Power Automate, Power Apps, AI Builder, Power Automate Desktop). Die Oberfläche gibt es auf Deutsch und Englisch.

Live-Demo: [nexymor-scope.streamlit.app](https://nexymor-scope.streamlit.app/)

Die Beispieldaten sind synthetisch. Die Ergebnisse sind Schätzungen als Diskussionsbasis.

## Author

Abdelhamid Moltazim · [github.com/Moltazim-Data](https://github.com/Moltazim-Data) · MIT License
