# Permanent, per-customer data (Supabase)

Without a database URL the app keeps data in a local SQLite file, and Streamlit Cloud can wipe that file
on any restart. Customers' saved clients and ROI history must live in a real database.

## How data is separated

| Visitor | Where their data goes | Who can see it |
|---|---|---|
| Not signed in | A private in-memory database for that browser tab, deleted when it closes | Only that tab |
| Signed in (email + order number) | The permanent database, every row tagged with their email | Only that customer |
| Your own local copy (`NEXYMOR_SINGLE_USER=1`) | Local file, one space | You |

Every query filters by the customer's email. Tests check that customer B can't list, open, change or delete
customer A's clients, assessments or tracked automations (SQLite and Postgres).

## Set up Supabase (free tier, ~10 minutes)

1. supabase.com → New project → **Region: Frankfurt (EU)** → choose a strong database password.
2. Project → **Connect** → copy the **Session pooler** connection string
   (`postgresql://postgres.<ref>:<password>@aws-...pooler.supabase.com:5432/postgres`).
3. Streamlit → Manage app → Settings → **Secrets** (type it yourself, never paste it in chat):

```toml
DATABASE_URL = "postgresql://postgres.<ref>:<password>@<host>:5432/postgres"
```

4. Reboot the app. The tables are created on the first visit.

## Checks after setup

- Sign in as two different test customers, add a client with each: each sees only their own.
- Reboot the app: signed-in data is still there.
- In Supabase → Table editor you can see the tables `clients`, `assessments`, `automations`, `measurements`, `workspaces`.
