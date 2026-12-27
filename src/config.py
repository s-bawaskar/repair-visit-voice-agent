import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"

# Cloud servers live in UTC, our customers live in IST
IST = timezone(timedelta(hours=5, minutes=30))
TOMORROW = (datetime.now(IST) + timedelta(days=1)).date()

# People say parso, databases say dates
DAYS = {"tomorrow": TOMORROW, "day_after": TOMORROW + timedelta(days=1)}
SLOTS = ("09-11", "11-13", "14-16", "16-18")
MAX_DIALS = 2
MAX_OFFERS = 1
MAX_TURNS = 4
EMBED_DIM = 768


def env(name, default=None):
    value = os.getenv(name) or default
    if not value:
        raise SystemExit(f"{name} is missing, copy .env.example to .env and fill it in")
    return value
