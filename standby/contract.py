"""The data contract: what a delay file must look like before it enters the warehouse.

A renamed column is accepted if the new name is a known variant. A missing column
stops the load. A bad row is set aside with a reason, and the load stops if there
are too many, because that means the file has changed and not just one entry.
"""
import re

import pandas as pd

MAX_REJECTED_SHARE = 0.01

# Warehouse column -> source names accepted, compared without case, spaces or punctuation.
COLUMNS = {
    "incident_date": ("Date", "Incident Date", "Report Date"),
    "incident_time": ("Time", "Incident Time"),
    "day_name": ("Day", "Day of Week"),
    "location_text": ("Station", "Location"),
    "delay_code": ("Code", "Delay Code"),
    "min_delay": ("Min Delay", "Delay", "Delay Minutes"),
    "min_gap": ("Min Gap", "Gap", "Gap Minutes"),
    "bound": ("Bound", "Direction"),
    "line_text": ("Line", "Route"),
    "vehicle": ("Vehicle", "Vehicle Number", "Train"),
}


class ContractError(ValueError):
    """The file cannot be trusted as a whole."""


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def conform(frame: pd.DataFrame, source: str) -> pd.DataFrame:
    """Rename source columns to warehouse names, or stop if one is missing."""
    present = {_key(c): c for c in frame.columns}
    rename, missing = {}, []
    for target, accepted in COLUMNS.items():
        found = next((present[_key(a)] for a in accepted if _key(a) in present), None)
        if found is None:
            missing.append(target)
        else:
            rename[found] = target
    if missing:
        raise ContractError(f"{source} has no column for: {', '.join(missing)}")
    return frame[list(rename)].rename(columns=rename)[list(COLUMNS)]


def split_rejects(frame: pd.DataFrame, source: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separate usable rows from rows that would break or distort the warehouse."""
    minutes = frame["min_delay"].str.fullmatch(r"\d+")
    checks = {
        "unreadable date": pd.to_datetime(frame["incident_date"], errors="coerce").isna(),
        "unreadable time": ~frame["incident_time"].str.match(r"([01]\d|2[0-3]):[0-5]\d").eq(True),
        "missing location": frame["location_text"].fillna("").str.strip().eq(""),
        "missing delay code": frame["delay_code"].fillna("").str.strip().eq(""),
        "delay is not a whole number": ~minutes.eq(True),
        "gap is not a whole number": ~frame["min_gap"].str.fullmatch(r"\d+").eq(True),
        "vehicle is not a whole number": ~frame["vehicle"].fillna("0").str.fullmatch(r"\d+").eq(True),
        "delay of a day or more": pd.to_numeric(frame["min_delay"], errors="coerce").ge(1440),
    }
    reason = pd.Series("", index=frame.index)
    for label, failed in checks.items():
        reason = reason.mask(failed & reason.eq(""), label)
    bad = reason.ne("")
    if len(frame) == 0 or bad.mean() > MAX_REJECTED_SHARE:
        raise ContractError(f"{source}: {int(bad.sum())} of {len(frame)} rows break the contract "
                            f"({reason[bad].value_counts().to_dict()})")
    return frame[~bad], frame[bad].assign(reason=reason[bad])
