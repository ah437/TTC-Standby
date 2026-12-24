import pandas as pd
import pytest


@pytest.fixture
def make_sample():
    """Build a small valid delay file with the City's column names."""
    def build(rows=200):
        return pd.DataFrame({
            "Date": "2026-01-05", "Time": "08:15", "Day": "Monday", "Station": "FINCH STATION",
            "Code": "MUI", "Min Delay": "5", "Min Gap": "8", "Bound": "S", "Line": "YU", "Vehicle": "5501",
        }, index=range(rows))
    return build
