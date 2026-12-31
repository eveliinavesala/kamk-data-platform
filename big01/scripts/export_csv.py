"""Export the gold tables to CSV for Tableau Public."""

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "export"
OUT.mkdir(parents=True, exist_ok=True)

with duckdb.connect(str(ROOT / "data" / "warehouse" / "warehouse.duckdb"), read_only=True) as con:
    for table in ("oulu_departures", "oulu_weekly_lateness"):
        target = OUT / f"{table}.csv"
        con.table(f"dev_gold.{table}").write_csv(str(target), header=True)
        print(f"wrote {target}")
