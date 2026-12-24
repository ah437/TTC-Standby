import pandas as pd
import pytest

from standby.config import REFERENCE
from standby.stations import STATION_PATTERNS, resolve


@pytest.mark.parametrize("raw, kind, station", [
    ("FINCH STATION", "station", "Finch"),
    ("FINCH WEST STATION", "station", "Finch West"),
    ("BLOOR STATION", "station", "Bloor-Yonge"),
    ("YONGE BD STATION", "station", "Bloor-Yonge"),
    ("SHEPPARD-YONGE STATION", "station", "Sheppard-Yonge"),
    ("YONGE SHP STATION", "station", "Sheppard-Yonge"),
    ("DUNDAS STATION", "station", "TMU"),            # renamed
    ("DUNDAS WEST STATION", "station", "Dundas West"),
    ("EGLINTON WEST STATION", "station", "Cedarvale"),  # renamed
    ("CEDARVALE YU STATION", "station", "Cedarvale"),
    ("ST. CLAIR STATION", "station", "St Clair"),
    ("QUEEN'S PARK STATION", "station", "Queen's Park"),
    ("QUEEN STATION - W/S", "station", "Queen"),
    ("BAYVIEW STATION", "station", "Bayview"),
    ("KIPLING STATION - PLAT", "station", "Kipling"),
    ("UNION STATION TO KING", "segment", "Union"),
    ("YONGE-UNIVERSITY AND B", "line", None),        # cut at 22 characters
    ("BLOOR DANFORTH SUBWAY", "line", None),
    ("GREENWOOD YARD", "facility", None),
    ("KENNEDY SRT STATION", "line_3", None),
    ("LAWRENCE EAST STATION", "line_3", None),
    ("TRACK LEVEL ACTIVITY", "unknown", None),
])
def test_resolve(raw, kind, station):
    found = resolve(raw)
    assert (found.location_type, found.station) == (kind, station)


def test_every_pattern_is_a_real_station():
    reference = set(pd.read_csv(REFERENCE / "line_stations.csv")["station"])
    assert set(STATION_PATTERNS) == reference
    assert len(reference) == 70
