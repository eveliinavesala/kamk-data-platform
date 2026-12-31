# /// script
# dependencies = [
#     "marimo",
#     "pyspark-client==4.1.1",
# ]
# requires-python = ">=3.14"
# ///

import marimo

__generated_with = "0.23.6"
app = marimo.App(width="medium")

with app.setup:
    import pyspark.sql.functions as F

    from pyspark.sql import SparkSession


@app.cell
def _():
    import marimo as mo

    return

@app.cell
def _():
    return

@app.cell
def _():
    return

@app.cell
def _():
    return

@app.cell
def _():
    return

@app.cell
def _():
    return

@app.cell
def _():
    return

@app.cell
def _():
    return

@app.cell
def _():
    return

@app.cell
def _():
    return




if __name__ == "__main__":
    app.run()