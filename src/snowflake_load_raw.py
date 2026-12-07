"""Upload the raw King County extracts to Snowflake and load them into RAW tables.

Every column is loaded as text (VARCHAR), exactly like the DuckDB step that used all_varchar=true;
types are cast later, in sql/snowflake/02_staging.sql.
The separator is detected per file: the sales file uses commas, the .txt extracts use tabs.
Credentials come from ~/.snowflake/connections.toml (connection name "home_pricing"), never from the repo.

Usage:  python src/snowflake_load_raw.py                      # load all three tables
        python src/snowflake_load_raw.py KC_RESBLDG KC_PARCEL # load only these
"""
import csv
import sys
from pathlib import Path
import snowflake.connector

FILES = {
    "KC_SALES":   "data/raw/EXTR_RPSale.csv",
    "KC_RESBLDG": "data/raw/EXTR_ResBldg.txt",
    "KC_PARCEL":  "data/raw/EXTR_Parcel.txt",
}
selected = sys.argv[1:] or list(FILES)
unknown = set(selected) - set(FILES)
if unknown:
    sys.exit(f"Unknown table(s): {', '.join(sorted(unknown))}. Choose from: {', '.join(FILES)}")

conn = snowflake.connector.connect(connection_name="home_pricing")
try:
    cur = conn.cursor()
    cur.execute("USE WAREHOUSE HOME_PRICING_WH")
    cur.execute("USE SCHEMA HOME_PRICING.RAW")

    for table in selected:
        path = FILES[table]
        with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
            first_line = f.readline()
        delimiter = "\t" if "\t" in first_line else ","
        file_format = "KC_TSV" if delimiter == "\t" else "KC_CSV"
        header = next(csv.reader([first_line], delimiter=delimiter))

        # Quoted upper-case names behave like normal unquoted names and are safe even if one is a SQL keyword
        cols = ", ".join(f'"{c.strip().upper()}" VARCHAR' for c in header)
        cur.execute(f"CREATE OR REPLACE TABLE {table} ({cols})")

        local = Path(path).resolve().as_posix()
        sep = "tab" if delimiter == "\t" else "comma"
        print(f"Uploading {path} ({Path(path).stat().st_size / 1e6:,.0f} MB, {sep}-separated, {len(header)} columns) ...")
        cur.execute(f"PUT 'file://{local}' @KC_STAGE/{table}/ AUTO_COMPRESS=TRUE OVERWRITE=TRUE PARALLEL=8")
        cur.execute(f"COPY INTO {table} FROM @KC_STAGE/{table}/ "
                    f"FILE_FORMAT = (FORMAT_NAME = '{file_format}') ON_ERROR = 'ABORT_STATEMENT'")
        rows = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table}: {rows:,} rows, {len(header)} columns")
finally:
    conn.close()
