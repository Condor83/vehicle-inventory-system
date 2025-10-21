#!/usr/bin/env python3
"""
Export the entire application database to an Excel workbook.

Each table is written to its own worksheet inside docs/database_export.xlsx.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import inspect
from sqlalchemy.engine import create_engine
from sqlalchemy.exc import SQLAlchemyError

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv  # noqa: E402

BASE_DIR = Path(__file__).parent.parent
load_dotenv(BASE_DIR / ".env")

from app.core.config import settings  # noqa: E402


def main() -> None:
    if not settings.DATABASE_URL:
        raise SystemExit("DATABASE_URL is not configured in the environment.")

    engine = create_engine(settings.DATABASE_URL)
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    if not tables:
        raise SystemExit("No tables found in the database.")

    output_path = BASE_DIR.parent / "docs" / "database_export.xlsx"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for table in tables:
            try:
                df = pd.read_sql_table(table, engine)
            except SQLAlchemyError as exc:
                print(f"[WARN] Failed to export table '{table}': {exc}")
                continue

            datetime_cols = df.select_dtypes(include=["datetimetz"]).columns
            for col in datetime_cols:
                tz = df[col].dt.tz
                if tz is not None:
                    df[col] = df[col].dt.tz_convert("UTC").dt.tz_localize(None)
                else:
                    df[col] = df[col].dt.tz_localize(None)

            df.to_excel(writer, sheet_name=table[:31], index=False)
            print(f"[OK] Exported table '{table}' with {len(df)} rows.")

    print(f"\nDatabase export complete: {output_path}")


if __name__ == "__main__":
    main()
