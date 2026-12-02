# Data Directory

## Dataset Source

This project uses the **Kaggle Healthcare Dataset** by Prasad22:
- URL: https://www.kaggle.com/datasets/prasad22/healthcare-dataset
- Expected filename: `healthcare_dataset.csv`
- Approximate size: ~10,000 records

## Obtaining the Real Dataset

1. Create a free Kaggle account at https://www.kaggle.com
2. Go to the dataset page linked above
3. Click **Download** and extract the CSV
4. Place `healthcare_dataset.csv` in `data/` (NOT in `data/samples/`)
5. Run the import: `python scripts/import_csv.py --file data/healthcare_dataset.csv`

## Sample Dataset

The files `samples/sample_healthcare.csv` and `samples/healthcare_sample.csv` provide a **50-row sample** created for testing when the real dataset is unavailable.

> ⚠️ **This sample data is synthetic and created solely for software testing.**
> It does NOT represent real patients, real medical events, or real clinical measurements.
> It shares names with the Kaggle dataset column format but the records are invented.

## Dataset Limitations (Kaggle Healthcare Dataset)

The Kaggle dataset has several known limitations relevant to this project:

| Limitation | Impact |
|---|---|
| No unique patient ID | Cannot reliably link multiple visits to the same person |
| Names may repeat or collide | Two "Alice Johnson" rows may be different people |
| Synthetic data | Records were generated, not extracted from real EHR systems |
| No longitudinal vitals | No blood pressure readings, weight, or lab trends over time |
| Single condition per row | Real patients often have comorbidities |
| Limited observation fields | Test Results column has only Normal/Abnormal/Inconclusive |

## Patient Identity Strategy

Because the dataset has no reliable patient ID, this application uses a **conservative composite identity key**:

```
identity_key = SHA-256(lowercase(name) + known(gender) + blood_type + approx_birth_year)
```

Records missing gender, blood type, or birth year are salted with `source_record_id` so two different people are **never automatically merged merely because their names match**. See `docs/DATASET_ANALYSIS.md` for full empirical analysis.
