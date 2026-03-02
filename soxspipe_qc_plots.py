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
    data_file = mo.notebook_dir() / "data" / "soxspipe.db"
    # Use the directory to read a file
    if data_file.exists():
        pass
    else:
        print(f"No data file found. {data_file}")

    DATABASE_URL = f"sqlite:///{data_file}"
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
        select `eso seq arm`, `qc_name`, `qc_value`, `qc_order`,  `qc_unit`,`soxspipe_recipe`, `mjd-obs`, `qc_flag`, `status`, `qc_comment` from quality_control_plus;
        """,
        output=False,
        engine=engine
    )
    return (qcDF,)


@app.cell
def _(qcDF):
    # RENAME ALL COLUMNS
    qcDF.rename(columns={"status": "product status"}, inplace=True)

    # BUILD ALL THE DATAFRAMES NEEDED FOR THE PLOTS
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
    return arm_recipe_dfs, uniqueArms


@app.cell
def _(arm_recipe_dfs, uniqueArms):
    # GLOBAL AND ORDER DATAFRAMES
    arm_recipe_global_dfs = {
        arm: {
            recipe: arm_recipe_dfs[arm][recipe][
                arm_recipe_dfs[arm][recipe]["qc_order"] == "-1"
            ]
            for recipe in arm_recipe_dfs[arm]
        }
        for arm in uniqueArms
    }

    arm_recipe_order_dfs = {
        arm: {
            recipe: arm_recipe_dfs[arm][recipe][
                arm_recipe_dfs[arm][recipe]["qc_order"] != "-1"
            ]
            for recipe in arm_recipe_dfs[arm]
        }
        for arm in uniqueArms
    }
    return arm_recipe_global_dfs, arm_recipe_order_dfs


@app.cell
def _(arm_recipe_global_dfs, arm_recipe_order_dfs, uniqueArms):
    # SPLIT BY QC_NAME
    arm_recipe_global_qc_dfs = {
        arm: {
            recipe: {
                qc_name: arm_recipe_global_dfs[arm][recipe][
                    arm_recipe_global_dfs[arm][recipe]["qc_name"] == qc_name
                ]
                for qc_name in arm_recipe_global_dfs[arm][recipe][
                    "qc_name"
                ].unique()
            }
            for recipe in arm_recipe_global_dfs[arm]
        }
        for arm in uniqueArms
    }

    arm_recipe_order_qc_dfs = {
        arm: {
            recipe: {
                qc_name: arm_recipe_order_dfs[arm][recipe][
                    arm_recipe_order_dfs[arm][recipe]["qc_name"] == qc_name
                ]
                for qc_name in arm_recipe_order_dfs[arm][recipe][
                    "qc_name"
                ].unique()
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


@app.function
# TIME SERIES CHARTS
def time_series_chart(df, median=None, std=None):
    qcName = df["qc_name"].iloc[0]
    unit = df["qc_unit"].iloc[0]
    df["qc_value"] = pd.to_numeric(df["qc_value"])

    chart = (
        alt.Chart(df)
        .mark_point(clip=False)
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
            ).scale(domain=(median - 3 * std, median + 3 * std), clamp=True),
            color=alt.Color('product status:N', scale=alt.Scale(scheme='set1'))
        )
    )
    return mo.ui.altair_chart(chart)


@app.cell
def scatter_chart():
    # SCATTER CHARTS
    from sqlalchemy.sql.operators import op


    def scatter_chart(df, median=None, std=None, minn=None, maxx=None):
        opposites = {"STRUCTX": "STRUCTY"}

        qcName = df["qc_name"].iloc[0].upper()
        # if qcName in opposites.keys():
        #     antiQcName = opposites[qcName]
        # elif qcName in opposites.values():
        #     antiQcName = next(
        #         key for key, value in opposites.items() if value == qcName
        #     )
        # else:
        #     antiQcName = "mjd-obs"
        antiQcName = "mjd-obs"

        if antiQcName == "mjd-obs":
            label = "MJD"
        else:
            label = antiQcName

        unit = df["qc_unit"].iloc[0]

        if median - 3 * std < minn-0.5*std:
            ymin = minn-0.5*std
        else:
            ymin = median - 3 * std

        if median + 3 * std < maxx+0.5*std:
            ymax = maxx+0.5*std
        else:
            ymax = median + 3 * std

        chart = (
            alt.Chart(df)
            .mark_point(clip=True)
            .encode(
                alt.X(
                    f"{antiQcName}:Q",
                    axis=alt.Axis(
                        title=f"{label}",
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
                ).scale(domain=(ymin, ymax), clamp=True),
                color=alt.Color('product status:N', scale=alt.Scale(scheme='set1'))
            )
        )
        return mo.ui.altair_chart(chart)

    return (scatter_chart,)


@app.cell
def _(arm_recipe_global_qc_dfs, arm_recipe_order_qc_dfs, scatter_chart):
    def generate_all_time_series_charts(globalDFDict, orderDFDict):
        globalPages = {}
        orderPages = {}
        def build_pages(dfDict, pages, suffix):
            for arm, armDF in dfDict.items():
                if arm not in pages:
                    pages[arm] = {}
                for recipe, recipeDF in armDF.items():
                    if recipe not in pages[arm]:
                        pages[arm][recipe] = (
                            f'mo.ui.text("No {suffix.replace("_ts_chart", "").strip("_")} QC data available for this recipe.")'
                        )
                    page = []
                    for qcName, qcNameDF in recipeDF.items():
                        qcComment = qcNameDF["qc_comment"].iloc[0] if "qc_comment" in qcNameDF.columns else ""
                        qcNameDF["qc_value"] = pd.to_numeric(qcNameDF["qc_value"])
                        qcNameDF = qcNameDF.round(2)
                        name = (
                            f"{arm}_{recipe}_{qcName}_{suffix}".lower()
                            .replace(" ", "_")
                            .replace("-", "_")
                        )
                        qcNameDF_stats = (
                            qcNameDF.groupby("product status")["qc_value"]
                            .agg(
                                [
                                    "median",
                                    ("mad_std", lambda x: np.median(np.abs(x - np.median(x)))),
                                    "mean",
                                    "std",
                                    "min",
                                    "max",
                                ]
                            )
                            .reset_index()
                            .round(2)
                        )
                        median = (
                            qcNameDF_stats.loc[qcNameDF_stats["product status"] == "pass", "median"].values[0]
                            if "pass" in qcNameDF_stats["product status"].values
                            else None
                        )
                        std = (
                            qcNameDF_stats.loc[qcNameDF_stats["product status"] == "pass", "std"].values[0]
                            if "pass" in qcNameDF_stats["product status"].values
                            else None
                        )
                        minn = (
                            qcNameDF_stats.loc[qcNameDF_stats["product status"] == "pass", "min"].values[0]
                            if "pass" in qcNameDF_stats["product status"].values
                            else None
                        )
                        maxx = (
                            qcNameDF_stats.loc[qcNameDF_stats["product status"] == "pass", "max"].values[0]
                            if "pass" in qcNameDF_stats["product status"].values
                            else None
                        )
                        globals()[name] = scatter_chart(qcNameDF, median=median, std=std, minn=minn, maxx=maxx)
                        globals()[name + "_stats"] = qcNameDF_stats
                        title = f"""mo.vstack([mo.md(
    '''
    /// details | {qcName}
        type: info

        {qcComment}
    ///
    ''')], align='stretch')"""
                        text = f"mo.vstack([{title},globals()['{name}'],mo.ui.table({name}_stats),mo.ui.table({name}.value)], align='stretch')"
                        page.append(text)
                    if len(page) > 0:
                        pages[arm][recipe] = "mo.vstack([" + ",".join(page) + "])"

        # Initialise globalPages and orderPages with default messages
        for arm, armDF in globalDFDict.items():
            globalPages[arm] = {}
            orderPages[arm] = {}
            for recipe in armDF:
                globalPages[arm][recipe] = 'mo.ui.text("No global QC data available for this recipe.")'
                orderPages[arm][recipe] = 'mo.ui.text("No order QC data available for this recipe.")'

        build_pages(globalDFDict, globalPages, suffix="global_ts_chart")
        build_pages(orderDFDict, orderPages, suffix="order_ts_chart")

        armTab = {}
        for arm, armContent in globalPages.items():
            recipeTab = {}
            for recipe, globalContent in armContent.items():
                orderContent = orderPages[arm][recipe]
                globalOrderTab = f"mo.ui.tabs({{'GLOBAL QCs': {globalContent}, 'ORDER QCs': {orderContent}}}, lazy=False)"
                recipeTab[recipe] = globalOrderTab
            recipeTab = (
                f"mo.ui.tabs({{"
                + ",".join(
                    [
                        f"'{recipe}': {content}"
                        for recipe, content in recipeTab.items()
                    ]
                )
                + "}, lazy=False)"
            )
            armTab[arm] = recipeTab
        armTab = (
            f"mo.ui.tabs({{"
            + ",".join([f"'{arm}': {content}" for arm, content in armTab.items()])
            + "}, lazy=False)"
        )

        return f"mo.hstack([mo.vstack([{armTab}], align='stretch')], justify='center')"


    content = generate_all_time_series_charts(
        globalDFDict=arm_recipe_global_qc_dfs, orderDFDict=arm_recipe_order_qc_dfs
    )

    mo.ui.text_area(content)
    return


@app.cell
def _(
    vis_soxs_mbias_badpix_frac_global_ts_chart,
    vis_soxs_mbias_badpix_frac_global_ts_chart_stats,
    vis_soxs_mbias_badpix_num_global_ts_chart,
    vis_soxs_mbias_badpix_num_global_ts_chart_stats,
    vis_soxs_mbias_fpn_fracmax_global_ts_chart,
    vis_soxs_mbias_fpn_fracmax_global_ts_chart_stats,
    vis_soxs_mbias_master_ron_global_ts_chart,
    vis_soxs_mbias_master_ron_global_ts_chart_stats,
    vis_soxs_mbias_mbias_median_global_ts_chart,
    vis_soxs_mbias_mbias_median_global_ts_chart_stats,
    vis_soxs_mbias_raw_ron_global_ts_chart,
    vis_soxs_mbias_raw_ron_global_ts_chart_stats,
    vis_soxs_mbias_structx_global_ts_chart,
    vis_soxs_mbias_structx_global_ts_chart_stats,
    vis_soxs_mbias_structy_global_ts_chart,
    vis_soxs_mbias_structy_global_ts_chart_stats,
):
    mo.hstack([mo.vstack([mo.ui.tabs({'VIS': mo.ui.tabs({'soxs-mbias': mo.ui.tabs({'GLOBAL QCs': mo.vstack([mo.vstack([mo.vstack([mo.md(
    '''
    /// details | BADPIX FRAC
        type: info

        Fraction of bad pixels
    ///
    ''')], align='stretch'),globals()['vis_soxs_mbias_badpix_frac_global_ts_chart'],mo.ui.table(vis_soxs_mbias_badpix_frac_global_ts_chart_stats),mo.ui.table(vis_soxs_mbias_badpix_frac_global_ts_chart.value)], align='stretch'),mo.vstack([mo.vstack([mo.md(
    '''
    /// details | BADPIX NUM
        type: info

        Number of bad pixels
    ///
    ''')], align='stretch'),globals()['vis_soxs_mbias_badpix_num_global_ts_chart'],mo.ui.table(vis_soxs_mbias_badpix_num_global_ts_chart_stats),mo.ui.table(vis_soxs_mbias_badpix_num_global_ts_chart.value)], align='stretch'),mo.vstack([mo.vstack([mo.md(
    '''
    /// details | FPN FRACMAX
        type: info

        Max periodic pattern noise ratio in raw bias frames
    ///
    ''')], align='stretch'),globals()['vis_soxs_mbias_fpn_fracmax_global_ts_chart'],mo.ui.table(vis_soxs_mbias_fpn_fracmax_global_ts_chart_stats),mo.ui.table(vis_soxs_mbias_fpn_fracmax_global_ts_chart.value)], align='stretch'),mo.vstack([mo.vstack([mo.md(
    '''
    /// details | MASTER RON
        type: info

        [e-] Combined RON in MBIAS
    ///
    ''')], align='stretch'),globals()['vis_soxs_mbias_master_ron_global_ts_chart'],mo.ui.table(vis_soxs_mbias_master_ron_global_ts_chart_stats),mo.ui.table(vis_soxs_mbias_master_ron_global_ts_chart.value)], align='stretch'),mo.vstack([mo.vstack([mo.md(
    '''
    /// details | MBIAS MEDIAN
        type: info

        [e-] Median flux level of master bias
    ///
    ''')], align='stretch'),globals()['vis_soxs_mbias_mbias_median_global_ts_chart'],mo.ui.table(vis_soxs_mbias_mbias_median_global_ts_chart_stats),mo.ui.table(vis_soxs_mbias_mbias_median_global_ts_chart.value)], align='stretch'),mo.vstack([mo.vstack([mo.md(
    '''
    /// details | RAW RON
        type: info

        [e-] RON in single BIAS
    ///
    ''')], align='stretch'),globals()['vis_soxs_mbias_raw_ron_global_ts_chart'],mo.ui.table(vis_soxs_mbias_raw_ron_global_ts_chart_stats),mo.ui.table(vis_soxs_mbias_raw_ron_global_ts_chart.value)], align='stretch'),mo.vstack([mo.vstack([mo.md(
    '''
    /// details | STRUCTX
        type: info

        Slope of BIAS in X direction
    ///
    ''')], align='stretch'),globals()['vis_soxs_mbias_structx_global_ts_chart'],mo.ui.table(vis_soxs_mbias_structx_global_ts_chart_stats),mo.ui.table(vis_soxs_mbias_structx_global_ts_chart.value)], align='stretch'),mo.vstack([mo.vstack([mo.md(
    '''
    /// details | STRUCTY
        type: info

        Slope of BIAS in Y direction
    ///
    ''')], align='stretch'),globals()['vis_soxs_mbias_structy_global_ts_chart'],mo.ui.table(vis_soxs_mbias_structy_global_ts_chart_stats),mo.ui.table(vis_soxs_mbias_structy_global_ts_chart.value)], align='stretch')]), 'ORDER QCs': mo.ui.text("No order QC data available for this recipe.")}, lazy=False)}, lazy=False)}, lazy=False)], align='stretch')], justify='center')
    return


@app.cell
def _():
    return


if __name__ == "__main__":
    app.run()
