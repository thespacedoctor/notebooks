import marimo

__generated_with = "0.19.11"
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
def _(qcDF):
    # BUILD ALL THE DATAFRAMES NEEDED FOR THE PLOTS
    from greenlet.tests.fail_initialstub_already_started import a
    uniqueArms = qcDF["eso seq arm"].unique()
    # ARM DATAFRAMES
    armDFs = {arm: qcDF[qcDF["eso seq arm"] == arm] for arm in uniqueArms}
    # RECIPE DATAFRAMES
    arm_recipe_dfs = {
        arm: {
            recipe: armDFs[arm][armDFs[arm]["soxspipe_recipe"] == recipe]
            for recipe in armDFs[arm]["soxspipe_recipe"].unique()
        }
        for arm in uniqueArms
    }

    # GLOBAL AND ORDER DATAFRAMES
    arm_recipe_global_dfs = {
        arm: {
            recipe: arm_recipe_dfs[arm][recipe][arm_recipe_dfs[arm][recipe]["qc_order"] == "-1"]
            for recipe in arm_recipe_dfs[arm]
        }
        for arm in uniqueArms
    }

    arm_recipe_order_dfs = {
        arm: {
            recipe: arm_recipe_dfs[arm][recipe][arm_recipe_dfs[arm][recipe]["qc_order"] != "-1"]
            for recipe in arm_recipe_dfs[arm]
        }
        for arm in uniqueArms
    }

    # SPLIT BY QC_NAME
    arm_recipe_global_qc_dfs = {
        arm: {
            recipe: {
                qc_name: arm_recipe_global_dfs[arm][recipe][arm_recipe_global_dfs[arm][recipe]["qc_name"] == qc_name]
                for qc_name in arm_recipe_global_dfs[arm][recipe]["qc_name"].unique()
            }
            for recipe in arm_recipe_global_dfs[arm]
        }
        for arm in uniqueArms
    }

    arm_recipe_order_qc_dfs = {
        arm: {
            recipe: {
                qc_name: arm_recipe_order_dfs[arm][recipe][arm_recipe_order_dfs[arm][recipe]["qc_name"] == qc_name]
                for qc_name in arm_recipe_order_dfs[arm][recipe]["qc_name"].unique()
            }
            for recipe in arm_recipe_order_dfs[arm]
        }
        for arm in uniqueArms
    }

    # TO USE THESE LATER, YOU CAN ACCESS THEM LIKE THIS:
    # for arm, armDF in arm_recipe_global_qc_dfs.items():
    #     print(arm)
    #     for recipe, recipeDF in armDF.items():
    #         print("\t",recipe)
    #         for qcName, qcNameDF in recipeDF.items():
    #             print(f"\t\tQC Name: {qcName}, DataFrame shape: {qcNameDF.shape}")

    # for arm, armDF in arm_recipe_order_qc_dfs.items():
    #     print(arm)
    #     for recipe, recipeDF in armDF.items():
    #         print("\t",recipe)
    #         for qcName, qcNameDF in recipeDF.items():
    #             print(f"\t\tQC Name: {qcName}, DataFrame shape: {qcNameDF.shape}")

    return arm_recipe_global_qc_dfs, arm_recipe_order_qc_dfs


@app.cell
def _(arm_recipe_global_qc_dfs, arm_recipe_order_qc_dfs):
    # BUILD ALL OF THE TIME SERIES CHARTS
    def _time_series_chart(df):
        qcName = df["qc_name"].iloc[0]
        unit = df["qc_unit"].iloc[0]
        df["qc_value"] = df["qc_value"].astype(float)
        if unit in ["lines"]:
            df["qc_value"] = df["qc_value"].astype(int)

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


    def generate_all_time_series_charts(dfDict, globalChart=True):
        chartNames = []
        if globalChart:
            suffix = "global"
        else:
            suffix = "orders"
        for arm, armDF in dfDict.items():
            for recipe, recipeDF in armDF.items():
                for qcName, qcNameDF in recipeDF.items():
                    name  = f"{arm}_{recipe}_{qcName}_{suffix}_ts_chart".lower().replace(" ", "_").replace("-", "_")
                    globals()[name] = _time_series_chart(qcNameDF)
                    chartNames.append(name)
        return chartNames 

    tsOrderChartNames =generate_all_time_series_charts(arm_recipe_order_qc_dfs, globalChart=False)
    tsGlobalChartNames =generate_all_time_series_charts(arm_recipe_global_qc_dfs, globalChart=False)
    return


if __name__ == "__main__":
    app.run()
