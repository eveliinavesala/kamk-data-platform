# /// script
# requires-python = ">=3.14"
# dependencies = [
#     "duckdb==2.0.0",
#     "marimo[sql]>=0.25.2",
#     "polars==2.1.0",
# ]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import polars as pl
    import duckdb

    conn = duckdb.connect()
    return conn, mo, pl


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # OLAP Cube of Penguins
    """)


@app.cell
def _(conn, pl):
    data = {
        "species": ["Adelie", "Adelie", "Adelie", "Adelie", "Adelie", "Adelie", "Chinstrap", "Chinstrap", "Chinstrap", "Chinstrap", "Chinstrap", "Chinstrap", "Gentoo", "Gentoo", "Gentoo", "Gentoo"],
        "island": ["Torgersen", "Torgersen", "Biscoe", "Dream", "Dream", "Dream", "Dream", "Dream", "Torgersen", "Torgersen", "Biscoe", "Biscoe", "Biscoe", "Biscoe", "Dream", "Dream"],
        "sex": ["female", "female", "male", "female", "male", "female", "male", "female", "male", "female", "male", "female", "male", "female", "male", "female"],
        "body_mass_g": [3730, 3200, 3850, 3150, 3700, 3050, 3800, 3150, 3700, 3050, 3750, 3100, 5250, 4800, 5250, 4850]
    }

    penguins = pl.DataFrame(data)
    conn.register("penguins", penguins)


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        SELECT * FROM penguins
        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    reference = mo.sql(
        f"""
        SELECT species, island, sex, COUNT() AS penguins
        FROM penguins
        GROUP BY CUBE (species, island, sex);
        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW g_total AS
        SELECT NULL::VARCHAR AS species, NULL::VARCHAR AS island, NULL::VARCHAR AS sex, COUNT() AS penguins
        FROM penguins;

        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW g_sex AS
        SELECT NULL::VARCHAR AS species, NULL::VARCHAR AS island, sex, COUNT() AS penguins
        FROM penguins GROUP BY sex;

        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW g_species AS
        SELECT species, NULL::VARCHAR AS island, NULL::VARCHAR AS sex, COUNT() AS penguins
        FROM penguins GROUP BY species;
        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW g_island AS
        SELECT NULL::VARCHAR AS species, island, NULL::VARCHAR AS sex, COUNT() AS penguins
        FROM penguins GROUP BY island;
        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW g_species_island AS
        SELECT species, island, NULL::VARCHAR AS sex, COUNT() AS penguins
        FROM penguins GROUP BY species, island;
        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW g_species_sex AS
        SELECT species, NULL::VARCHAR AS island, sex, COUNT() AS penguins
        FROM penguins GROUP BY species, sex;
        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW g_island_sex AS
        SELECT NULL::VARCHAR AS species, island, sex, COUNT() AS penguins
        FROM penguins GROUP BY island, sex;
        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW g_all AS
        SELECT species, island, sex, COUNT() AS penguins
        FROM penguins GROUP BY species, island, sex;
        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE TABLE my_cube AS
        SELECT * FROM g_total UNION ALL
        SELECT * FROM g_sex UNION ALL
        SELECT * FROM g_species UNION ALL
        SELECT * FROM g_island UNION ALL
        SELECT * FROM g_species_island UNION ALL
        SELECT * FROM g_species_sex UNION ALL
        SELECT * FROM g_island_sex UNION ALL
        SELECT * FROM g_all;

        SELECT * FROM my_cube;
        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    _df = mo.sql(
        f"""
        (SELECT 'only in reference' AS diff, * FROM (SELECT * FROM reference EXCEPT ALL SELECT * FROM my_cube))
        UNION ALL
        (SELECT 'only in my_cube' AS diff, * FROM (SELECT * FROM my_cube EXCEPT ALL SELECT * FROM reference));
        """,
        engine=conn
    )


@app.cell
def _(conn, mo):
    bi_cube = mo.sql(
        f"""
        SELECT species, island, sex,
               COUNT() AS penguin_count,
               SUM(body_mass_g) AS total_mass_g,
               ROUND(AVG(body_mass_g), 1) AS avg_mass_g
        FROM penguins
        GROUP BY CUBE (species, island, sex);
        """,
        engine=conn
    )
    return (bi_cube,)


@app.cell
def _(bi_cube, mo):
    cube = bi_cube.fill_null("Any")
    dims = ["species", "island", "sex"]

    filters = mo.ui.dictionary({
        d: mo.ui.multiselect(
            options=cube[d].unique().sort().to_list(), value=["Any"], label=d
        )
        for d in dims
    })
    measures = mo.ui.multiselect(
        options=["penguin_count", "total_mass_g", "avg_mass_g"],
        value=["penguin_count"],
        label="measures",
    )
    mo.vstack([filters, measures])
    return cube, dims, filters, measures


@app.cell
def _(cube, dims, filters, measures, pl):
    result = cube.filter(
        *[pl.col(d).is_in(filters.value[d]) for d in dims]
    ).select(dims + measures.value)
    result


if __name__ == "__main__":
    app.run()
