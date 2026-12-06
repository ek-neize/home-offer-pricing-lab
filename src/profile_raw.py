"""Quick profile of raw King County extracts: row counts, columns, sample rows."""
import duckdb

FILES = {
    "sales":    "data/raw/EXTR_RPSale.csv",
    "resbldg":  "data/raw/EXTR_ResBldg.txt",
    "parcel":   "data/raw/EXTR_Parcel.txt",
}

con = duckdb.connect()

def read(path):
    """Try UTF-8, then Latin-1. Runs a count inside the try so encoding errors surface here."""
    last = None
    for enc in ("utf-8", "latin-1"):
        src = f"read_csv('{path}', all_varchar=true, encoding='{enc}')"
        try:
            n = con.sql(f"SELECT count(*) FROM {src}").fetchall()[0][0]
            return src, enc, n
        except Exception as e:
            last = e
    raise last

for name, path in FILES.items():
    src, enc, n = read(path)
    rel = con.sql(f"SELECT * FROM {src}")
    print(f"\n=== {name}  ({path}, encoding={enc}) ===")
    print(f"rows: {n:,}")
    print("columns:", rel.columns)
    print(rel.limit(2).df().T)
