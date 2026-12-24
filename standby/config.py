"""Paths and settings shared by every pipeline step."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
RAW = ROOT / "data" / "raw"
REFERENCE = ROOT / "data" / "reference"
MANIFEST = RAW / "MANIFEST.json"

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://standby:standby@localhost:5432/standby"
)

CKAN_API = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action"
CKAN_PACKAGE = "ttc-subway-delay-data"

# Planning assumptions. Change them here and every result downstream follows.
REACH_STOPS = 2          # a crew can cover stations up to this many stops away
MAX_CREWS = 6
PUBLICATION_LAG = 1      # months between a month ending and its data being usable
HISTORY_MONTHS = 12
BACKTEST_START = "2023-01-01"
