#!/usr/bin/env bash
# Full pipeline: ingest -> bronze/silver/gold + tests -> CSV. Extra arguments go to the ingestor.
set -euo pipefail
cd "$(dirname "$0")/.."

uv run python src/ingestor/rata.py "$@"
(cd dbt_warehouse && uv run dbt deps && uv run dbt build)
uv run python scripts/export_csv.py
