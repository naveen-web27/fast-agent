"""RightOffers chatbot endpoints.

* GET/POST /api/v1/whatsapp/webhook - Meta's Callback URL for the RightOffers number. GET answers Meta's one-time check
  (hub.verify_token must equal WHATSAPP_VERIFY_TOKEN). POST carries customer messages, signed with the app secret
  (X-Hub-Signature-256); the API answers 200 at once and replies in the background (free within 24 hours).
* POST /api/v1/offers/bot - the chat panel on the website/app (no login; the visitor's chosen PIN code is sent along).
"""
import hmac
import json
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import SessionLocal, get_db
from app.features.auth import whatsapp
from app.features.offers import bot, bot_service

logger = logging.getLogger(__name__)
webhook_router = APIRouter()
chat_router = APIRouter()


class BotInput(BaseModel):
    model_config = {"extra": "forbid"}
    text: str = Field(default="", max_length=bot.MAX_TEXT)
    pincode: str | None = Field(default=None, pattern=r"^[1-9][0-9]{5}$")


class BotButton(BaseModel):
    id: str
    title: str


class BotOffer(BaseModel):
    slug: str
    title: str
    shop: str
    area: str
    deal: str
    deal_auto: bool
    ends: str
    thumb_url: str
    url: str


class BotLink(BaseModel):
    title: str
    url: str


class BotOutput(BaseModel):
    text: str
    buttons: list[BotButton]
    offers: list[BotOffer]
    links: list[BotLink]
    pincode: str | None = None


@chat_router.post("/bot", response_model=BotOutput)
async def chat(payload: BotInput, session: AsyncSession = Depends(get_db),
               settings: Settings = Depends(get_settings)) -> BotOutput:
    """The website/app chat panel: same answers as the WhatsApp bot, without stats or offer messages (no proven number)."""
    reply, pincode = await bot_service.answer(session, settings, payload.text, pincode=payload.pincode)
    return BotOutput(text=reply.text.replace("*", ""), buttons=[BotButton(id=key, title=bot.BUTTONS[key]) for key in reply.buttons],
                     offers=[BotOffer(**{key: item[key] for key in BotOffer.model_fields}) for item in reply.offers],
                     links=[BotLink(title=title, url=url) for title, url in reply.links], pincode=pincode)


@webhook_router.get("/webhook", include_in_schema=False)
async def verify_webhook(mode: str = Query(default="", alias="hub.mode"), token: str = Query(default="", alias="hub.verify_token"),
                         challenge: str = Query(default="", alias="hub.challenge", max_length=200),
                         settings: Settings = Depends(get_settings)) -> PlainTextResponse:
    if (mode == "subscribe" and settings.whatsapp_bot and challenge.isdigit()
            and hmac.compare_digest(token.encode(), settings.whatsapp_verify_token.encode())):
        return PlainTextResponse(challenge)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verification failed")


async def _reply_all(settings: Settings, messages: list[dict]) -> None:
    for message in messages:
        try:
            async with SessionLocal() as session:
                if not await bot_service.first_time(session, message["id"]):
                    continue
                reply, _ = await bot_service.answer(session, settings, message["text"], mobile=message["mobile"])
            for body in bot.whatsapp_messages(f"91{message['mobile']}", reply):
                await whatsapp.send_message(settings, body)
        except Exception:  # noqa: BLE001 - one bad message must not stop the others.
            logger.exception("WhatsApp chatbot failed on a message")


@webhook_router.post("/webhook", include_in_schema=False)
async def receive_webhook(request: Request, background: BackgroundTasks, settings: Settings = Depends(get_settings)) -> Response:
    body = await request.body()
    if not settings.whatsapp_bot:
        return Response(status_code=status.HTTP_404_NOT_FOUND)
    if not bot.signature_ok(settings.whatsapp_app_secret, body, request.headers.get("x-hub-signature-256")):
        logger.warning("Rejected WhatsApp webhook: bad signature")
        return Response(status_code=status.HTTP_401_UNAUTHORIZED)
    try:
        payload = json.loads(body)
    except ValueError:
        return Response(status_code=status.HTTP_400_BAD_REQUEST)
    payload = payload if isinstance(payload, dict) else {}
    messages = bot.inbound_messages(payload, settings.whatsapp_phone_number_id.strip())
    if messages:
        logger.info("WhatsApp webhook: %d customer message(s)", len(messages))
    elif (ids := bot.phone_ids(payload)) and settings.whatsapp_phone_number_id.strip() not in ids:
        logger.warning("WhatsApp webhook for phone_number_id %s ignored: WHATSAPP_PHONE_NUMBER_ID is %s",
                       ", ".join(sorted(ids)), settings.whatsapp_phone_number_id.strip())
    if messages and SessionLocal is not None:
        background.add_task(_reply_all, settings, messages)
    return Response(status_code=status.HTTP_200_OK)
