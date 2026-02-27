import marimo

__generated_with = "0.20.2"
app = marimo.App(width="full", app_title="SOXSPIPE QCs", sql_output="pandas")

with app.setup:
    # IMPORTS AND SETUP
    import marimo as mo
    import sqlalchemy
    import pandas as pd
    import numpy as np
    import altair as alt


@app.cell
def connect_to_sqlite_database():
    DATABASE_URL = "sqlite:///data/soxspipe.db"
    engine = sqlalchemy.create_engine(DATABASE_URL)
    return (engine,)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
 
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    # SOXSPIPE QC Plots
    """)
    return


@app.cell
def _(engine):
    qcDF = mo.sql(
        f"""
        select `eso seq arm`, `qc_name`, `qc_value`, `qc_order`,  `qc_unit`,`soxspipe_recipe`, `mjd-obs` from quality_control_plus;
        """,
        engine=engine
    )
    return (qcDF,)


@app.cell
def _(column, plot_time_series, qcDF, tab_content):
    # GET UNIQUE VALUES IN COLUMN
    uniqueArms = qcDF["eso seq arm"].unique()
    armTab = {a: mo.md("None").center() for a in uniqueArms}

    for arm in uniqueArms:
        # ARM DATAFRAME
        armDF = qcDF[qcDF["eso seq arm"] == arm]
        # GET UNIQUE RECIPES IN COLUMN
        recipes = armDF["soxspipe_recipe"].unique()
        recipesTab = {r: mo.md("None").center() for r in recipes}

        for recipe in recipes:
            recipeDF = armDF[armDF["soxspipe_recipe"] == recipe]
            globalQCs = recipeDF[recipeDF["qc_order"] == "-1"]
            orderQCs = recipeDF[recipeDF["qc_order"] != "-1"]
            column1 = column(globalQCs)
            timeSeriesCharts = [
                plot_time_series(globalQCs[globalQCs["qc_name"] == qcName])
                for qcName in globalQCs["qc_name"].unique()
            ]
            # table = mo.vstack([timeSeriesCharts[0],mo.ui.table(timeSeriesCharts[0].value.head())])
            column2 = column(globalQCs)
            column3 = column(globalQCs)
            tabContent = mo.hstack(
                [column1, column2, column3],
                align="center",
                justify="center",
                gap=2,
            )
            globalQCContent = tab_content(globalQCs)
            orderQCContent = tab_content(orderQCs)

            globalOrdersTab = {
                "global": tabContent,
                "orders": mo.vstack(orderQCContent),
            }
            globalOrdersTab = mo.md(f"{mo.ui.tabs(globalOrdersTab)}")
            recipesTab[recipe] = globalOrdersTab
        recipesTab = mo.ui.tabs(recipesTab)

        armTab[arm] = recipesTab
    armTab = mo.ui.tabs(armTab)
    return armTab, timeSeriesCharts


@app.cell
def _(tabulate):
    def plot_time_series(df):
        qcName = df["qc_name"].iloc[0]
        unit = df["qc_unit"].iloc[0]
        print(unit)
        df["qc_value"] = df["qc_value"].astype(float)
        if unit in ["lines"]:
            df["qc_value"] = df["qc_value"].astype(int)


        print(tabulate(df, headers="keys", tablefmt="psql"))

        # chart = (
        #     alt.Chart(df)
        #     .mark_point()
        #     .encode(
        #         alt.X(
        #             "mjd-obs:Q",
        #             axis=alt.Axis(
        #                 title="MJD",
        #                 format="d",
        #                 titleFontSize=16,
        #                 labelFontSize=14,
        #                 titlePadding=10,
        #             ),
        #         ).scale(zero=False),
        #         alt.Y(
        #             "qc_value:Q",
        #             axis=alt.Axis(
        #                 title=qcName,
        #                 titleFontSize=16,
        #                 labelFontSize=14,
        #                 titlePadding=10,
        #             ),
        #         ).scale(zero=False),
        #     )
        #     .properties(height=300, width=600)
        # )
        chart = (
            alt.Chart(df)
            .mark_point()
            .encode(
                x="mjd-obs:Q",  # Encoding along the x-axis
                y="qc_value:Q",  # Encoding along the y-axis
            )
        )

        return mo.ui.altair_chart(chart)

    return (plot_time_series,)


@app.function
def plot_scatter(df):
    qcName = df["qc_name"].iloc[0]
    chart = (
        alt.Chart(df)
        .mark_point()
        .encode(
            alt.X(
                "mjd-obs:Q",
                axis=alt.Axis(
                    title="MJD",
                    format="d",
                    titleFontSize=16,
                    labelFontSize=14,
                    titlePadding=10,
                ),
            ).scale(zero=False),
            alt.Y(
                "qc_value:Q",
                axis=alt.Axis(
                    title=qcName,
                    titleFontSize=16,
                    labelFontSize=14,
                    titlePadding=10,
                ),
            ).scale(zero=False),
        )
        .properties(height=300, width=600)
    )
    return mo.ui.altair_chart(chart)


@app.cell
def _(qc_module_content):
    def tab_content(df):
        content = []
        for qc in df["qc_name"].unique():
            table, moduleContent = qc_module_content(df[df["qc_name"] == qc])
            content.append(moduleContent)
        return content

    return (tab_content,)


@app.cell
def _(plot_time_series):
    def qc_module_content(df):
        qcName = df["qc_name"].iloc[0]
        chart = plot_time_series(df)
        return chart, mo.md(f"""
    ## {qcName}

    {chart}

    """)

    return (qc_module_content,)


@app.cell
def _(armTab, timeSeriesCharts):
    this = mo.hstack(
        [
            mo.center(
                mo.md(f"""
    {armTab}
    """)
            )
        ],
        align="center",
        gap=2,
    )

    mo.vstack(
        [this, mo.md("-----------------------------")],
        align="center",
        gap=1,
    )

    table = mo.vstack(
        [timeSeriesCharts[1], mo.ui.table(timeSeriesCharts[1].value)]
    )
    return


@app.cell
def _():
    def grid_box(side=800, name="name"):
        return mo.Html(
            f"<div style='min-width: {side}px; min-height: {side}px; text-align: center; border-width: 1px; align-items: center; display: flex; justify-content: center;'>{name}</div>"
        )


    def column(df):
        boxes = [grid_box(name=name) for name in df["qc_name"].unique()]
        column = mo.vstack(
            boxes,
            align="center",
            justify="center",
            gap=2,
        )
        return column

    return (column,)


@app.cell
def _():
    justify = mo.ui.dropdown(
        ["start", "center", "end", "space-between", "space-around"],
        value="space-between",
        label="justify",
    )
    align = mo.ui.dropdown(
        ["start", "center", "end", "stretch"], value="center", label="align"
    )
    gap = mo.ui.number(start=0, step=0.25, stop=2, value=0.25, label="gap")
    wrap = mo.ui.checkbox(label="wrap")
    return


@app.cell
def _(timeSeriesCharts):
    timeSeriesCharts[1]
    return


@app.cell
def _(timeSeriesCharts):
    mo.ui.table(timeSeriesCharts[1].value)
    return


@app.cell
def _():
    # import marimo as mo
    # import altair as alt
    import vega_datasets

    # Load some data
    cars = vega_datasets.data.cars()

    from tabulate import tabulate
    print(tabulate(cars, headers="keys", tablefmt="psql"))

    # Create an Altair chart
    chart = (
        alt.Chart(cars)
        .mark_point()
        .encode(
            x="Horsepower",  # Encoding along the x-axis
            y="Miles_per_Gallon",  # Encoding along the y-axis
            color="Origin",  # Category encoding by color
        )
    )

    # Make it reactive ⚡
    chart = mo.ui.altair_chart(chart)
    return chart, tabulate


@app.cell
def _(chart):
    # In a new cell, display the chart and its data filtered by the selection
    mo.vstack([chart, chart.value.head()])
    return


if __name__ == "__main__":
    app.run()
