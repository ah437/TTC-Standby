# Data sources

| Source | Used for | Coverage | Licence |
|---|---|---|---|
| [TTC subway delay data](https://open.toronto.ca/dataset/ttc-subway-delay-data/) | Every incident | Jan 2018 to Sep 2026 | Open Government Licence – Toronto |
| [TTC subway ridership](https://cdn.ttc.ca/-/media/Project/TTC/DevProto/Documents/Home/Transparency-and-accountability/Subway-Ridership-20232024.pdf) | Riders per station | Typical weekday, Sep 2023 to Aug 2024 | Published by the TTC |
| TTC GTFS stops | Station coordinates | 2025 schedule | Open Government Licence – Toronto |
| [Open-Meteo](https://open-meteo.com/) | Hourly weather | Jan 2023 to Sep 2026 | CC BY 4.0 |

## How this snapshot was checked

The raw delay files here were collected from public copies of the City's dataset, not downloaded directly from the portal. Each file was compared by SHA-256 with a second copy held by an unrelated project, and every pair matched. The weather and station coordinates came from one public copy each and were not cross-checked. The checksums are in [`MANIFEST.json`](../data/raw/MANIFEST.json), and `load` stops if a file changes.

`python -m standby extract` fetches from the portal itself. It is covered by tests that use a stand-in for the portal. It has not yet been run against the live site.

Station ridership was checked against the TTC's own totals. Usage counts people getting on and off, so the stations on each line should add up to twice that line's boardings. All three lines do, and a dbt test keeps it that way.

## Quirks worth knowing

- **Most entries have no delay.** About two thirds of rows record zero minutes. They are kept as incidents but not counted as delays.
- **The day runs past midnight.** An incident at 1 a.m. Saturday belongs to Friday's service. Anything before 5 a.m. is assigned to the day before.
- **Locations are cut at 22 characters.** `YONGE-UNIVERSITY AND B` means two whole lines, not a station.
- **Stations were renamed.** Dundas became TMU, and Eglinton West became Cedarvale. Both names point to one station.
- **Exact duplicates.** 240 rows repeat another row in every field and are removed.
- **Line 3** closed in July 2023. Its 4,610 incidents are excluded.
- **Unlisted codes.** 19 codes in the log are missing from the published list and are marked as such.
- **Holidays** are treated as ordinary days, although the TTC runs a different schedule.
