"""A.B.S.O.L.U.T.E. License Server - Billing Routes"""

from fastapi import APIRouter

router = APIRouter()


@router.post("/stripe/webhook")
async def stripe_webhook():
    """Handle Stripe webhook events"""
    return {"message": "Webhook received"}


@router.post("/subscription/create")
async def create_subscription():
    """Create new subscription"""
    return {"message": "Subscription created"}
