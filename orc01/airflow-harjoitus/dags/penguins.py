import importlib.util
import logging
from datetime import datetime, timedelta

from airflow.sdk import Asset, DAG, task


log = logging.getLogger(__name__)

PENGUINS_SOURCE_URL = "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/penguins.csv"
PENGUINS_OUTPUT_PATH = "/opt/airflow/data/penguins.csv"
PENGUINS_ASSET = Asset(
    uri=f"file://{PENGUINS_OUTPUT_PATH}",
    name="penguins_csv",
)


def is_venv_installed() -> bool:
    return importlib.util.find_spec("virtualenv") is not None


def _process_penguins(csv_url: str, output_path: str) -> str:
    import pandas as pd
    from pathlib import Path

    dataframe = pd.read_csv(csv_url)
    dataframe["body_mass_kg"] = (dataframe["body_mass_g"] / 1000).round(3)

    preview = dataframe.head(10)
    print("Palmer Penguins preview:")
    print(preview.to_string(index=False))

    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    dataframe.to_csv(output_file, index=False)

    print(f"Stored {len(dataframe)} rows in {output_file}")
    return str(output_file)


@task(task_id="virtualenv_missing")
def virtualenv_missing() -> None:
    raise RuntimeError(
        "The penguins DAG needs virtualenv so it can install pandas for @task.virtualenv. "
        "Install virtualenv in the Airflow environment and refresh the DAG."
    )


if is_venv_installed():
    process_penguins = task.virtualenv(
        task_id="process_penguins",
        requirements=["pandas"],
        system_site_packages=False,
        outlets=[PENGUINS_ASSET],
    )(_process_penguins)
else:
    process_penguins = None


with DAG(
    "penguins",
    default_args={
        "depends_on_past": False,
        "retries": 1,
        "retry_delay": timedelta(minutes=1),
    },
    schedule="20 9 * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["asset", "kamk"],
) as dag:
    if process_penguins is None:
        log.warning(
            "virtualenv is not installed, so the penguins task cannot create its pandas environment."
        )
        virtualenv_missing()
    else:
        process_penguins(
            csv_url=PENGUINS_SOURCE_URL,
            output_path=PENGUINS_OUTPUT_PATH,
        )