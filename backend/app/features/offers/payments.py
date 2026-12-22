"""Razorpay Standard Checkout for Namma Ooru Offers packs (₹99 poster pack, ₹49 boost, ₹99 table QR plan). The webhook is the fallback."""
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.features.offers import service
from app.features.offers.schemas import OwnerShop, PackOrderInput, PaymentProof
from app.features.payments.router import razorpay_api
from app.features.payments.verification import matching_payment, valid_payment_signature
from app.models.offer import OfferPack, OfferShop

PRODUCT = {"posters": "offer_posters", "boost": "offer_boost", "qr": "offer_qr"}


async def create_order(session: AsyncSession, settings: Settings, actor: service.Actor, payload: PackOrderInput) -> dict:
    pack = await service.new_pack(session, settings, actor, payload.shop_id, payload.kind, payload.offer_id)
    order = await razorpay_api(settings, "POST", "orders", {
        "amount": pack.amount_paise, "currency": "INR", "receipt": f"offer-{pack.id.hex[:24]}",
        "notes": {"rightconnect_product": PRODUCT[pack.kind], "rightconnect_offer_pack_id": str(pack.id),
                  "rightconnect_origin": settings.app_base_url.rstrip("/")},
    })
    order_id = order.get("id")
    if not isinstance(order_id, str) or not order_id.startswith("order_") or order.get("amount") != pack.amount_paise \
            or order.get("currency") != "INR":
        raise HTTPException(status_code=500, detail="Invalid order returned by provider")
    pack.razorpay_order_id = order_id
    await session.commit()
    return {"order_id": order_id, "amount": pack.amount_paise, "currency": "INR", "key_id": settings.razorpay_key_id,
            "kind": pack.kind, "slots": pack.slots, "days": pack.days, "extend": pack.kind == "posters" and pack.offer_id is not None}


async def verify(session: AsyncSession, settings: Settings, auth_user_id: UUID, proof: PaymentProof) -> dict:
    if not settings.razorpay_key_id or not settings.razorpay_key_secret:
        raise HTTPException(status_code=503, detail="Payment verification is unavailable")
    pack = await session.scalar(select(OfferPack).where(OfferPack.razorpay_order_id == proof.razorpay_order_id,
                                                        OfferPack.owner_auth_id == auth_user_id).with_for_update())
    if pack is None:
        raise HTTPException(status_code=400, detail="Unknown order for this account")
    if not valid_payment_signature(pack.razorpay_order_id, proof.razorpay_payment_id, proof.razorpay_signature,
                                   settings.razorpay_key_secret):
        raise HTTPException(status_code=400, detail="Invalid payment signature")
    if pack.status != "paid":
        captured = await razorpay_api(settings, "GET", f"payments/{proof.razorpay_payment_id}")
        if not matching_payment(captured, pack.razorpay_order_id, pack.amount_paise, proof.razorpay_payment_id):
            raise HTTPException(status_code=400, detail="Payment details do not match")
        if captured["status"] != "captured":
            return {"status": "pending", "detail": "Payment authorized; awaiting capture. Do not pay again."}
        await service.activate_pack(session, pack, proof.razorpay_payment_id, settings)
        await session.commit()
    shop = await session.get(OfferShop, pack.shop_id)
    result: OwnerShop = await service._owner_shop(session, shop, service.now_utc(), settings)
    return {"status": "paid", "expires_at": pack.expires_at.isoformat(), "shop": result.model_dump(mode="json")}


async def activate_from_webhook(session: AsyncSession, pack_id: str, order: dict, captured: dict,
                                settings: Settings | None = None) -> dict[str, str]:
    try:
        pack = await session.get(OfferPack, UUID(pack_id), with_for_update=True)
    except (ValueError, TypeError):
        return {"status": "ignored"}
    if pack is None or pack.razorpay_order_id != order.get("id"):
        raise HTTPException(status_code=503, detail="Pack record not ready")
    provider_payment_id = captured.get("id")
    if not isinstance(provider_payment_id, str) or not provider_payment_id or order.get("status") != "paid" \
            or order.get("currency") != "INR" or order.get("amount_paid") != pack.amount_paise \
            or not matching_payment(captured, pack.razorpay_order_id, pack.amount_paise, provider_payment_id) \
            or captured.get("status") != "captured":
        raise HTTPException(status_code=400, detail="Payment details do not match")
    await service.activate_pack(session, pack, provider_payment_id, settings)
    await session.commit()
    return {"status": "ok"}
