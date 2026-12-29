"""Billing webhook endpoint (Streamlit cannot receive webhooks, so this runs next to it).

Run:  uvicorn api.webhooks:app --port 8001
Then point the Stripe webhook (test mode) to https://<your-host>/stripe/webhook, or locally:
      stripe listen --forward-to localhost:8001/stripe/webhook
Needs STRIPE_SECRET_KEY and STRIPE_WEBHOOK_SECRET in the environment.
"""
from fastapi import FastAPI, HTTPException, Request

from nexymor_scope.billing import StripeBilling
from nexymor_scope.storage import connect

app = FastAPI(title="Nexymor Scope billing webhooks")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/stripe/webhook")
async def stripe_webhook(request: Request):
    payload = await request.body()
    signature = request.headers.get("stripe-signature", "")
    try:
        result = StripeBilling().handle_webhook(connect(), payload, signature)
    except Exception as exc:  # bad signature or payload
        raise HTTPException(status_code=400, detail=type(exc).__name__)
    return {"received": True, "result": result}
