from datetime import datetime
from airflow.sdk import Asset, DAG, task

PENGUINS_ASSET = Asset(
    uri="file:///opt/airflow/data/penguins.csv",
    name="penguins_csv",
)

with DAG(
    "penguins_summary",
    schedule=[PENGUINS_ASSET],
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["asset", "kamk"],
) as dag:

    @task
    def summarize_penguins():
        import pandas as pd

        df = pd.read_csv("/opt/airflow/data/penguins.csv")
        print(df.groupby("species")["body_mass_kg"].mean())

    summarize_penguins()