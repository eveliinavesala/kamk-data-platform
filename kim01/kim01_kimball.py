# /// script
# dependencies = [
#     "marimo[recommended]",
#     "pandas",
# ]
# requires-python = ">=3.14"
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # KIM01: Kimball harjoitus
    """)


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        PRAGMA VERSION
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW group_meal_plans AS
        SELECT id AS meal_plan_id,
               group_id::UUID AS group_id,
               recipe_id::UUID AS recipe_id,
               user_id::UUID AS user_id,
               * EXCLUDE (id, group_id, recipe_id, user_id)
        FROM read_parquet('data/group_meal_plans_MODIFIED.parquet');
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW groups AS
        SELECT id::UUID AS group_id, * EXCLUDE (id)
        FROM read_parquet('data/groups.parquet');
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW recipes AS
        SELECT id::UUID AS recipe_id,
               group_id::UUID AS group_id,
               user_id::UUID AS user_id,
               * EXCLUDE (id, group_id, user_id)
        FROM read_parquet('data/recipes.parquet');
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW users AS
        SELECT id::UUID AS user_id,
               group_id::UUID AS group_id,
               * EXCLUDE (id, group_id)
        FROM read_parquet('data/users.parquet');
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW recipes_timefixed AS
        SELECT recipe_id, group_id, user_id,
               EPOCH(TRY_CAST(prep_time AS INTERVAL))::BIGINT AS prep_time_seconds,
               EPOCH(TRY_CAST(perform_time AS INTERVAL))::BIGINT AS perform_time_seconds,
               EPOCH(TRY_CAST(total_time AS INTERVAL))::BIGINT AS total_time_seconds,
               * EXCLUDE (recipe_id, group_id, user_id, prep_time, perform_time, total_time)
        FROM recipes;
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW fact_meal_plan AS
        SELECT gmp.date::DATE AS date_key,
               recipe_id,
               gmp.user_id,
               gmp.group_id,
               r.prep_time_seconds,
               r.perform_time_seconds,
               r.total_time_seconds,
               1 AS planned_meal_count
        FROM group_meal_plans gmp
        LEFT JOIN recipes_timefixed r USING (recipe_id);
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW dim_group AS
        SELECT group_id, name AS group_name
        FROM groups;
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW dim_date AS
        SELECT DISTINCT
            date_key,
            YEAR(date_key) AS year,
            MONTH(date_key) AS month,
            DAY(date_key) AS day,
            (MONTH(date_key) = 12 AND DAY(date_key) IN (24, 25)) AS is_xmas_time,
            DAYOFWEEK(date_key) IN (0, 6) AS is_weekend
        FROM fact_meal_plan;
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW dim_recipe AS
        SELECT recipe_id, name AS recipe_name, recipe_servings
        FROM recipes;
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        CREATE OR REPLACE VIEW dim_user AS
        SELECT user_id, username AS mealie_user, created_at::DATE AS registration_date
        FROM users;
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        SELECT date_key, user_id, recipe_id, group_id, COUNT(*) AS n
        FROM fact_meal_plan
        GROUP BY ALL
        HAVING COUNT(*) > 1;
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        SELECT u.mealie_user, SUM(f.planned_meal_count) AS planned_meals
        FROM fact_meal_plan f
        JOIN dim_user u USING (user_id)
        GROUP BY u.mealie_user
        ORDER BY planned_meals DESC;
        """
    )


@app.cell
def _(mo):
    _df = mo.sql(
        f"""
        SELECT * FROM fact_meal_plan;
        """
    )


if __name__ == "__main__":
    app.run()
