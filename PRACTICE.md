# Nexymor Scope v2 – Practice guide

This ZIP is your existing Nexymor Scope repo **plus a v2 that turns it into a startup MVP**.
Every new feature is already built and tested, so you can use it as the **reference solution**.
The best way to learn: do each exercise yourself on a new branch, then compare with the files here.

| v1 (live today) | v2 (this ZIP) |
|---|---|
| One process list, scores, PDF report | + **Consultant workspace**: many clients, saved assessments (SQLite) |
| You must know scores 1-5 | + **Guided interview**: plain questions → numbers |
| Rule-based tool suggestion | + **AI action plan** per process (Claude API, never invents numbers, works without key) |
| – | + **AI register & AI-literacy checklist** (EU AI Act, Art. 4) |
| 11 tests | **22 tests** |

---

## 0. Setup (15 min)

```bash
cd Nexymor_Scope_v2
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q          # expect: 22 passed
streamlit run app.py         # new pages appear in the left sidebar
```

Optional AI: create a key at console.anthropic.com, then
`set ANTHROPIC_API_KEY=...` (Windows) or `export ANTHROPIC_API_KEY=...` (Mac/Linux).
Without a key the app uses the rule-based plan, so you can practise for free.

---

## Exercise 1 – Guided interview (2 h) · file: `nexymor_scope/interview.py`

**Why:** SME owners don't know "feasibility 4/5". They know "we do it daily, the data comes as PDF".

1. Write the 5 answer dictionaries (`FREQUENCY`, `RULES`, `DATA`, `EXCEPTIONS`, `INPUT`).
2. Write `answers_to_row(a)` that returns the 10 columns `scoring.py` needs.
3. Raise `ValueError` for: unknown answer, 0 minutes, mistakes > 100, empty name.
4. Test: `pytest tests/test_v2_modules.py -k interview`
5. Build the page `pages/2_Interview.py` with a `st.form`.

✅ Done when: daily × 5 invoices = **105 runs/month**, and the test with 10 min gives **17.5 h/month**.

## Exercise 2 – Consultant workspace (3 h) · file: `nexymor_scope/storage.py`

**Why:** consultants are the paying customers. They need many clients and saved work.

1. Create 2 tables: `clients` and `assessments` (with `ON DELETE CASCADE`).
2. Functions: `add_client`, `list_clients`, `save_assessment` (insert **and** update), `load_assessment`, `delete_client`.
3. Store the process table as JSON, the settings as JSON.
4. Test with a temporary database (`tmp_path` in pytest).
5. Build `pages/1_Workspace.py`.

✅ Done when: deleting a client also deletes its assessments (GDPR right to erasure).

## Exercise 3 – AI action plan (3 h) · file: `nexymor_scope/ai_plan.py`

**Why:** a score says *what*; customers pay for *how*.

1. Collect the calculated facts of one process (`facts_from_row`).
2. Write a system prompt with the rule **"use ONLY the numbers given, never invent numbers"**.
3. Call the Anthropic API (`client.messages.create`) only when a key exists.
4. Write `fallback_plan()` so the app works offline.
5. Catch every API error and fall back — the app must never crash.
6. Test with a **fake client** (see `FakeClient` in the tests) — no real API cost in tests.

✅ Done when: `pytest -k plan` passes without internet.

## Exercise 4 – AI register (2 h) · file: `nexymor_scope/ai_register.py`

**Why:** since 2 Feb 2025 companies using AI must take care of staff AI literacy (AI Act Art. 4). A simple record of tools + trainings is what SMEs can actually do.

1. Two tables: tools (tool, purpose, department, personal_data, owner, approved) and trainings.
2. `readiness()` → score 0-100 + list of gaps.
3. `register_markdown()` → downloadable record.

✅ Done when: a tool without owner and not approved shows **2 gaps**.

## Exercise 5 – Your own next steps (no solution included)

| # | Feature | Hint |
|---|---|---|
| 5.1 | Login per consultant | `streamlit-authenticator` or deploy behind Microsoft Entra |
| 5.2 | Put the client logo on the PDF report | `report_pdf.py`, ReportLab `Image` |
| 5.3 | German UI for the 3 new pages | reuse `labels.py` |
| 5.4 | Move from SQLite to Postgres (Supabase / Neon) | needed before you have paying users |
| 5.5 | Usage analytics: how many reports per client | one more table `events` |

---

## Git – commit under your own name

```bash
git checkout -b v2-practice
git config user.name "Abdelhamid Moltazim"
git config user.email "248902538+Moltazim-Data@users.noreply.github.com"
git add . && git commit -m "Add guided interview"   # one commit per exercise
```

## Files in this ZIP

```
app.py, nexymor_scope/scoring.py, report_pdf.py, labels.py   (v1, unchanged)
nexymor_scope/interview.py      Exercise 1
nexymor_scope/storage.py        Exercise 2
nexymor_scope/ai_plan.py        Exercise 3
nexymor_scope/ai_register.py    Exercise 4
pages/1_Workspace.py, 2_Interview.py, 3_AI_Register.py
tests/test_v2_modules.py         11 new tests
brand/                           logo (SVG + PNG)
startup_kit/                     interview script, 30-day plan, budget & pricing sheets
```
