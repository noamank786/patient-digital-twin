# Dataset Analysis & Patient Identity Strategy

## 1. Source

- **Dataset:** Kaggle Healthcare Dataset (`prasad22/healthcare-dataset`)
- **URL:** https://www.kaggle.com/datasets/prasad22/healthcare-dataset
- **Expected file:** `data/healthcare_dataset.csv` (~8.4 MB, **55,500** rows)
- **Fallback sample files:**
  - `data/samples/sample_healthcare.csv` (50 synthetic test rows)
  - `data/samples/healthcare_sample.csv` (identical 50-row copy retained for backwards compatibility)

## 2. Schema & Inspected Columns

| Column | Type | Required | Handling & Validation |
|---|---|---|---|
| `Name` | string | **Yes** | Normalized whitespace; missing/NaN row is rejected |
| `Age` | integer | **Yes** | Validated `0–150`; out-of-range clamped to `NULL` with warning |
| `Gender` | string | **Yes** | Validated ∈ `{Male, Female, Other}`; unknown mapped to `'Unknown'` |
| `Blood Type` | string | No | `A+`, `A-`, `B+`, `B-`, `AB+`, `AB-`, `O+`, `O-` (NULL if missing) |
| `Medical Condition` | string | No | Normalized into `conditions` + `encounter_conditions` |
| `Date of Admission` | date | **Yes** | Multiple date formats parsed (`YYYY-MM-DD`, `MM/DD/YYYY`, `DD/MM/YYYY`) |
| `Doctor` | string | No | Normalized into `doctors` |
| `Hospital` | string | No | Normalized into `hospitals` |
| `Insurance Provider` | string | No | Stored on `encounters.insurance_provider` |
| `Billing Amount` | decimal | No | Negative values clamped to `NULL` with warning (`ck_encounters_billing >= 0`) |
| `Room Number` | string | No | Stored on `encounters.room_number` |
| `Admission Type` | string | No | Canonicalized to `Elective`, `Emergency`, `Urgent`, or `Unknown` |
| `Discharge Date` | date | No | Validated `discharge_date >= admission_date`; invalid clamped to `NULL` |
| `Medication` | string | No | Normalized into `medications` + `encounter_medications` |
| `Test Results` | string | No | Restricted to `Normal`, `Abnormal`, `Inconclusive`; populates `observations` (`source='imported'`) |

---

## 3. Empirical Inspection of `healthcare_dataset.csv` (55,500 Rows)

Direct inspection of the 55,500-row CSV revealed critical data-quality characteristics:

1. **No Unique Patient Identifier:** There is no MRN, SSN, or national ID column.
2. **Name Collisions Across Unrelated Ages:**
   - Total rows: **55,500**
   - Unique lowercase names: **40,235**
   - Unique `(name, gender, blood_type)` triples: **48,896** (6,282 triples appear more than once)
   - Unique `(name, gender, blood_type, approx_birth_year)` tuples: **54,943**
   - **Concrete collision example found in the CSV:**
     - Row 70: `MicHAEl MillEr`, Age **31**, `Male`, `B+`, Admission `2024-02-06` (approx. birth year **1993**)
     - Row 16082: `miCHAeL MILleR`, Age **34**, `Male`, `B+`, Admission `2019-09-26` (approx. birth year **1985**)
     - Row 16421: `mICHAel mILleR`, Age **71**, `Male`, `B+`, Admission `2021-09-06` (approx. birth year **1950**)
     Merging solely on `(name, gender, blood_type)` would falsely merge a 31-year-old and a 71-year-old into a single Digital Twin!
3. **Perturbed-Age Duplicates & Exact Duplicates:**
   - **534** rows are exact duplicates (caught and skipped idempotently via `source_record_id = SHA-256(name|age|gender|blood_type|condition|adm_date|hospital|doctor)`).
   - Roughly 5,000 trailing rows repeat an earlier encounter with `Age` perturbed by ±1–5 years (e.g., rows 206 & 50880).
4. **Negative Billing Amounts:**
   - Several records contain negative floats (e.g., `-502.51`), which would violate `CHECK (billing_amount >= 0)` if not sanitized during ETL. Our importer clamps negative values to `NULL` and logs a validation warning.
5. **No Longitudinal Clinical Telemetry:**
   - Zero vital signs (blood pressure, pulse, BMI), lab series (HbA1c, creatinine), or imaging records exist in the CSV. Only categorical `Test Results` (`Normal` / `Abnormal` / `Inconclusive`) exist. The system **never fabricates** historical vitals or lab trend curves.

---

## 4. Safe Patient Identity Strategy (`identity_hash`)

To **avoid unsafe automatic merging by name**, `Patient.compute_identity_hash` enforces strict conservative rules:

```
if name empty OR gender not in {Male, Female, Other} OR blood_type empty:
    identity_hash = SHA-256("unmerged|<name>|<gender>|<blood_type>|<source_record_id>")
else if approx_birth_year (= admission_year - age) is known:
    identity_hash = SHA-256("<name>|<gender>|<blood_type>|yob:<approx_birth_year>")
else if unique_fallback is provided (missing age or admission_date during import):
    identity_hash = SHA-256("unmerged_no_yob|<name>|<gender>|<blood_type>|<source_record_id>")
```

### Guarantees
1. **Never merges by name alone:** Two rows with the same name and missing gender or missing blood type receive distinct `source_record_id`-salted hashes and remain separate `patients` rows.
2. **Never merges across generations:** Two rows with the same name, gender, and blood type but different birth years (e.g., age 31 vs age 71) remain separate `patients` rows.
3. **Preserves genuine longitudinal links:** When a patient returns across years with matching `(name, gender, blood_type, approx_birth_year)` (as demonstrated in `sample_healthcare.csv`, e.g., Alice Johnson age 45 in 2022 and 46 in 2023 → both `yob:1977`), both encounters link to the same Digital Twin.
4. **Documented Limitation:** In a production hospital Master Patient Index (MPI), deterministic matching uses MRN/SSN/DOB/address or probabilistic Fellegi–Sunter record linkage with human steward review.
