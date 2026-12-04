"""Application configuration."""
import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "allkit-dev-secret")
    SITE_NAME = "Allkit"
    SITE_TAGLINE = "Every tool you need, in one kit."
    SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:5000")
    # Third-party integrations are opt-in / off by default.
    ADSENSE_CLIENT = os.environ.get("ADSENSE_CLIENT", "")
    GA_ID = os.environ.get("GA_ID", "")
    CURRENCIES = ("INR", "USD")
    JSON_SORT_KEYS = False
    TEMPLATES_AUTO_RELOAD = True
