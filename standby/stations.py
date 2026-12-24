"""Turn the TTC's free-text location field into one of 70 physical stations.

The source column holds more than two thousand spellings: "FINCH STATION",
"KIPLING STATION - PLAT", "UNION STATION TO KING", "GREENWOOD YARD",
"YONGE-UNIVERSITY AND B" (cut at 22 characters), and so on. Each one is sorted
into a location type:

station   an incident at one station
segment   between two stations; assigned to the first station named
line      a whole line or the whole system
facility  yards, carhouses, control centre and other non-passenger places
line_3    the Scarborough RT, which closed in July 2023 and is out of scope
unknown   anything the rules cannot place with confidence
"""
import re
from dataclasses import dataclass

STATION_PATTERNS = {
    "Vaughan Metropolitan Centre": r"VAUGHAN(?: M\w*)?(?: C\w*)?|VMC",
    "Highway 407": r"HIGHWAY 407|HWY 407|407",
    "Pioneer Village": r"PIONEER VILLAGE|PIONEER",
    "York University": r"YORK UNIV\w*|YORK U",
    "Finch West": r"FINCH WEST",
    "Downsview Park": r"DOWNSVIEW PARK",
    "Sheppard West": r"SHEPPARD WEST|DOWNSVIEW(?! PARK)",
    "Wilson": r"WILSON",
    "Yorkdale": r"YORKDALE",
    "Lawrence West": r"LAWRENCE WEST",
    "Glencairn": r"GLENCAIRN",
    "Cedarvale": r"CEDARVALE|EGLINTON WEST",
    "St Clair West": r"ST CLAIR WEST",
    "Dupont": r"DUPONT",
    "Spadina": r"SPADINA",
    "St George": r"ST GEORGE",
    "Museum": r"MUSEUM",
    "Queen's Park": r"QUEENS PARK",
    "St Patrick": r"ST PATRICK",
    "Osgoode": r"OSGOODE",
    "St Andrew": r"ST ANDREWS?",
    "Union": r"UNION",
    "King": r"KING",
    "Queen": r"QUEEN(?!S)",
    "TMU": r"TMU|DUNDAS(?! WEST)",
    "College": r"COLLEGE",
    "Wellesley": r"WELLESLEY",
    "Rosedale": r"ROSEDALE",
    "Summerhill": r"SUMMERHILL",
    "St Clair": r"ST CLAIR(?! WEST)",
    "Davisville": r"DAVISVILLE",
    "Eglinton": r"EGLINTON(?! WEST)",
    "Lawrence": r"LAWRENCE(?! WEST| EAST)",
    "York Mills": r"YORK MILLS",
    "Sheppard-Yonge": r"SHEPPARD YONGE|YONGE SHP|YONGE SHEP\w*|SHEPPARD(?! WEST| LINE| SUBWAY)",
    "North York Centre": r"NORTH YORK C\w*|NORTH YORK",
    "Finch": r"FINCH(?! WEST)",
    "Kipling": r"KIPLING",
    "Islington": r"ISLINGTON",
    "Royal York": r"ROYAL YORK",
    "Old Mill": r"OLD MILL",
    "Jane": r"JANE",
    "Runnymede": r"RUNNYMEDE",
    "High Park": r"HIGH PARK",
    "Keele": r"KEELE",
    "Dundas West": r"DUNDAS WEST",
    "Lansdowne": r"LANSDOWNE",
    "Dufferin": r"DUFFERIN",
    "Ossington": r"OSSINGTON",
    "Christie": r"CHRISTIE",
    "Bathurst": r"BATHURST",
    "Bay": r"BAY(?!VIEW)",
    "Bloor-Yonge": r"YONGE BD|YONGE (?:AND )?BLOOR|BLOOR (?:AND )?YONGE|BLOOR(?! DANFORTH)|(?<!SHEPPARD )YONGE STATION",
    "Sherbourne": r"SHERBOURNE",
    "Castle Frank": r"CASTLE FRANK",
    "Broadview": r"BROADVIEW",
    "Chester": r"CHESTER",
    "Pape": r"PAPE",
    "Donlands": r"DONLANDS",
    "Greenwood": r"GREENWOOD",
    "Coxwell": r"COXWELL",
    "Woodbine": r"WOODBINE",
    "Main Street": r"MAIN(?: STREET| ST)?",
    "Victoria Park": r"VICTORIA PARK|VIC PARK",
    "Warden": r"WARDEN",
    "Kennedy": r"KENNEDY",
    "Bayview": r"BAYVIEW",
    "Bessarion": r"BESSARION",
    "Leslie": r"LESLIE",
    "Don Mills": r"DON MILLS",
}
_COMPILED = {name: re.compile(rf"\b(?:{p})\b") for name, p in STATION_PATTERNS.items()}

_LINE_3 = re.compile(
    r"\bSRT\b|\bSCARB|\bMCCOWAN|\bMIDLAND\b|\bELLESMERE\b|LAWRENCE EAST|\bLINE 3\b|RAPID TRAN"
)
_FACILITY = re.compile(
    r"\bYARD\b|CAR ?HOUSE|\bHOSTLER|\bSHOPS?\b|\bBUILDING\b|\bBUILD ?UP\b|\bWYE\b|"
    r"\bDIVISION\b|\bCOMPLEX\b|TRANSIT CONTROL|\bGUNN\b|MCBRIEN|HILLCREST|TRAINING|"
    r"\bPORTAL\b|\bEE\b|\bESB\b|GATEHOUSE"
)
_LINE_WIDE = re.compile(
    r"YONGE UNIV\w*|YOUNG UNIV\w*|\bYUS?\b(?= BD| DB| LINE|$)|BLOOR DANF\w*|SHEPPARD (?:LINE|SUBWAY)|"
    r"\bLINE [1245]\b|SYSTEM ?WIDE|TORONTO TRANSIT|ALL LINES|\bSUBWAY CLOSURE"
)


@dataclass(frozen=True)
class Location:
    raw: str
    location_type: str
    station: str | None


def normalise(text: str) -> str:
    """Upper-case, drop apostrophes and punctuation, squeeze spaces."""
    text = str(text).upper().replace("'", "").replace("’", "")
    text = re.sub(r"[^A-Z0-9 ]+", " ", text)
    text = re.sub(r"\bW\b(?= STATION| STN)", "WEST", text)
    return re.sub(r"\s+", " ", text).strip()


def resolve(raw: str) -> Location:
    text = normalise(raw)
    # "KENNEDY SRT STATION" belongs to Line 3 even though Kennedy is on Line 2.
    if _LINE_3.search(text):
        return Location(raw, "line_3", None)
    if _FACILITY.search(text):
        return Location(raw, "facility", None)

    # Remove line names first, so "YONGE UNIVERSITY" is not read as a station.
    remainder = _LINE_WIDE.sub(" ", text)
    hits = []
    for name, pattern in _COMPILED.items():
        match = pattern.search(remainder)
        if match:
            hits.append((match.start(), -len(match.group()), name))
    if not hits:
        kind = "line" if _LINE_WIDE.search(text) else "unknown"
        return Location(raw, kind, None)

    hits.sort()
    names = [name for _, _, name in hits]
    # A line name with stray station-like letters after a truncation
    # ("YONGE-UNIVERSITY AND B") never reaches here, because "B" is no station.
    return Location(raw, "segment" if len(names) > 1 else "station", names[0])
