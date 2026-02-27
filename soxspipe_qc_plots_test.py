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


    print(DATABASE_URL)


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
        select `eso seq arm`, `qc_name`, `qc_value`, `qc_order`,  `qc_unit`,`soxspipe_recipe`, `mjd-obs` from quality_control_plus;
        """,
        output=False,
        engine=engine,
    )
    return (qcDF,)


@app.cell
def _(qcDF):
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
        )
        return mo.ui.altair_chart(chart)


    def generate_all_time_series_charts(globalDFDict, orderDFDict):
        globalPages = {}
        orderPages = {}
        for arm, armDF in globalDFDict.items():
            globalPages[arm] = {}
            orderPages[arm] = {}
            for recipe, recipeDF in armDF.items():
                globalPages[arm][recipe] = (
                    'mo.ui.text("No global QC data available for this recipe.")'
                )
                orderPages[arm][recipe] = (
                    'mo.ui.text("No order QC data available for this recipe.")'
                )
                page = []
                for qcName, qcNameDF in recipeDF.items():
                    name = (
                        f"{arm}_{recipe}_{qcName}_global_ts_chart".lower()
                        .replace(" ", "_")
                        .replace("-", "_")
                    )
                    globals()[name] = _time_series_chart(qcNameDF)
                    text = f"mo.vstack([globals()['{name}'],mo.ui.table({name}.value)], align='stretch')"
                    page.append(text)
                if len(page) > 0:
                    globalPages[arm][recipe] = (
                        "mo.vstack([" + ",".join(page) + "])"
                    )

        for arm, armDF in orderDFDict.items():
            if arm not in orderPages:
                orderPages[arm] = {}
            for recipe, recipeDF in armDF.items():
                if recipe not in orderPages[arm]:
                    orderPages[arm][recipe] = (
                        'mo.ui.text("No order QC data available for this recipe.")'
                    )
                page = []
                for qcName, qcNameDF in recipeDF.items():
                    name = (
                        f"{arm}_{recipe}_{qcName}_order_ts_chart".lower()
                        .replace(" ", "_")
                        .replace("-", "_")
                    )
                    globals()[name] = _time_series_chart(qcNameDF)
                    text = f"mo.vstack([globals()['{name}'],mo.ui.table({name}.value)], align='stretch')"
                    page.append(text)
                if len(page) > 0:
                    orderPages[arm][recipe] = "mo.vstack([" + ",".join(page) + "])"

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

    print(content)
    return


@app.cell
def _(
    nir_soxs_disp_solution_detlines_clip_num_global_ts_chart,
    nir_soxs_disp_solution_detlines_frac_global_ts_chart,
    nir_soxs_disp_solution_detlines_num_global_ts_chart,
    nir_soxs_disp_solution_detlines_tot_global_ts_chart,
    nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart,
    nir_soxs_disp_solution_r_pin_median_order_ts_chart,
    nir_soxs_disp_solution_x_diff_median_order_ts_chart,
    nir_soxs_disp_solution_x_res_max_global_ts_chart,
    nir_soxs_disp_solution_x_res_min_global_ts_chart,
    nir_soxs_disp_solution_x_res_rms_order_ts_chart,
    nir_soxs_disp_solution_xy_diff_median_order_ts_chart,
    nir_soxs_disp_solution_xy_res_max_global_ts_chart,
    nir_soxs_disp_solution_xy_res_min_global_ts_chart,
    nir_soxs_disp_solution_xy_res_rms_order_ts_chart,
    nir_soxs_disp_solution_y_diff_median_order_ts_chart,
    nir_soxs_disp_solution_y_res_max_global_ts_chart,
    nir_soxs_disp_solution_y_res_min_global_ts_chart,
    nir_soxs_disp_solution_y_res_rms_order_ts_chart,
    nir_soxs_mdark_hotpix_frac_global_ts_chart,
    nir_soxs_mdark_hotpix_num_global_ts_chart,
    nir_soxs_mdark_mdark_median_global_ts_chart,
    nir_soxs_mdark_raw_ron_global_ts_chart,
    vis_soxs_disp_solution_detlines_clip_num_global_ts_chart,
    vis_soxs_disp_solution_detlines_frac_global_ts_chart,
    vis_soxs_disp_solution_detlines_num_global_ts_chart,
    vis_soxs_disp_solution_detlines_tot_global_ts_chart,
    vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart,
    vis_soxs_disp_solution_r_pin_median_order_ts_chart,
    vis_soxs_disp_solution_x_diff_median_order_ts_chart,
    vis_soxs_disp_solution_x_res_max_global_ts_chart,
    vis_soxs_disp_solution_x_res_min_global_ts_chart,
    vis_soxs_disp_solution_x_res_rms_order_ts_chart,
    vis_soxs_disp_solution_xy_diff_median_order_ts_chart,
    vis_soxs_disp_solution_xy_res_max_global_ts_chart,
    vis_soxs_disp_solution_xy_res_min_global_ts_chart,
    vis_soxs_disp_solution_xy_res_rms_order_ts_chart,
    vis_soxs_disp_solution_y_diff_median_order_ts_chart,
    vis_soxs_disp_solution_y_res_max_global_ts_chart,
    vis_soxs_disp_solution_y_res_min_global_ts_chart,
    vis_soxs_disp_solution_y_res_rms_order_ts_chart,
    vis_soxs_mbias_badpix_frac_global_ts_chart,
    vis_soxs_mbias_badpix_num_global_ts_chart,
    vis_soxs_mbias_fpn_fracmax_global_ts_chart,
    vis_soxs_mbias_master_ron_global_ts_chart,
    vis_soxs_mbias_mbias_median_global_ts_chart,
    vis_soxs_mbias_raw_ron_global_ts_chart,
    vis_soxs_mbias_structx_global_ts_chart,
    vis_soxs_mbias_structy_global_ts_chart,
    vis_soxs_mdark_hotpix_frac_global_ts_chart,
    vis_soxs_mdark_hotpix_num_global_ts_chart,
    vis_soxs_mdark_mdark_median_global_ts_chart,
    vis_soxs_mdark_raw_ron_global_ts_chart,
):
    mo.hstack(
        [
            mo.vstack(
                [
                    mo.ui.tabs(
                        {
                            "VIS": mo.ui.tabs(
                                {
                                    "soxs-mbias": mo.ui.tabs(
                                        {
                                            "GLOBAL QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mbias_badpix_frac_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mbias_badpix_frac_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mbias_badpix_num_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mbias_badpix_num_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mbias_fpn_fracmax_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mbias_fpn_fracmax_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mbias_master_ron_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mbias_master_ron_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mbias_mbias_median_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mbias_mbias_median_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mbias_raw_ron_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mbias_raw_ron_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mbias_structx_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mbias_structx_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mbias_structy_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mbias_structy_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ]
                                            ),
                                            "ORDER QCs": mo.ui.text(
                                                "No order QC data available for this recipe."
                                            ),
                                        },
                                        lazy=False,
                                    ),
                                    "soxs-mdark": mo.ui.tabs(
                                        {
                                            "GLOBAL QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mdark_hotpix_frac_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mdark_hotpix_frac_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mdark_hotpix_num_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mdark_hotpix_num_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mdark_mdark_median_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mdark_mdark_median_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_mdark_raw_ron_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_mdark_raw_ron_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ]
                                            ),
                                            "ORDER QCs": mo.ui.text(
                                                "No order QC data available for this recipe."
                                            ),
                                        },
                                        lazy=False,
                                    ),
                                    "soxs-disp-solution": mo.ui.tabs(
                                        {
                                            "GLOBAL QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_detlines_clip_num_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_clip_num_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_detlines_frac_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_frac_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_detlines_num_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_num_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_detlines_tot_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_tot_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_x_res_max_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_max_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_x_res_min_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_min_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_xy_res_max_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_res_max_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_xy_res_min_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_res_min_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_y_res_max_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_y_res_max_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_y_res_min_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_y_res_min_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ]
                                            ),
                                            "ORDER QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_r_pin_median_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_r_pin_median_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_x_diff_median_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_diff_median_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_x_res_rms_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_rms_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_xy_diff_median_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_diff_median_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_xy_res_rms_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_res_rms_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_y_diff_median_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_y_diff_median_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "vis_soxs_disp_solution_y_res_rms_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_y_res_rms_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ]
                                            ),
                                        },
                                        lazy=False,
                                    ),
                                },
                                lazy=False,
                            ),
                            "NIR": mo.ui.tabs(
                                {
                                    "soxs-mdark": mo.ui.tabs(
                                        {
                                            "GLOBAL QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_mdark_hotpix_frac_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_mdark_hotpix_frac_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_mdark_hotpix_num_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_mdark_hotpix_num_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_mdark_mdark_median_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_mdark_mdark_median_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_mdark_raw_ron_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_mdark_raw_ron_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ]
                                            ),
                                            "ORDER QCs": mo.ui.text(
                                                "No order QC data available for this recipe."
                                            ),
                                        },
                                        lazy=False,
                                    ),
                                    "soxs-disp-solution": mo.ui.tabs(
                                        {
                                            "GLOBAL QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_detlines_clip_num_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_clip_num_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_detlines_frac_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_frac_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_detlines_num_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_num_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_detlines_tot_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_tot_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_x_res_max_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_max_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_x_res_min_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_min_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_xy_res_max_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_res_max_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_xy_res_min_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_res_min_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_y_res_max_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_y_res_max_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_y_res_min_global_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_y_res_min_global_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ]
                                            ),
                                            "ORDER QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_r_pin_median_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_r_pin_median_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_x_diff_median_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_diff_median_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_x_res_rms_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_rms_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_xy_diff_median_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_diff_median_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_xy_res_rms_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_res_rms_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_y_diff_median_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_y_diff_median_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            globals()[
                                                                "nir_soxs_disp_solution_y_res_rms_order_ts_chart"
                                                            ],
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_y_res_rms_order_ts_chart.value
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ]
                                            ),
                                        },
                                        lazy=False,
                                    ),
                                },
                                lazy=False,
                            ),
                        },
                        lazy=False,
                    )
                ],
                align="stretch",
            )
        ],
        justify="center",
    )
    return


@app.cell
def _():
    return


@app.cell
def _():
    return


if __name__ == "__main__":
    app.run()
