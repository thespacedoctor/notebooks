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
        select `eso seq arm`, `qc_name`, `qc_value`, `qc_value_min`, `qc_value_max`, `qc_order`,  `qc_unit`,`soxspipe_recipe`, `mjd-obs`, `qc_flag`, `status`, `qc_comment`, `sof_name`, `file`  as 'product' , `binning`, `slit`, `exptime`, `rospeed`  from quality_control_plus;
        """,
        output=False,
        engine=engine,
    )
    return (qcDF,)


@app.cell
def _(qcDF):
    # RENAME ALL COLUMNS
    qcDF.rename(columns={"status": "product status"}, inplace=True)

    # CLEAN VALUES
    qcDF.loc[
        (qcDF["qc_value"] == "nan"),
        "qc_value",
    ] = np.nan
    qcDF.dropna(axis="index", how="any", subset=["qc_value"], inplace=True)
    qcDF.loc[
        (qcDF["slit"].isna())
        | (qcDF["slit"].isin(["PINHOLE", "MULTIPINHOLE", "BLANK"])),
        "slit",
    ] = ""
    # BUILD ALL THE DATAFRAMES NEEDED FOR THE PLOTS
    uniqueArms = qcDF["eso seq arm"].unique()
    # ARM DATAFRAMES
    armDFs = {arm: qcDF[qcDF["eso seq arm"] == arm] for arm in uniqueArms}

    for kk, vv in armDFs.items():
        vv["group"] = ""
        if kk.upper() != "NIR":
            vv.loc[vv["rospeed"].notna(), "group"] += (
                " ro" + vv.loc[vv["rospeed"].notna()]["rospeed"]
            )
            vv.loc[vv["binning"].notna(), "group"] += (
                " bin" + vv.loc[vv["binning"].notna()]["binning"]
            )
            vv.loc[vv["slit"].notna(), "group"] += " " + vv.loc[
                vv["slit"].notna()
            ]["slit"].astype(str)
        elif kk.upper() == "NIR":
            vv.loc[vv["soxspipe_recipe"] == "soxs-mdark", "group"] += (
                " exp"
                + vv.loc[vv["soxspipe_recipe"] == "soxs-mdark"]["exptime"]
                .astype(int)
                .astype(str)
                .str.zfill(4)
            )

        vv.loc[vv["qc_order"] != "-1", "group"] += (
            " ord" + vv.loc[vv["qc_order"] != "-1"]["qc_order"]
        )
        # vv.loc[vv["product status"] == "fail", "group"] = "fail"
        vv.sort_values(["group"], inplace=True)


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
                if qc_name not in ["X RES MIN", "Y RES MIN"]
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
                if qc_name not in ["X RES MIN", "Y RES MIN"]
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
def scatter_chart():
    # SCATTER CHARTS
    from sqlalchemy.sql.operators import op


    def create_charts(df, receipDF, median=None, std=None, minn=None, maxx=None):
        qcName = df["qc_name"].iloc[0].upper()
        qcArm = df["eso seq arm"].iloc[0].upper()
        qcRecipe = df["soxspipe_recipe"].iloc[0].lower()
        lower_bound = df["qc_value_min"].iloc[0]
        upper_bound = df["qc_value_max"].iloc[0]

        bounds = False
        if lower_bound != "nan":
            bounds = True
            lower_bound = float(lower_bound)
            upper_bound = float(upper_bound)
            band = (
                alt.Chart(
                    pd.DataFrame({"lower": [lower_bound], "upper": [upper_bound]})
                )
                .mark_rect(opacity=0.2, color="lightblue")
                .encode(
                    y=alt.Y("lower:Q"),
                    y2=alt.Y2("upper:Q"),
                    tooltip=alt.value("Acceptable Data Region"),
                )
            )

            line_lower = (
                alt.Chart(pd.DataFrame({"y": [lower_bound]}))
                .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
                .encode(y="y:Q", tooltip=alt.value("Pipeline Lower Guardrail"))
            )

            line_upper = (
                alt.Chart(pd.DataFrame({"y": [upper_bound]}))
                .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
                .encode(y="y:Q", tooltip=alt.value("Pipeline Upper Guardrail"))
            )

        opposites = {
            "STRUCTX": "STRUCTY",
            "X DIFF MEDIAN": "Y DIFF MEDIAN",
            "X DIFF SD": "Y DIFF SD",
            "X RES MAX": "Y RES MAX",
            "X RES MIN": "Y RES MIN",
            "R PIN MEDIAN": "R PIN SD",
            "FWHM PIN MEDIAN": "FWHM PIN SD",
            "XY RES MAX": "XY RES MIN",
            "XY DIFF MEDIAN": "XY DIFF SD",
            "X RES MEDIAN": "Y RES MEDIAN",
            "X RES SD": "Y RES SD",
            "XY RES MEDIAN": "XY RES SD",
        }

        if qcName in opposites.values():
            return None, None, None, None

        keepColumns = [
            "product",
            "mjd-obs",
            qcName,
            "exptime",
            "binning",
            "rospeed",
            "slit",
            "qc_order",
            "qc_flag",
            "product status",
            "group",
        ]
        if qcArm == "NIR":
            keepColumns.remove("binning")
            keepColumns.remove("rospeed")
        if qcRecipe in ["soxs-mbias", "soxs-mdark", "soxs-disp-sol"]:
            keepColumns.remove("slit")

        qcOrder = df["qc_order"].iloc[0]
        if qcOrder == "-1":
            keepColumns.remove("qc_order")
        df.rename(columns={"qc_value": qcName}, inplace=True)

        if qcName in opposites.keys():
            antiQcName = opposites[qcName]
        elif qcName in opposites.values():
            antiQcName = next(
                key for key, value in opposites.items() if value == qcName
            )
        else:
            antiQcName = "mjd-obs"

        # DETERMINE Y-AXIS LIMITS BASED ON THE MEDIAN AND STD OF THE QC VALUES
        if bounds:
            ymin = lower_bound - (upper_bound - lower_bound) * 0.15
            ymax = upper_bound + (upper_bound - lower_bound) * 0.15
        else:
            if median - 5 * std < minn - 0.5 * std:
                ymin = minn - 0.5 * std
            else:
                ymin = median - 5 * std

            if median + 5 * std < maxx + 0.5 * std:
                ymax = maxx + 0.5 * std
            else:
                ymax = median + 5 * std
        unit = df["qc_unit"].iloc[0]
        if unit and str(unit) != "nan":
            unit = f" ({unit})"
        else:
            unit = ""

        if antiQcName == "mjd-obs":
            label = "MJD"
            scatter_chart = None
            timeseries_chart2 = None
            antiQc = None
        else:
            antiQc = {}
            receipDF = receipDF[antiQcName]
            antiQc["name"] = antiQcName
            antiQc["comment"] = receipDF["qc_comment"].iloc[0]

            receipDF["qc_value"] = pd.to_numeric(receipDF["qc_value"])
            receipDF = receipDF.round(3)

            # match receipDF and df on the sof_name column to ensure they are aligned
            df = df.merge(
                receipDF, on="sof_name", how="inner", suffixes=("", "_merged")
            )
            if "product" in df.columns:
                df.set_index("product", inplace=True)

            qcNameDF_stats, median_anti, std_anti, minn_anti, maxx_anti = (
                get_qc_stats(receipDF)
            )

            lower_bound2 = df["qc_value_min"].iloc[0]
            upper_bound2 = df["qc_value_max"].iloc[0]
            bounds2 = False
            if lower_bound2 != "nan":
                bounds2 = True
                lower_bound2 = float(lower_bound2)
                upper_bound2 = float(upper_bound2)
                band2 = (
                    alt.Chart(
                        pd.DataFrame(
                            {"lower": [lower_bound2], "upper": [upper_bound2]}
                        )
                    )
                    .mark_rect(opacity=0.1, color="lightblue")
                    .encode(
                        y=alt.Y("lower:Q"),
                        y2=alt.Y2("upper:Q"),
                        tooltip=alt.value("Acceptable Data Region"),
                    )
                )

                line_lower2 = (
                    alt.Chart(pd.DataFrame({"y": [lower_bound2]}))
                    .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
                    .encode(y="y:Q", tooltip=alt.value("Pipeline Lower Guardrail"))
                )

                line_upper2 = (
                    alt.Chart(pd.DataFrame({"y": [upper_bound2]}))
                    .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
                    .encode(y="y:Q", tooltip=alt.value("Pipeline Upper Guardrail"))
                )

                line_lowerx = (
                    alt.Chart(pd.DataFrame({"x": [lower_bound2]}))
                    .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
                    .encode(x="x:Q", tooltip=alt.value("Pipeline Lower Guardrail"))
                )

                line_upperx = (
                    alt.Chart(pd.DataFrame({"x": [upper_bound2]}))
                    .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
                    .encode(x="x:Q", tooltip=alt.value("Pipeline Upper Guardrail"))
                )

                if bounds:
                    box = (
                        alt.Chart(
                            pd.DataFrame(
                                {
                                    "x": [lower_bound2],
                                    "x2": [upper_bound2],
                                    "y": [lower_bound],
                                    "y2": [upper_bound],
                                }
                            )
                        )
                        .mark_rect(opacity=0.1, color="lightblue")
                        .encode(
                            x="x:Q",
                            x2="x2:Q",
                            y="y:Q",
                            y2="y2:Q",
                            tooltip=alt.value("Acceptable Data Region"),
                        )
                    )
                else:
                    box = band2

            if bounds2:
                xmin = lower_bound2 - (upper_bound2 - lower_bound2) * 0.15
                xmax = upper_bound2 + (upper_bound2 - lower_bound2) * 0.15
            else:
                if median_anti - 5 * std_anti < minn_anti - 0.5 * std_anti:
                    xmin = minn_anti - 0.5 * std_anti
                else:
                    xmin = median_anti - 5 * std_anti

                if median_anti + 5 * std_anti < maxx_anti + 0.5 * std_anti:
                    xmax = maxx_anti + 0.5 * std_anti
                else:
                    xmax = median_anti + 5 * std_anti

            df.rename(columns={"qc_value": antiQcName}, inplace=True)
            label = antiQcName

            keepColumns.insert(2, antiQcName)

            if "product" in df.columns:
                df = df[keepColumns]
                df.set_index("product", inplace=True)
            elif "product" in keepColumns:
                keepColumns.remove("product")

            df = df[keepColumns]

            selection1 = alt.selection_interval(name="top_layer_selection")

            scatter_chart = (
                alt.Chart(df)
                .mark_point(clip=True, filled=True, opacity=0.75, size=55)
                .encode(
                    alt.X(
                        f"{antiQcName}:Q",
                        axis=alt.Axis(
                            title=f"{label}{unit}",
                            format="d",
                            titleFontSize=16,
                            labelFontSize=14,
                            titlePadding=10,
                        ),
                    ).scale(domain=(xmin, xmax), clamp=True),
                    alt.Y(
                        f"{qcName}:Q",
                        axis=alt.Axis(
                            title=f"{qcName}{unit}",
                            titleFontSize=16,
                            labelFontSize=14,
                            titlePadding=10,
                        ),
                    ).scale(domain=(ymin, ymax), clamp=True),
                    color=alt.Color(
                        "group:N", scale=alt.Scale(scheme="tableau20")
                    ),
                    shape=alt.Shape("product status:N").scale(
                        domain=["pass", "fail"], range=["circle", "square"]
                    ),
                )
            ).add_params(selection1)

            selection2 = alt.selection_interval(name="top_layer_selection")

            timeseries_chart2 = (
                alt.Chart(df)
                .mark_point(clip=True, filled=True, opacity=0.75, size=55)
                .encode(
                    alt.X(
                        f"mjd-obs:Q",
                        axis=alt.Axis(
                            title="MJD",
                            format="d",
                            titleFontSize=16,
                            labelFontSize=14,
                            titlePadding=10,
                        ),
                    ).scale(zero=False),
                    alt.Y(
                        f"{antiQcName}:Q",
                        axis=alt.Axis(
                            title=f"{antiQcName}{unit}",
                            titleFontSize=16,
                            labelFontSize=14,
                            titlePadding=10,
                        ),
                    ).scale(domain=(xmin, xmax), clamp=True),
                    color=alt.Color(
                        "group:N", scale=alt.Scale(scheme="tableau20")
                    ),
                    shape=alt.Shape("product status:N").scale(
                        domain=["pass", "fail"], range=["circle", "square"]
                    ),
                )
            ).add_params(selection2)

            if bounds and bounds2:
                scatter_chart = alt.layer(
                    box,
                    line_lower,
                    line_upper,
                    line_lowerx,
                    line_upperx,
                    scatter_chart,
                    data=df,
                )
            elif bounds:
                scatter_chart = alt.layer(
                    band, line_lower, line_upper, scatter_chart, data=df
                )
            elif bounds2:
                scatter_chart = alt.layer(
                    box, line_lowerx, line_upperx, scatter_chart, data=df
                )

            if bounds2:
                timeseries_chart2 = alt.layer(
                    band2, line_lower2, line_upper2, timeseries_chart2, data=df
                )

        if "product" in df.columns:
            df = df[keepColumns]
            df.set_index("product", inplace=True)

        elif "product" in keepColumns:
            keepColumns.remove("product")
            df = df[keepColumns]

        condition1 = alt.condition(
            alt.datum["product status"] == "pass",
            alt.value(1),
            alt.value("transparent"),
        )

        # selection3 = alt.selection_interval(
        #     name="top_layer_selection",
        # )

        # HERE
        # timeseries_chart = (
        #     alt.Chart(df)
        #     .mark_point(
        #         clip=True, size=55, filled=True,strokeWidth=0.2
        #     )
        #     .encode(
        #         alt.X(
        #             f"mjd-obs:Q",
        #             axis=alt.Axis(
        #                 title="MJD",
        #                 format="d",
        #                 titleFontSize=16,
        #                 labelFontSize=14,
        #                 titlePadding=10,
        #             ),
        #         ).scale(zero=False),
        #         alt.Y(
        #             f"{qcName}:Q",
        #             axis=alt.Axis(
        #                 title=f"{qcName}{unit}",
        #                 titleFontSize=16,
        #                 labelFontSize=14,
        #                 titlePadding=10,
        #             ),
        #         ).scale(domain=(ymin, ymax), clamp=True),
        #         color=alt.Color("group:N", scale=alt.Scale(scheme="tableau20")),
        #         stroke=alt.Stroke("group:N", scale=alt.Scale(scheme="tableau20")),
        #         shape=alt.Shape("product status:N").scale(
        #             domain=["pass", "fail"],
        #             range=["circle", "square"],
        #         ),
        #         fillOpacity=alt.Fill("product status:N")
        #         .legend(None)
        #         .scale(domain=["pass", "fail"], range=[0.7, 0.1]),
        #     )
        # )

        timeseries_chart = (
            alt.Chart(df)
            .mark_point(clip=True, size=55, filled=True, strokeWidth=0.2)
            .encode(
                alt.X(
                    f"mjd-obs:Q",
                    axis=alt.Axis(
                        title="MJD",
                        format="d",
                        titleFontSize=16,
                        labelFontSize=14,
                        titlePadding=10,
                    ),
                ).scale(zero=False),
                alt.Y(
                    f"{qcName}:Q",
                    axis=alt.Axis(
                        title=f"{qcName}{unit}",
                        titleFontSize=16,
                        labelFontSize=14,
                        titlePadding=10,
                    ),
                ).scale(domain=(ymin, ymax), clamp=True),
                color=alt.Color("group:N", scale=alt.Scale(scheme="tableau20")),
            )
        )

        if bounds:
            timeseries_chart = alt.layer(
                band + line_lower + line_upper, timeseries_chart, data=df
            )

        if scatter_chart is None:
            return (
                mo.ui.altair_chart(timeseries_chart),
                None,
                None,
                None,
            )

        return (
            mo.ui.altair_chart(timeseries_chart),
            mo.ui.altair_chart(scatter_chart),
            mo.ui.altair_chart(timeseries_chart2),
            antiQc,
        )

    return (create_charts,)


@app.function
def get_qc_stats(qc_name_df):
    qc_name_df_stats = (
        qc_name_df.groupby("product status")["qc_value"]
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
        .round(3)
    )

    pass_rows = qc_name_df_stats["product status"] == "pass"
    fail_rows = qc_name_df_stats["product status"] == "fail"
    if pass_rows.any():
        pass_stats = qc_name_df_stats.loc[pass_rows].iloc[0]
        median = pass_stats["median"]
        std = pass_stats["std"]
        minn = pass_stats["min"]
        maxx = pass_stats["max"]
    elif fail_rows.any():
        fail_stats = qc_name_df_stats.loc[fail_rows].iloc[0]
        median = fail_stats["median"]
        std = fail_stats["std"]
        minn = fail_stats["min"]
        maxx = fail_stats["max"]

    return qc_name_df_stats, median, std, minn, maxx


@app.cell
def _(arm_recipe_global_qc_dfs, arm_recipe_order_qc_dfs, create_charts):
    def generate_all_time_series_charts(globalDFDict, orderDFDict):
        globalPages = {}
        orderPages = {}
        dataTables = ""

        def build_pages(dfDict, pages, suffix, dataTables):
            for arm, armDF in dfDict.items():
                if arm not in pages:
                    pages[arm] = {}
                for recipe, recipeDF in armDF.items():
                    if recipe not in pages[arm]:
                        pages[arm][recipe] = (
                            f'mo.ui.text("No {suffix.replace("_ts_chart", "").strip("_")} QC data available for this recipe.")'
                        )
                    page = []
                    dataTable = []
                    for qcName, qcNameDF in recipeDF.items():
                        qcComment = (
                            qcNameDF["qc_comment"].iloc[0]
                            if "qc_comment" in qcNameDF.columns
                            else ""
                        )
                        qcNameDF["qc_value"] = pd.to_numeric(qcNameDF["qc_value"])
                        qcNameDF = qcNameDF.round(3)
                        nameTS = (
                            f"{arm}_{recipe}_{qcName}_{suffix}".lower()
                            .replace(" ", "_")
                            .replace("-", "_")
                        )
                        nameScat = nameTS.replace("_ts_chart", "_scat_chart")
                        nameTS2 = nameTS.replace("_ts_chart", "_ts2_chart")

                        qcNameDF_stats, median, std, minn, maxx = get_qc_stats(
                            qcNameDF
                        )

                        (
                            globals()[nameTS],
                            globals()[nameScat],
                            globals()[nameTS2],
                            antiQc,
                        ) = create_charts(
                            qcNameDF,
                            receipDF=recipeDF,
                            median=median,
                            std=std,
                            minn=minn,
                            maxx=maxx,
                        )

                        if globals()[nameTS]:
                            globals()[nameTS + "_stats"] = qcNameDF_stats

                            if globals()[nameScat] is not None:
                                antiQcComment = (
                                    qcNameDF["qc_comment"].iloc[0]
                                    if "qc_comment" in qcNameDF.columns
                                    else ""
                                )
                                title = f"""mo.vstack([mo.md(
        '''
        /// details | {qcName} & {antiQc["name"]}
            type: info

            {qcComment} & {antiQc["comment"]}
        ///
        ''')], align='stretch')"""
                                scatterChart = f"mo.vstack([globals()['{nameScat}']], align='stretch'),"
                                tsChart2 = f",mo.vstack([globals()['{nameTS2}']], align='stretch')"
                                widths = "[1,2,2]"

                                nameTSTable = f"""
    if not {nameScat}.value.empty:
        {nameTS}_tab = {nameScat}.value
    elif not {nameTS2}.value.empty:
        {nameTS}_tab = {nameTS2}.value
    else:
        {nameTS}_tab = {nameTS}.value    
                                """

                            else:
                                title = f"""mo.vstack([mo.md(
        '''
        /// details | {qcName}
            type: info

            {qcComment}
        ///
        ''')], align='stretch')"""
                                scatterChart = ""
                                tsChart2 = ""
                                widths = "[1]"
                                nameTSTable = f"""
    {nameTS}_tab = {nameTS}.value
                                """
                            text = f"mo.vstack([{title},mo.hstack([{scatterChart}mo.vstack([globals()['{nameTS}']], align='stretch'){tsChart2}], widths={widths}),mo.ui.table({nameTS}_stats),mo.ui.table({nameTS}_tab)], align='stretch')"
                            page.append(text)
                            dataTable.append(f"{nameTSTable}")
                    if len(page) > 0:
                        pages[arm][recipe] = (
                            "mo.vstack([" + ",".join(page) + "], gap=10)"
                        )
                        dataTables += "\n".join(dataTable) + "\n"

            return dataTables

        # Initialise globalPages and orderPages with default messages
        for arm, armDF in globalDFDict.items():
            globalPages[arm] = {}
            orderPages[arm] = {}
            for recipe in armDF:
                globalPages[arm][recipe] = (
                    'mo.ui.text("No global QC data available for this recipe.")'
                )
                orderPages[arm][recipe] = (
                    'mo.ui.text("No order QC data available for this recipe.")'
                )

        dataTables = build_pages(
            globalDFDict,
            globalPages,
            suffix="global_ts_chart",
            dataTables=dataTables,
        )
        dataTables = build_pages(
            orderDFDict, orderPages, suffix="order_ts_chart", dataTables=dataTables
        )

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

        return (
            f"mo.hstack([mo.vstack([{armTab}], align='stretch')], justify='center')",
            dataTables,
        )


    content, dataTables = generate_all_time_series_charts(
        globalDFDict=arm_recipe_global_qc_dfs, orderDFDict=arm_recipe_order_qc_dfs
    )

    mo.ui.text_area(dataTables + "\n\n" + content)
    return


@app.cell
def _(
    nir_soxs_disp_solution_detlines_clip_num_global_ts_chart,
    nir_soxs_disp_solution_detlines_clip_num_global_ts_chart_stats,
    nir_soxs_disp_solution_detlines_frac_global_ts_chart,
    nir_soxs_disp_solution_detlines_frac_global_ts_chart_stats,
    nir_soxs_disp_solution_detlines_num_global_ts_chart,
    nir_soxs_disp_solution_detlines_num_global_ts_chart_stats,
    nir_soxs_disp_solution_detlines_tot_global_ts_chart,
    nir_soxs_disp_solution_detlines_tot_global_ts_chart_stats,
    nir_soxs_disp_solution_fwhm_pin_median_global_scat_chart,
    nir_soxs_disp_solution_fwhm_pin_median_global_ts2_chart,
    nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart,
    nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart_stats,
    nir_soxs_disp_solution_fwhm_pin_median_order_scat_chart,
    nir_soxs_disp_solution_fwhm_pin_median_order_ts2_chart,
    nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart,
    nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart_stats,
    nir_soxs_disp_solution_r_pin_median_global_scat_chart,
    nir_soxs_disp_solution_r_pin_median_global_ts2_chart,
    nir_soxs_disp_solution_r_pin_median_global_ts_chart,
    nir_soxs_disp_solution_r_pin_median_global_ts_chart_stats,
    nir_soxs_disp_solution_r_pin_median_order_scat_chart,
    nir_soxs_disp_solution_r_pin_median_order_ts2_chart,
    nir_soxs_disp_solution_r_pin_median_order_ts_chart,
    nir_soxs_disp_solution_r_pin_median_order_ts_chart_stats,
    nir_soxs_disp_solution_x_diff_median_global_scat_chart,
    nir_soxs_disp_solution_x_diff_median_global_ts2_chart,
    nir_soxs_disp_solution_x_diff_median_global_ts_chart,
    nir_soxs_disp_solution_x_diff_median_global_ts_chart_stats,
    nir_soxs_disp_solution_x_diff_median_order_scat_chart,
    nir_soxs_disp_solution_x_diff_median_order_ts2_chart,
    nir_soxs_disp_solution_x_diff_median_order_ts_chart,
    nir_soxs_disp_solution_x_diff_median_order_ts_chart_stats,
    nir_soxs_disp_solution_x_diff_sd_global_scat_chart,
    nir_soxs_disp_solution_x_diff_sd_global_ts2_chart,
    nir_soxs_disp_solution_x_diff_sd_global_ts_chart,
    nir_soxs_disp_solution_x_diff_sd_global_ts_chart_stats,
    nir_soxs_disp_solution_x_diff_sd_order_scat_chart,
    nir_soxs_disp_solution_x_diff_sd_order_ts2_chart,
    nir_soxs_disp_solution_x_diff_sd_order_ts_chart,
    nir_soxs_disp_solution_x_diff_sd_order_ts_chart_stats,
    nir_soxs_disp_solution_x_res_max_global_scat_chart,
    nir_soxs_disp_solution_x_res_max_global_ts2_chart,
    nir_soxs_disp_solution_x_res_max_global_ts_chart,
    nir_soxs_disp_solution_x_res_max_global_ts_chart_stats,
    nir_soxs_disp_solution_x_res_median_global_scat_chart,
    nir_soxs_disp_solution_x_res_median_global_ts2_chart,
    nir_soxs_disp_solution_x_res_median_global_ts_chart,
    nir_soxs_disp_solution_x_res_median_global_ts_chart_stats,
    nir_soxs_disp_solution_x_res_median_order_scat_chart,
    nir_soxs_disp_solution_x_res_median_order_ts2_chart,
    nir_soxs_disp_solution_x_res_median_order_ts_chart,
    nir_soxs_disp_solution_x_res_median_order_ts_chart_stats,
    nir_soxs_disp_solution_x_res_sd_global_scat_chart,
    nir_soxs_disp_solution_x_res_sd_global_ts2_chart,
    nir_soxs_disp_solution_x_res_sd_global_ts_chart,
    nir_soxs_disp_solution_x_res_sd_global_ts_chart_stats,
    nir_soxs_disp_solution_x_res_sd_order_scat_chart,
    nir_soxs_disp_solution_x_res_sd_order_ts2_chart,
    nir_soxs_disp_solution_x_res_sd_order_ts_chart,
    nir_soxs_disp_solution_x_res_sd_order_ts_chart_stats,
    nir_soxs_disp_solution_xy_diff_median_global_scat_chart,
    nir_soxs_disp_solution_xy_diff_median_global_ts2_chart,
    nir_soxs_disp_solution_xy_diff_median_global_ts_chart,
    nir_soxs_disp_solution_xy_diff_median_global_ts_chart_stats,
    nir_soxs_disp_solution_xy_diff_median_order_scat_chart,
    nir_soxs_disp_solution_xy_diff_median_order_ts2_chart,
    nir_soxs_disp_solution_xy_diff_median_order_ts_chart,
    nir_soxs_disp_solution_xy_diff_median_order_ts_chart_stats,
    nir_soxs_disp_solution_xy_res_max_global_scat_chart,
    nir_soxs_disp_solution_xy_res_max_global_ts2_chart,
    nir_soxs_disp_solution_xy_res_max_global_ts_chart,
    nir_soxs_disp_solution_xy_res_max_global_ts_chart_stats,
    nir_soxs_disp_solution_xy_res_median_global_scat_chart,
    nir_soxs_disp_solution_xy_res_median_global_ts2_chart,
    nir_soxs_disp_solution_xy_res_median_global_ts_chart,
    nir_soxs_disp_solution_xy_res_median_global_ts_chart_stats,
    nir_soxs_disp_solution_xy_res_median_order_scat_chart,
    nir_soxs_disp_solution_xy_res_median_order_ts2_chart,
    nir_soxs_disp_solution_xy_res_median_order_ts_chart,
    nir_soxs_disp_solution_xy_res_median_order_ts_chart_stats,
    nir_soxs_mdark_hotpix_frac_global_ts_chart,
    nir_soxs_mdark_hotpix_frac_global_ts_chart_stats,
    nir_soxs_mdark_hotpix_num_global_ts_chart,
    nir_soxs_mdark_hotpix_num_global_ts_chart_stats,
    nir_soxs_mdark_mdark_median_global_ts_chart,
    nir_soxs_mdark_mdark_median_global_ts_chart_stats,
    nir_soxs_mdark_raw_ron_global_ts_chart,
    nir_soxs_mdark_raw_ron_global_ts_chart_stats,
    nir_soxs_order_centres_norders_global_ts_chart,
    nir_soxs_order_centres_norders_global_ts_chart_stats,
    nir_soxs_order_centres_psamp_global_ts_chart,
    nir_soxs_order_centres_psamp_global_ts_chart_stats,
    nir_soxs_order_centres_samples_nclip_global_ts_chart,
    nir_soxs_order_centres_samples_nclip_global_ts_chart_stats,
    nir_soxs_order_centres_samples_num_global_ts_chart,
    nir_soxs_order_centres_samples_num_global_ts_chart_stats,
    nir_soxs_order_centres_samples_tot_global_ts_chart,
    nir_soxs_order_centres_samples_tot_global_ts_chart_stats,
    nir_soxs_order_centres_yresmax_global_ts_chart,
    nir_soxs_order_centres_yresmax_global_ts_chart_stats,
    nir_soxs_order_centres_yresmin_global_ts_chart,
    nir_soxs_order_centres_yresmin_global_ts_chart_stats,
    nir_soxs_order_centres_yresrms_global_ts_chart,
    nir_soxs_order_centres_yresrms_global_ts_chart_stats,
    vis_soxs_disp_solution_detlines_clip_num_global_ts_chart,
    vis_soxs_disp_solution_detlines_clip_num_global_ts_chart_stats,
    vis_soxs_disp_solution_detlines_frac_global_ts_chart,
    vis_soxs_disp_solution_detlines_frac_global_ts_chart_stats,
    vis_soxs_disp_solution_detlines_num_global_ts_chart,
    vis_soxs_disp_solution_detlines_num_global_ts_chart_stats,
    vis_soxs_disp_solution_detlines_tot_global_ts_chart,
    vis_soxs_disp_solution_detlines_tot_global_ts_chart_stats,
    vis_soxs_disp_solution_fwhm_pin_median_global_scat_chart,
    vis_soxs_disp_solution_fwhm_pin_median_global_ts2_chart,
    vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart,
    vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart_stats,
    vis_soxs_disp_solution_fwhm_pin_median_order_scat_chart,
    vis_soxs_disp_solution_fwhm_pin_median_order_ts2_chart,
    vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart,
    vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart_stats,
    vis_soxs_disp_solution_r_pin_median_global_scat_chart,
    vis_soxs_disp_solution_r_pin_median_global_ts2_chart,
    vis_soxs_disp_solution_r_pin_median_global_ts_chart,
    vis_soxs_disp_solution_r_pin_median_global_ts_chart_stats,
    vis_soxs_disp_solution_r_pin_median_order_scat_chart,
    vis_soxs_disp_solution_r_pin_median_order_ts2_chart,
    vis_soxs_disp_solution_r_pin_median_order_ts_chart,
    vis_soxs_disp_solution_r_pin_median_order_ts_chart_stats,
    vis_soxs_disp_solution_x_diff_median_global_scat_chart,
    vis_soxs_disp_solution_x_diff_median_global_ts2_chart,
    vis_soxs_disp_solution_x_diff_median_global_ts_chart,
    vis_soxs_disp_solution_x_diff_median_global_ts_chart_stats,
    vis_soxs_disp_solution_x_diff_median_order_scat_chart,
    vis_soxs_disp_solution_x_diff_median_order_ts2_chart,
    vis_soxs_disp_solution_x_diff_median_order_ts_chart,
    vis_soxs_disp_solution_x_diff_median_order_ts_chart_stats,
    vis_soxs_disp_solution_x_diff_sd_global_scat_chart,
    vis_soxs_disp_solution_x_diff_sd_global_ts2_chart,
    vis_soxs_disp_solution_x_diff_sd_global_ts_chart,
    vis_soxs_disp_solution_x_diff_sd_global_ts_chart_stats,
    vis_soxs_disp_solution_x_diff_sd_order_scat_chart,
    vis_soxs_disp_solution_x_diff_sd_order_ts2_chart,
    vis_soxs_disp_solution_x_diff_sd_order_ts_chart,
    vis_soxs_disp_solution_x_diff_sd_order_ts_chart_stats,
    vis_soxs_disp_solution_x_res_max_global_scat_chart,
    vis_soxs_disp_solution_x_res_max_global_ts2_chart,
    vis_soxs_disp_solution_x_res_max_global_ts_chart,
    vis_soxs_disp_solution_x_res_max_global_ts_chart_stats,
    vis_soxs_disp_solution_x_res_median_global_scat_chart,
    vis_soxs_disp_solution_x_res_median_global_ts2_chart,
    vis_soxs_disp_solution_x_res_median_global_ts_chart,
    vis_soxs_disp_solution_x_res_median_global_ts_chart_stats,
    vis_soxs_disp_solution_x_res_median_order_scat_chart,
    vis_soxs_disp_solution_x_res_median_order_ts2_chart,
    vis_soxs_disp_solution_x_res_median_order_ts_chart,
    vis_soxs_disp_solution_x_res_median_order_ts_chart_stats,
    vis_soxs_disp_solution_x_res_sd_global_scat_chart,
    vis_soxs_disp_solution_x_res_sd_global_ts2_chart,
    vis_soxs_disp_solution_x_res_sd_global_ts_chart,
    vis_soxs_disp_solution_x_res_sd_global_ts_chart_stats,
    vis_soxs_disp_solution_x_res_sd_order_scat_chart,
    vis_soxs_disp_solution_x_res_sd_order_ts2_chart,
    vis_soxs_disp_solution_x_res_sd_order_ts_chart,
    vis_soxs_disp_solution_x_res_sd_order_ts_chart_stats,
    vis_soxs_disp_solution_xy_diff_median_global_scat_chart,
    vis_soxs_disp_solution_xy_diff_median_global_ts2_chart,
    vis_soxs_disp_solution_xy_diff_median_global_ts_chart,
    vis_soxs_disp_solution_xy_diff_median_global_ts_chart_stats,
    vis_soxs_disp_solution_xy_diff_median_order_scat_chart,
    vis_soxs_disp_solution_xy_diff_median_order_ts2_chart,
    vis_soxs_disp_solution_xy_diff_median_order_ts_chart,
    vis_soxs_disp_solution_xy_diff_median_order_ts_chart_stats,
    vis_soxs_disp_solution_xy_res_max_global_scat_chart,
    vis_soxs_disp_solution_xy_res_max_global_ts2_chart,
    vis_soxs_disp_solution_xy_res_max_global_ts_chart,
    vis_soxs_disp_solution_xy_res_max_global_ts_chart_stats,
    vis_soxs_disp_solution_xy_res_median_global_scat_chart,
    vis_soxs_disp_solution_xy_res_median_global_ts2_chart,
    vis_soxs_disp_solution_xy_res_median_global_ts_chart,
    vis_soxs_disp_solution_xy_res_median_global_ts_chart_stats,
    vis_soxs_disp_solution_xy_res_median_order_scat_chart,
    vis_soxs_disp_solution_xy_res_median_order_ts2_chart,
    vis_soxs_disp_solution_xy_res_median_order_ts_chart,
    vis_soxs_disp_solution_xy_res_median_order_ts_chart_stats,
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
    vis_soxs_mbias_structx_global_scat_chart,
    vis_soxs_mbias_structx_global_ts2_chart,
    vis_soxs_mbias_structx_global_ts_chart,
    vis_soxs_mbias_structx_global_ts_chart_stats,
    vis_soxs_mdark_hotpix_frac_global_ts_chart,
    vis_soxs_mdark_hotpix_frac_global_ts_chart_stats,
    vis_soxs_mdark_hotpix_num_global_ts_chart,
    vis_soxs_mdark_hotpix_num_global_ts_chart_stats,
    vis_soxs_mdark_mdark_median_global_ts_chart,
    vis_soxs_mdark_mdark_median_global_ts_chart_stats,
    vis_soxs_mdark_raw_ron_global_ts_chart,
    vis_soxs_mdark_raw_ron_global_ts_chart_stats,
    vis_soxs_order_centres_norders_global_ts_chart,
    vis_soxs_order_centres_norders_global_ts_chart_stats,
    vis_soxs_order_centres_psamp_global_ts_chart,
    vis_soxs_order_centres_psamp_global_ts_chart_stats,
    vis_soxs_order_centres_samples_nclip_global_ts_chart,
    vis_soxs_order_centres_samples_nclip_global_ts_chart_stats,
    vis_soxs_order_centres_samples_num_global_ts_chart,
    vis_soxs_order_centres_samples_num_global_ts_chart_stats,
    vis_soxs_order_centres_samples_tot_global_ts_chart,
    vis_soxs_order_centres_samples_tot_global_ts_chart_stats,
    vis_soxs_order_centres_xresmax_global_ts_chart,
    vis_soxs_order_centres_xresmax_global_ts_chart_stats,
    vis_soxs_order_centres_xresmin_global_ts_chart,
    vis_soxs_order_centres_xresmin_global_ts_chart_stats,
    vis_soxs_order_centres_xresrms_global_ts_chart,
    vis_soxs_order_centres_xresrms_global_ts_chart_stats,
):
    vis_soxs_mbias_badpix_frac_global_ts_chart_tab = (
        vis_soxs_mbias_badpix_frac_global_ts_chart.value
    )


    vis_soxs_mbias_badpix_num_global_ts_chart_tab = (
        vis_soxs_mbias_badpix_num_global_ts_chart.value
    )


    vis_soxs_mbias_fpn_fracmax_global_ts_chart_tab = (
        vis_soxs_mbias_fpn_fracmax_global_ts_chart.value
    )


    vis_soxs_mbias_master_ron_global_ts_chart_tab = (
        vis_soxs_mbias_master_ron_global_ts_chart.value
    )


    vis_soxs_mbias_mbias_median_global_ts_chart_tab = (
        vis_soxs_mbias_mbias_median_global_ts_chart.value
    )


    vis_soxs_mbias_raw_ron_global_ts_chart_tab = (
        vis_soxs_mbias_raw_ron_global_ts_chart.value
    )


    if not vis_soxs_mbias_structx_global_scat_chart.value.empty:
        vis_soxs_mbias_structx_global_ts_chart_tab = (
            vis_soxs_mbias_structx_global_scat_chart.value
        )
    elif not vis_soxs_mbias_structx_global_ts2_chart.value.empty:
        vis_soxs_mbias_structx_global_ts_chart_tab = (
            vis_soxs_mbias_structx_global_ts2_chart.value
        )
    else:
        vis_soxs_mbias_structx_global_ts_chart_tab = (
            vis_soxs_mbias_structx_global_ts_chart.value
        )


    vis_soxs_mdark_hotpix_frac_global_ts_chart_tab = (
        vis_soxs_mdark_hotpix_frac_global_ts_chart.value
    )


    vis_soxs_mdark_hotpix_num_global_ts_chart_tab = (
        vis_soxs_mdark_hotpix_num_global_ts_chart.value
    )


    vis_soxs_mdark_mdark_median_global_ts_chart_tab = (
        vis_soxs_mdark_mdark_median_global_ts_chart.value
    )


    vis_soxs_mdark_raw_ron_global_ts_chart_tab = (
        vis_soxs_mdark_raw_ron_global_ts_chart.value
    )


    vis_soxs_disp_solution_detlines_clip_num_global_ts_chart_tab = (
        vis_soxs_disp_solution_detlines_clip_num_global_ts_chart.value
    )


    vis_soxs_disp_solution_detlines_frac_global_ts_chart_tab = (
        vis_soxs_disp_solution_detlines_frac_global_ts_chart.value
    )


    vis_soxs_disp_solution_detlines_num_global_ts_chart_tab = (
        vis_soxs_disp_solution_detlines_num_global_ts_chart.value
    )


    vis_soxs_disp_solution_detlines_tot_global_ts_chart_tab = (
        vis_soxs_disp_solution_detlines_tot_global_ts_chart.value
    )


    if not vis_soxs_disp_solution_fwhm_pin_median_global_scat_chart.value.empty:
        vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_fwhm_pin_median_global_scat_chart.value
        )
    elif not vis_soxs_disp_solution_fwhm_pin_median_global_ts2_chart.value.empty:
        vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_fwhm_pin_median_global_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart.value
        )


    if not vis_soxs_disp_solution_r_pin_median_global_scat_chart.value.empty:
        vis_soxs_disp_solution_r_pin_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_r_pin_median_global_scat_chart.value
        )
    elif not vis_soxs_disp_solution_r_pin_median_global_ts2_chart.value.empty:
        vis_soxs_disp_solution_r_pin_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_r_pin_median_global_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_r_pin_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_r_pin_median_global_ts_chart.value
        )


    if not vis_soxs_disp_solution_x_diff_median_global_scat_chart.value.empty:
        vis_soxs_disp_solution_x_diff_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_median_global_scat_chart.value
        )
    elif not vis_soxs_disp_solution_x_diff_median_global_ts2_chart.value.empty:
        vis_soxs_disp_solution_x_diff_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_median_global_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_x_diff_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_median_global_ts_chart.value
        )


    if not vis_soxs_disp_solution_x_diff_sd_global_scat_chart.value.empty:
        vis_soxs_disp_solution_x_diff_sd_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_sd_global_scat_chart.value
        )
    elif not vis_soxs_disp_solution_x_diff_sd_global_ts2_chart.value.empty:
        vis_soxs_disp_solution_x_diff_sd_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_sd_global_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_x_diff_sd_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_sd_global_ts_chart.value
        )


    if not vis_soxs_disp_solution_x_res_max_global_scat_chart.value.empty:
        vis_soxs_disp_solution_x_res_max_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_max_global_scat_chart.value
        )
    elif not vis_soxs_disp_solution_x_res_max_global_ts2_chart.value.empty:
        vis_soxs_disp_solution_x_res_max_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_max_global_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_x_res_max_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_max_global_ts_chart.value
        )


    if not vis_soxs_disp_solution_x_res_median_global_scat_chart.value.empty:
        vis_soxs_disp_solution_x_res_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_median_global_scat_chart.value
        )
    elif not vis_soxs_disp_solution_x_res_median_global_ts2_chart.value.empty:
        vis_soxs_disp_solution_x_res_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_median_global_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_x_res_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_median_global_ts_chart.value
        )


    if not vis_soxs_disp_solution_x_res_sd_global_scat_chart.value.empty:
        vis_soxs_disp_solution_x_res_sd_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_sd_global_scat_chart.value
        )
    elif not vis_soxs_disp_solution_x_res_sd_global_ts2_chart.value.empty:
        vis_soxs_disp_solution_x_res_sd_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_sd_global_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_x_res_sd_global_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_sd_global_ts_chart.value
        )


    if not vis_soxs_disp_solution_xy_diff_median_global_scat_chart.value.empty:
        vis_soxs_disp_solution_xy_diff_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_xy_diff_median_global_scat_chart.value
        )
    elif not vis_soxs_disp_solution_xy_diff_median_global_ts2_chart.value.empty:
        vis_soxs_disp_solution_xy_diff_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_xy_diff_median_global_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_xy_diff_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_xy_diff_median_global_ts_chart.value
        )


    if not vis_soxs_disp_solution_xy_res_max_global_scat_chart.value.empty:
        vis_soxs_disp_solution_xy_res_max_global_ts_chart_tab = (
            vis_soxs_disp_solution_xy_res_max_global_scat_chart.value
        )
    elif not vis_soxs_disp_solution_xy_res_max_global_ts2_chart.value.empty:
        vis_soxs_disp_solution_xy_res_max_global_ts_chart_tab = (
            vis_soxs_disp_solution_xy_res_max_global_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_xy_res_max_global_ts_chart_tab = (
            vis_soxs_disp_solution_xy_res_max_global_ts_chart.value
        )


    if not vis_soxs_disp_solution_xy_res_median_global_scat_chart.value.empty:
        vis_soxs_disp_solution_xy_res_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_xy_res_median_global_scat_chart.value
        )
    elif not vis_soxs_disp_solution_xy_res_median_global_ts2_chart.value.empty:
        vis_soxs_disp_solution_xy_res_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_xy_res_median_global_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_xy_res_median_global_ts_chart_tab = (
            vis_soxs_disp_solution_xy_res_median_global_ts_chart.value
        )


    vis_soxs_order_centres_norders_global_ts_chart_tab = (
        vis_soxs_order_centres_norders_global_ts_chart.value
    )


    vis_soxs_order_centres_psamp_global_ts_chart_tab = (
        vis_soxs_order_centres_psamp_global_ts_chart.value
    )


    vis_soxs_order_centres_samples_nclip_global_ts_chart_tab = (
        vis_soxs_order_centres_samples_nclip_global_ts_chart.value
    )


    vis_soxs_order_centres_samples_num_global_ts_chart_tab = (
        vis_soxs_order_centres_samples_num_global_ts_chart.value
    )


    vis_soxs_order_centres_samples_tot_global_ts_chart_tab = (
        vis_soxs_order_centres_samples_tot_global_ts_chart.value
    )


    vis_soxs_order_centres_xresmax_global_ts_chart_tab = (
        vis_soxs_order_centres_xresmax_global_ts_chart.value
    )


    vis_soxs_order_centres_xresmin_global_ts_chart_tab = (
        vis_soxs_order_centres_xresmin_global_ts_chart.value
    )


    vis_soxs_order_centres_xresrms_global_ts_chart_tab = (
        vis_soxs_order_centres_xresrms_global_ts_chart.value
    )


    nir_soxs_disp_solution_detlines_clip_num_global_ts_chart_tab = (
        nir_soxs_disp_solution_detlines_clip_num_global_ts_chart.value
    )


    nir_soxs_disp_solution_detlines_frac_global_ts_chart_tab = (
        nir_soxs_disp_solution_detlines_frac_global_ts_chart.value
    )


    nir_soxs_disp_solution_detlines_num_global_ts_chart_tab = (
        nir_soxs_disp_solution_detlines_num_global_ts_chart.value
    )


    nir_soxs_disp_solution_detlines_tot_global_ts_chart_tab = (
        nir_soxs_disp_solution_detlines_tot_global_ts_chart.value
    )


    if not nir_soxs_disp_solution_fwhm_pin_median_global_scat_chart.value.empty:
        nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_fwhm_pin_median_global_scat_chart.value
        )
    elif not nir_soxs_disp_solution_fwhm_pin_median_global_ts2_chart.value.empty:
        nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_fwhm_pin_median_global_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart.value
        )


    if not nir_soxs_disp_solution_r_pin_median_global_scat_chart.value.empty:
        nir_soxs_disp_solution_r_pin_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_r_pin_median_global_scat_chart.value
        )
    elif not nir_soxs_disp_solution_r_pin_median_global_ts2_chart.value.empty:
        nir_soxs_disp_solution_r_pin_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_r_pin_median_global_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_r_pin_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_r_pin_median_global_ts_chart.value
        )


    if not nir_soxs_disp_solution_x_diff_median_global_scat_chart.value.empty:
        nir_soxs_disp_solution_x_diff_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_median_global_scat_chart.value
        )
    elif not nir_soxs_disp_solution_x_diff_median_global_ts2_chart.value.empty:
        nir_soxs_disp_solution_x_diff_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_median_global_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_x_diff_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_median_global_ts_chart.value
        )


    if not nir_soxs_disp_solution_x_diff_sd_global_scat_chart.value.empty:
        nir_soxs_disp_solution_x_diff_sd_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_sd_global_scat_chart.value
        )
    elif not nir_soxs_disp_solution_x_diff_sd_global_ts2_chart.value.empty:
        nir_soxs_disp_solution_x_diff_sd_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_sd_global_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_x_diff_sd_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_sd_global_ts_chart.value
        )


    if not nir_soxs_disp_solution_x_res_max_global_scat_chart.value.empty:
        nir_soxs_disp_solution_x_res_max_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_max_global_scat_chart.value
        )
    elif not nir_soxs_disp_solution_x_res_max_global_ts2_chart.value.empty:
        nir_soxs_disp_solution_x_res_max_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_max_global_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_x_res_max_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_max_global_ts_chart.value
        )


    if not nir_soxs_disp_solution_x_res_median_global_scat_chart.value.empty:
        nir_soxs_disp_solution_x_res_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_median_global_scat_chart.value
        )
    elif not nir_soxs_disp_solution_x_res_median_global_ts2_chart.value.empty:
        nir_soxs_disp_solution_x_res_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_median_global_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_x_res_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_median_global_ts_chart.value
        )


    if not nir_soxs_disp_solution_x_res_sd_global_scat_chart.value.empty:
        nir_soxs_disp_solution_x_res_sd_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_sd_global_scat_chart.value
        )
    elif not nir_soxs_disp_solution_x_res_sd_global_ts2_chart.value.empty:
        nir_soxs_disp_solution_x_res_sd_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_sd_global_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_x_res_sd_global_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_sd_global_ts_chart.value
        )


    if not nir_soxs_disp_solution_xy_diff_median_global_scat_chart.value.empty:
        nir_soxs_disp_solution_xy_diff_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_xy_diff_median_global_scat_chart.value
        )
    elif not nir_soxs_disp_solution_xy_diff_median_global_ts2_chart.value.empty:
        nir_soxs_disp_solution_xy_diff_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_xy_diff_median_global_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_xy_diff_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_xy_diff_median_global_ts_chart.value
        )


    if not nir_soxs_disp_solution_xy_res_max_global_scat_chart.value.empty:
        nir_soxs_disp_solution_xy_res_max_global_ts_chart_tab = (
            nir_soxs_disp_solution_xy_res_max_global_scat_chart.value
        )
    elif not nir_soxs_disp_solution_xy_res_max_global_ts2_chart.value.empty:
        nir_soxs_disp_solution_xy_res_max_global_ts_chart_tab = (
            nir_soxs_disp_solution_xy_res_max_global_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_xy_res_max_global_ts_chart_tab = (
            nir_soxs_disp_solution_xy_res_max_global_ts_chart.value
        )


    if not nir_soxs_disp_solution_xy_res_median_global_scat_chart.value.empty:
        nir_soxs_disp_solution_xy_res_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_xy_res_median_global_scat_chart.value
        )
    elif not nir_soxs_disp_solution_xy_res_median_global_ts2_chart.value.empty:
        nir_soxs_disp_solution_xy_res_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_xy_res_median_global_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_xy_res_median_global_ts_chart_tab = (
            nir_soxs_disp_solution_xy_res_median_global_ts_chart.value
        )


    nir_soxs_order_centres_norders_global_ts_chart_tab = (
        nir_soxs_order_centres_norders_global_ts_chart.value
    )


    nir_soxs_order_centres_psamp_global_ts_chart_tab = (
        nir_soxs_order_centres_psamp_global_ts_chart.value
    )


    nir_soxs_order_centres_samples_nclip_global_ts_chart_tab = (
        nir_soxs_order_centres_samples_nclip_global_ts_chart.value
    )


    nir_soxs_order_centres_samples_num_global_ts_chart_tab = (
        nir_soxs_order_centres_samples_num_global_ts_chart.value
    )


    nir_soxs_order_centres_samples_tot_global_ts_chart_tab = (
        nir_soxs_order_centres_samples_tot_global_ts_chart.value
    )


    nir_soxs_order_centres_yresmax_global_ts_chart_tab = (
        nir_soxs_order_centres_yresmax_global_ts_chart.value
    )


    nir_soxs_order_centres_yresmin_global_ts_chart_tab = (
        nir_soxs_order_centres_yresmin_global_ts_chart.value
    )


    nir_soxs_order_centres_yresrms_global_ts_chart_tab = (
        nir_soxs_order_centres_yresrms_global_ts_chart.value
    )


    nir_soxs_mdark_hotpix_frac_global_ts_chart_tab = (
        nir_soxs_mdark_hotpix_frac_global_ts_chart.value
    )


    nir_soxs_mdark_hotpix_num_global_ts_chart_tab = (
        nir_soxs_mdark_hotpix_num_global_ts_chart.value
    )


    nir_soxs_mdark_mdark_median_global_ts_chart_tab = (
        nir_soxs_mdark_mdark_median_global_ts_chart.value
    )


    nir_soxs_mdark_raw_ron_global_ts_chart_tab = (
        nir_soxs_mdark_raw_ron_global_ts_chart.value
    )


    if not vis_soxs_disp_solution_fwhm_pin_median_order_scat_chart.value.empty:
        vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_fwhm_pin_median_order_scat_chart.value
        )
    elif not vis_soxs_disp_solution_fwhm_pin_median_order_ts2_chart.value.empty:
        vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_fwhm_pin_median_order_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart.value
        )


    if not vis_soxs_disp_solution_r_pin_median_order_scat_chart.value.empty:
        vis_soxs_disp_solution_r_pin_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_r_pin_median_order_scat_chart.value
        )
    elif not vis_soxs_disp_solution_r_pin_median_order_ts2_chart.value.empty:
        vis_soxs_disp_solution_r_pin_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_r_pin_median_order_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_r_pin_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_r_pin_median_order_ts_chart.value
        )


    if not vis_soxs_disp_solution_x_diff_median_order_scat_chart.value.empty:
        vis_soxs_disp_solution_x_diff_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_median_order_scat_chart.value
        )
    elif not vis_soxs_disp_solution_x_diff_median_order_ts2_chart.value.empty:
        vis_soxs_disp_solution_x_diff_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_median_order_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_x_diff_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_median_order_ts_chart.value
        )


    if not vis_soxs_disp_solution_x_diff_sd_order_scat_chart.value.empty:
        vis_soxs_disp_solution_x_diff_sd_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_sd_order_scat_chart.value
        )
    elif not vis_soxs_disp_solution_x_diff_sd_order_ts2_chart.value.empty:
        vis_soxs_disp_solution_x_diff_sd_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_sd_order_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_x_diff_sd_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_diff_sd_order_ts_chart.value
        )


    if not vis_soxs_disp_solution_x_res_median_order_scat_chart.value.empty:
        vis_soxs_disp_solution_x_res_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_median_order_scat_chart.value
        )
    elif not vis_soxs_disp_solution_x_res_median_order_ts2_chart.value.empty:
        vis_soxs_disp_solution_x_res_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_median_order_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_x_res_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_median_order_ts_chart.value
        )


    if not vis_soxs_disp_solution_x_res_sd_order_scat_chart.value.empty:
        vis_soxs_disp_solution_x_res_sd_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_sd_order_scat_chart.value
        )
    elif not vis_soxs_disp_solution_x_res_sd_order_ts2_chart.value.empty:
        vis_soxs_disp_solution_x_res_sd_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_sd_order_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_x_res_sd_order_ts_chart_tab = (
            vis_soxs_disp_solution_x_res_sd_order_ts_chart.value
        )


    if not vis_soxs_disp_solution_xy_diff_median_order_scat_chart.value.empty:
        vis_soxs_disp_solution_xy_diff_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_xy_diff_median_order_scat_chart.value
        )
    elif not vis_soxs_disp_solution_xy_diff_median_order_ts2_chart.value.empty:
        vis_soxs_disp_solution_xy_diff_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_xy_diff_median_order_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_xy_diff_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_xy_diff_median_order_ts_chart.value
        )


    if not vis_soxs_disp_solution_xy_res_median_order_scat_chart.value.empty:
        vis_soxs_disp_solution_xy_res_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_xy_res_median_order_scat_chart.value
        )
    elif not vis_soxs_disp_solution_xy_res_median_order_ts2_chart.value.empty:
        vis_soxs_disp_solution_xy_res_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_xy_res_median_order_ts2_chart.value
        )
    else:
        vis_soxs_disp_solution_xy_res_median_order_ts_chart_tab = (
            vis_soxs_disp_solution_xy_res_median_order_ts_chart.value
        )


    if not nir_soxs_disp_solution_fwhm_pin_median_order_scat_chart.value.empty:
        nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_fwhm_pin_median_order_scat_chart.value
        )
    elif not nir_soxs_disp_solution_fwhm_pin_median_order_ts2_chart.value.empty:
        nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_fwhm_pin_median_order_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart.value
        )


    if not nir_soxs_disp_solution_r_pin_median_order_scat_chart.value.empty:
        nir_soxs_disp_solution_r_pin_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_r_pin_median_order_scat_chart.value
        )
    elif not nir_soxs_disp_solution_r_pin_median_order_ts2_chart.value.empty:
        nir_soxs_disp_solution_r_pin_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_r_pin_median_order_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_r_pin_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_r_pin_median_order_ts_chart.value
        )


    if not nir_soxs_disp_solution_x_diff_median_order_scat_chart.value.empty:
        nir_soxs_disp_solution_x_diff_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_median_order_scat_chart.value
        )
    elif not nir_soxs_disp_solution_x_diff_median_order_ts2_chart.value.empty:
        nir_soxs_disp_solution_x_diff_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_median_order_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_x_diff_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_median_order_ts_chart.value
        )


    if not nir_soxs_disp_solution_x_diff_sd_order_scat_chart.value.empty:
        nir_soxs_disp_solution_x_diff_sd_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_sd_order_scat_chart.value
        )
    elif not nir_soxs_disp_solution_x_diff_sd_order_ts2_chart.value.empty:
        nir_soxs_disp_solution_x_diff_sd_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_sd_order_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_x_diff_sd_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_diff_sd_order_ts_chart.value
        )


    if not nir_soxs_disp_solution_x_res_median_order_scat_chart.value.empty:
        nir_soxs_disp_solution_x_res_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_median_order_scat_chart.value
        )
    elif not nir_soxs_disp_solution_x_res_median_order_ts2_chart.value.empty:
        nir_soxs_disp_solution_x_res_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_median_order_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_x_res_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_median_order_ts_chart.value
        )


    if not nir_soxs_disp_solution_x_res_sd_order_scat_chart.value.empty:
        nir_soxs_disp_solution_x_res_sd_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_sd_order_scat_chart.value
        )
    elif not nir_soxs_disp_solution_x_res_sd_order_ts2_chart.value.empty:
        nir_soxs_disp_solution_x_res_sd_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_sd_order_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_x_res_sd_order_ts_chart_tab = (
            nir_soxs_disp_solution_x_res_sd_order_ts_chart.value
        )


    if not nir_soxs_disp_solution_xy_diff_median_order_scat_chart.value.empty:
        nir_soxs_disp_solution_xy_diff_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_xy_diff_median_order_scat_chart.value
        )
    elif not nir_soxs_disp_solution_xy_diff_median_order_ts2_chart.value.empty:
        nir_soxs_disp_solution_xy_diff_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_xy_diff_median_order_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_xy_diff_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_xy_diff_median_order_ts_chart.value
        )


    if not nir_soxs_disp_solution_xy_res_median_order_scat_chart.value.empty:
        nir_soxs_disp_solution_xy_res_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_xy_res_median_order_scat_chart.value
        )
    elif not nir_soxs_disp_solution_xy_res_median_order_ts2_chart.value.empty:
        nir_soxs_disp_solution_xy_res_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_xy_res_median_order_ts2_chart.value
        )
    else:
        nir_soxs_disp_solution_xy_res_median_order_ts_chart_tab = (
            nir_soxs_disp_solution_xy_res_median_order_ts_chart.value
        )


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
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | BADPIX FRAC
            type: info

            Fraction of bad pixels
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mbias_badpix_frac_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_badpix_frac_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_badpix_frac_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | BADPIX NUM
            type: info

            Number of bad pixels
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mbias_badpix_num_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_badpix_num_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_badpix_num_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | FPN FRACMAX
            type: info

            Max periodic pattern noise ratio in raw bias frames
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mbias_fpn_fracmax_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_fpn_fracmax_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_fpn_fracmax_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | MASTER RON
            type: info

            [e-] Combined RON in MBIAS
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mbias_master_ron_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_master_ron_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_master_ron_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | MBIAS MEDIAN
            type: info

            [e-] Median flux level of master bias
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mbias_mbias_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_mbias_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_mbias_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | RAW RON
            type: info

            [e-] RON in single BIAS
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mbias_raw_ron_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_raw_ron_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_raw_ron_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | STRUCTX & STRUCTY
            type: info

            Slope of BIAS in X direction & Slope of BIAS in Y direction
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mbias_structx_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mbias_structx_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mbias_structx_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_structx_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mbias_structx_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ],
                                                gap=10,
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
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | HOTPIX FRAC
            type: info

            Fraction of hot pixels
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mdark_hotpix_frac_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mdark_hotpix_frac_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mdark_hotpix_frac_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | HOTPIX NUM
            type: info

            Number of hot pixels
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mdark_hotpix_num_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mdark_hotpix_num_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mdark_hotpix_num_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | MDARK MEDIAN
            type: info

            [e-] Median flux level of master dark
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mdark_mdark_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mdark_mdark_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mdark_mdark_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | RAW RON
            type: info

            [e-] RON in single DARK
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_mdark_raw_ron_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mdark_raw_ron_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_mdark_raw_ron_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ],
                                                gap=10,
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
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | DETLINES CLIP NUM
            type: info

            Total number of detected lines clipped during solution fitting
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_detlines_clip_num_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_clip_num_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_clip_num_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | DETLINES FRAC
            type: info

            Proportion of input line-list lines detected on single pinhole frame
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_detlines_frac_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_frac_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_frac_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | DETLINES NUM
            type: info

            Number of lines detected in single pinhole frame
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_detlines_num_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_num_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_num_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | DETLINES TOT
            type: info

            Total number of line in single line-list
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_detlines_tot_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_tot_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_detlines_tot_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | FWHM PIN MEDIAN & FWHM PIN SD
            type: info

            [px] Median FWHM of detected lines in pinhole frames & [px] Std-dev FWHM of detected lines in pinhole frames
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_fwhm_pin_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_fwhm_pin_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | R PIN MEDIAN & R PIN SD
            type: info

            Median spectral resolution measured from detected lines in pinhole frames & Std-dev spectral resolution measured from detected lines in pinhole frames
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_r_pin_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_r_pin_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_r_pin_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_r_pin_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_r_pin_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X DIFF MEDIAN & Y DIFF MEDIAN
            type: info

            [px] Median absolute difference between predicted and observed line positions along x-axis & [px] Median absolute difference between predicted and observed line positions along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_diff_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_diff_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X DIFF SD & Y DIFF SD
            type: info

            [px] Std-dev of difference between predicted and observed line positions along x-axis & [px] Std-dev of difference between predicted and observed line positions along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_sd_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_sd_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_sd_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_diff_sd_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_diff_sd_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X RES MAX & Y RES MAX
            type: info

            [px] Maximum residual in dispersion solution fit along x-axis & [px] Maximum residual in dispersion solution fit along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_max_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_max_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_max_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_max_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_max_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X RES MEDIAN & Y RES MEDIAN
            type: info

            [px] Median residual in dispersion solution fit along x-axis & [px] Median residual in dispersion solution fit along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X RES SD & Y RES SD
            type: info

            [px] Std-dev of residual in dispersion solution fit along x-axis & [px] Std-dev of residual in dispersion solution fit along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_sd_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_sd_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_sd_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_sd_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_sd_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XY DIFF MEDIAN & XY DIFF SD
            type: info

            [px] Median difference between predicted and observed line positions (XY combined) & [px] Std-dev of difference between predicted and observed line positions (XY combined)
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_diff_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_diff_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_diff_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_diff_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_diff_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XY RES MAX & XY RES MIN
            type: info

            [px] Maximum residual in dispersion solution fit (XY combined) & [px] Minimum residual in dispersion solution fit (XY combined)
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_res_max_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_res_max_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_res_max_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_res_max_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_res_max_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XY RES MEDIAN & XY RES SD
            type: info

            [px] Median residual in dispersion solution fit (XY combined) & [px] Std-dev of residual in dispersion solution (XY combined)
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_res_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_res_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_res_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_res_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_res_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ],
                                                gap=10,
                                            ),
                                            "ORDER QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | FWHM PIN MEDIAN & FWHM PIN SD
            type: info

            [px] Median FWHM of detected lines in pinhole frames for order 3 & [px] Std-dev of FWHM of detected lines in pinhole frames for order 3
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_fwhm_pin_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_fwhm_pin_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | R PIN MEDIAN & R PIN SD
            type: info

            Median spectral resolution measured from detected lines in pinhole frames for order 3 & Std-dev of spectral resolution measured from detected lines in pinhole frames for order 3
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_r_pin_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_r_pin_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_r_pin_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_r_pin_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_r_pin_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X DIFF MEDIAN & Y DIFF MEDIAN
            type: info

            [px] Median difference between predicted and observed line positions along x-axis for order 3 & [px] Median difference between predicted and observed line positions along y-axis for order 3
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_diff_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_diff_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X DIFF SD & Y DIFF SD
            type: info

            [px] Std-dev of difference between predicted and observed line positions along x-axis for order 3 & [px] Std-dev of difference between predicted and observed line positions along y-axis for order 3
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_sd_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_sd_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_diff_sd_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_diff_sd_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_diff_sd_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X RES MEDIAN & Y RES MEDIAN
            type: info

            [px] Median residual in dispersion solution fit along x-axis for order 3 & [px] Median residual in dispersion solution fit along y-axis for order 3
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X RES SD & Y RES SD
            type: info

            [px] Std-dev of residual in dispersion solution fit along x-axis for order 3 & [px] Std-dev of residual in dispersion solution fit along y-axis for order 3
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_sd_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_sd_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_x_res_sd_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_sd_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_x_res_sd_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XY DIFF MEDIAN & XY DIFF SD
            type: info

            [px] Median difference between predicted and observed line positions (XY combined) for order 3 & [px] Std-dev of difference between predicted and observed line positions (XY combined) for order 3
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_diff_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_diff_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_diff_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_diff_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_diff_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XY RES MEDIAN & XY RES SD
            type: info

            [px] Median residual in dispersion solution fit (XY combined) for order 3 & [px] Std-dev of residual in dispersion solution (XY combined) for order 3
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_res_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_res_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_disp_solution_xy_res_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_res_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_disp_solution_xy_res_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ],
                                                gap=10,
                                            ),
                                        },
                                        lazy=False,
                                    ),
                                    "soxs-order-centres": mo.ui.tabs(
                                        {
                                            "GLOBAL QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | NORDERS
            type: info

            Number of order centre traces found
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_order_centres_norders_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_norders_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_norders_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | PSAMP
            type: info

            Proportion of samples where a continuum is detected
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_order_centres_psamp_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_psamp_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_psamp_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | SAMPLES NCLIP
            type: info

            Number of continuum sample clipped during solution fitting
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_order_centres_samples_nclip_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_samples_nclip_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_samples_nclip_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | SAMPLES NUM
            type: info

            Number of samples where a continuum is detected
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_order_centres_samples_num_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_samples_num_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_samples_num_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | SAMPLES TOT
            type: info

            Total number of samples along orders
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_order_centres_samples_tot_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_samples_tot_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_samples_tot_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XRESMAX
            type: info

            [px] Maximum residual in order centres fit along x-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_order_centres_xresmax_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_xresmax_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_xresmax_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XRESMIN
            type: info

            [px] Minimum residual in order centres fit along x-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_order_centres_xresmin_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_xresmin_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_xresmin_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XRESRMS
            type: info

            [px] Std-dev of residual order centres fit along x-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "vis_soxs_order_centres_xresrms_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_xresrms_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                vis_soxs_order_centres_xresrms_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ],
                                                gap=10,
                                            ),
                                            "ORDER QCs": mo.ui.text(
                                                "No order QC data available for this recipe."
                                            ),
                                        },
                                        lazy=False,
                                    ),
                                },
                                lazy=False,
                            ),
                            "NIR": mo.ui.tabs(
                                {
                                    "soxs-disp-solution": mo.ui.tabs(
                                        {
                                            "GLOBAL QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | DETLINES CLIP NUM
            type: info

            Total number of detected lines clipped during solution fitting
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_detlines_clip_num_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_clip_num_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_clip_num_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | DETLINES FRAC
            type: info

            Proportion of input line-list lines detected on single pinhole frame
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_detlines_frac_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_frac_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_frac_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | DETLINES NUM
            type: info

            Number of lines detected in single pinhole frame
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_detlines_num_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_num_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_num_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | DETLINES TOT
            type: info

            Total number of line in single line-list
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_detlines_tot_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_tot_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_detlines_tot_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | FWHM PIN MEDIAN & FWHM PIN SD
            type: info

            [px] Median FWHM of detected lines in pinhole frames & [px] Std-dev FWHM of detected lines in pinhole frames
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_fwhm_pin_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_fwhm_pin_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | R PIN MEDIAN & R PIN SD
            type: info

            Median spectral resolution measured from detected lines in pinhole frames & Std-dev spectral resolution measured from detected lines in pinhole frames
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_r_pin_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_r_pin_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_r_pin_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_r_pin_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_r_pin_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X DIFF MEDIAN & Y DIFF MEDIAN
            type: info

            [px] Median absolute difference between predicted and observed line positions along x-axis & [px] Median absolute difference between predicted and observed line positions along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_diff_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_diff_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X DIFF SD & Y DIFF SD
            type: info

            [px] Std-dev of difference between predicted and observed line positions along x-axis & [px] Std-dev of difference between predicted and observed line positions along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_sd_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_sd_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_sd_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_diff_sd_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_diff_sd_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X RES MAX & Y RES MAX
            type: info

            [px] Maximum residual in dispersion solution fit along x-axis & [px] Maximum residual in dispersion solution fit along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_max_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_max_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_max_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_max_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_max_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X RES MEDIAN & Y RES MEDIAN
            type: info

            [px] Median residual in dispersion solution fit along x-axis & [px] Median residual in dispersion solution fit along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X RES SD & Y RES SD
            type: info

            [px] Std-dev of residual in dispersion solution fit along x-axis & [px] Std-dev of residual in dispersion solution fit along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_sd_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_sd_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_sd_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_sd_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_sd_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XY DIFF MEDIAN & XY DIFF SD
            type: info

            [px] Median difference between predicted and observed line positions (XY combined) & [px] Std-dev of difference between predicted and observed line positions (XY combined)
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_diff_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_diff_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_diff_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_diff_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_diff_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XY RES MAX & XY RES MIN
            type: info

            [px] Maximum residual in dispersion solution fit (XY combined) & [px] Minimum residual in dispersion solution fit (XY combined)
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_res_max_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_res_max_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_res_max_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_res_max_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_res_max_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XY RES MEDIAN & XY RES SD
            type: info

            [px] Median residual in dispersion solution fit (XY combined) & [px] Std-dev of residual in dispersion solution (XY combined)
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_res_median_global_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_res_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_res_median_global_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_res_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_res_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ],
                                                gap=10,
                                            ),
                                            "ORDER QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | FWHM PIN MEDIAN & FWHM PIN SD
            type: info

            [px] Median FWHM of detected lines in pinhole frames for order 10 & [px] Std-dev of FWHM of detected lines in pinhole frames for order 10
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_fwhm_pin_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_fwhm_pin_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | R PIN MEDIAN & R PIN SD
            type: info

            Median spectral resolution measured from detected lines in pinhole frames for order 10 & Std-dev of spectral resolution measured from detected lines in pinhole frames for order 10
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_r_pin_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_r_pin_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_r_pin_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_r_pin_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_r_pin_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X DIFF MEDIAN & Y DIFF MEDIAN
            type: info

            [px] Median difference between predicted and observed line positions along x-axis for order 10 & [px] Median difference between predicted and observed line positions along y-axis for order 10
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_diff_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_diff_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X DIFF SD & Y DIFF SD
            type: info

            [px] Std-dev of difference between predicted and observed line positions along x-axis for order 10 & [px] Std-dev of difference between predicted and observed line positions along y-axis for order 10
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_sd_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_sd_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_diff_sd_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_diff_sd_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_diff_sd_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X RES MEDIAN & Y RES MEDIAN
            type: info

            [px] Median residual in dispersion solution fit along x-axis for order 10 & [px] Median residual in dispersion solution fit along y-axis for order 10
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | X RES SD & Y RES SD
            type: info

            [px] Std-dev of residual in dispersion solution fit along x-axis for order 10 & [px] Std-dev of residual in dispersion solution fit along y-axis for order 10
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_sd_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_sd_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_x_res_sd_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_sd_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_x_res_sd_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XY DIFF MEDIAN & XY DIFF SD
            type: info

            [px] Median difference between predicted and observed line positions (XY combined) for order 10 & [px] Std-dev of difference between predicted and observed line positions (XY combined) for order 10
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_diff_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_diff_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_diff_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_diff_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_diff_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | XY RES MEDIAN & XY RES SD
            type: info

            [px] Median residual in dispersion solution fit (XY combined) for order 10 & [px] Std-dev of residual in dispersion solution (XY combined) for order 10
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_res_median_order_scat_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_res_median_order_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_disp_solution_xy_res_median_order_ts2_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    ),
                                                                ],
                                                                widths=[1, 2, 2],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_res_median_order_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_disp_solution_xy_res_median_order_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ],
                                                gap=10,
                                            ),
                                        },
                                        lazy=False,
                                    ),
                                    "soxs-order-centres": mo.ui.tabs(
                                        {
                                            "GLOBAL QCs": mo.vstack(
                                                [
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | NORDERS
            type: info

            Number of order centre traces found
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_order_centres_norders_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_norders_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_norders_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | PSAMP
            type: info

            Proportion of samples where a continuum is detected
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_order_centres_psamp_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_psamp_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_psamp_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | SAMPLES NCLIP
            type: info

            Number of continuum sample clipped during solution fitting
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_order_centres_samples_nclip_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_samples_nclip_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_samples_nclip_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | SAMPLES NUM
            type: info

            Number of samples where a continuum is detected
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_order_centres_samples_num_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_samples_num_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_samples_num_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | SAMPLES TOT
            type: info

            Total number of samples along orders
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_order_centres_samples_tot_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_samples_tot_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_samples_tot_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | YRESMAX
            type: info

            [px] Maximum residual in order centres fit along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_order_centres_yresmax_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_yresmax_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_yresmax_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | YRESMIN
            type: info

            [px] Minimum residual in order centres fit along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_order_centres_yresmin_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_yresmin_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_yresmin_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | YRESRMS
            type: info

            [px] Std-dev of residual order centres fit along y-axis
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_order_centres_yresrms_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_yresrms_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_order_centres_yresrms_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ],
                                                gap=10,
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
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | HOTPIX FRAC
            type: info

            Fraction of hot pixels
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_mdark_hotpix_frac_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_mdark_hotpix_frac_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_mdark_hotpix_frac_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | HOTPIX NUM
            type: info

            Number of hot pixels
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_mdark_hotpix_num_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_mdark_hotpix_num_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_mdark_hotpix_num_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | MDARK MEDIAN
            type: info

            [e-] Median flux level of master dark
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_mdark_mdark_median_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_mdark_mdark_median_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_mdark_mdark_median_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                    mo.vstack(
                                                        [
                                                            mo.vstack(
                                                                [
                                                                    mo.md(
                                                                        """
        /// details | RAW RON
            type: info

            [e-] RON in single DARK
        ///
        """
                                                                    )
                                                                ],
                                                                align="stretch",
                                                            ),
                                                            mo.hstack(
                                                                [
                                                                    mo.vstack(
                                                                        [
                                                                            globals()[
                                                                                "nir_soxs_mdark_raw_ron_global_ts_chart"
                                                                            ]
                                                                        ],
                                                                        align="stretch",
                                                                    )
                                                                ],
                                                                widths=[1],
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_mdark_raw_ron_global_ts_chart_stats
                                                            ),
                                                            mo.ui.table(
                                                                nir_soxs_mdark_raw_ron_global_ts_chart_tab
                                                            ),
                                                        ],
                                                        align="stretch",
                                                    ),
                                                ],
                                                gap=10,
                                            ),
                                            "ORDER QCs": mo.ui.text(
                                                "No order QC data available for this recipe."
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


if __name__ == "__main__":
    app.run()
