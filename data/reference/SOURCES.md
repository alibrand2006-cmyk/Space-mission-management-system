# Historical Reference Dataset Sources

## Space Missions (1957–2022)

- **Local File:** `data/reference/space_missions.csv`
- **Original Dataset URL:** https://www.kaggle.com/datasets/mysarahmadbhat/space-missions
- **Source Attribution:** Compiled and published on Kaggle by **mysar ahmad bhat** (`mysarahmadbhat`), titled *"Space Missions from 1957 to 2022"*.
- **License (as stated by source):** `CC0: Public Domain` (verified via Kaggle dataset API metadata).
- **Coverage Period:** `1957-10-04` to `2022-07-29` (1957–2022).
- **Raw Row Count:** `4,630` rows (`9` columns).
- **Validated Row Count (after exact deduplication):** `4,629` unique launch records (`1` exact duplicate row removed: `CASC`, `2008-11-05 00:15:00`, `Long March 2D`, `Shiyan-3 & Chuangxin-1(02)`).

### Schema

| Column | Non-Null Count (Raw) | Description |
| --- | --- | --- |
| `Company` | 4,630 | Launch organization / agency name (62 unique values) |
| `Location` | 4,630 | Launch site and country |
| `Date` | 4,630 | Launch date (`YYYY-MM-DD`, 0 invalid dates) |
| `Time` | 4,503 | Launch time UTC (`127` missing values) |
| `Rocket` | 4,630 | Launch vehicle name |
| `Mission` | 4,630 | Mission / payload name |
| `RocketStatus` | 4,630 | Vehicle fleet status (`Retired`: 3,620; `Active`: 1,010) |
| `Price` | 1,265 | Reported launch cost in USD millions (`3,365` missing values) |
| `MissionStatus` | 4,630 | Mission outcome (`Success`: 4,162; `Failure`: 357; `Partial Failure`: 107; `Prelaunch Failure`: 4) |

### Data Limitations & Separation Rules

1. **Missing Metadata:** `Time` is missing for 127 records and `Price` is missing for 3,365 records. Missing fields are preserved as `NaN` and never imputed or fabricated.
2. **Legacy Text Encoding:** The source CSV contains ISO-8859-1 / Latin-1 byte sequences (e.g., `Armée de l'Air`, `Astérix`) and legacy symbol artifacts; the loader decodes safely using UTF-8 with Latin-1 fallback.
3. **Outcome vs. Vehicle Status:** `RocketStatus` (`Active` / `Retired`) reflects whether the rocket family remained in service as of dataset publication, **not** whether the individual launch succeeded. Mission success rate is calculated strictly from `MissionStatus == "Success"` divided by total validated launches in the active filter selection.
4. **Strict Operational Isolation:** This CSV is read-only reference data for historical analytics. It is never imported into `MissionControl` or written to `data/orbitops.json`.
