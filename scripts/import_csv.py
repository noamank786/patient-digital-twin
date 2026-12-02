#!/usr/bin/env python
"""Command-line CSV import script.

Usage:
    python scripts/import_csv.py --file data/healthcare_dataset.csv
    python scripts/import_csv.py --file data/samples/healthcare_sample.csv --sample

Options:
    --file PATH     Path to the CSV file to import
    --sample        Mark import as sample/test data
    --dry-run       Preview only, do not write to DB
"""

import argparse
import sys
import os

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Allow running from repo root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.core.config import get_settings
from app.db.database import get_db_context
from app.services.import_service import preview_csv, execute_import


def main():
    parser = argparse.ArgumentParser(
        description="Import healthcare CSV into Patient Digital Twin database"
    )
    parser.add_argument("--file", required=True, help="Path to CSV file")
    parser.add_argument("--sample", action="store_true", help="Mark as sample data")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"❌ File not found: {args.file}")
        sys.exit(1)

    with open(args.file, "rb") as f:
        content = f.read()

    filename = os.path.basename(args.file)
    if args.sample:
        filename = f"sample_{filename}"

    print(f"\n{'='*60}")
    print(f"  Patient Digital Twin – CSV Import")
    print(f"  File: {args.file} ({len(content):,} bytes)")
    print(f"{'='*60}\n")

    # Preview
    print("🔍 Validating CSV...")
    preview = preview_csv(content, filename)
    print(f"  Columns found:    {', '.join(preview.columns_found)}")
    if preview.missing_required_columns:
        print(f"  ⚠️  Missing required columns: {', '.join(preview.missing_required_columns)}")
        sys.exit(1)
    print(f"  Total rows:       {preview.total_rows:,}")
    print(f"  Valid rows:       {preview.valid_rows:,}")
    print(f"  Warning rows:     {preview.warning_rows:,}")
    print(f"  Rejected rows:    {preview.rejected_rows:,}")
    print(f"  Sample data:      {'Yes ⚠️' if preview.is_sample_data else 'No'}")

    if preview.missing_required_columns:
        print(f"\n❌ Cannot import: missing required columns.")
        sys.exit(1)

    if args.dry_run:
        print("\n✅ Dry-run complete. No data written to database.")
        return

    # Execute
    print("\n📥 Importing into database...")
    with get_db_context() as db:
        result = execute_import(db, content, filename)

    print(f"\n✅ Import complete!")
    print(f"  Batch ID:         {result.batch_id}")
    print(f"  Records imported: {result.records_imported:,}")
    print(f"  Records rejected: {result.records_rejected:,}")
    print(f"  Duration:         {result.duration_seconds:.2f}s")

    if result.rejected_rows:
        print(f"\n⚠️  First {min(5, len(result.rejected_rows))} rejected rows:")
        for row in result.rejected_rows[:5]:
            print(f"  Row {row['row_number']}: {row['reason']}")

    if preview.is_sample_data:
        print("\n⚠️  NOTE: This data is marked as SAMPLE/SYNTHETIC.")
        print("     It was NOT sourced from real patient records.")


if __name__ == "__main__":
    main()
