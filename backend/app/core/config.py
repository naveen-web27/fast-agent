"""Environment-based settings for the RightConnect API."""
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration loaded from backend/.env in local development."""

    model_config = SettingsConfigDict(env_file=(".env", "backend/.env"), env_file_encoding="utf-8", extra="ignore")

    app_name: str = "RightConnect API"
    api_prefix: str = "/api/v1"
    database_url: str = ""
    # Only enable with Supabase's session pooler (port 5432) or a direct connection, never port 6543.
    db_statement_cache: bool = False
    cors_origins: str = "http://localhost:8000,http://127.0.0.1:8000"
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    resend_api_key: str = ""
    resend_from_email: str = "RightConnect <onboarding@resend.dev>"
    # WhatsApp sign-in (the API makes and checks codes; sent as a WhatsApp Cloud API authentication template from a
    # dedicated number).
    # Signs RightConnect's own sign-in tokens (WhatsApp login). 32+ random characters; several joined by "|" while
    # rotating (the first signs). Different per environment. Changing it signs everyone out of WhatsApp sessions.
    auth_token_secret: str = ""
    # WhatsApp chatbot webhook (Meta app -> WhatsApp -> Configuration): the app secret (App settings -> Basic) that signs
    # webhook calls, and a verify token you make up and type into Meta's Callback URL form. Both empty = bot off.
    whatsapp_app_secret: str = ""
    whatsapp_verify_token: str = ""
    # Weekly offer messages (admin "📣 Marketing"): an approved Marketing template's name and language. Empty = sending
    # off (it needs Meta business verification first).
    whatsapp_marketing_template: str = ""
    whatsapp_marketing_language: str = "en_US"
    # Cost cap: at most this many WhatsApp sign-in codes a day in total (India date).
    whatsapp_daily_code_limit: int = 2000
    whatsapp_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_otp_template: str = ""
    whatsapp_otp_language: str = "en"
    # Graph API version for WhatsApp Cloud API calls; use the one shown in the app dashboard's API Setup code sample.
    whatsapp_api_version: str = "v25.0"
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    razorpay_pro_amount_paise: int = 0
    razorpay_enterprise_amount_paise: int = 0
    razorpay_kattam_report_amount_paise: int = 9900
    razorpay_porutham_pack_amount_paise: int = 29900
    porutham_pack_reports: int = 20
    porutham_pack_days: int = 90
    # Namma Ooru Offers (local shop offer posters): one pack = poster slots for a number of days; boost = top of the local feed.
    razorpay_offer_pack_amount_paise: int = 9900
    # One offer card per pack; each offer can hold up to 3 swipe images.
    offer_pack_posters: int = 1
    offer_pack_days: int = 30
    offer_pack_videos: int = 3
    # First offers are free (per shop phone / owner account, one running at a time) so owners see results before paying.
    offer_free_publishes: int = 3
    offer_free_days: int = 15
    offer_free_videos: int = 1
    # Table QR plan: customer reviews from the QR (the menu QR always works). First offer_qr_trial_days free per shop phone.
    razorpay_offer_qr_amount_paise: int = 9900
    offer_qr_days: int = 90
    offer_qr_trial_days: int = 30
    # Big banner on the offers page: paid PIN-code banners first, then a fair daily rotation of nearby offers.
    offer_spotlight_size: int = 5
    razorpay_offer_boost_amount_paise: int = 4900
    offer_boost_days: int = 3
    offer_default_days: int = 15
    offer_max_days: int = 30
    # Distinct user reports that hide an offer until an admin reviews it.
    offer_report_hide_threshold: int = 3
    # Comma-separated extra words blocked in offer text (added to the built-in list).
    offer_blocked_words: str = ""
    # Optional automatic poster check (OpenAI moderation API, accepts images). Empty key = skipped.
    offer_moderation_api_key: str = ""
    offer_moderation_url: str = "https://api.openai.com/v1/moderations"
    offer_moderation_model: str = "omni-moderation-latest"
    porutham_history_limit: int = 30
    porutham_admin_history_limit: int = 200
    app_base_url: str = "http://127.0.0.1:8000"
    # Admin console is only served when ADMIN_PATH is set, e.g. "/ops-7f3k2", behind HTTP Basic auth.
    admin_path: str = ""
    admin_basic_user: str = ""
    admin_basic_password: str = ""
    # Comma-separated; when set, only these platform_admin emails may call /admin APIs.
    admin_emails: str = ""
    # Android TWA: package name + comma-separated SHA-256 cert fingerprints from Play Console > App signing.
    android_package_name: str = "app.rightconnect.twa"
    android_sha256_fingerprints: str = ""
    ai_reports_enabled: bool = False
    ai_report_api_key: str = ""
    ai_report_api_url: str = "https://api.openai.com/v1/chat/completions"
    ai_report_model: str = ""
    ai_report_rate_salt: str = ""
    ai_report_hourly_limit: int = 5
    ai_report_daily_limit: int = 100
    ai_report_retention_days: int = 30
    ai_report_family_limit: int = 20
    # API protection (app/core/protection.py). Render puts one proxy in front of the app; set 2 if Cloudflare is added.
    trusted_proxy_hops: int = 1
    rate_limits_enabled: bool = True
    max_request_body_bytes: int = 1_048_576
    # Extra domains that open RightOffers (the offers page) at "/", e.g. "rightoffers.in,www.rightoffers.in".
    # Share links and WhatsApp previews made on these domains use them; APP_BASE_URL stays the RightConnect domain.
    offers_domains: str = ""
    # RightOffers Android app notifications (Firebase Cloud Messaging). The Firebase service-account key (Project
    # settings > Service accounts > Generate new private key): the JSON itself or base64 of it. Empty = notifications off.
    firebase_service_account: str = ""
    # India hour (0-23) for the daily "new offers near you" notification.
    push_digest_hour_ist: int = 9
    # Page a notification opens in the app (must be on a RightOffers domain).
    push_open_url: str = "https://rightoffers.in/"
    api_docs_enabled: bool = False

    # Values pasted into Render often carry a trailing line break or space, which breaks links and API calls.
    @field_validator("app_base_url", "whatsapp_token", "whatsapp_phone_number_id", "whatsapp_otp_template",
                     "whatsapp_otp_language", "whatsapp_api_version", "whatsapp_app_secret", "whatsapp_verify_token",
                     "whatsapp_marketing_template", "whatsapp_marketing_language", "auth_token_secret", mode="before")
    @classmethod
    def _trim(cls, value):
        return value.strip() if isinstance(value, str) else value

    @property
    def whatsapp_signin(self) -> bool:
        """WhatsApp sign-in is fully set up. Only then do offer features require a WhatsApp-verified mobile."""
        return bool(len(self.auth_token_secret.split("|")[0].strip()) >= 32 and self.whatsapp_token
                    and self.whatsapp_phone_number_id and self.whatsapp_otp_template)

    @property
    def whatsapp_bot(self) -> bool:
        """The WhatsApp chatbot is set up: it needs the Cloud API token and number, plus the webhook secret and token."""
        return bool(self.whatsapp_token and self.whatsapp_phone_number_id and self.whatsapp_app_secret
                    and len(self.whatsapp_verify_token) >= 16)

    @property
    def admin_email_list(self) -> set[str]:
        return {email.strip().lower() for email in self.admin_emails.split(",") if email.strip()}

    @property
    def offers_domain_list(self) -> set[str]:
        return {domain.strip().lower().rstrip(".") for domain in self.offers_domains.split(",") if domain.strip()}

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached settings instance."""
    return Settings()