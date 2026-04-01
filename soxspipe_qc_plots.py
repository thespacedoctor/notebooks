# /// script
# requires-python = ">=3.14"
# dependencies = []
# ///
import marimo

__generated_with = "0.22.0"
app = marimo.App(width="full", app_title="SOXS QCs", sql_output="pandas")

with app.setup:
    import marimo as mo
    import sqlalchemy
    import polars as pl
    import pandas as pd
    import numpy as np
    import altair as alt
    import polars.selectors as sc
    from sqlalchemy.sql.operators import op

    from toolkit import create_charts, get_qc_stats
    import numpy as np
    import random
    from datetime import datetime, timezone

    firstPass = [False]

    data_file = mo.notebook_dir() / "data" / "soxspipe.db"
    # Use the directory to read a file
    if data_file.exists():
        pass
    else:
        print(f"No data file found. {data_file}")

    DATABASE_URL = f"sqlite:///{data_file}"
    engine = sqlalchemy.create_engine(DATABASE_URL)

    debugLimit = 1000


@app.cell
def _():
    mo.md(r"""
    # SOXS QUALITY CONTROL
    """)
    return


@app.cell
def _():
    qcDFPandas = mo.sql(
        f"""
        -- `afc1 pos1`,`afc1 pos2`,`afc2 pos1`,`afc2 pos2`
        -- where soxspipe_recipe in ('soxs-mbias', 'soxs-mdark', 'soxs-disp-solution') 
        select `eso seq arm`, `qc_name`, `qc_value`, `qc_value_min`, `qc_value_max`, `qc_order`,  `qc_unit`, `soxspipe_recipe`, `recipe_order`, `mjd-obs`, `qc_flag`, `status` as `product status`, `qc_comment`, `file`  as 'product', `binning`, `slit`, `exptime`, `rospeed`, `nir temp k`,`vis temp c`,`absrot`, `cp temp c`, `gain`  from quality_control_plus order by `recipe_order`;
        """,
        output=False,
        engine=engine
    )
    return (qcDFPandas,)


@app.cell
def _():
    callout = mo.callout("Click and drag on the plots, or click on a legend key, to select data-points. Selected points will appear in the table below the plots.\nHold down ⌘ or ⌃ while using the mouse to pan and zoom.", kind="info")
    mo.vstack([callout], align="stretch", gap=0)
    return


@app.cell
def _(qcDFPandas):
    refreshTime = datetime.now(timezone.utc)

    ## CLEAN UP THE DATA BEFORE PROCESSING
    qcDF = pl.from_pandas(qcDFPandas)

    # REPLACE "nan" STRINGS WITH NULLS IN THE "qc_value" COLUMN
    qcDF = qcDF.with_columns(
        pl.when(pl.col("qc_value") == "nan").then(None).otherwise(pl.col("qc_value")).alias("qc_value")
    )

    # DROP ROWS WHERE "qc_value" IS NULL
    qcDF = qcDF.drop_nulls(subset=["qc_value"])

    # REPLACE ALL NULLS WITH "" FOR STRING COLUMNS
    string_cols = [c for c, dt in qcDF.schema.items() if dt == pl.Utf8]
    if string_cols:
        qcDF = qcDF.with_columns([pl.col(c).fill_null("").alias(c) for c in string_cols])

    # REPLACE NULLS IN "slit" COLUMN WITH "" IF THE VALUE IS NULL OR IN ["PINHOLE", "MULTIPINHOLE", "BLANK"]
    qcDF = qcDF.with_columns(
        pl.when(pl.col("slit").is_null() | pl.col("slit").is_in(["PINHOLE", "MULTIPINHOLE", "BLANK"]))
        .then(pl.lit(""))
        .otherwise(pl.col("slit"))
        .alias("slit")
    )

    # CAST THE RELEVANT COLUMNS TO FLOAT64 (SOME ARE STRINGS)
    for c in [
        "nir temp k",
        "vis temp c",
        "absrot",
        "cp temp c",
        "qc_value",
        "qc_value_min",
        "qc_value_max",
        "recipe_order",
    ]:
        qcDF = qcDF.with_columns(pl.col(c).cast(pl.Float64, strict=False).alias(c))
    return qcDF, refreshTime


@app.cell
def _():
    ## Build all of the data frames for the plots
    return


@app.cell
def _():
    ### Arms
    return


@app.cell
def _(qcDF):
    # BUILD ALL THE DATAFRAMES NEEDED FOR THE PLOTS (Polars-only)

    uniqueArms = qcDF.select(pl.col("eso seq arm").drop_nulls().unique().sort()).to_series().to_list()

    # CREATE A DICTIONARY TO HOLD THE DATAFRAMES FOR EACH ARM
    armDFs = {}

    for arm in uniqueArms:
        arm_str = str(arm)
        is_nir = arm_str.upper() == "NIR"

        df_arm = qcDF.filter(pl.col("eso seq arm") == arm).with_columns(pl.lit("").alias("group"))

        if not is_nir:
            group_expr = (
                pl.when(pl.col("rospeed").is_not_null())
                .then(pl.lit(" ro") + pl.col("rospeed").cast(pl.Utf8))
                .otherwise(pl.lit(""))
                + pl.when(pl.col("binning").is_not_null())
                .then(pl.lit(" bin") + pl.col("binning").cast(pl.Utf8))
                .otherwise(pl.lit(""))
                + pl.when(pl.col("slit").is_not_null() & (pl.col("slit").cast(pl.Utf8) != ""))
                .then(pl.lit(" ") + pl.col("slit").cast(pl.Utf8))
                .otherwise(pl.lit(""))
            )
        else:
            group_expr = (
                pl.when(pl.col("soxspipe_recipe") == "soxs-mdark")
                .then(pl.lit(" exp") + pl.col("exptime").cast(pl.Int64, strict=False).cast(pl.Utf8).str.zfill(4))
                .otherwise(pl.lit(""))
            )

        df_arm = (
            df_arm.with_columns(group_expr.alias("group"))
            .with_columns(
                pl.when(pl.col("qc_order") != "-1")
                .then(pl.lit("order ") + pl.col("qc_order").cast(pl.Utf8))
                .otherwise(pl.col("group"))
                .alias("group")
            )
            .sort("group")
        )
        armDFs[arm_str] = df_arm
    return armDFs, uniqueArms


@app.cell
def _():
    ### Recipes
    return


@app.cell
def _(armDFs, uniqueArms):
    # RECIPE DATAFRAMES
    arm_recipe_dfs = {
        arm: {
            recipe: armDFs[arm].filter(pl.col("soxspipe_recipe") == recipe)
            for recipe in armDFs[arm].select(pl.col("soxspipe_recipe").unique()).to_series().to_list()
        }
        for arm in uniqueArms
    }
    return (arm_recipe_dfs,)


@app.cell
def _():
    ### RECIPE-GLOBAL
    return


@app.cell
def _(arm_recipe_dfs, uniqueArms):
    arm_recipe_global_dfs = {
        arm: {recipe: arm_recipe_dfs[arm][recipe].filter(pl.col("qc_order") == "-1") for recipe in arm_recipe_dfs[arm]}
        for arm in uniqueArms
    }
    return (arm_recipe_global_dfs,)


@app.cell
def _():
    ### RECIPE-ORDER
    return


@app.cell
def _(arm_recipe_dfs):
    arm_recipe_order_dfs = {
        arm: {recipe: recipe_df.filter(pl.col("qc_order") != "-1") for recipe, recipe_df in recipe_dfs.items()}
        for arm, recipe_dfs in arm_recipe_dfs.items()
    }
    return (arm_recipe_order_dfs,)


@app.cell
def _():
    ### QCs GLOBAL
    return


@app.cell
def _(arm_recipe_global_dfs):
    # SPLIT BY QC_NAME (Polars-only, reusable)
    def split_by_qc_name(
        arm_recipe_dfs: dict,
        debug_limit: int,
    ):
        return {
            arm: {
                recipe: {
                    qc_name: recipe_df.filter(pl.col("qc_name") == qc_name)
                    for qc_name in (
                        recipe_df.select(pl.col("qc_name").drop_nulls().unique().sort())
                        .to_series()
                        .head(debug_limit)
                        .to_list()
                    )
                }
                for recipe, recipe_df in recipe_map.items()
            }
            for arm, recipe_map in arm_recipe_dfs.items()
        }

    arm_recipe_global_qc_dfs = split_by_qc_name(arm_recipe_global_dfs, debugLimit)
    return arm_recipe_global_qc_dfs, split_by_qc_name


@app.cell
def _():
    ### QCs ORDERS
    return


@app.cell
def _(arm_recipe_order_dfs, split_by_qc_name):
    # QCs ORDERS (Polars-only, reusable)
    arm_recipe_order_qc_dfs = split_by_qc_name(arm_recipe_order_dfs, debugLimit)
    return (arm_recipe_order_qc_dfs,)


@app.cell
def _():
    ## Add all dataframes to the global namespace
    return


@app.cell
def _(arm_recipe_global_qc_dfs):
    def _():
        for arm, armDFList in arm_recipe_global_qc_dfs.items():
            for recipe, recipeDFList in armDFList.items():
                globals()[f"{arm}_{recipe}_global_dataframe_list"] = recipeDFList
                for qcName, qcNameDF in recipeDFList.items():
                    globals()[f"{arm}_{recipe}_{qcName}_global_dataframe"] = qcNameDF

    _()
    return


@app.cell
def _(arm_recipe_order_qc_dfs):
    def _():
        for arm, armDFList in arm_recipe_order_qc_dfs.items():
            for recipe, recipeDFList in armDFList.items():
                globals()[f"{arm}_{recipe}_order_dataframe_list"] = recipeDFList
                for qcName, qcNameDF in recipeDFList.items():
                    globals()[f"{arm}_{recipe}_{qcName}_order_dataframe"] = qcNameDF

    _()
    return


@app.cell
def _():
    ## Add all charts to the global namespace
    return


@app.function
def all_charts_to_global_namespace(allDFs, level):
    # print("all_charts_to_global_namespace")
    registryItems = {}
    for arm, armDFList in allDFs.items():
        for recipe, recipeDFList in armDFList.items():
            for qcName, _ in recipeDFList.items():
                qcNameDF = globals()[f"{arm}_{recipe}_{qcName}_{level}_dataframe"]
                nameTS = f"{arm}_{recipe}_{qcName}_{level}_ts_chart".lower().replace(" ", "_").replace("-", "_")
                nameScat = nameTS.replace("_ts_chart", "_scat_chart")
                nameTS2 = nameTS.replace("_ts_chart", "_ts2_chart")

                skip = False

                if f"{nameTS}" not in globals():
                    globals()[f"{nameTS}_stats"], median, std, minn, maxx = get_qc_stats(qcNameDF)

                    (
                        globals()[nameTS],
                        globals()[nameScat],
                        globals()[nameTS2],
                        globals()[f"{nameTS}_antiqc"],
                    ) = create_charts(
                        qcNameDF,
                        recipeDF=recipeDFList,
                        median=median,
                        std=std,
                        minn=minn,
                        maxx=maxx,
                    )
                    if globals()[nameTS] is not None:
                        dataTable = globals()[nameTS].data
                    else:
                        skip = True

                # ALL NONES RETURNED - 'OPPOSITE' CHART CREATED
                elif globals()[nameTS] is None:
                    skip = True
                else:
                    dataTable = globals()[f"{nameTS}_tab"]

                if not skip and globals()[nameScat] is not None:
                    prints = f"""
if "{nameTS}" in globals() and ((len({nameTS}.value) and not {nameTS}.value.equals({nameTS}_tab)) or (len({nameScat}.value) and not {nameScat}.value.equals({nameTS}_tab)) or (len({nameTS2}.value) and not {nameTS2}.value.equals({nameTS}_tab))):
    update_uuid = "{nameTS}"
                    """
                elif not skip:
                    prints = f"""
if "{nameTS}" in globals() and len({nameTS}.value) and not {nameTS}.value.equals({nameTS}_tab):
    update_uuid = "{nameTS}"
                    """

                if not skip:
                    registryItem = {
                        "uuid": nameTS,
                        "arm": arm,
                        "recipe": recipe,
                        "qcName": qcName,
                        "level": level,
                        "title": qcName + " (time-series)",
                        "charts": [nameTS, nameScat, nameTS2],
                        "tables": [f"{nameTS}_stats", f"{nameTS}_tab"],
                        "prints": prints,
                        "update": 1,
                        "qcBlock": f"{nameTS}_qcblock",
                        "recipe_order": (
                            qcNameDF.select(pl.col("recipe_order")).item(0, 0)
                            if "recipe_order" in qcNameDF.columns
                            else None
                        ),
                    }

                    comment = (
                        qcNameDF.select(pl.col("qc_comment")).item(0, 0) if "qc_comment" in qcNameDF.columns else ""
                    )

                    antiQc = globals()[f"{nameTS}_antiqc"]

                    if antiQc:
                        title = f"{qcName} + {antiQc['name']} (time-series)"
                        comment += f" &  {antiQc['comment']}"
                    else:
                        title = qcName + " (time-series)"

                    registryItem["title"] = title
                    registryItem["desc"] = comment
                    registryItems[nameTS] = registryItem

                extraPlots = {}
                if qcName  in ("MASTER RON", "RAW RON","HOTPIX FRAC","MDARK MEDIAN","DETLINES FRAC", "FWHM PIN MEDIAN", "FWHM PIN SD", "R PIN MEDIAN", "R PIN SD", "X DIFF MEDIAN", "X DIFF SD", "Y DIFF MEDIAN", "Y DIFF SD","XY DIFF MEDIAN", "XY DIFF SD", "ORDEXP90", "COLDPIX FRAC","GOODLINES FRAC", "BADPIX FRAC", "EFF MEDIAN", "INNER ORDER PIX SUM", "SAMPLES CLIP FRAC", "SNR MEDIAN"):
                    if arm == "VIS":
                        allExtras = ["vis temp c", "cp temp c"]
                    if arm == "NIR":
                        allExtras = ["nir temp k", "cp temp c"]
                    for ii, ep in enumerate(allExtras):
                        nameEP = nameTS.replace("_ts_chart", f"_extra_chart{ii:02d}")
                        if f"{nameEP}" not in globals():
                            (
                                globals()[nameEP],
                                _,
                                _,
                                _,
                            ) = create_charts(
                                qcNameDF,
                                recipeDF=recipeDFList,
                                median=median,
                                std=std,
                                minn=minn,
                                maxx=maxx,
                                xaxis=ep,
                            )
                            if globals()[nameEP] is not None:
                                dataTable = globals()[nameEP].data
                                extraPlots[nameEP] = globals()[nameEP]
                            else:
                                continue
                        # ALL NONES RETURNED - 'OPPOSITE' CHART CREATED
                        elif globals()[nameEP] is None:
                            continue
                        else:
                            dataTable = globals()[nameEP].data
                            extraPlots[nameEP] = globals()[nameEP]

                if len(extraPlots):
                    uuid = nameEP[:-2]
                    one = list(extraPlots.keys())[0]
                    two = list(extraPlots.keys())[1]
                    prints = f"""
if "{one}" in globals() and ((len({one}.value) and not {one}.value.equals({uuid}_tab)) or (len({two}.value) and not {two}.value.equals({uuid}_tab))):
    update_uuid = "{uuid}"
                    """

                    comment = (
                        qcNameDF.select(pl.col("qc_comment")).item(0, 0) if "qc_comment" in qcNameDF.columns else ""
                    )


                    registryItem = {
                        "uuid": uuid,
                        "arm": arm,
                        "recipe": recipe,
                        "qcName": qcName,
                        "level": level,
                        "title": qcName + " (temperatures)",
                        "charts": [one, two],
                        "tables": [f"{nameTS}_stats", f"{nameEP}_tab"],
                        "prints": prints,
                        "desc": comment,
                        "update": 1,
                        "qcBlock": f"{nameEP}_qcblock",
                        "recipe_order": (
                            qcNameDF.select(pl.col("recipe_order")).item(0, 0)
                            if "recipe_order" in qcNameDF.columns
                            else None
                        ),
                    }
                    registryItems[uuid] = registryItem

    return registryItems


@app.cell
def _(arm_recipe_global_qc_dfs, arm_recipe_order_qc_dfs):
    tmp = all_charts_to_global_namespace(arm_recipe_global_qc_dfs, "global")
    tmp2 = all_charts_to_global_namespace(arm_recipe_order_qc_dfs, "order")
    return


@app.function
def all_chart_tables_to_global_namespace(allDFs, level):
    # print("all_chart_tables_to_global_namespace")
    for arm, armDFList in allDFs.items():
        for recipe, recipeDFList in armDFList.items():
            for qcName, _ in recipeDFList.items():
                nameTS = f"{arm}_{recipe}_{qcName}_{level}_ts_chart".lower().replace(" ", "_").replace("-", "_")
                nameScat = nameTS.replace("_ts_chart", "_scat_chart")
                nameTS2 = nameTS.replace("_ts_chart", "_ts2_chart")
                explot = nameTS.replace("_ts_chart", "_extra_chart")
                explot1 = explot + "00"
                explot2 = explot + "01"

                # ALL NONES RETURNED - 'OPPOSITE' CHART CREATED
                if globals()[nameTS] is None:
                    continue

                if len(globals()[nameTS].value):
                    globals()[f"{nameTS}_tab"] = globals()[nameTS].value
                elif globals()[nameScat] is not None and len(globals()[nameScat].value):
                    globals()[f"{nameTS}_tab"] = globals()[nameScat].value
                elif globals()[nameTS2] is not None and len(globals()[nameTS2].value):
                    globals()[f"{nameTS}_tab"] = globals()[nameTS2].value
                else:
                    globals()[f"{nameTS}_tab"] = globals()[nameTS].data

                if explot1 not in globals() or globals()[explot1] is None:
                    continue
                if len(globals()[explot1].value):
                    globals()[f"{explot}_tab"] = globals()[explot1].value
                elif len(globals()[explot2].value):
                    globals()[f"{explot}_tab"] = globals()[explot2].value
                else:
                    globals()[f"{explot}_tab"] = globals()[nameTS].data
    return


@app.cell
def _(arm_recipe_global_qc_dfs, arm_recipe_order_qc_dfs):
    all_chart_tables_to_global_namespace(arm_recipe_global_qc_dfs, "global")
    all_chart_tables_to_global_namespace(arm_recipe_order_qc_dfs, "order")
    return


@app.cell
def _(arm_recipe_global_qc_dfs, arm_recipe_order_qc_dfs):
    registryItems1 = all_charts_to_global_namespace(arm_recipe_global_qc_dfs, "global")
    registryItems2 = all_charts_to_global_namespace(arm_recipe_order_qc_dfs, "order")
    registryItems = {**registryItems1, **registryItems2}
    return (registryItems,)


@app.cell
def _(registryItems):
    tmpDF = pl.DataFrame(
        list(registryItems.values()),
    )

    extraPrints = ("").join(tmpDF["prints"].to_list())
    buildCommand = """
    timeDiff = (datetime.now(timezone.utc) - refreshTime).total_seconds()

    reload = False
    if update_uuid or timeDiff < 300:
        # print(timeDiff)
        globals()["qc_registry"] = globals()["qc_registry"].with_columns(
            pl.when(pl.col("uuid") == update_uuid)
            .then(random.randint(1, 100000))
            .otherwise(pl.col("update"))
            .alias("update")
        )
        reload = True

    mo.hstack(
        [build_arm_tabs(qc_registry, reload=reload)],
        justify="center",
        align="stretch",
        widths=[1],
    )
    """
    # mo.ui.text_area("update_uuid = False\n\n" + extraPrints + buildCommand)
    return


@app.cell
def _(registryItems):
    qc_registry = pl.DataFrame(
        list(registryItems.values()),
    )
    return (qc_registry,)


@app.cell
def _():
    return


@app.function
def qc_block(row):
    # print(
    #     f"            qc_block {row.uuid}",
    #     datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-4],
    # )

    # Precompute values

    if "extra_chart" in row.uuid:
        nameEC = row.uuid
        nameEC00 = nameEC + "00"
        nameEC01 = nameEC + "01"
        nameEC00_value = globals().get(nameEC00)
        nameEC01_value = globals().get(nameEC01)
        currentValue = globals().get(f"{nameEC}_tab")
        if nameEC00_value is not None and len(nameEC00_value.value) and not nameEC00_value.value.equals(currentValue):
            globals()[f"{nameEC}_tab"] = nameEC00_value.value
        elif nameEC01_value is not None and len(nameEC01_value.value) and not nameEC01_value.value.equals(currentValue):
            globals()[f"{nameEC}_tab"] = nameEC01_value.value
        else:
            globals()[f"{nameEC}_tab"] = nameEC00_value.data
        row.tables = [globals()[row.tables[0]], globals()[f"{nameEC}_tab"]]
    else:
        nameTS = row.uuid
        nameScat = f"{nameTS.replace('_ts_chart', '_scat_chart')}"
        nameTS2 = f"{nameTS.replace('_ts_chart', '_ts2_chart')}"
        nameTS_value = globals().get(nameTS)
        nameScat_value = globals().get(nameScat)
        nameTS2_value = globals().get(nameTS2)
        currentValue = globals().get(f"{nameTS}_tab")
        if nameTS_value is not None and len(nameTS_value.value) and not nameTS_value.value.equals(currentValue):
            globals()[f"{nameTS}_tab"] = nameTS_value.value
        elif nameScat_value is not None and len(nameScat_value.value) and not nameScat_value.value.equals(currentValue):
            globals()[f"{nameTS}_tab"] = nameScat_value.value
        elif nameTS2_value is not None and len(nameTS2_value.value) and not nameTS2_value.value.equals(currentValue):
            globals()[f"{nameTS}_tab"] = nameTS2_value.value
        else:
            globals()[f"{nameTS}_tab"] = nameTS_value.data

        col2 = globals()[f"{nameTS}_tab"].columns
        col2 = [c for c in col2 if c not in ("recipe_order", "group")]

        row.tables = [globals()[row.tables[0]], globals()[f"{nameTS}_tab"][col2]]

    # Update row tables

    row.update = 0

    # Precompute widths
    if len(row.charts) == 1:
        widths = [1]
    elif len(row.charts) == 2:
        widths = [1, 1]
    else:
        widths = [3, 2, 3]

    # Optimise vstack and hstack
    valid_charts = [globals()[c] for c in row.charts if globals().get(c) is not None]
    chart_stacks = [mo.vstack([chart]) for chart in valid_charts]

    mdBlock = mo.md(
        f"""
/// details | {row.title}
    type: info

    {row.desc}
///
"""
    )

    chartBlock = mo.hstack(chart_stacks, widths=widths)
    tableBlock = [
        mo.ui.table(t.with_columns((sc.by_dtype(pl.Float32) | sc.by_dtype(pl.Float64)).round(3)), selection=None)
        for t in row.tables
    ]
    globals()[f"{row.uuid}_qcblock"] = mo.vstack([mdBlock, chartBlock] + tableBlock, align="stretch")
    row.qcBlock = f"{row.uuid}_qcblock"

    return row


@app.function
def build_qc_section(df):
    # print(
    #     "        build_qc_section",
    #     datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-4],
    # )

    # FILTER BY UPDATE COLUMN - use polars filtering
    to_update_df = df.filter(pl.col("update") != 0)
    if len(to_update_df) == 0:
        qcBlocks = df.sort("qcName")["qcBlock"].to_list()
        # print("        NO QC BLOCKS TO UPDATE")
    else:
        from types import SimpleNamespace

        # Process only rows that need updating
        updated_rows = [vars(qc_block(SimpleNamespace(**row))) for row in to_update_df.iter_rows(named=True)]

        # Update the dataframe with new qcBlocks and reset update flag
        update_indices = to_update_df.with_row_index("__idx__")["__idx__"].to_list()

        # Reconstruct the dataframe with updates
        for i, row in zip(update_indices, updated_rows):
            # print("        uuid to update:", row["uuid"])
            df = df.with_columns(
                pl.when(pl.col("uuid") == row["uuid"])
                .then(pl.lit(row["qcBlock"], allow_object=True))
                .otherwise(pl.col("qcBlock"))
                .alias("qcBlock")
            )
            globals()["qc_registry"] = (
                globals()["qc_registry"]
                .with_columns(
                    pl.when(pl.col("uuid") == row["uuid"])
                    .then(pl.lit(row["qcBlock"], allow_object=True))
                    .otherwise(pl.col("qcBlock"))
                    .alias("qcBlock")
                )
                .with_columns(
                    pl.when(pl.col("uuid") == row["uuid"]).then(pl.lit(0)).otherwise(pl.col("update")).alias("update")
                )
            )

        qcBlocks = df.sort("qcName")["qcBlock"].to_list()

    qcBlocks = [globals()[qc] for qc in qcBlocks]

    # df[df["update"] != 0]["update"] = 0
    return mo.vstack(
        qcBlocks,
        gap=10,
    )


@app.function
def build_recipe_tabs(df, arm):
    # print(
    #     "    build_recipe_tabs",
    #     datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-4],
    # )

    tabs = {}

    for recipe, rdf in df.sort("recipe_order").group_by("recipe", maintain_order=True):

        level_tabs = {}
        to_update_df = rdf.filter(pl.col("update") != 0)
        if len(to_update_df) != 0:
            for level, ldf in rdf.sort("level").group_by("level"):
                to_update_df = ldf.filter(pl.col("update") != 0)
                if len(to_update_df) != 0:
                    globals()[f"{arm}_{recipe}_{level}_tab"] = build_qc_section(ldf)
                level_tabs[f"{level[0]} QCs"] = globals()[f"{arm}_{recipe}_{level}_tab"]
            globals()[f"{arm}_{recipe}_tab"] = mo.ui.tabs(level_tabs, lazy=False)

        tabs[recipe[0]] = globals()[f"{arm}_{recipe}_tab"]

    return mo.ui.tabs(tabs, lazy=False)


@app.function
def build_arm_tabs(df, reload):
    mo.stop(not reload, "No updates needed, skipping build_arm_tabs")
    # print(
    #     "build_arm_tabs",
    #     datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-4],
    # )

    tabs = {}
    for arm, idf in df.sort(["arm", "recipe_order"], descending=[True, False]).group_by("arm"):
        # FILTER BY UPDATE COLUMN - use polars filtering
        to_update_df = idf.filter(pl.col("update") != 0)
        if len(to_update_df) != 0:
            globals()[f"{arm}_tab"] = build_recipe_tabs(idf, arm)
        tabs[arm[0]] = globals()[f"{arm}_tab"]

    return mo.ui.tabs(tabs, lazy=False)


@app.cell
def _(
    nir_soxs_disp_solution_cpath_temp_global_ts_chart,
    nir_soxs_disp_solution_cpath_temp_global_ts_chart_tab,
    nir_soxs_disp_solution_detector_temp_global_ts_chart,
    nir_soxs_disp_solution_detector_temp_global_ts_chart_tab,
    nir_soxs_disp_solution_detlines_frac_global_extra_chart00,
    nir_soxs_disp_solution_detlines_frac_global_extra_chart01,
    nir_soxs_disp_solution_detlines_frac_global_extra_chart_tab,
    nir_soxs_disp_solution_detlines_frac_global_ts_chart,
    nir_soxs_disp_solution_detlines_frac_global_ts_chart_tab,
    nir_soxs_disp_solution_fwhm_pin_median_global_extra_chart00,
    nir_soxs_disp_solution_fwhm_pin_median_global_extra_chart01,
    nir_soxs_disp_solution_fwhm_pin_median_global_extra_chart_tab,
    nir_soxs_disp_solution_fwhm_pin_median_global_scat_chart,
    nir_soxs_disp_solution_fwhm_pin_median_global_ts2_chart,
    nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart,
    nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab,
    nir_soxs_disp_solution_fwhm_pin_median_order_extra_chart00,
    nir_soxs_disp_solution_fwhm_pin_median_order_extra_chart01,
    nir_soxs_disp_solution_fwhm_pin_median_order_extra_chart_tab,
    nir_soxs_disp_solution_fwhm_pin_median_order_scat_chart,
    nir_soxs_disp_solution_fwhm_pin_median_order_ts2_chart,
    nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart,
    nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab,
    nir_soxs_disp_solution_fwhm_pin_sd_global_extra_chart00,
    nir_soxs_disp_solution_fwhm_pin_sd_global_extra_chart01,
    nir_soxs_disp_solution_fwhm_pin_sd_global_extra_chart_tab,
    nir_soxs_disp_solution_fwhm_pin_sd_order_extra_chart00,
    nir_soxs_disp_solution_fwhm_pin_sd_order_extra_chart01,
    nir_soxs_disp_solution_fwhm_pin_sd_order_extra_chart_tab,
    nir_soxs_disp_solution_r_pin_median_global_extra_chart00,
    nir_soxs_disp_solution_r_pin_median_global_extra_chart01,
    nir_soxs_disp_solution_r_pin_median_global_extra_chart_tab,
    nir_soxs_disp_solution_r_pin_median_global_scat_chart,
    nir_soxs_disp_solution_r_pin_median_global_ts2_chart,
    nir_soxs_disp_solution_r_pin_median_global_ts_chart,
    nir_soxs_disp_solution_r_pin_median_global_ts_chart_tab,
    nir_soxs_disp_solution_r_pin_median_order_extra_chart00,
    nir_soxs_disp_solution_r_pin_median_order_extra_chart01,
    nir_soxs_disp_solution_r_pin_median_order_extra_chart_tab,
    nir_soxs_disp_solution_r_pin_median_order_scat_chart,
    nir_soxs_disp_solution_r_pin_median_order_ts2_chart,
    nir_soxs_disp_solution_r_pin_median_order_ts_chart,
    nir_soxs_disp_solution_r_pin_median_order_ts_chart_tab,
    nir_soxs_disp_solution_r_pin_sd_global_extra_chart00,
    nir_soxs_disp_solution_r_pin_sd_global_extra_chart01,
    nir_soxs_disp_solution_r_pin_sd_global_extra_chart_tab,
    nir_soxs_disp_solution_r_pin_sd_order_extra_chart00,
    nir_soxs_disp_solution_r_pin_sd_order_extra_chart01,
    nir_soxs_disp_solution_r_pin_sd_order_extra_chart_tab,
    nir_soxs_disp_solution_x_diff_median_global_extra_chart00,
    nir_soxs_disp_solution_x_diff_median_global_extra_chart01,
    nir_soxs_disp_solution_x_diff_median_global_extra_chart_tab,
    nir_soxs_disp_solution_x_diff_median_global_scat_chart,
    nir_soxs_disp_solution_x_diff_median_global_ts2_chart,
    nir_soxs_disp_solution_x_diff_median_global_ts_chart,
    nir_soxs_disp_solution_x_diff_median_global_ts_chart_tab,
    nir_soxs_disp_solution_x_diff_median_order_extra_chart00,
    nir_soxs_disp_solution_x_diff_median_order_extra_chart01,
    nir_soxs_disp_solution_x_diff_median_order_extra_chart_tab,
    nir_soxs_disp_solution_x_diff_median_order_scat_chart,
    nir_soxs_disp_solution_x_diff_median_order_ts2_chart,
    nir_soxs_disp_solution_x_diff_median_order_ts_chart,
    nir_soxs_disp_solution_x_diff_median_order_ts_chart_tab,
    nir_soxs_disp_solution_x_diff_sd_global_extra_chart00,
    nir_soxs_disp_solution_x_diff_sd_global_extra_chart01,
    nir_soxs_disp_solution_x_diff_sd_global_extra_chart_tab,
    nir_soxs_disp_solution_x_diff_sd_global_scat_chart,
    nir_soxs_disp_solution_x_diff_sd_global_ts2_chart,
    nir_soxs_disp_solution_x_diff_sd_global_ts_chart,
    nir_soxs_disp_solution_x_diff_sd_global_ts_chart_tab,
    nir_soxs_disp_solution_x_diff_sd_order_extra_chart00,
    nir_soxs_disp_solution_x_diff_sd_order_extra_chart01,
    nir_soxs_disp_solution_x_diff_sd_order_extra_chart_tab,
    nir_soxs_disp_solution_x_diff_sd_order_scat_chart,
    nir_soxs_disp_solution_x_diff_sd_order_ts2_chart,
    nir_soxs_disp_solution_x_diff_sd_order_ts_chart,
    nir_soxs_disp_solution_x_diff_sd_order_ts_chart_tab,
    nir_soxs_disp_solution_x_res_median_global_scat_chart,
    nir_soxs_disp_solution_x_res_median_global_ts2_chart,
    nir_soxs_disp_solution_x_res_median_global_ts_chart,
    nir_soxs_disp_solution_x_res_median_global_ts_chart_tab,
    nir_soxs_disp_solution_x_res_median_order_scat_chart,
    nir_soxs_disp_solution_x_res_median_order_ts2_chart,
    nir_soxs_disp_solution_x_res_median_order_ts_chart,
    nir_soxs_disp_solution_x_res_median_order_ts_chart_tab,
    nir_soxs_disp_solution_x_res_sd_global_scat_chart,
    nir_soxs_disp_solution_x_res_sd_global_ts2_chart,
    nir_soxs_disp_solution_x_res_sd_global_ts_chart,
    nir_soxs_disp_solution_x_res_sd_global_ts_chart_tab,
    nir_soxs_disp_solution_x_res_sd_order_scat_chart,
    nir_soxs_disp_solution_x_res_sd_order_ts2_chart,
    nir_soxs_disp_solution_x_res_sd_order_ts_chart,
    nir_soxs_disp_solution_x_res_sd_order_ts_chart_tab,
    nir_soxs_disp_solution_xy_diff_median_global_extra_chart00,
    nir_soxs_disp_solution_xy_diff_median_global_extra_chart01,
    nir_soxs_disp_solution_xy_diff_median_global_extra_chart_tab,
    nir_soxs_disp_solution_xy_diff_median_global_scat_chart,
    nir_soxs_disp_solution_xy_diff_median_global_ts2_chart,
    nir_soxs_disp_solution_xy_diff_median_global_ts_chart,
    nir_soxs_disp_solution_xy_diff_median_global_ts_chart_tab,
    nir_soxs_disp_solution_xy_diff_median_order_extra_chart00,
    nir_soxs_disp_solution_xy_diff_median_order_extra_chart01,
    nir_soxs_disp_solution_xy_diff_median_order_extra_chart_tab,
    nir_soxs_disp_solution_xy_diff_median_order_scat_chart,
    nir_soxs_disp_solution_xy_diff_median_order_ts2_chart,
    nir_soxs_disp_solution_xy_diff_median_order_ts_chart,
    nir_soxs_disp_solution_xy_diff_median_order_ts_chart_tab,
    nir_soxs_disp_solution_xy_diff_sd_global_extra_chart00,
    nir_soxs_disp_solution_xy_diff_sd_global_extra_chart01,
    nir_soxs_disp_solution_xy_diff_sd_global_extra_chart_tab,
    nir_soxs_disp_solution_xy_diff_sd_order_extra_chart00,
    nir_soxs_disp_solution_xy_diff_sd_order_extra_chart01,
    nir_soxs_disp_solution_xy_diff_sd_order_extra_chart_tab,
    nir_soxs_disp_solution_xy_res_median_global_scat_chart,
    nir_soxs_disp_solution_xy_res_median_global_ts2_chart,
    nir_soxs_disp_solution_xy_res_median_global_ts_chart,
    nir_soxs_disp_solution_xy_res_median_global_ts_chart_tab,
    nir_soxs_disp_solution_xy_res_median_order_scat_chart,
    nir_soxs_disp_solution_xy_res_median_order_ts2_chart,
    nir_soxs_disp_solution_xy_res_median_order_ts_chart,
    nir_soxs_disp_solution_xy_res_median_order_ts_chart_tab,
    nir_soxs_disp_solution_y_diff_median_global_extra_chart00,
    nir_soxs_disp_solution_y_diff_median_global_extra_chart01,
    nir_soxs_disp_solution_y_diff_median_global_extra_chart_tab,
    nir_soxs_disp_solution_y_diff_median_order_extra_chart00,
    nir_soxs_disp_solution_y_diff_median_order_extra_chart01,
    nir_soxs_disp_solution_y_diff_median_order_extra_chart_tab,
    nir_soxs_disp_solution_y_diff_sd_global_extra_chart00,
    nir_soxs_disp_solution_y_diff_sd_global_extra_chart01,
    nir_soxs_disp_solution_y_diff_sd_global_extra_chart_tab,
    nir_soxs_disp_solution_y_diff_sd_order_extra_chart00,
    nir_soxs_disp_solution_y_diff_sd_order_extra_chart01,
    nir_soxs_disp_solution_y_diff_sd_order_extra_chart_tab,
    nir_soxs_mdark_cpath_temp_global_ts_chart,
    nir_soxs_mdark_cpath_temp_global_ts_chart_tab,
    nir_soxs_mdark_detector_temp_global_ts_chart,
    nir_soxs_mdark_detector_temp_global_ts_chart_tab,
    nir_soxs_mdark_hotpix_frac_global_extra_chart00,
    nir_soxs_mdark_hotpix_frac_global_extra_chart01,
    nir_soxs_mdark_hotpix_frac_global_extra_chart_tab,
    nir_soxs_mdark_hotpix_frac_global_ts_chart,
    nir_soxs_mdark_hotpix_frac_global_ts_chart_tab,
    nir_soxs_mdark_mdark_median_global_extra_chart00,
    nir_soxs_mdark_mdark_median_global_extra_chart01,
    nir_soxs_mdark_mdark_median_global_extra_chart_tab,
    nir_soxs_mdark_mdark_median_global_ts_chart,
    nir_soxs_mdark_mdark_median_global_ts_chart_tab,
    nir_soxs_mdark_raw_ron_global_extra_chart00,
    nir_soxs_mdark_raw_ron_global_extra_chart01,
    nir_soxs_mdark_raw_ron_global_extra_chart_tab,
    nir_soxs_mdark_raw_ron_global_ts_chart,
    nir_soxs_mdark_raw_ron_global_ts_chart_tab,
    nir_soxs_mflat_coldpix_frac_global_ts_chart,
    nir_soxs_mflat_coldpix_frac_global_ts_chart_tab,
    nir_soxs_mflat_cpath_temp_global_ts_chart,
    nir_soxs_mflat_cpath_temp_global_ts_chart_tab,
    nir_soxs_mflat_detector_temp_global_ts_chart,
    nir_soxs_mflat_detector_temp_global_ts_chart_tab,
    nir_soxs_mflat_inner_order_pix_mean_global_ts_chart,
    nir_soxs_mflat_inner_order_pix_mean_global_ts_chart_tab,
    nir_soxs_mflat_n_low_sens_global_ts_chart,
    nir_soxs_mflat_n_low_sens_global_ts_chart_tab,
    nir_soxs_mflat_ordexp10_global_ts_chart,
    nir_soxs_mflat_ordexp10_global_ts_chart_tab,
    nir_soxs_mflat_ordexp50_global_ts_chart,
    nir_soxs_mflat_ordexp50_global_ts_chart_tab,
    nir_soxs_mflat_ordexp90_global_ts_chart,
    nir_soxs_mflat_ordexp90_global_ts_chart_tab,
    nir_soxs_mflat_x_res_sd_global_ts_chart,
    nir_soxs_mflat_x_res_sd_global_ts_chart_tab,
    nir_soxs_nod_badpix_frac_global_ts_chart,
    nir_soxs_nod_badpix_frac_global_ts_chart_tab,
    nir_soxs_nod_cpath_temp_global_ts_chart,
    nir_soxs_nod_cpath_temp_global_ts_chart_tab,
    nir_soxs_nod_detector_temp_global_ts_chart,
    nir_soxs_nod_detector_temp_global_ts_chart_tab,
    nir_soxs_nod_inner_order_pix_mean_global_ts_chart,
    nir_soxs_nod_inner_order_pix_mean_global_ts_chart_tab,
    nir_soxs_nod_n_orders_global_ts_chart,
    nir_soxs_nod_n_orders_global_ts_chart_tab,
    nir_soxs_nod_samples_clip_frac_global_ts_chart,
    nir_soxs_nod_samples_clip_frac_global_ts_chart_tab,
    nir_soxs_nod_samples_det_frac_global_ts_chart,
    nir_soxs_nod_samples_det_frac_global_ts_chart_tab,
    nir_soxs_nod_snr_median_global_ts_chart,
    nir_soxs_nod_snr_median_global_ts_chart_tab,
    nir_soxs_nod_snr_median_order_ts_chart,
    nir_soxs_nod_snr_median_order_ts_chart_tab,
    nir_soxs_nod_std_badpix_frac_global_ts_chart,
    nir_soxs_nod_std_badpix_frac_global_ts_chart_tab,
    nir_soxs_nod_std_cpath_temp_global_ts_chart,
    nir_soxs_nod_std_cpath_temp_global_ts_chart_tab,
    nir_soxs_nod_std_detector_temp_global_ts_chart,
    nir_soxs_nod_std_detector_temp_global_ts_chart_tab,
    nir_soxs_nod_std_eff_median_global_ts_chart,
    nir_soxs_nod_std_eff_median_global_ts_chart_tab,
    nir_soxs_nod_std_eff_median_order_ts_chart,
    nir_soxs_nod_std_eff_median_order_ts_chart_tab,
    nir_soxs_nod_std_inner_order_pix_mean_global_ts_chart,
    nir_soxs_nod_std_inner_order_pix_mean_global_ts_chart_tab,
    nir_soxs_nod_std_n_orders_global_ts_chart,
    nir_soxs_nod_std_n_orders_global_ts_chart_tab,
    nir_soxs_nod_std_samples_clip_frac_global_ts_chart,
    nir_soxs_nod_std_samples_clip_frac_global_ts_chart_tab,
    nir_soxs_nod_std_samples_det_frac_global_ts_chart,
    nir_soxs_nod_std_samples_det_frac_global_ts_chart_tab,
    nir_soxs_nod_std_snr_median_global_ts_chart,
    nir_soxs_nod_std_snr_median_global_ts_chart_tab,
    nir_soxs_nod_std_snr_median_order_ts_chart,
    nir_soxs_nod_std_snr_median_order_ts_chart_tab,
    nir_soxs_nod_std_y_res_median_global_ts_chart,
    nir_soxs_nod_std_y_res_median_global_ts_chart_tab,
    nir_soxs_nod_std_y_res_sd_global_ts_chart,
    nir_soxs_nod_std_y_res_sd_global_ts_chart_tab,
    nir_soxs_nod_y_res_median_global_ts_chart,
    nir_soxs_nod_y_res_median_global_ts_chart_tab,
    nir_soxs_nod_y_res_sd_global_ts_chart,
    nir_soxs_nod_y_res_sd_global_ts_chart_tab,
    nir_soxs_order_centres_cpath_temp_global_ts_chart,
    nir_soxs_order_centres_cpath_temp_global_ts_chart_tab,
    nir_soxs_order_centres_detector_temp_global_ts_chart,
    nir_soxs_order_centres_detector_temp_global_ts_chart_tab,
    nir_soxs_order_centres_n_orders_global_ts_chart,
    nir_soxs_order_centres_n_orders_global_ts_chart_tab,
    nir_soxs_order_centres_samples_det_frac_global_ts_chart,
    nir_soxs_order_centres_samples_det_frac_global_ts_chart_tab,
    nir_soxs_order_centres_y_res_sd_global_ts_chart,
    nir_soxs_order_centres_y_res_sd_global_ts_chart_tab,
    nir_soxs_spat_solution_cpath_temp_global_ts_chart,
    nir_soxs_spat_solution_cpath_temp_global_ts_chart_tab,
    nir_soxs_spat_solution_detector_temp_global_ts_chart,
    nir_soxs_spat_solution_detector_temp_global_ts_chart_tab,
    nir_soxs_spat_solution_detlines_frac_global_extra_chart00,
    nir_soxs_spat_solution_detlines_frac_global_extra_chart01,
    nir_soxs_spat_solution_detlines_frac_global_extra_chart_tab,
    nir_soxs_spat_solution_detlines_frac_global_ts_chart,
    nir_soxs_spat_solution_detlines_frac_global_ts_chart_tab,
    nir_soxs_spat_solution_fwhm_pin_median_global_extra_chart00,
    nir_soxs_spat_solution_fwhm_pin_median_global_extra_chart01,
    nir_soxs_spat_solution_fwhm_pin_median_global_extra_chart_tab,
    nir_soxs_spat_solution_fwhm_pin_median_global_scat_chart,
    nir_soxs_spat_solution_fwhm_pin_median_global_ts2_chart,
    nir_soxs_spat_solution_fwhm_pin_median_global_ts_chart,
    nir_soxs_spat_solution_fwhm_pin_median_global_ts_chart_tab,
    nir_soxs_spat_solution_fwhm_pin_median_order_extra_chart00,
    nir_soxs_spat_solution_fwhm_pin_median_order_extra_chart01,
    nir_soxs_spat_solution_fwhm_pin_median_order_extra_chart_tab,
    nir_soxs_spat_solution_fwhm_pin_median_order_scat_chart,
    nir_soxs_spat_solution_fwhm_pin_median_order_ts2_chart,
    nir_soxs_spat_solution_fwhm_pin_median_order_ts_chart,
    nir_soxs_spat_solution_fwhm_pin_median_order_ts_chart_tab,
    nir_soxs_spat_solution_fwhm_pin_sd_global_extra_chart00,
    nir_soxs_spat_solution_fwhm_pin_sd_global_extra_chart01,
    nir_soxs_spat_solution_fwhm_pin_sd_global_extra_chart_tab,
    nir_soxs_spat_solution_fwhm_pin_sd_order_extra_chart00,
    nir_soxs_spat_solution_fwhm_pin_sd_order_extra_chart01,
    nir_soxs_spat_solution_fwhm_pin_sd_order_extra_chart_tab,
    nir_soxs_spat_solution_goodlines_frac_global_ts_chart,
    nir_soxs_spat_solution_goodlines_frac_global_ts_chart_tab,
    nir_soxs_spat_solution_pinhole_count_min_global_ts_chart,
    nir_soxs_spat_solution_pinhole_count_min_global_ts_chart_tab,
    nir_soxs_spat_solution_r_pin_median_global_extra_chart00,
    nir_soxs_spat_solution_r_pin_median_global_extra_chart01,
    nir_soxs_spat_solution_r_pin_median_global_extra_chart_tab,
    nir_soxs_spat_solution_r_pin_median_global_scat_chart,
    nir_soxs_spat_solution_r_pin_median_global_ts2_chart,
    nir_soxs_spat_solution_r_pin_median_global_ts_chart,
    nir_soxs_spat_solution_r_pin_median_global_ts_chart_tab,
    nir_soxs_spat_solution_r_pin_median_order_extra_chart00,
    nir_soxs_spat_solution_r_pin_median_order_extra_chart01,
    nir_soxs_spat_solution_r_pin_median_order_extra_chart_tab,
    nir_soxs_spat_solution_r_pin_median_order_scat_chart,
    nir_soxs_spat_solution_r_pin_median_order_ts2_chart,
    nir_soxs_spat_solution_r_pin_median_order_ts_chart,
    nir_soxs_spat_solution_r_pin_median_order_ts_chart_tab,
    nir_soxs_spat_solution_r_pin_sd_global_extra_chart00,
    nir_soxs_spat_solution_r_pin_sd_global_extra_chart01,
    nir_soxs_spat_solution_r_pin_sd_global_extra_chart_tab,
    nir_soxs_spat_solution_r_pin_sd_order_extra_chart00,
    nir_soxs_spat_solution_r_pin_sd_order_extra_chart01,
    nir_soxs_spat_solution_r_pin_sd_order_extra_chart_tab,
    nir_soxs_spat_solution_x_diff_median_global_extra_chart00,
    nir_soxs_spat_solution_x_diff_median_global_extra_chart01,
    nir_soxs_spat_solution_x_diff_median_global_extra_chart_tab,
    nir_soxs_spat_solution_x_diff_median_global_scat_chart,
    nir_soxs_spat_solution_x_diff_median_global_ts2_chart,
    nir_soxs_spat_solution_x_diff_median_global_ts_chart,
    nir_soxs_spat_solution_x_diff_median_global_ts_chart_tab,
    nir_soxs_spat_solution_x_diff_median_order_extra_chart00,
    nir_soxs_spat_solution_x_diff_median_order_extra_chart01,
    nir_soxs_spat_solution_x_diff_median_order_extra_chart_tab,
    nir_soxs_spat_solution_x_diff_median_order_scat_chart,
    nir_soxs_spat_solution_x_diff_median_order_ts2_chart,
    nir_soxs_spat_solution_x_diff_median_order_ts_chart,
    nir_soxs_spat_solution_x_diff_median_order_ts_chart_tab,
    nir_soxs_spat_solution_x_diff_sd_global_extra_chart00,
    nir_soxs_spat_solution_x_diff_sd_global_extra_chart01,
    nir_soxs_spat_solution_x_diff_sd_global_extra_chart_tab,
    nir_soxs_spat_solution_x_diff_sd_global_scat_chart,
    nir_soxs_spat_solution_x_diff_sd_global_ts2_chart,
    nir_soxs_spat_solution_x_diff_sd_global_ts_chart,
    nir_soxs_spat_solution_x_diff_sd_global_ts_chart_tab,
    nir_soxs_spat_solution_x_diff_sd_order_extra_chart00,
    nir_soxs_spat_solution_x_diff_sd_order_extra_chart01,
    nir_soxs_spat_solution_x_diff_sd_order_extra_chart_tab,
    nir_soxs_spat_solution_x_diff_sd_order_scat_chart,
    nir_soxs_spat_solution_x_diff_sd_order_ts2_chart,
    nir_soxs_spat_solution_x_diff_sd_order_ts_chart,
    nir_soxs_spat_solution_x_diff_sd_order_ts_chart_tab,
    nir_soxs_spat_solution_x_res_median_global_scat_chart,
    nir_soxs_spat_solution_x_res_median_global_ts2_chart,
    nir_soxs_spat_solution_x_res_median_global_ts_chart,
    nir_soxs_spat_solution_x_res_median_global_ts_chart_tab,
    nir_soxs_spat_solution_x_res_median_order_scat_chart,
    nir_soxs_spat_solution_x_res_median_order_ts2_chart,
    nir_soxs_spat_solution_x_res_median_order_ts_chart,
    nir_soxs_spat_solution_x_res_median_order_ts_chart_tab,
    nir_soxs_spat_solution_x_res_sd_global_scat_chart,
    nir_soxs_spat_solution_x_res_sd_global_ts2_chart,
    nir_soxs_spat_solution_x_res_sd_global_ts_chart,
    nir_soxs_spat_solution_x_res_sd_global_ts_chart_tab,
    nir_soxs_spat_solution_x_res_sd_order_scat_chart,
    nir_soxs_spat_solution_x_res_sd_order_ts2_chart,
    nir_soxs_spat_solution_x_res_sd_order_ts_chart,
    nir_soxs_spat_solution_x_res_sd_order_ts_chart_tab,
    nir_soxs_spat_solution_xy_diff_median_global_extra_chart00,
    nir_soxs_spat_solution_xy_diff_median_global_extra_chart01,
    nir_soxs_spat_solution_xy_diff_median_global_extra_chart_tab,
    nir_soxs_spat_solution_xy_diff_median_global_scat_chart,
    nir_soxs_spat_solution_xy_diff_median_global_ts2_chart,
    nir_soxs_spat_solution_xy_diff_median_global_ts_chart,
    nir_soxs_spat_solution_xy_diff_median_global_ts_chart_tab,
    nir_soxs_spat_solution_xy_diff_median_order_extra_chart00,
    nir_soxs_spat_solution_xy_diff_median_order_extra_chart01,
    nir_soxs_spat_solution_xy_diff_median_order_extra_chart_tab,
    nir_soxs_spat_solution_xy_diff_median_order_scat_chart,
    nir_soxs_spat_solution_xy_diff_median_order_ts2_chart,
    nir_soxs_spat_solution_xy_diff_median_order_ts_chart,
    nir_soxs_spat_solution_xy_diff_median_order_ts_chart_tab,
    nir_soxs_spat_solution_xy_diff_sd_global_extra_chart00,
    nir_soxs_spat_solution_xy_diff_sd_global_extra_chart01,
    nir_soxs_spat_solution_xy_diff_sd_global_extra_chart_tab,
    nir_soxs_spat_solution_xy_diff_sd_order_extra_chart00,
    nir_soxs_spat_solution_xy_diff_sd_order_extra_chart01,
    nir_soxs_spat_solution_xy_diff_sd_order_extra_chart_tab,
    nir_soxs_spat_solution_xy_res_median_global_scat_chart,
    nir_soxs_spat_solution_xy_res_median_global_ts2_chart,
    nir_soxs_spat_solution_xy_res_median_global_ts_chart,
    nir_soxs_spat_solution_xy_res_median_global_ts_chart_tab,
    nir_soxs_spat_solution_xy_res_median_order_scat_chart,
    nir_soxs_spat_solution_xy_res_median_order_ts2_chart,
    nir_soxs_spat_solution_xy_res_median_order_ts_chart,
    nir_soxs_spat_solution_xy_res_median_order_ts_chart_tab,
    nir_soxs_spat_solution_y_diff_median_global_extra_chart00,
    nir_soxs_spat_solution_y_diff_median_global_extra_chart01,
    nir_soxs_spat_solution_y_diff_median_global_extra_chart_tab,
    nir_soxs_spat_solution_y_diff_median_order_extra_chart00,
    nir_soxs_spat_solution_y_diff_median_order_extra_chart01,
    nir_soxs_spat_solution_y_diff_median_order_extra_chart_tab,
    nir_soxs_spat_solution_y_diff_sd_global_extra_chart00,
    nir_soxs_spat_solution_y_diff_sd_global_extra_chart01,
    nir_soxs_spat_solution_y_diff_sd_global_extra_chart_tab,
    nir_soxs_spat_solution_y_diff_sd_order_extra_chart00,
    nir_soxs_spat_solution_y_diff_sd_order_extra_chart01,
    nir_soxs_spat_solution_y_diff_sd_order_extra_chart_tab,
    qc_registry,
    refreshTime,
    vis_soxs_disp_solution_cpath_temp_global_ts_chart,
    vis_soxs_disp_solution_cpath_temp_global_ts_chart_tab,
    vis_soxs_disp_solution_detector_temp_global_ts_chart,
    vis_soxs_disp_solution_detector_temp_global_ts_chart_tab,
    vis_soxs_disp_solution_detlines_frac_global_extra_chart00,
    vis_soxs_disp_solution_detlines_frac_global_extra_chart01,
    vis_soxs_disp_solution_detlines_frac_global_extra_chart_tab,
    vis_soxs_disp_solution_detlines_frac_global_ts_chart,
    vis_soxs_disp_solution_detlines_frac_global_ts_chart_tab,
    vis_soxs_disp_solution_fwhm_pin_median_global_extra_chart00,
    vis_soxs_disp_solution_fwhm_pin_median_global_extra_chart01,
    vis_soxs_disp_solution_fwhm_pin_median_global_extra_chart_tab,
    vis_soxs_disp_solution_fwhm_pin_median_global_scat_chart,
    vis_soxs_disp_solution_fwhm_pin_median_global_ts2_chart,
    vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart,
    vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab,
    vis_soxs_disp_solution_fwhm_pin_median_order_extra_chart00,
    vis_soxs_disp_solution_fwhm_pin_median_order_extra_chart01,
    vis_soxs_disp_solution_fwhm_pin_median_order_extra_chart_tab,
    vis_soxs_disp_solution_fwhm_pin_median_order_scat_chart,
    vis_soxs_disp_solution_fwhm_pin_median_order_ts2_chart,
    vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart,
    vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab,
    vis_soxs_disp_solution_fwhm_pin_sd_global_extra_chart00,
    vis_soxs_disp_solution_fwhm_pin_sd_global_extra_chart01,
    vis_soxs_disp_solution_fwhm_pin_sd_global_extra_chart_tab,
    vis_soxs_disp_solution_fwhm_pin_sd_order_extra_chart00,
    vis_soxs_disp_solution_fwhm_pin_sd_order_extra_chart01,
    vis_soxs_disp_solution_fwhm_pin_sd_order_extra_chart_tab,
    vis_soxs_disp_solution_r_pin_median_global_extra_chart00,
    vis_soxs_disp_solution_r_pin_median_global_extra_chart01,
    vis_soxs_disp_solution_r_pin_median_global_extra_chart_tab,
    vis_soxs_disp_solution_r_pin_median_global_scat_chart,
    vis_soxs_disp_solution_r_pin_median_global_ts2_chart,
    vis_soxs_disp_solution_r_pin_median_global_ts_chart,
    vis_soxs_disp_solution_r_pin_median_global_ts_chart_tab,
    vis_soxs_disp_solution_r_pin_median_order_extra_chart00,
    vis_soxs_disp_solution_r_pin_median_order_extra_chart01,
    vis_soxs_disp_solution_r_pin_median_order_extra_chart_tab,
    vis_soxs_disp_solution_r_pin_median_order_scat_chart,
    vis_soxs_disp_solution_r_pin_median_order_ts2_chart,
    vis_soxs_disp_solution_r_pin_median_order_ts_chart,
    vis_soxs_disp_solution_r_pin_median_order_ts_chart_tab,
    vis_soxs_disp_solution_r_pin_sd_global_extra_chart00,
    vis_soxs_disp_solution_r_pin_sd_global_extra_chart01,
    vis_soxs_disp_solution_r_pin_sd_global_extra_chart_tab,
    vis_soxs_disp_solution_r_pin_sd_order_extra_chart00,
    vis_soxs_disp_solution_r_pin_sd_order_extra_chart01,
    vis_soxs_disp_solution_r_pin_sd_order_extra_chart_tab,
    vis_soxs_disp_solution_x_diff_median_global_extra_chart00,
    vis_soxs_disp_solution_x_diff_median_global_extra_chart01,
    vis_soxs_disp_solution_x_diff_median_global_extra_chart_tab,
    vis_soxs_disp_solution_x_diff_median_global_scat_chart,
    vis_soxs_disp_solution_x_diff_median_global_ts2_chart,
    vis_soxs_disp_solution_x_diff_median_global_ts_chart,
    vis_soxs_disp_solution_x_diff_median_global_ts_chart_tab,
    vis_soxs_disp_solution_x_diff_median_order_extra_chart00,
    vis_soxs_disp_solution_x_diff_median_order_extra_chart01,
    vis_soxs_disp_solution_x_diff_median_order_extra_chart_tab,
    vis_soxs_disp_solution_x_diff_median_order_scat_chart,
    vis_soxs_disp_solution_x_diff_median_order_ts2_chart,
    vis_soxs_disp_solution_x_diff_median_order_ts_chart,
    vis_soxs_disp_solution_x_diff_median_order_ts_chart_tab,
    vis_soxs_disp_solution_x_diff_sd_global_extra_chart00,
    vis_soxs_disp_solution_x_diff_sd_global_extra_chart01,
    vis_soxs_disp_solution_x_diff_sd_global_extra_chart_tab,
    vis_soxs_disp_solution_x_diff_sd_global_scat_chart,
    vis_soxs_disp_solution_x_diff_sd_global_ts2_chart,
    vis_soxs_disp_solution_x_diff_sd_global_ts_chart,
    vis_soxs_disp_solution_x_diff_sd_global_ts_chart_tab,
    vis_soxs_disp_solution_x_diff_sd_order_extra_chart00,
    vis_soxs_disp_solution_x_diff_sd_order_extra_chart01,
    vis_soxs_disp_solution_x_diff_sd_order_extra_chart_tab,
    vis_soxs_disp_solution_x_diff_sd_order_scat_chart,
    vis_soxs_disp_solution_x_diff_sd_order_ts2_chart,
    vis_soxs_disp_solution_x_diff_sd_order_ts_chart,
    vis_soxs_disp_solution_x_diff_sd_order_ts_chart_tab,
    vis_soxs_disp_solution_x_res_median_global_scat_chart,
    vis_soxs_disp_solution_x_res_median_global_ts2_chart,
    vis_soxs_disp_solution_x_res_median_global_ts_chart,
    vis_soxs_disp_solution_x_res_median_global_ts_chart_tab,
    vis_soxs_disp_solution_x_res_median_order_scat_chart,
    vis_soxs_disp_solution_x_res_median_order_ts2_chart,
    vis_soxs_disp_solution_x_res_median_order_ts_chart,
    vis_soxs_disp_solution_x_res_median_order_ts_chart_tab,
    vis_soxs_disp_solution_x_res_sd_global_scat_chart,
    vis_soxs_disp_solution_x_res_sd_global_ts2_chart,
    vis_soxs_disp_solution_x_res_sd_global_ts_chart,
    vis_soxs_disp_solution_x_res_sd_global_ts_chart_tab,
    vis_soxs_disp_solution_x_res_sd_order_scat_chart,
    vis_soxs_disp_solution_x_res_sd_order_ts2_chart,
    vis_soxs_disp_solution_x_res_sd_order_ts_chart,
    vis_soxs_disp_solution_x_res_sd_order_ts_chart_tab,
    vis_soxs_disp_solution_xy_diff_median_global_extra_chart00,
    vis_soxs_disp_solution_xy_diff_median_global_extra_chart01,
    vis_soxs_disp_solution_xy_diff_median_global_extra_chart_tab,
    vis_soxs_disp_solution_xy_diff_median_global_scat_chart,
    vis_soxs_disp_solution_xy_diff_median_global_ts2_chart,
    vis_soxs_disp_solution_xy_diff_median_global_ts_chart,
    vis_soxs_disp_solution_xy_diff_median_global_ts_chart_tab,
    vis_soxs_disp_solution_xy_diff_median_order_extra_chart00,
    vis_soxs_disp_solution_xy_diff_median_order_extra_chart01,
    vis_soxs_disp_solution_xy_diff_median_order_extra_chart_tab,
    vis_soxs_disp_solution_xy_diff_median_order_scat_chart,
    vis_soxs_disp_solution_xy_diff_median_order_ts2_chart,
    vis_soxs_disp_solution_xy_diff_median_order_ts_chart,
    vis_soxs_disp_solution_xy_diff_median_order_ts_chart_tab,
    vis_soxs_disp_solution_xy_diff_sd_global_extra_chart00,
    vis_soxs_disp_solution_xy_diff_sd_global_extra_chart01,
    vis_soxs_disp_solution_xy_diff_sd_global_extra_chart_tab,
    vis_soxs_disp_solution_xy_diff_sd_order_extra_chart00,
    vis_soxs_disp_solution_xy_diff_sd_order_extra_chart01,
    vis_soxs_disp_solution_xy_diff_sd_order_extra_chart_tab,
    vis_soxs_disp_solution_xy_res_median_global_scat_chart,
    vis_soxs_disp_solution_xy_res_median_global_ts2_chart,
    vis_soxs_disp_solution_xy_res_median_global_ts_chart,
    vis_soxs_disp_solution_xy_res_median_global_ts_chart_tab,
    vis_soxs_disp_solution_xy_res_median_order_scat_chart,
    vis_soxs_disp_solution_xy_res_median_order_ts2_chart,
    vis_soxs_disp_solution_xy_res_median_order_ts_chart,
    vis_soxs_disp_solution_xy_res_median_order_ts_chart_tab,
    vis_soxs_disp_solution_y_diff_median_global_extra_chart00,
    vis_soxs_disp_solution_y_diff_median_global_extra_chart01,
    vis_soxs_disp_solution_y_diff_median_global_extra_chart_tab,
    vis_soxs_disp_solution_y_diff_median_order_extra_chart00,
    vis_soxs_disp_solution_y_diff_median_order_extra_chart01,
    vis_soxs_disp_solution_y_diff_median_order_extra_chart_tab,
    vis_soxs_disp_solution_y_diff_sd_global_extra_chart00,
    vis_soxs_disp_solution_y_diff_sd_global_extra_chart01,
    vis_soxs_disp_solution_y_diff_sd_global_extra_chart_tab,
    vis_soxs_disp_solution_y_diff_sd_order_extra_chart00,
    vis_soxs_disp_solution_y_diff_sd_order_extra_chart01,
    vis_soxs_disp_solution_y_diff_sd_order_extra_chart_tab,
    vis_soxs_mbias_badpix_frac_global_ts_chart,
    vis_soxs_mbias_badpix_frac_global_ts_chart_tab,
    vis_soxs_mbias_cpath_temp_global_ts_chart,
    vis_soxs_mbias_cpath_temp_global_ts_chart_tab,
    vis_soxs_mbias_detector_temp_global_ts_chart,
    vis_soxs_mbias_detector_temp_global_ts_chart_tab,
    vis_soxs_mbias_fpn_fracmax_global_ts_chart,
    vis_soxs_mbias_fpn_fracmax_global_ts_chart_tab,
    vis_soxs_mbias_master_ron_global_extra_chart00,
    vis_soxs_mbias_master_ron_global_extra_chart01,
    vis_soxs_mbias_master_ron_global_extra_chart_tab,
    vis_soxs_mbias_master_ron_global_ts_chart,
    vis_soxs_mbias_master_ron_global_ts_chart_tab,
    vis_soxs_mbias_mbias_median_global_ts_chart,
    vis_soxs_mbias_mbias_median_global_ts_chart_tab,
    vis_soxs_mbias_raw_ron_global_extra_chart00,
    vis_soxs_mbias_raw_ron_global_extra_chart01,
    vis_soxs_mbias_raw_ron_global_extra_chart_tab,
    vis_soxs_mbias_raw_ron_global_ts_chart,
    vis_soxs_mbias_raw_ron_global_ts_chart_tab,
    vis_soxs_mbias_structx_global_scat_chart,
    vis_soxs_mbias_structx_global_ts2_chart,
    vis_soxs_mbias_structx_global_ts_chart,
    vis_soxs_mbias_structx_global_ts_chart_tab,
    vis_soxs_mdark_cpath_temp_global_ts_chart,
    vis_soxs_mdark_cpath_temp_global_ts_chart_tab,
    vis_soxs_mdark_detector_temp_global_ts_chart,
    vis_soxs_mdark_detector_temp_global_ts_chart_tab,
    vis_soxs_mdark_hotpix_frac_global_extra_chart00,
    vis_soxs_mdark_hotpix_frac_global_extra_chart01,
    vis_soxs_mdark_hotpix_frac_global_extra_chart_tab,
    vis_soxs_mdark_hotpix_frac_global_ts_chart,
    vis_soxs_mdark_hotpix_frac_global_ts_chart_tab,
    vis_soxs_mdark_mdark_median_global_extra_chart00,
    vis_soxs_mdark_mdark_median_global_extra_chart01,
    vis_soxs_mdark_mdark_median_global_extra_chart_tab,
    vis_soxs_mdark_mdark_median_global_ts_chart,
    vis_soxs_mdark_mdark_median_global_ts_chart_tab,
    vis_soxs_mdark_raw_ron_global_extra_chart00,
    vis_soxs_mdark_raw_ron_global_extra_chart01,
    vis_soxs_mdark_raw_ron_global_extra_chart_tab,
    vis_soxs_mdark_raw_ron_global_ts_chart,
    vis_soxs_mdark_raw_ron_global_ts_chart_tab,
    vis_soxs_mflat_coldpix_frac_global_ts_chart,
    vis_soxs_mflat_coldpix_frac_global_ts_chart_tab,
    vis_soxs_mflat_cpath_temp_global_ts_chart,
    vis_soxs_mflat_cpath_temp_global_ts_chart_tab,
    vis_soxs_mflat_detector_temp_global_ts_chart,
    vis_soxs_mflat_detector_temp_global_ts_chart_tab,
    vis_soxs_mflat_inner_order_pix_mean_global_ts_chart,
    vis_soxs_mflat_inner_order_pix_mean_global_ts_chart_tab,
    vis_soxs_mflat_ordexp10_global_ts_chart,
    vis_soxs_mflat_ordexp10_global_ts_chart_tab,
    vis_soxs_mflat_ordexp50_global_ts_chart,
    vis_soxs_mflat_ordexp50_global_ts_chart_tab,
    vis_soxs_mflat_ordexp90_global_ts_chart,
    vis_soxs_mflat_ordexp90_global_ts_chart_tab,
    vis_soxs_mflat_x_res_sd_global_ts_chart,
    vis_soxs_mflat_x_res_sd_global_ts_chart_tab,
    vis_soxs_nod_badpix_frac_global_ts_chart,
    vis_soxs_nod_badpix_frac_global_ts_chart_tab,
    vis_soxs_nod_cpath_temp_global_ts_chart,
    vis_soxs_nod_cpath_temp_global_ts_chart_tab,
    vis_soxs_nod_detector_temp_global_ts_chart,
    vis_soxs_nod_detector_temp_global_ts_chart_tab,
    vis_soxs_nod_inner_order_pix_mean_global_ts_chart,
    vis_soxs_nod_inner_order_pix_mean_global_ts_chart_tab,
    vis_soxs_nod_n_orders_global_ts_chart,
    vis_soxs_nod_n_orders_global_ts_chart_tab,
    vis_soxs_nod_samples_clip_frac_global_ts_chart,
    vis_soxs_nod_samples_clip_frac_global_ts_chart_tab,
    vis_soxs_nod_samples_det_frac_global_ts_chart,
    vis_soxs_nod_samples_det_frac_global_ts_chart_tab,
    vis_soxs_nod_snr_median_global_ts_chart,
    vis_soxs_nod_snr_median_global_ts_chart_tab,
    vis_soxs_nod_snr_median_order_ts_chart,
    vis_soxs_nod_snr_median_order_ts_chart_tab,
    vis_soxs_nod_std_badpix_frac_global_ts_chart,
    vis_soxs_nod_std_badpix_frac_global_ts_chart_tab,
    vis_soxs_nod_std_cpath_temp_global_ts_chart,
    vis_soxs_nod_std_cpath_temp_global_ts_chart_tab,
    vis_soxs_nod_std_detector_temp_global_ts_chart,
    vis_soxs_nod_std_detector_temp_global_ts_chart_tab,
    vis_soxs_nod_std_eff_median_global_ts_chart,
    vis_soxs_nod_std_eff_median_global_ts_chart_tab,
    vis_soxs_nod_std_eff_median_order_ts_chart,
    vis_soxs_nod_std_eff_median_order_ts_chart_tab,
    vis_soxs_nod_std_inner_order_pix_mean_global_ts_chart,
    vis_soxs_nod_std_inner_order_pix_mean_global_ts_chart_tab,
    vis_soxs_nod_std_n_orders_global_ts_chart,
    vis_soxs_nod_std_n_orders_global_ts_chart_tab,
    vis_soxs_nod_std_samples_clip_frac_global_ts_chart,
    vis_soxs_nod_std_samples_clip_frac_global_ts_chart_tab,
    vis_soxs_nod_std_samples_det_frac_global_ts_chart,
    vis_soxs_nod_std_samples_det_frac_global_ts_chart_tab,
    vis_soxs_nod_std_snr_median_global_ts_chart,
    vis_soxs_nod_std_snr_median_global_ts_chart_tab,
    vis_soxs_nod_std_snr_median_order_ts_chart,
    vis_soxs_nod_std_snr_median_order_ts_chart_tab,
    vis_soxs_nod_std_x_res_median_global_ts_chart,
    vis_soxs_nod_std_x_res_median_global_ts_chart_tab,
    vis_soxs_nod_std_x_res_sd_global_ts_chart,
    vis_soxs_nod_std_x_res_sd_global_ts_chart_tab,
    vis_soxs_nod_x_res_median_global_ts_chart,
    vis_soxs_nod_x_res_median_global_ts_chart_tab,
    vis_soxs_nod_x_res_sd_global_ts_chart,
    vis_soxs_nod_x_res_sd_global_ts_chart_tab,
    vis_soxs_order_centres_cpath_temp_global_ts_chart,
    vis_soxs_order_centres_cpath_temp_global_ts_chart_tab,
    vis_soxs_order_centres_detector_temp_global_ts_chart,
    vis_soxs_order_centres_detector_temp_global_ts_chart_tab,
    vis_soxs_order_centres_n_orders_global_ts_chart,
    vis_soxs_order_centres_n_orders_global_ts_chart_tab,
    vis_soxs_order_centres_samples_det_frac_global_ts_chart,
    vis_soxs_order_centres_samples_det_frac_global_ts_chart_tab,
    vis_soxs_order_centres_x_res_sd_global_ts_chart,
    vis_soxs_order_centres_x_res_sd_global_ts_chart_tab,
    vis_soxs_spat_solution_cpath_temp_global_ts_chart,
    vis_soxs_spat_solution_cpath_temp_global_ts_chart_tab,
    vis_soxs_spat_solution_detector_temp_global_ts_chart,
    vis_soxs_spat_solution_detector_temp_global_ts_chart_tab,
    vis_soxs_spat_solution_detlines_frac_global_extra_chart00,
    vis_soxs_spat_solution_detlines_frac_global_extra_chart01,
    vis_soxs_spat_solution_detlines_frac_global_extra_chart_tab,
    vis_soxs_spat_solution_detlines_frac_global_ts_chart,
    vis_soxs_spat_solution_detlines_frac_global_ts_chart_tab,
    vis_soxs_spat_solution_fwhm_pin_median_global_extra_chart00,
    vis_soxs_spat_solution_fwhm_pin_median_global_extra_chart01,
    vis_soxs_spat_solution_fwhm_pin_median_global_extra_chart_tab,
    vis_soxs_spat_solution_fwhm_pin_median_global_scat_chart,
    vis_soxs_spat_solution_fwhm_pin_median_global_ts2_chart,
    vis_soxs_spat_solution_fwhm_pin_median_global_ts_chart,
    vis_soxs_spat_solution_fwhm_pin_median_global_ts_chart_tab,
    vis_soxs_spat_solution_fwhm_pin_median_order_extra_chart00,
    vis_soxs_spat_solution_fwhm_pin_median_order_extra_chart01,
    vis_soxs_spat_solution_fwhm_pin_median_order_extra_chart_tab,
    vis_soxs_spat_solution_fwhm_pin_median_order_scat_chart,
    vis_soxs_spat_solution_fwhm_pin_median_order_ts2_chart,
    vis_soxs_spat_solution_fwhm_pin_median_order_ts_chart,
    vis_soxs_spat_solution_fwhm_pin_median_order_ts_chart_tab,
    vis_soxs_spat_solution_fwhm_pin_sd_global_extra_chart00,
    vis_soxs_spat_solution_fwhm_pin_sd_global_extra_chart01,
    vis_soxs_spat_solution_fwhm_pin_sd_global_extra_chart_tab,
    vis_soxs_spat_solution_fwhm_pin_sd_order_extra_chart00,
    vis_soxs_spat_solution_fwhm_pin_sd_order_extra_chart01,
    vis_soxs_spat_solution_fwhm_pin_sd_order_extra_chart_tab,
    vis_soxs_spat_solution_goodlines_frac_global_ts_chart,
    vis_soxs_spat_solution_goodlines_frac_global_ts_chart_tab,
    vis_soxs_spat_solution_pinhole_count_min_global_ts_chart,
    vis_soxs_spat_solution_pinhole_count_min_global_ts_chart_tab,
    vis_soxs_spat_solution_r_pin_median_global_extra_chart00,
    vis_soxs_spat_solution_r_pin_median_global_extra_chart01,
    vis_soxs_spat_solution_r_pin_median_global_extra_chart_tab,
    vis_soxs_spat_solution_r_pin_median_global_scat_chart,
    vis_soxs_spat_solution_r_pin_median_global_ts2_chart,
    vis_soxs_spat_solution_r_pin_median_global_ts_chart,
    vis_soxs_spat_solution_r_pin_median_global_ts_chart_tab,
    vis_soxs_spat_solution_r_pin_median_order_extra_chart00,
    vis_soxs_spat_solution_r_pin_median_order_extra_chart01,
    vis_soxs_spat_solution_r_pin_median_order_extra_chart_tab,
    vis_soxs_spat_solution_r_pin_median_order_scat_chart,
    vis_soxs_spat_solution_r_pin_median_order_ts2_chart,
    vis_soxs_spat_solution_r_pin_median_order_ts_chart,
    vis_soxs_spat_solution_r_pin_median_order_ts_chart_tab,
    vis_soxs_spat_solution_r_pin_sd_global_extra_chart00,
    vis_soxs_spat_solution_r_pin_sd_global_extra_chart01,
    vis_soxs_spat_solution_r_pin_sd_global_extra_chart_tab,
    vis_soxs_spat_solution_r_pin_sd_order_extra_chart00,
    vis_soxs_spat_solution_r_pin_sd_order_extra_chart01,
    vis_soxs_spat_solution_r_pin_sd_order_extra_chart_tab,
    vis_soxs_spat_solution_x_diff_median_global_extra_chart00,
    vis_soxs_spat_solution_x_diff_median_global_extra_chart01,
    vis_soxs_spat_solution_x_diff_median_global_extra_chart_tab,
    vis_soxs_spat_solution_x_diff_median_global_scat_chart,
    vis_soxs_spat_solution_x_diff_median_global_ts2_chart,
    vis_soxs_spat_solution_x_diff_median_global_ts_chart,
    vis_soxs_spat_solution_x_diff_median_global_ts_chart_tab,
    vis_soxs_spat_solution_x_diff_median_order_extra_chart00,
    vis_soxs_spat_solution_x_diff_median_order_extra_chart01,
    vis_soxs_spat_solution_x_diff_median_order_extra_chart_tab,
    vis_soxs_spat_solution_x_diff_median_order_scat_chart,
    vis_soxs_spat_solution_x_diff_median_order_ts2_chart,
    vis_soxs_spat_solution_x_diff_median_order_ts_chart,
    vis_soxs_spat_solution_x_diff_median_order_ts_chart_tab,
    vis_soxs_spat_solution_x_diff_sd_global_extra_chart00,
    vis_soxs_spat_solution_x_diff_sd_global_extra_chart01,
    vis_soxs_spat_solution_x_diff_sd_global_extra_chart_tab,
    vis_soxs_spat_solution_x_diff_sd_global_scat_chart,
    vis_soxs_spat_solution_x_diff_sd_global_ts2_chart,
    vis_soxs_spat_solution_x_diff_sd_global_ts_chart,
    vis_soxs_spat_solution_x_diff_sd_global_ts_chart_tab,
    vis_soxs_spat_solution_x_diff_sd_order_extra_chart00,
    vis_soxs_spat_solution_x_diff_sd_order_extra_chart01,
    vis_soxs_spat_solution_x_diff_sd_order_extra_chart_tab,
    vis_soxs_spat_solution_x_diff_sd_order_scat_chart,
    vis_soxs_spat_solution_x_diff_sd_order_ts2_chart,
    vis_soxs_spat_solution_x_diff_sd_order_ts_chart,
    vis_soxs_spat_solution_x_diff_sd_order_ts_chart_tab,
    vis_soxs_spat_solution_x_res_median_global_scat_chart,
    vis_soxs_spat_solution_x_res_median_global_ts2_chart,
    vis_soxs_spat_solution_x_res_median_global_ts_chart,
    vis_soxs_spat_solution_x_res_median_global_ts_chart_tab,
    vis_soxs_spat_solution_x_res_median_order_scat_chart,
    vis_soxs_spat_solution_x_res_median_order_ts2_chart,
    vis_soxs_spat_solution_x_res_median_order_ts_chart,
    vis_soxs_spat_solution_x_res_median_order_ts_chart_tab,
    vis_soxs_spat_solution_x_res_sd_global_scat_chart,
    vis_soxs_spat_solution_x_res_sd_global_ts2_chart,
    vis_soxs_spat_solution_x_res_sd_global_ts_chart,
    vis_soxs_spat_solution_x_res_sd_global_ts_chart_tab,
    vis_soxs_spat_solution_x_res_sd_order_scat_chart,
    vis_soxs_spat_solution_x_res_sd_order_ts2_chart,
    vis_soxs_spat_solution_x_res_sd_order_ts_chart,
    vis_soxs_spat_solution_x_res_sd_order_ts_chart_tab,
    vis_soxs_spat_solution_xy_diff_median_global_extra_chart00,
    vis_soxs_spat_solution_xy_diff_median_global_extra_chart01,
    vis_soxs_spat_solution_xy_diff_median_global_extra_chart_tab,
    vis_soxs_spat_solution_xy_diff_median_global_scat_chart,
    vis_soxs_spat_solution_xy_diff_median_global_ts2_chart,
    vis_soxs_spat_solution_xy_diff_median_global_ts_chart,
    vis_soxs_spat_solution_xy_diff_median_global_ts_chart_tab,
    vis_soxs_spat_solution_xy_diff_median_order_extra_chart00,
    vis_soxs_spat_solution_xy_diff_median_order_extra_chart01,
    vis_soxs_spat_solution_xy_diff_median_order_extra_chart_tab,
    vis_soxs_spat_solution_xy_diff_median_order_scat_chart,
    vis_soxs_spat_solution_xy_diff_median_order_ts2_chart,
    vis_soxs_spat_solution_xy_diff_median_order_ts_chart,
    vis_soxs_spat_solution_xy_diff_median_order_ts_chart_tab,
    vis_soxs_spat_solution_xy_diff_sd_global_extra_chart00,
    vis_soxs_spat_solution_xy_diff_sd_global_extra_chart01,
    vis_soxs_spat_solution_xy_diff_sd_global_extra_chart_tab,
    vis_soxs_spat_solution_xy_diff_sd_order_extra_chart00,
    vis_soxs_spat_solution_xy_diff_sd_order_extra_chart01,
    vis_soxs_spat_solution_xy_diff_sd_order_extra_chart_tab,
    vis_soxs_spat_solution_xy_res_median_global_scat_chart,
    vis_soxs_spat_solution_xy_res_median_global_ts2_chart,
    vis_soxs_spat_solution_xy_res_median_global_ts_chart,
    vis_soxs_spat_solution_xy_res_median_global_ts_chart_tab,
    vis_soxs_spat_solution_xy_res_median_order_scat_chart,
    vis_soxs_spat_solution_xy_res_median_order_ts2_chart,
    vis_soxs_spat_solution_xy_res_median_order_ts_chart,
    vis_soxs_spat_solution_xy_res_median_order_ts_chart_tab,
    vis_soxs_spat_solution_y_diff_median_global_extra_chart00,
    vis_soxs_spat_solution_y_diff_median_global_extra_chart01,
    vis_soxs_spat_solution_y_diff_median_global_extra_chart_tab,
    vis_soxs_spat_solution_y_diff_median_order_extra_chart00,
    vis_soxs_spat_solution_y_diff_median_order_extra_chart01,
    vis_soxs_spat_solution_y_diff_median_order_extra_chart_tab,
    vis_soxs_spat_solution_y_diff_sd_global_extra_chart00,
    vis_soxs_spat_solution_y_diff_sd_global_extra_chart01,
    vis_soxs_spat_solution_y_diff_sd_global_extra_chart_tab,
    vis_soxs_spat_solution_y_diff_sd_order_extra_chart00,
    vis_soxs_spat_solution_y_diff_sd_order_extra_chart01,
    vis_soxs_spat_solution_y_diff_sd_order_extra_chart_tab,
):
    update_uuid = False


    if "nir_soxs_mflat_coldpix_frac_global_ts_chart" in globals() and len(nir_soxs_mflat_coldpix_frac_global_ts_chart.value) and not nir_soxs_mflat_coldpix_frac_global_ts_chart.value.equals(nir_soxs_mflat_coldpix_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_mflat_coldpix_frac_global_ts_chart"

    if "nir_soxs_mflat_cpath_temp_global_ts_chart" in globals() and len(nir_soxs_mflat_cpath_temp_global_ts_chart.value) and not nir_soxs_mflat_cpath_temp_global_ts_chart.value.equals(nir_soxs_mflat_cpath_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_mflat_cpath_temp_global_ts_chart"

    if "nir_soxs_mflat_detector_temp_global_ts_chart" in globals() and len(nir_soxs_mflat_detector_temp_global_ts_chart.value) and not nir_soxs_mflat_detector_temp_global_ts_chart.value.equals(nir_soxs_mflat_detector_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_mflat_detector_temp_global_ts_chart"

    if "nir_soxs_mflat_inner_order_pix_mean_global_ts_chart" in globals() and len(nir_soxs_mflat_inner_order_pix_mean_global_ts_chart.value) and not nir_soxs_mflat_inner_order_pix_mean_global_ts_chart.value.equals(nir_soxs_mflat_inner_order_pix_mean_global_ts_chart_tab):
        update_uuid = "nir_soxs_mflat_inner_order_pix_mean_global_ts_chart"

    if "nir_soxs_mflat_n_low_sens_global_ts_chart" in globals() and len(nir_soxs_mflat_n_low_sens_global_ts_chart.value) and not nir_soxs_mflat_n_low_sens_global_ts_chart.value.equals(nir_soxs_mflat_n_low_sens_global_ts_chart_tab):
        update_uuid = "nir_soxs_mflat_n_low_sens_global_ts_chart"

    if "nir_soxs_mflat_ordexp10_global_ts_chart" in globals() and len(nir_soxs_mflat_ordexp10_global_ts_chart.value) and not nir_soxs_mflat_ordexp10_global_ts_chart.value.equals(nir_soxs_mflat_ordexp10_global_ts_chart_tab):
        update_uuid = "nir_soxs_mflat_ordexp10_global_ts_chart"

    if "nir_soxs_mflat_ordexp50_global_ts_chart" in globals() and len(nir_soxs_mflat_ordexp50_global_ts_chart.value) and not nir_soxs_mflat_ordexp50_global_ts_chart.value.equals(nir_soxs_mflat_ordexp50_global_ts_chart_tab):
        update_uuid = "nir_soxs_mflat_ordexp50_global_ts_chart"

    if "nir_soxs_mflat_ordexp90_global_ts_chart" in globals() and len(nir_soxs_mflat_ordexp90_global_ts_chart.value) and not nir_soxs_mflat_ordexp90_global_ts_chart.value.equals(nir_soxs_mflat_ordexp90_global_ts_chart_tab):
        update_uuid = "nir_soxs_mflat_ordexp90_global_ts_chart"

    if "nir_soxs_mflat_x_res_sd_global_ts_chart" in globals() and len(nir_soxs_mflat_x_res_sd_global_ts_chart.value) and not nir_soxs_mflat_x_res_sd_global_ts_chart.value.equals(nir_soxs_mflat_x_res_sd_global_ts_chart_tab):
        update_uuid = "nir_soxs_mflat_x_res_sd_global_ts_chart"

    if "nir_soxs_nod_badpix_frac_global_ts_chart" in globals() and len(nir_soxs_nod_badpix_frac_global_ts_chart.value) and not nir_soxs_nod_badpix_frac_global_ts_chart.value.equals(nir_soxs_nod_badpix_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_badpix_frac_global_ts_chart"

    if "nir_soxs_nod_cpath_temp_global_ts_chart" in globals() and len(nir_soxs_nod_cpath_temp_global_ts_chart.value) and not nir_soxs_nod_cpath_temp_global_ts_chart.value.equals(nir_soxs_nod_cpath_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_cpath_temp_global_ts_chart"

    if "nir_soxs_nod_detector_temp_global_ts_chart" in globals() and len(nir_soxs_nod_detector_temp_global_ts_chart.value) and not nir_soxs_nod_detector_temp_global_ts_chart.value.equals(nir_soxs_nod_detector_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_detector_temp_global_ts_chart"

    if "nir_soxs_nod_inner_order_pix_mean_global_ts_chart" in globals() and len(nir_soxs_nod_inner_order_pix_mean_global_ts_chart.value) and not nir_soxs_nod_inner_order_pix_mean_global_ts_chart.value.equals(nir_soxs_nod_inner_order_pix_mean_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_inner_order_pix_mean_global_ts_chart"

    if "nir_soxs_nod_n_orders_global_ts_chart" in globals() and len(nir_soxs_nod_n_orders_global_ts_chart.value) and not nir_soxs_nod_n_orders_global_ts_chart.value.equals(nir_soxs_nod_n_orders_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_n_orders_global_ts_chart"

    if "nir_soxs_nod_samples_clip_frac_global_ts_chart" in globals() and len(nir_soxs_nod_samples_clip_frac_global_ts_chart.value) and not nir_soxs_nod_samples_clip_frac_global_ts_chart.value.equals(nir_soxs_nod_samples_clip_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_samples_clip_frac_global_ts_chart"

    if "nir_soxs_nod_samples_det_frac_global_ts_chart" in globals() and len(nir_soxs_nod_samples_det_frac_global_ts_chart.value) and not nir_soxs_nod_samples_det_frac_global_ts_chart.value.equals(nir_soxs_nod_samples_det_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_samples_det_frac_global_ts_chart"

    if "nir_soxs_nod_snr_median_global_ts_chart" in globals() and len(nir_soxs_nod_snr_median_global_ts_chart.value) and not nir_soxs_nod_snr_median_global_ts_chart.value.equals(nir_soxs_nod_snr_median_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_snr_median_global_ts_chart"

    if "nir_soxs_nod_y_res_median_global_ts_chart" in globals() and len(nir_soxs_nod_y_res_median_global_ts_chart.value) and not nir_soxs_nod_y_res_median_global_ts_chart.value.equals(nir_soxs_nod_y_res_median_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_y_res_median_global_ts_chart"

    if "nir_soxs_nod_y_res_sd_global_ts_chart" in globals() and len(nir_soxs_nod_y_res_sd_global_ts_chart.value) and not nir_soxs_nod_y_res_sd_global_ts_chart.value.equals(nir_soxs_nod_y_res_sd_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_y_res_sd_global_ts_chart"

    if "nir_soxs_spat_solution_cpath_temp_global_ts_chart" in globals() and len(nir_soxs_spat_solution_cpath_temp_global_ts_chart.value) and not nir_soxs_spat_solution_cpath_temp_global_ts_chart.value.equals(nir_soxs_spat_solution_cpath_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_spat_solution_cpath_temp_global_ts_chart"

    if "nir_soxs_spat_solution_detector_temp_global_ts_chart" in globals() and len(nir_soxs_spat_solution_detector_temp_global_ts_chart.value) and not nir_soxs_spat_solution_detector_temp_global_ts_chart.value.equals(nir_soxs_spat_solution_detector_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_spat_solution_detector_temp_global_ts_chart"

    if "nir_soxs_spat_solution_detlines_frac_global_ts_chart" in globals() and len(nir_soxs_spat_solution_detlines_frac_global_ts_chart.value) and not nir_soxs_spat_solution_detlines_frac_global_ts_chart.value.equals(nir_soxs_spat_solution_detlines_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_spat_solution_detlines_frac_global_ts_chart"

    if "nir_soxs_spat_solution_detlines_frac_global_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_detlines_frac_global_extra_chart00.value) and not nir_soxs_spat_solution_detlines_frac_global_extra_chart00.value.equals(nir_soxs_spat_solution_detlines_frac_global_extra_chart_tab)) or (len(nir_soxs_spat_solution_detlines_frac_global_extra_chart01.value) and not nir_soxs_spat_solution_detlines_frac_global_extra_chart01.value.equals(nir_soxs_spat_solution_detlines_frac_global_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_detlines_frac_global_extra_chart"

    if "nir_soxs_spat_solution_fwhm_pin_median_global_ts_chart" in globals() and ((len(nir_soxs_spat_solution_fwhm_pin_median_global_ts_chart.value) and not nir_soxs_spat_solution_fwhm_pin_median_global_ts_chart.value.equals(nir_soxs_spat_solution_fwhm_pin_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_fwhm_pin_median_global_scat_chart.value) and not nir_soxs_spat_solution_fwhm_pin_median_global_scat_chart.value.equals(nir_soxs_spat_solution_fwhm_pin_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_fwhm_pin_median_global_ts2_chart.value) and not nir_soxs_spat_solution_fwhm_pin_median_global_ts2_chart.value.equals(nir_soxs_spat_solution_fwhm_pin_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_fwhm_pin_median_global_ts_chart"

    if "nir_soxs_spat_solution_fwhm_pin_median_global_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_fwhm_pin_median_global_extra_chart00.value) and not nir_soxs_spat_solution_fwhm_pin_median_global_extra_chart00.value.equals(nir_soxs_spat_solution_fwhm_pin_median_global_extra_chart_tab)) or (len(nir_soxs_spat_solution_fwhm_pin_median_global_extra_chart01.value) and not nir_soxs_spat_solution_fwhm_pin_median_global_extra_chart01.value.equals(nir_soxs_spat_solution_fwhm_pin_median_global_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_fwhm_pin_median_global_extra_chart"

    if "nir_soxs_spat_solution_fwhm_pin_sd_global_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_fwhm_pin_sd_global_extra_chart00.value) and not nir_soxs_spat_solution_fwhm_pin_sd_global_extra_chart00.value.equals(nir_soxs_spat_solution_fwhm_pin_sd_global_extra_chart_tab)) or (len(nir_soxs_spat_solution_fwhm_pin_sd_global_extra_chart01.value) and not nir_soxs_spat_solution_fwhm_pin_sd_global_extra_chart01.value.equals(nir_soxs_spat_solution_fwhm_pin_sd_global_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_fwhm_pin_sd_global_extra_chart"

    if "nir_soxs_spat_solution_goodlines_frac_global_ts_chart" in globals() and len(nir_soxs_spat_solution_goodlines_frac_global_ts_chart.value) and not nir_soxs_spat_solution_goodlines_frac_global_ts_chart.value.equals(nir_soxs_spat_solution_goodlines_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_spat_solution_goodlines_frac_global_ts_chart"

    if "nir_soxs_spat_solution_pinhole_count_min_global_ts_chart" in globals() and len(nir_soxs_spat_solution_pinhole_count_min_global_ts_chart.value) and not nir_soxs_spat_solution_pinhole_count_min_global_ts_chart.value.equals(nir_soxs_spat_solution_pinhole_count_min_global_ts_chart_tab):
        update_uuid = "nir_soxs_spat_solution_pinhole_count_min_global_ts_chart"

    if "nir_soxs_spat_solution_r_pin_median_global_ts_chart" in globals() and ((len(nir_soxs_spat_solution_r_pin_median_global_ts_chart.value) and not nir_soxs_spat_solution_r_pin_median_global_ts_chart.value.equals(nir_soxs_spat_solution_r_pin_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_r_pin_median_global_scat_chart.value) and not nir_soxs_spat_solution_r_pin_median_global_scat_chart.value.equals(nir_soxs_spat_solution_r_pin_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_r_pin_median_global_ts2_chart.value) and not nir_soxs_spat_solution_r_pin_median_global_ts2_chart.value.equals(nir_soxs_spat_solution_r_pin_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_r_pin_median_global_ts_chart"

    if "nir_soxs_spat_solution_r_pin_median_global_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_r_pin_median_global_extra_chart00.value) and not nir_soxs_spat_solution_r_pin_median_global_extra_chart00.value.equals(nir_soxs_spat_solution_r_pin_median_global_extra_chart_tab)) or (len(nir_soxs_spat_solution_r_pin_median_global_extra_chart01.value) and not nir_soxs_spat_solution_r_pin_median_global_extra_chart01.value.equals(nir_soxs_spat_solution_r_pin_median_global_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_r_pin_median_global_extra_chart"

    if "nir_soxs_spat_solution_r_pin_sd_global_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_r_pin_sd_global_extra_chart00.value) and not nir_soxs_spat_solution_r_pin_sd_global_extra_chart00.value.equals(nir_soxs_spat_solution_r_pin_sd_global_extra_chart_tab)) or (len(nir_soxs_spat_solution_r_pin_sd_global_extra_chart01.value) and not nir_soxs_spat_solution_r_pin_sd_global_extra_chart01.value.equals(nir_soxs_spat_solution_r_pin_sd_global_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_r_pin_sd_global_extra_chart"

    if "nir_soxs_spat_solution_x_diff_median_global_ts_chart" in globals() and ((len(nir_soxs_spat_solution_x_diff_median_global_ts_chart.value) and not nir_soxs_spat_solution_x_diff_median_global_ts_chart.value.equals(nir_soxs_spat_solution_x_diff_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_median_global_scat_chart.value) and not nir_soxs_spat_solution_x_diff_median_global_scat_chart.value.equals(nir_soxs_spat_solution_x_diff_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_median_global_ts2_chart.value) and not nir_soxs_spat_solution_x_diff_median_global_ts2_chart.value.equals(nir_soxs_spat_solution_x_diff_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_diff_median_global_ts_chart"

    if "nir_soxs_spat_solution_x_diff_median_global_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_x_diff_median_global_extra_chart00.value) and not nir_soxs_spat_solution_x_diff_median_global_extra_chart00.value.equals(nir_soxs_spat_solution_x_diff_median_global_extra_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_median_global_extra_chart01.value) and not nir_soxs_spat_solution_x_diff_median_global_extra_chart01.value.equals(nir_soxs_spat_solution_x_diff_median_global_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_diff_median_global_extra_chart"

    if "nir_soxs_spat_solution_x_diff_sd_global_ts_chart" in globals() and ((len(nir_soxs_spat_solution_x_diff_sd_global_ts_chart.value) and not nir_soxs_spat_solution_x_diff_sd_global_ts_chart.value.equals(nir_soxs_spat_solution_x_diff_sd_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_sd_global_scat_chart.value) and not nir_soxs_spat_solution_x_diff_sd_global_scat_chart.value.equals(nir_soxs_spat_solution_x_diff_sd_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_sd_global_ts2_chart.value) and not nir_soxs_spat_solution_x_diff_sd_global_ts2_chart.value.equals(nir_soxs_spat_solution_x_diff_sd_global_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_diff_sd_global_ts_chart"

    if "nir_soxs_spat_solution_x_diff_sd_global_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_x_diff_sd_global_extra_chart00.value) and not nir_soxs_spat_solution_x_diff_sd_global_extra_chart00.value.equals(nir_soxs_spat_solution_x_diff_sd_global_extra_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_sd_global_extra_chart01.value) and not nir_soxs_spat_solution_x_diff_sd_global_extra_chart01.value.equals(nir_soxs_spat_solution_x_diff_sd_global_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_diff_sd_global_extra_chart"

    if "nir_soxs_spat_solution_x_res_median_global_ts_chart" in globals() and ((len(nir_soxs_spat_solution_x_res_median_global_ts_chart.value) and not nir_soxs_spat_solution_x_res_median_global_ts_chart.value.equals(nir_soxs_spat_solution_x_res_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_res_median_global_scat_chart.value) and not nir_soxs_spat_solution_x_res_median_global_scat_chart.value.equals(nir_soxs_spat_solution_x_res_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_res_median_global_ts2_chart.value) and not nir_soxs_spat_solution_x_res_median_global_ts2_chart.value.equals(nir_soxs_spat_solution_x_res_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_res_median_global_ts_chart"

    if "nir_soxs_spat_solution_x_res_sd_global_ts_chart" in globals() and ((len(nir_soxs_spat_solution_x_res_sd_global_ts_chart.value) and not nir_soxs_spat_solution_x_res_sd_global_ts_chart.value.equals(nir_soxs_spat_solution_x_res_sd_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_res_sd_global_scat_chart.value) and not nir_soxs_spat_solution_x_res_sd_global_scat_chart.value.equals(nir_soxs_spat_solution_x_res_sd_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_res_sd_global_ts2_chart.value) and not nir_soxs_spat_solution_x_res_sd_global_ts2_chart.value.equals(nir_soxs_spat_solution_x_res_sd_global_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_res_sd_global_ts_chart"

    if "nir_soxs_spat_solution_xy_diff_median_global_ts_chart" in globals() and ((len(nir_soxs_spat_solution_xy_diff_median_global_ts_chart.value) and not nir_soxs_spat_solution_xy_diff_median_global_ts_chart.value.equals(nir_soxs_spat_solution_xy_diff_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_xy_diff_median_global_scat_chart.value) and not nir_soxs_spat_solution_xy_diff_median_global_scat_chart.value.equals(nir_soxs_spat_solution_xy_diff_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_xy_diff_median_global_ts2_chart.value) and not nir_soxs_spat_solution_xy_diff_median_global_ts2_chart.value.equals(nir_soxs_spat_solution_xy_diff_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_xy_diff_median_global_ts_chart"

    if "nir_soxs_spat_solution_xy_diff_median_global_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_xy_diff_median_global_extra_chart00.value) and not nir_soxs_spat_solution_xy_diff_median_global_extra_chart00.value.equals(nir_soxs_spat_solution_xy_diff_median_global_extra_chart_tab)) or (len(nir_soxs_spat_solution_xy_diff_median_global_extra_chart01.value) and not nir_soxs_spat_solution_xy_diff_median_global_extra_chart01.value.equals(nir_soxs_spat_solution_xy_diff_median_global_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_xy_diff_median_global_extra_chart"

    if "nir_soxs_spat_solution_xy_diff_sd_global_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_xy_diff_sd_global_extra_chart00.value) and not nir_soxs_spat_solution_xy_diff_sd_global_extra_chart00.value.equals(nir_soxs_spat_solution_xy_diff_sd_global_extra_chart_tab)) or (len(nir_soxs_spat_solution_xy_diff_sd_global_extra_chart01.value) and not nir_soxs_spat_solution_xy_diff_sd_global_extra_chart01.value.equals(nir_soxs_spat_solution_xy_diff_sd_global_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_xy_diff_sd_global_extra_chart"

    if "nir_soxs_spat_solution_xy_res_median_global_ts_chart" in globals() and ((len(nir_soxs_spat_solution_xy_res_median_global_ts_chart.value) and not nir_soxs_spat_solution_xy_res_median_global_ts_chart.value.equals(nir_soxs_spat_solution_xy_res_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_xy_res_median_global_scat_chart.value) and not nir_soxs_spat_solution_xy_res_median_global_scat_chart.value.equals(nir_soxs_spat_solution_xy_res_median_global_ts_chart_tab)) or (len(nir_soxs_spat_solution_xy_res_median_global_ts2_chart.value) and not nir_soxs_spat_solution_xy_res_median_global_ts2_chart.value.equals(nir_soxs_spat_solution_xy_res_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_xy_res_median_global_ts_chart"

    if "nir_soxs_spat_solution_y_diff_median_global_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_y_diff_median_global_extra_chart00.value) and not nir_soxs_spat_solution_y_diff_median_global_extra_chart00.value.equals(nir_soxs_spat_solution_y_diff_median_global_extra_chart_tab)) or (len(nir_soxs_spat_solution_y_diff_median_global_extra_chart01.value) and not nir_soxs_spat_solution_y_diff_median_global_extra_chart01.value.equals(nir_soxs_spat_solution_y_diff_median_global_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_y_diff_median_global_extra_chart"

    if "nir_soxs_spat_solution_y_diff_sd_global_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_y_diff_sd_global_extra_chart00.value) and not nir_soxs_spat_solution_y_diff_sd_global_extra_chart00.value.equals(nir_soxs_spat_solution_y_diff_sd_global_extra_chart_tab)) or (len(nir_soxs_spat_solution_y_diff_sd_global_extra_chart01.value) and not nir_soxs_spat_solution_y_diff_sd_global_extra_chart01.value.equals(nir_soxs_spat_solution_y_diff_sd_global_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_y_diff_sd_global_extra_chart"

    if "nir_soxs_disp_solution_cpath_temp_global_ts_chart" in globals() and len(nir_soxs_disp_solution_cpath_temp_global_ts_chart.value) and not nir_soxs_disp_solution_cpath_temp_global_ts_chart.value.equals(nir_soxs_disp_solution_cpath_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_disp_solution_cpath_temp_global_ts_chart"

    if "nir_soxs_disp_solution_detector_temp_global_ts_chart" in globals() and len(nir_soxs_disp_solution_detector_temp_global_ts_chart.value) and not nir_soxs_disp_solution_detector_temp_global_ts_chart.value.equals(nir_soxs_disp_solution_detector_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_disp_solution_detector_temp_global_ts_chart"

    if "nir_soxs_disp_solution_detlines_frac_global_ts_chart" in globals() and len(nir_soxs_disp_solution_detlines_frac_global_ts_chart.value) and not nir_soxs_disp_solution_detlines_frac_global_ts_chart.value.equals(nir_soxs_disp_solution_detlines_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_disp_solution_detlines_frac_global_ts_chart"

    if "nir_soxs_disp_solution_detlines_frac_global_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_detlines_frac_global_extra_chart00.value) and not nir_soxs_disp_solution_detlines_frac_global_extra_chart00.value.equals(nir_soxs_disp_solution_detlines_frac_global_extra_chart_tab)) or (len(nir_soxs_disp_solution_detlines_frac_global_extra_chart01.value) and not nir_soxs_disp_solution_detlines_frac_global_extra_chart01.value.equals(nir_soxs_disp_solution_detlines_frac_global_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_detlines_frac_global_extra_chart"

    if "nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart" in globals() and ((len(nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart.value) and not nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart.value.equals(nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_fwhm_pin_median_global_scat_chart.value) and not nir_soxs_disp_solution_fwhm_pin_median_global_scat_chart.value.equals(nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_fwhm_pin_median_global_ts2_chart.value) and not nir_soxs_disp_solution_fwhm_pin_median_global_ts2_chart.value.equals(nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_fwhm_pin_median_global_ts_chart"

    if "nir_soxs_disp_solution_fwhm_pin_median_global_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_fwhm_pin_median_global_extra_chart00.value) and not nir_soxs_disp_solution_fwhm_pin_median_global_extra_chart00.value.equals(nir_soxs_disp_solution_fwhm_pin_median_global_extra_chart_tab)) or (len(nir_soxs_disp_solution_fwhm_pin_median_global_extra_chart01.value) and not nir_soxs_disp_solution_fwhm_pin_median_global_extra_chart01.value.equals(nir_soxs_disp_solution_fwhm_pin_median_global_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_fwhm_pin_median_global_extra_chart"

    if "nir_soxs_disp_solution_fwhm_pin_sd_global_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_fwhm_pin_sd_global_extra_chart00.value) and not nir_soxs_disp_solution_fwhm_pin_sd_global_extra_chart00.value.equals(nir_soxs_disp_solution_fwhm_pin_sd_global_extra_chart_tab)) or (len(nir_soxs_disp_solution_fwhm_pin_sd_global_extra_chart01.value) and not nir_soxs_disp_solution_fwhm_pin_sd_global_extra_chart01.value.equals(nir_soxs_disp_solution_fwhm_pin_sd_global_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_fwhm_pin_sd_global_extra_chart"

    if "nir_soxs_disp_solution_r_pin_median_global_ts_chart" in globals() and ((len(nir_soxs_disp_solution_r_pin_median_global_ts_chart.value) and not nir_soxs_disp_solution_r_pin_median_global_ts_chart.value.equals(nir_soxs_disp_solution_r_pin_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_r_pin_median_global_scat_chart.value) and not nir_soxs_disp_solution_r_pin_median_global_scat_chart.value.equals(nir_soxs_disp_solution_r_pin_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_r_pin_median_global_ts2_chart.value) and not nir_soxs_disp_solution_r_pin_median_global_ts2_chart.value.equals(nir_soxs_disp_solution_r_pin_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_r_pin_median_global_ts_chart"

    if "nir_soxs_disp_solution_r_pin_median_global_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_r_pin_median_global_extra_chart00.value) and not nir_soxs_disp_solution_r_pin_median_global_extra_chart00.value.equals(nir_soxs_disp_solution_r_pin_median_global_extra_chart_tab)) or (len(nir_soxs_disp_solution_r_pin_median_global_extra_chart01.value) and not nir_soxs_disp_solution_r_pin_median_global_extra_chart01.value.equals(nir_soxs_disp_solution_r_pin_median_global_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_r_pin_median_global_extra_chart"

    if "nir_soxs_disp_solution_r_pin_sd_global_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_r_pin_sd_global_extra_chart00.value) and not nir_soxs_disp_solution_r_pin_sd_global_extra_chart00.value.equals(nir_soxs_disp_solution_r_pin_sd_global_extra_chart_tab)) or (len(nir_soxs_disp_solution_r_pin_sd_global_extra_chart01.value) and not nir_soxs_disp_solution_r_pin_sd_global_extra_chart01.value.equals(nir_soxs_disp_solution_r_pin_sd_global_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_r_pin_sd_global_extra_chart"

    if "nir_soxs_disp_solution_x_diff_median_global_ts_chart" in globals() and ((len(nir_soxs_disp_solution_x_diff_median_global_ts_chart.value) and not nir_soxs_disp_solution_x_diff_median_global_ts_chart.value.equals(nir_soxs_disp_solution_x_diff_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_median_global_scat_chart.value) and not nir_soxs_disp_solution_x_diff_median_global_scat_chart.value.equals(nir_soxs_disp_solution_x_diff_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_median_global_ts2_chart.value) and not nir_soxs_disp_solution_x_diff_median_global_ts2_chart.value.equals(nir_soxs_disp_solution_x_diff_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_diff_median_global_ts_chart"

    if "nir_soxs_disp_solution_x_diff_median_global_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_x_diff_median_global_extra_chart00.value) and not nir_soxs_disp_solution_x_diff_median_global_extra_chart00.value.equals(nir_soxs_disp_solution_x_diff_median_global_extra_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_median_global_extra_chart01.value) and not nir_soxs_disp_solution_x_diff_median_global_extra_chart01.value.equals(nir_soxs_disp_solution_x_diff_median_global_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_diff_median_global_extra_chart"

    if "nir_soxs_disp_solution_x_diff_sd_global_ts_chart" in globals() and ((len(nir_soxs_disp_solution_x_diff_sd_global_ts_chart.value) and not nir_soxs_disp_solution_x_diff_sd_global_ts_chart.value.equals(nir_soxs_disp_solution_x_diff_sd_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_sd_global_scat_chart.value) and not nir_soxs_disp_solution_x_diff_sd_global_scat_chart.value.equals(nir_soxs_disp_solution_x_diff_sd_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_sd_global_ts2_chart.value) and not nir_soxs_disp_solution_x_diff_sd_global_ts2_chart.value.equals(nir_soxs_disp_solution_x_diff_sd_global_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_diff_sd_global_ts_chart"

    if "nir_soxs_disp_solution_x_diff_sd_global_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_x_diff_sd_global_extra_chart00.value) and not nir_soxs_disp_solution_x_diff_sd_global_extra_chart00.value.equals(nir_soxs_disp_solution_x_diff_sd_global_extra_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_sd_global_extra_chart01.value) and not nir_soxs_disp_solution_x_diff_sd_global_extra_chart01.value.equals(nir_soxs_disp_solution_x_diff_sd_global_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_diff_sd_global_extra_chart"

    if "nir_soxs_disp_solution_x_res_median_global_ts_chart" in globals() and ((len(nir_soxs_disp_solution_x_res_median_global_ts_chart.value) and not nir_soxs_disp_solution_x_res_median_global_ts_chart.value.equals(nir_soxs_disp_solution_x_res_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_res_median_global_scat_chart.value) and not nir_soxs_disp_solution_x_res_median_global_scat_chart.value.equals(nir_soxs_disp_solution_x_res_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_res_median_global_ts2_chart.value) and not nir_soxs_disp_solution_x_res_median_global_ts2_chart.value.equals(nir_soxs_disp_solution_x_res_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_res_median_global_ts_chart"

    if "nir_soxs_disp_solution_x_res_sd_global_ts_chart" in globals() and ((len(nir_soxs_disp_solution_x_res_sd_global_ts_chart.value) and not nir_soxs_disp_solution_x_res_sd_global_ts_chart.value.equals(nir_soxs_disp_solution_x_res_sd_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_res_sd_global_scat_chart.value) and not nir_soxs_disp_solution_x_res_sd_global_scat_chart.value.equals(nir_soxs_disp_solution_x_res_sd_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_res_sd_global_ts2_chart.value) and not nir_soxs_disp_solution_x_res_sd_global_ts2_chart.value.equals(nir_soxs_disp_solution_x_res_sd_global_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_res_sd_global_ts_chart"

    if "nir_soxs_disp_solution_xy_diff_median_global_ts_chart" in globals() and ((len(nir_soxs_disp_solution_xy_diff_median_global_ts_chart.value) and not nir_soxs_disp_solution_xy_diff_median_global_ts_chart.value.equals(nir_soxs_disp_solution_xy_diff_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_xy_diff_median_global_scat_chart.value) and not nir_soxs_disp_solution_xy_diff_median_global_scat_chart.value.equals(nir_soxs_disp_solution_xy_diff_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_xy_diff_median_global_ts2_chart.value) and not nir_soxs_disp_solution_xy_diff_median_global_ts2_chart.value.equals(nir_soxs_disp_solution_xy_diff_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_xy_diff_median_global_ts_chart"

    if "nir_soxs_disp_solution_xy_diff_median_global_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_xy_diff_median_global_extra_chart00.value) and not nir_soxs_disp_solution_xy_diff_median_global_extra_chart00.value.equals(nir_soxs_disp_solution_xy_diff_median_global_extra_chart_tab)) or (len(nir_soxs_disp_solution_xy_diff_median_global_extra_chart01.value) and not nir_soxs_disp_solution_xy_diff_median_global_extra_chart01.value.equals(nir_soxs_disp_solution_xy_diff_median_global_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_xy_diff_median_global_extra_chart"

    if "nir_soxs_disp_solution_xy_diff_sd_global_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_xy_diff_sd_global_extra_chart00.value) and not nir_soxs_disp_solution_xy_diff_sd_global_extra_chart00.value.equals(nir_soxs_disp_solution_xy_diff_sd_global_extra_chart_tab)) or (len(nir_soxs_disp_solution_xy_diff_sd_global_extra_chart01.value) and not nir_soxs_disp_solution_xy_diff_sd_global_extra_chart01.value.equals(nir_soxs_disp_solution_xy_diff_sd_global_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_xy_diff_sd_global_extra_chart"

    if "nir_soxs_disp_solution_xy_res_median_global_ts_chart" in globals() and ((len(nir_soxs_disp_solution_xy_res_median_global_ts_chart.value) and not nir_soxs_disp_solution_xy_res_median_global_ts_chart.value.equals(nir_soxs_disp_solution_xy_res_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_xy_res_median_global_scat_chart.value) and not nir_soxs_disp_solution_xy_res_median_global_scat_chart.value.equals(nir_soxs_disp_solution_xy_res_median_global_ts_chart_tab)) or (len(nir_soxs_disp_solution_xy_res_median_global_ts2_chart.value) and not nir_soxs_disp_solution_xy_res_median_global_ts2_chart.value.equals(nir_soxs_disp_solution_xy_res_median_global_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_xy_res_median_global_ts_chart"

    if "nir_soxs_disp_solution_y_diff_median_global_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_y_diff_median_global_extra_chart00.value) and not nir_soxs_disp_solution_y_diff_median_global_extra_chart00.value.equals(nir_soxs_disp_solution_y_diff_median_global_extra_chart_tab)) or (len(nir_soxs_disp_solution_y_diff_median_global_extra_chart01.value) and not nir_soxs_disp_solution_y_diff_median_global_extra_chart01.value.equals(nir_soxs_disp_solution_y_diff_median_global_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_y_diff_median_global_extra_chart"

    if "nir_soxs_disp_solution_y_diff_sd_global_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_y_diff_sd_global_extra_chart00.value) and not nir_soxs_disp_solution_y_diff_sd_global_extra_chart00.value.equals(nir_soxs_disp_solution_y_diff_sd_global_extra_chart_tab)) or (len(nir_soxs_disp_solution_y_diff_sd_global_extra_chart01.value) and not nir_soxs_disp_solution_y_diff_sd_global_extra_chart01.value.equals(nir_soxs_disp_solution_y_diff_sd_global_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_y_diff_sd_global_extra_chart"

    if "nir_soxs_mdark_cpath_temp_global_ts_chart" in globals() and len(nir_soxs_mdark_cpath_temp_global_ts_chart.value) and not nir_soxs_mdark_cpath_temp_global_ts_chart.value.equals(nir_soxs_mdark_cpath_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_mdark_cpath_temp_global_ts_chart"

    if "nir_soxs_mdark_detector_temp_global_ts_chart" in globals() and len(nir_soxs_mdark_detector_temp_global_ts_chart.value) and not nir_soxs_mdark_detector_temp_global_ts_chart.value.equals(nir_soxs_mdark_detector_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_mdark_detector_temp_global_ts_chart"

    if "nir_soxs_mdark_hotpix_frac_global_ts_chart" in globals() and len(nir_soxs_mdark_hotpix_frac_global_ts_chart.value) and not nir_soxs_mdark_hotpix_frac_global_ts_chart.value.equals(nir_soxs_mdark_hotpix_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_mdark_hotpix_frac_global_ts_chart"

    if "nir_soxs_mdark_hotpix_frac_global_extra_chart00" in globals() and ((len(nir_soxs_mdark_hotpix_frac_global_extra_chart00.value) and not nir_soxs_mdark_hotpix_frac_global_extra_chart00.value.equals(nir_soxs_mdark_hotpix_frac_global_extra_chart_tab)) or (len(nir_soxs_mdark_hotpix_frac_global_extra_chart01.value) and not nir_soxs_mdark_hotpix_frac_global_extra_chart01.value.equals(nir_soxs_mdark_hotpix_frac_global_extra_chart_tab))):
        update_uuid = "nir_soxs_mdark_hotpix_frac_global_extra_chart"

    if "nir_soxs_mdark_mdark_median_global_ts_chart" in globals() and len(nir_soxs_mdark_mdark_median_global_ts_chart.value) and not nir_soxs_mdark_mdark_median_global_ts_chart.value.equals(nir_soxs_mdark_mdark_median_global_ts_chart_tab):
        update_uuid = "nir_soxs_mdark_mdark_median_global_ts_chart"

    if "nir_soxs_mdark_mdark_median_global_extra_chart00" in globals() and ((len(nir_soxs_mdark_mdark_median_global_extra_chart00.value) and not nir_soxs_mdark_mdark_median_global_extra_chart00.value.equals(nir_soxs_mdark_mdark_median_global_extra_chart_tab)) or (len(nir_soxs_mdark_mdark_median_global_extra_chart01.value) and not nir_soxs_mdark_mdark_median_global_extra_chart01.value.equals(nir_soxs_mdark_mdark_median_global_extra_chart_tab))):
        update_uuid = "nir_soxs_mdark_mdark_median_global_extra_chart"

    if "nir_soxs_mdark_raw_ron_global_ts_chart" in globals() and len(nir_soxs_mdark_raw_ron_global_ts_chart.value) and not nir_soxs_mdark_raw_ron_global_ts_chart.value.equals(nir_soxs_mdark_raw_ron_global_ts_chart_tab):
        update_uuid = "nir_soxs_mdark_raw_ron_global_ts_chart"

    if "nir_soxs_mdark_raw_ron_global_extra_chart00" in globals() and ((len(nir_soxs_mdark_raw_ron_global_extra_chart00.value) and not nir_soxs_mdark_raw_ron_global_extra_chart00.value.equals(nir_soxs_mdark_raw_ron_global_extra_chart_tab)) or (len(nir_soxs_mdark_raw_ron_global_extra_chart01.value) and not nir_soxs_mdark_raw_ron_global_extra_chart01.value.equals(nir_soxs_mdark_raw_ron_global_extra_chart_tab))):
        update_uuid = "nir_soxs_mdark_raw_ron_global_extra_chart"

    if "nir_soxs_order_centres_cpath_temp_global_ts_chart" in globals() and len(nir_soxs_order_centres_cpath_temp_global_ts_chart.value) and not nir_soxs_order_centres_cpath_temp_global_ts_chart.value.equals(nir_soxs_order_centres_cpath_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_order_centres_cpath_temp_global_ts_chart"

    if "nir_soxs_order_centres_detector_temp_global_ts_chart" in globals() and len(nir_soxs_order_centres_detector_temp_global_ts_chart.value) and not nir_soxs_order_centres_detector_temp_global_ts_chart.value.equals(nir_soxs_order_centres_detector_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_order_centres_detector_temp_global_ts_chart"

    if "nir_soxs_order_centres_n_orders_global_ts_chart" in globals() and len(nir_soxs_order_centres_n_orders_global_ts_chart.value) and not nir_soxs_order_centres_n_orders_global_ts_chart.value.equals(nir_soxs_order_centres_n_orders_global_ts_chart_tab):
        update_uuid = "nir_soxs_order_centres_n_orders_global_ts_chart"

    if "nir_soxs_order_centres_samples_det_frac_global_ts_chart" in globals() and len(nir_soxs_order_centres_samples_det_frac_global_ts_chart.value) and not nir_soxs_order_centres_samples_det_frac_global_ts_chart.value.equals(nir_soxs_order_centres_samples_det_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_order_centres_samples_det_frac_global_ts_chart"

    if "nir_soxs_order_centres_y_res_sd_global_ts_chart" in globals() and len(nir_soxs_order_centres_y_res_sd_global_ts_chart.value) and not nir_soxs_order_centres_y_res_sd_global_ts_chart.value.equals(nir_soxs_order_centres_y_res_sd_global_ts_chart_tab):
        update_uuid = "nir_soxs_order_centres_y_res_sd_global_ts_chart"

    if "nir_soxs_nod_std_badpix_frac_global_ts_chart" in globals() and len(nir_soxs_nod_std_badpix_frac_global_ts_chart.value) and not nir_soxs_nod_std_badpix_frac_global_ts_chart.value.equals(nir_soxs_nod_std_badpix_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_badpix_frac_global_ts_chart"

    if "nir_soxs_nod_std_cpath_temp_global_ts_chart" in globals() and len(nir_soxs_nod_std_cpath_temp_global_ts_chart.value) and not nir_soxs_nod_std_cpath_temp_global_ts_chart.value.equals(nir_soxs_nod_std_cpath_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_cpath_temp_global_ts_chart"

    if "nir_soxs_nod_std_detector_temp_global_ts_chart" in globals() and len(nir_soxs_nod_std_detector_temp_global_ts_chart.value) and not nir_soxs_nod_std_detector_temp_global_ts_chart.value.equals(nir_soxs_nod_std_detector_temp_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_detector_temp_global_ts_chart"

    if "nir_soxs_nod_std_eff_median_global_ts_chart" in globals() and len(nir_soxs_nod_std_eff_median_global_ts_chart.value) and not nir_soxs_nod_std_eff_median_global_ts_chart.value.equals(nir_soxs_nod_std_eff_median_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_eff_median_global_ts_chart"

    if "nir_soxs_nod_std_inner_order_pix_mean_global_ts_chart" in globals() and len(nir_soxs_nod_std_inner_order_pix_mean_global_ts_chart.value) and not nir_soxs_nod_std_inner_order_pix_mean_global_ts_chart.value.equals(nir_soxs_nod_std_inner_order_pix_mean_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_inner_order_pix_mean_global_ts_chart"

    if "nir_soxs_nod_std_n_orders_global_ts_chart" in globals() and len(nir_soxs_nod_std_n_orders_global_ts_chart.value) and not nir_soxs_nod_std_n_orders_global_ts_chart.value.equals(nir_soxs_nod_std_n_orders_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_n_orders_global_ts_chart"

    if "nir_soxs_nod_std_samples_clip_frac_global_ts_chart" in globals() and len(nir_soxs_nod_std_samples_clip_frac_global_ts_chart.value) and not nir_soxs_nod_std_samples_clip_frac_global_ts_chart.value.equals(nir_soxs_nod_std_samples_clip_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_samples_clip_frac_global_ts_chart"

    if "nir_soxs_nod_std_samples_det_frac_global_ts_chart" in globals() and len(nir_soxs_nod_std_samples_det_frac_global_ts_chart.value) and not nir_soxs_nod_std_samples_det_frac_global_ts_chart.value.equals(nir_soxs_nod_std_samples_det_frac_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_samples_det_frac_global_ts_chart"

    if "nir_soxs_nod_std_snr_median_global_ts_chart" in globals() and len(nir_soxs_nod_std_snr_median_global_ts_chart.value) and not nir_soxs_nod_std_snr_median_global_ts_chart.value.equals(nir_soxs_nod_std_snr_median_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_snr_median_global_ts_chart"

    if "nir_soxs_nod_std_y_res_median_global_ts_chart" in globals() and len(nir_soxs_nod_std_y_res_median_global_ts_chart.value) and not nir_soxs_nod_std_y_res_median_global_ts_chart.value.equals(nir_soxs_nod_std_y_res_median_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_y_res_median_global_ts_chart"

    if "nir_soxs_nod_std_y_res_sd_global_ts_chart" in globals() and len(nir_soxs_nod_std_y_res_sd_global_ts_chart.value) and not nir_soxs_nod_std_y_res_sd_global_ts_chart.value.equals(nir_soxs_nod_std_y_res_sd_global_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_y_res_sd_global_ts_chart"

    if "vis_soxs_nod_badpix_frac_global_ts_chart" in globals() and len(vis_soxs_nod_badpix_frac_global_ts_chart.value) and not vis_soxs_nod_badpix_frac_global_ts_chart.value.equals(vis_soxs_nod_badpix_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_badpix_frac_global_ts_chart"

    if "vis_soxs_nod_cpath_temp_global_ts_chart" in globals() and len(vis_soxs_nod_cpath_temp_global_ts_chart.value) and not vis_soxs_nod_cpath_temp_global_ts_chart.value.equals(vis_soxs_nod_cpath_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_cpath_temp_global_ts_chart"

    if "vis_soxs_nod_detector_temp_global_ts_chart" in globals() and len(vis_soxs_nod_detector_temp_global_ts_chart.value) and not vis_soxs_nod_detector_temp_global_ts_chart.value.equals(vis_soxs_nod_detector_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_detector_temp_global_ts_chart"

    if "vis_soxs_nod_inner_order_pix_mean_global_ts_chart" in globals() and len(vis_soxs_nod_inner_order_pix_mean_global_ts_chart.value) and not vis_soxs_nod_inner_order_pix_mean_global_ts_chart.value.equals(vis_soxs_nod_inner_order_pix_mean_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_inner_order_pix_mean_global_ts_chart"

    if "vis_soxs_nod_n_orders_global_ts_chart" in globals() and len(vis_soxs_nod_n_orders_global_ts_chart.value) and not vis_soxs_nod_n_orders_global_ts_chart.value.equals(vis_soxs_nod_n_orders_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_n_orders_global_ts_chart"

    if "vis_soxs_nod_samples_clip_frac_global_ts_chart" in globals() and len(vis_soxs_nod_samples_clip_frac_global_ts_chart.value) and not vis_soxs_nod_samples_clip_frac_global_ts_chart.value.equals(vis_soxs_nod_samples_clip_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_samples_clip_frac_global_ts_chart"

    if "vis_soxs_nod_samples_det_frac_global_ts_chart" in globals() and len(vis_soxs_nod_samples_det_frac_global_ts_chart.value) and not vis_soxs_nod_samples_det_frac_global_ts_chart.value.equals(vis_soxs_nod_samples_det_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_samples_det_frac_global_ts_chart"

    if "vis_soxs_nod_snr_median_global_ts_chart" in globals() and len(vis_soxs_nod_snr_median_global_ts_chart.value) and not vis_soxs_nod_snr_median_global_ts_chart.value.equals(vis_soxs_nod_snr_median_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_snr_median_global_ts_chart"

    if "vis_soxs_nod_x_res_median_global_ts_chart" in globals() and len(vis_soxs_nod_x_res_median_global_ts_chart.value) and not vis_soxs_nod_x_res_median_global_ts_chart.value.equals(vis_soxs_nod_x_res_median_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_x_res_median_global_ts_chart"

    if "vis_soxs_nod_x_res_sd_global_ts_chart" in globals() and len(vis_soxs_nod_x_res_sd_global_ts_chart.value) and not vis_soxs_nod_x_res_sd_global_ts_chart.value.equals(vis_soxs_nod_x_res_sd_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_x_res_sd_global_ts_chart"

    if "vis_soxs_order_centres_cpath_temp_global_ts_chart" in globals() and len(vis_soxs_order_centres_cpath_temp_global_ts_chart.value) and not vis_soxs_order_centres_cpath_temp_global_ts_chart.value.equals(vis_soxs_order_centres_cpath_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_order_centres_cpath_temp_global_ts_chart"

    if "vis_soxs_order_centres_detector_temp_global_ts_chart" in globals() and len(vis_soxs_order_centres_detector_temp_global_ts_chart.value) and not vis_soxs_order_centres_detector_temp_global_ts_chart.value.equals(vis_soxs_order_centres_detector_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_order_centres_detector_temp_global_ts_chart"

    if "vis_soxs_order_centres_n_orders_global_ts_chart" in globals() and len(vis_soxs_order_centres_n_orders_global_ts_chart.value) and not vis_soxs_order_centres_n_orders_global_ts_chart.value.equals(vis_soxs_order_centres_n_orders_global_ts_chart_tab):
        update_uuid = "vis_soxs_order_centres_n_orders_global_ts_chart"

    if "vis_soxs_order_centres_samples_det_frac_global_ts_chart" in globals() and len(vis_soxs_order_centres_samples_det_frac_global_ts_chart.value) and not vis_soxs_order_centres_samples_det_frac_global_ts_chart.value.equals(vis_soxs_order_centres_samples_det_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_order_centres_samples_det_frac_global_ts_chart"

    if "vis_soxs_order_centres_x_res_sd_global_ts_chart" in globals() and len(vis_soxs_order_centres_x_res_sd_global_ts_chart.value) and not vis_soxs_order_centres_x_res_sd_global_ts_chart.value.equals(vis_soxs_order_centres_x_res_sd_global_ts_chart_tab):
        update_uuid = "vis_soxs_order_centres_x_res_sd_global_ts_chart"

    if "vis_soxs_mbias_badpix_frac_global_ts_chart" in globals() and len(vis_soxs_mbias_badpix_frac_global_ts_chart.value) and not vis_soxs_mbias_badpix_frac_global_ts_chart.value.equals(vis_soxs_mbias_badpix_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_mbias_badpix_frac_global_ts_chart"

    if "vis_soxs_mbias_cpath_temp_global_ts_chart" in globals() and len(vis_soxs_mbias_cpath_temp_global_ts_chart.value) and not vis_soxs_mbias_cpath_temp_global_ts_chart.value.equals(vis_soxs_mbias_cpath_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_mbias_cpath_temp_global_ts_chart"

    if "vis_soxs_mbias_detector_temp_global_ts_chart" in globals() and len(vis_soxs_mbias_detector_temp_global_ts_chart.value) and not vis_soxs_mbias_detector_temp_global_ts_chart.value.equals(vis_soxs_mbias_detector_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_mbias_detector_temp_global_ts_chart"

    if "vis_soxs_mbias_fpn_fracmax_global_ts_chart" in globals() and len(vis_soxs_mbias_fpn_fracmax_global_ts_chart.value) and not vis_soxs_mbias_fpn_fracmax_global_ts_chart.value.equals(vis_soxs_mbias_fpn_fracmax_global_ts_chart_tab):
        update_uuid = "vis_soxs_mbias_fpn_fracmax_global_ts_chart"

    if "vis_soxs_mbias_master_ron_global_ts_chart" in globals() and len(vis_soxs_mbias_master_ron_global_ts_chart.value) and not vis_soxs_mbias_master_ron_global_ts_chart.value.equals(vis_soxs_mbias_master_ron_global_ts_chart_tab):
        update_uuid = "vis_soxs_mbias_master_ron_global_ts_chart"

    if "vis_soxs_mbias_master_ron_global_extra_chart00" in globals() and ((len(vis_soxs_mbias_master_ron_global_extra_chart00.value) and not vis_soxs_mbias_master_ron_global_extra_chart00.value.equals(vis_soxs_mbias_master_ron_global_extra_chart_tab)) or (len(vis_soxs_mbias_master_ron_global_extra_chart01.value) and not vis_soxs_mbias_master_ron_global_extra_chart01.value.equals(vis_soxs_mbias_master_ron_global_extra_chart_tab))):
        update_uuid = "vis_soxs_mbias_master_ron_global_extra_chart"

    if "vis_soxs_mbias_mbias_median_global_ts_chart" in globals() and len(vis_soxs_mbias_mbias_median_global_ts_chart.value) and not vis_soxs_mbias_mbias_median_global_ts_chart.value.equals(vis_soxs_mbias_mbias_median_global_ts_chart_tab):
        update_uuid = "vis_soxs_mbias_mbias_median_global_ts_chart"

    if "vis_soxs_mbias_raw_ron_global_ts_chart" in globals() and len(vis_soxs_mbias_raw_ron_global_ts_chart.value) and not vis_soxs_mbias_raw_ron_global_ts_chart.value.equals(vis_soxs_mbias_raw_ron_global_ts_chart_tab):
        update_uuid = "vis_soxs_mbias_raw_ron_global_ts_chart"

    if "vis_soxs_mbias_raw_ron_global_extra_chart00" in globals() and ((len(vis_soxs_mbias_raw_ron_global_extra_chart00.value) and not vis_soxs_mbias_raw_ron_global_extra_chart00.value.equals(vis_soxs_mbias_raw_ron_global_extra_chart_tab)) or (len(vis_soxs_mbias_raw_ron_global_extra_chart01.value) and not vis_soxs_mbias_raw_ron_global_extra_chart01.value.equals(vis_soxs_mbias_raw_ron_global_extra_chart_tab))):
        update_uuid = "vis_soxs_mbias_raw_ron_global_extra_chart"

    if "vis_soxs_mbias_structx_global_ts_chart" in globals() and ((len(vis_soxs_mbias_structx_global_ts_chart.value) and not vis_soxs_mbias_structx_global_ts_chart.value.equals(vis_soxs_mbias_structx_global_ts_chart_tab)) or (len(vis_soxs_mbias_structx_global_scat_chart.value) and not vis_soxs_mbias_structx_global_scat_chart.value.equals(vis_soxs_mbias_structx_global_ts_chart_tab)) or (len(vis_soxs_mbias_structx_global_ts2_chart.value) and not vis_soxs_mbias_structx_global_ts2_chart.value.equals(vis_soxs_mbias_structx_global_ts_chart_tab))):
        update_uuid = "vis_soxs_mbias_structx_global_ts_chart"

    if "vis_soxs_spat_solution_cpath_temp_global_ts_chart" in globals() and len(vis_soxs_spat_solution_cpath_temp_global_ts_chart.value) and not vis_soxs_spat_solution_cpath_temp_global_ts_chart.value.equals(vis_soxs_spat_solution_cpath_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_spat_solution_cpath_temp_global_ts_chart"

    if "vis_soxs_spat_solution_detector_temp_global_ts_chart" in globals() and len(vis_soxs_spat_solution_detector_temp_global_ts_chart.value) and not vis_soxs_spat_solution_detector_temp_global_ts_chart.value.equals(vis_soxs_spat_solution_detector_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_spat_solution_detector_temp_global_ts_chart"

    if "vis_soxs_spat_solution_detlines_frac_global_ts_chart" in globals() and len(vis_soxs_spat_solution_detlines_frac_global_ts_chart.value) and not vis_soxs_spat_solution_detlines_frac_global_ts_chart.value.equals(vis_soxs_spat_solution_detlines_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_spat_solution_detlines_frac_global_ts_chart"

    if "vis_soxs_spat_solution_detlines_frac_global_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_detlines_frac_global_extra_chart00.value) and not vis_soxs_spat_solution_detlines_frac_global_extra_chart00.value.equals(vis_soxs_spat_solution_detlines_frac_global_extra_chart_tab)) or (len(vis_soxs_spat_solution_detlines_frac_global_extra_chart01.value) and not vis_soxs_spat_solution_detlines_frac_global_extra_chart01.value.equals(vis_soxs_spat_solution_detlines_frac_global_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_detlines_frac_global_extra_chart"

    if "vis_soxs_spat_solution_fwhm_pin_median_global_ts_chart" in globals() and ((len(vis_soxs_spat_solution_fwhm_pin_median_global_ts_chart.value) and not vis_soxs_spat_solution_fwhm_pin_median_global_ts_chart.value.equals(vis_soxs_spat_solution_fwhm_pin_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_fwhm_pin_median_global_scat_chart.value) and not vis_soxs_spat_solution_fwhm_pin_median_global_scat_chart.value.equals(vis_soxs_spat_solution_fwhm_pin_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_fwhm_pin_median_global_ts2_chart.value) and not vis_soxs_spat_solution_fwhm_pin_median_global_ts2_chart.value.equals(vis_soxs_spat_solution_fwhm_pin_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_fwhm_pin_median_global_ts_chart"

    if "vis_soxs_spat_solution_fwhm_pin_median_global_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_fwhm_pin_median_global_extra_chart00.value) and not vis_soxs_spat_solution_fwhm_pin_median_global_extra_chart00.value.equals(vis_soxs_spat_solution_fwhm_pin_median_global_extra_chart_tab)) or (len(vis_soxs_spat_solution_fwhm_pin_median_global_extra_chart01.value) and not vis_soxs_spat_solution_fwhm_pin_median_global_extra_chart01.value.equals(vis_soxs_spat_solution_fwhm_pin_median_global_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_fwhm_pin_median_global_extra_chart"

    if "vis_soxs_spat_solution_fwhm_pin_sd_global_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_fwhm_pin_sd_global_extra_chart00.value) and not vis_soxs_spat_solution_fwhm_pin_sd_global_extra_chart00.value.equals(vis_soxs_spat_solution_fwhm_pin_sd_global_extra_chart_tab)) or (len(vis_soxs_spat_solution_fwhm_pin_sd_global_extra_chart01.value) and not vis_soxs_spat_solution_fwhm_pin_sd_global_extra_chart01.value.equals(vis_soxs_spat_solution_fwhm_pin_sd_global_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_fwhm_pin_sd_global_extra_chart"

    if "vis_soxs_spat_solution_goodlines_frac_global_ts_chart" in globals() and len(vis_soxs_spat_solution_goodlines_frac_global_ts_chart.value) and not vis_soxs_spat_solution_goodlines_frac_global_ts_chart.value.equals(vis_soxs_spat_solution_goodlines_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_spat_solution_goodlines_frac_global_ts_chart"

    if "vis_soxs_spat_solution_pinhole_count_min_global_ts_chart" in globals() and len(vis_soxs_spat_solution_pinhole_count_min_global_ts_chart.value) and not vis_soxs_spat_solution_pinhole_count_min_global_ts_chart.value.equals(vis_soxs_spat_solution_pinhole_count_min_global_ts_chart_tab):
        update_uuid = "vis_soxs_spat_solution_pinhole_count_min_global_ts_chart"

    if "vis_soxs_spat_solution_r_pin_median_global_ts_chart" in globals() and ((len(vis_soxs_spat_solution_r_pin_median_global_ts_chart.value) and not vis_soxs_spat_solution_r_pin_median_global_ts_chart.value.equals(vis_soxs_spat_solution_r_pin_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_r_pin_median_global_scat_chart.value) and not vis_soxs_spat_solution_r_pin_median_global_scat_chart.value.equals(vis_soxs_spat_solution_r_pin_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_r_pin_median_global_ts2_chart.value) and not vis_soxs_spat_solution_r_pin_median_global_ts2_chart.value.equals(vis_soxs_spat_solution_r_pin_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_r_pin_median_global_ts_chart"

    if "vis_soxs_spat_solution_r_pin_median_global_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_r_pin_median_global_extra_chart00.value) and not vis_soxs_spat_solution_r_pin_median_global_extra_chart00.value.equals(vis_soxs_spat_solution_r_pin_median_global_extra_chart_tab)) or (len(vis_soxs_spat_solution_r_pin_median_global_extra_chart01.value) and not vis_soxs_spat_solution_r_pin_median_global_extra_chart01.value.equals(vis_soxs_spat_solution_r_pin_median_global_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_r_pin_median_global_extra_chart"

    if "vis_soxs_spat_solution_r_pin_sd_global_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_r_pin_sd_global_extra_chart00.value) and not vis_soxs_spat_solution_r_pin_sd_global_extra_chart00.value.equals(vis_soxs_spat_solution_r_pin_sd_global_extra_chart_tab)) or (len(vis_soxs_spat_solution_r_pin_sd_global_extra_chart01.value) and not vis_soxs_spat_solution_r_pin_sd_global_extra_chart01.value.equals(vis_soxs_spat_solution_r_pin_sd_global_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_r_pin_sd_global_extra_chart"

    if "vis_soxs_spat_solution_x_diff_median_global_ts_chart" in globals() and ((len(vis_soxs_spat_solution_x_diff_median_global_ts_chart.value) and not vis_soxs_spat_solution_x_diff_median_global_ts_chart.value.equals(vis_soxs_spat_solution_x_diff_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_median_global_scat_chart.value) and not vis_soxs_spat_solution_x_diff_median_global_scat_chart.value.equals(vis_soxs_spat_solution_x_diff_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_median_global_ts2_chart.value) and not vis_soxs_spat_solution_x_diff_median_global_ts2_chart.value.equals(vis_soxs_spat_solution_x_diff_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_diff_median_global_ts_chart"

    if "vis_soxs_spat_solution_x_diff_median_global_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_x_diff_median_global_extra_chart00.value) and not vis_soxs_spat_solution_x_diff_median_global_extra_chart00.value.equals(vis_soxs_spat_solution_x_diff_median_global_extra_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_median_global_extra_chart01.value) and not vis_soxs_spat_solution_x_diff_median_global_extra_chart01.value.equals(vis_soxs_spat_solution_x_diff_median_global_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_diff_median_global_extra_chart"

    if "vis_soxs_spat_solution_x_diff_sd_global_ts_chart" in globals() and ((len(vis_soxs_spat_solution_x_diff_sd_global_ts_chart.value) and not vis_soxs_spat_solution_x_diff_sd_global_ts_chart.value.equals(vis_soxs_spat_solution_x_diff_sd_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_sd_global_scat_chart.value) and not vis_soxs_spat_solution_x_diff_sd_global_scat_chart.value.equals(vis_soxs_spat_solution_x_diff_sd_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_sd_global_ts2_chart.value) and not vis_soxs_spat_solution_x_diff_sd_global_ts2_chart.value.equals(vis_soxs_spat_solution_x_diff_sd_global_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_diff_sd_global_ts_chart"

    if "vis_soxs_spat_solution_x_diff_sd_global_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_x_diff_sd_global_extra_chart00.value) and not vis_soxs_spat_solution_x_diff_sd_global_extra_chart00.value.equals(vis_soxs_spat_solution_x_diff_sd_global_extra_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_sd_global_extra_chart01.value) and not vis_soxs_spat_solution_x_diff_sd_global_extra_chart01.value.equals(vis_soxs_spat_solution_x_diff_sd_global_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_diff_sd_global_extra_chart"

    if "vis_soxs_spat_solution_x_res_median_global_ts_chart" in globals() and ((len(vis_soxs_spat_solution_x_res_median_global_ts_chart.value) and not vis_soxs_spat_solution_x_res_median_global_ts_chart.value.equals(vis_soxs_spat_solution_x_res_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_res_median_global_scat_chart.value) and not vis_soxs_spat_solution_x_res_median_global_scat_chart.value.equals(vis_soxs_spat_solution_x_res_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_res_median_global_ts2_chart.value) and not vis_soxs_spat_solution_x_res_median_global_ts2_chart.value.equals(vis_soxs_spat_solution_x_res_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_res_median_global_ts_chart"

    if "vis_soxs_spat_solution_x_res_sd_global_ts_chart" in globals() and ((len(vis_soxs_spat_solution_x_res_sd_global_ts_chart.value) and not vis_soxs_spat_solution_x_res_sd_global_ts_chart.value.equals(vis_soxs_spat_solution_x_res_sd_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_res_sd_global_scat_chart.value) and not vis_soxs_spat_solution_x_res_sd_global_scat_chart.value.equals(vis_soxs_spat_solution_x_res_sd_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_res_sd_global_ts2_chart.value) and not vis_soxs_spat_solution_x_res_sd_global_ts2_chart.value.equals(vis_soxs_spat_solution_x_res_sd_global_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_res_sd_global_ts_chart"

    if "vis_soxs_spat_solution_xy_diff_median_global_ts_chart" in globals() and ((len(vis_soxs_spat_solution_xy_diff_median_global_ts_chart.value) and not vis_soxs_spat_solution_xy_diff_median_global_ts_chart.value.equals(vis_soxs_spat_solution_xy_diff_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_xy_diff_median_global_scat_chart.value) and not vis_soxs_spat_solution_xy_diff_median_global_scat_chart.value.equals(vis_soxs_spat_solution_xy_diff_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_xy_diff_median_global_ts2_chart.value) and not vis_soxs_spat_solution_xy_diff_median_global_ts2_chart.value.equals(vis_soxs_spat_solution_xy_diff_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_xy_diff_median_global_ts_chart"

    if "vis_soxs_spat_solution_xy_diff_median_global_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_xy_diff_median_global_extra_chart00.value) and not vis_soxs_spat_solution_xy_diff_median_global_extra_chart00.value.equals(vis_soxs_spat_solution_xy_diff_median_global_extra_chart_tab)) or (len(vis_soxs_spat_solution_xy_diff_median_global_extra_chart01.value) and not vis_soxs_spat_solution_xy_diff_median_global_extra_chart01.value.equals(vis_soxs_spat_solution_xy_diff_median_global_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_xy_diff_median_global_extra_chart"

    if "vis_soxs_spat_solution_xy_diff_sd_global_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_xy_diff_sd_global_extra_chart00.value) and not vis_soxs_spat_solution_xy_diff_sd_global_extra_chart00.value.equals(vis_soxs_spat_solution_xy_diff_sd_global_extra_chart_tab)) or (len(vis_soxs_spat_solution_xy_diff_sd_global_extra_chart01.value) and not vis_soxs_spat_solution_xy_diff_sd_global_extra_chart01.value.equals(vis_soxs_spat_solution_xy_diff_sd_global_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_xy_diff_sd_global_extra_chart"

    if "vis_soxs_spat_solution_xy_res_median_global_ts_chart" in globals() and ((len(vis_soxs_spat_solution_xy_res_median_global_ts_chart.value) and not vis_soxs_spat_solution_xy_res_median_global_ts_chart.value.equals(vis_soxs_spat_solution_xy_res_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_xy_res_median_global_scat_chart.value) and not vis_soxs_spat_solution_xy_res_median_global_scat_chart.value.equals(vis_soxs_spat_solution_xy_res_median_global_ts_chart_tab)) or (len(vis_soxs_spat_solution_xy_res_median_global_ts2_chart.value) and not vis_soxs_spat_solution_xy_res_median_global_ts2_chart.value.equals(vis_soxs_spat_solution_xy_res_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_xy_res_median_global_ts_chart"

    if "vis_soxs_spat_solution_y_diff_median_global_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_y_diff_median_global_extra_chart00.value) and not vis_soxs_spat_solution_y_diff_median_global_extra_chart00.value.equals(vis_soxs_spat_solution_y_diff_median_global_extra_chart_tab)) or (len(vis_soxs_spat_solution_y_diff_median_global_extra_chart01.value) and not vis_soxs_spat_solution_y_diff_median_global_extra_chart01.value.equals(vis_soxs_spat_solution_y_diff_median_global_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_y_diff_median_global_extra_chart"

    if "vis_soxs_spat_solution_y_diff_sd_global_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_y_diff_sd_global_extra_chart00.value) and not vis_soxs_spat_solution_y_diff_sd_global_extra_chart00.value.equals(vis_soxs_spat_solution_y_diff_sd_global_extra_chart_tab)) or (len(vis_soxs_spat_solution_y_diff_sd_global_extra_chart01.value) and not vis_soxs_spat_solution_y_diff_sd_global_extra_chart01.value.equals(vis_soxs_spat_solution_y_diff_sd_global_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_y_diff_sd_global_extra_chart"

    if "vis_soxs_disp_solution_cpath_temp_global_ts_chart" in globals() and len(vis_soxs_disp_solution_cpath_temp_global_ts_chart.value) and not vis_soxs_disp_solution_cpath_temp_global_ts_chart.value.equals(vis_soxs_disp_solution_cpath_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_disp_solution_cpath_temp_global_ts_chart"

    if "vis_soxs_disp_solution_detector_temp_global_ts_chart" in globals() and len(vis_soxs_disp_solution_detector_temp_global_ts_chart.value) and not vis_soxs_disp_solution_detector_temp_global_ts_chart.value.equals(vis_soxs_disp_solution_detector_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_disp_solution_detector_temp_global_ts_chart"

    if "vis_soxs_disp_solution_detlines_frac_global_ts_chart" in globals() and len(vis_soxs_disp_solution_detlines_frac_global_ts_chart.value) and not vis_soxs_disp_solution_detlines_frac_global_ts_chart.value.equals(vis_soxs_disp_solution_detlines_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_disp_solution_detlines_frac_global_ts_chart"

    if "vis_soxs_disp_solution_detlines_frac_global_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_detlines_frac_global_extra_chart00.value) and not vis_soxs_disp_solution_detlines_frac_global_extra_chart00.value.equals(vis_soxs_disp_solution_detlines_frac_global_extra_chart_tab)) or (len(vis_soxs_disp_solution_detlines_frac_global_extra_chart01.value) and not vis_soxs_disp_solution_detlines_frac_global_extra_chart01.value.equals(vis_soxs_disp_solution_detlines_frac_global_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_detlines_frac_global_extra_chart"

    if "vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart" in globals() and ((len(vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart.value) and not vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart.value.equals(vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_fwhm_pin_median_global_scat_chart.value) and not vis_soxs_disp_solution_fwhm_pin_median_global_scat_chart.value.equals(vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_fwhm_pin_median_global_ts2_chart.value) and not vis_soxs_disp_solution_fwhm_pin_median_global_ts2_chart.value.equals(vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_fwhm_pin_median_global_ts_chart"

    if "vis_soxs_disp_solution_fwhm_pin_median_global_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_fwhm_pin_median_global_extra_chart00.value) and not vis_soxs_disp_solution_fwhm_pin_median_global_extra_chart00.value.equals(vis_soxs_disp_solution_fwhm_pin_median_global_extra_chart_tab)) or (len(vis_soxs_disp_solution_fwhm_pin_median_global_extra_chart01.value) and not vis_soxs_disp_solution_fwhm_pin_median_global_extra_chart01.value.equals(vis_soxs_disp_solution_fwhm_pin_median_global_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_fwhm_pin_median_global_extra_chart"

    if "vis_soxs_disp_solution_fwhm_pin_sd_global_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_fwhm_pin_sd_global_extra_chart00.value) and not vis_soxs_disp_solution_fwhm_pin_sd_global_extra_chart00.value.equals(vis_soxs_disp_solution_fwhm_pin_sd_global_extra_chart_tab)) or (len(vis_soxs_disp_solution_fwhm_pin_sd_global_extra_chart01.value) and not vis_soxs_disp_solution_fwhm_pin_sd_global_extra_chart01.value.equals(vis_soxs_disp_solution_fwhm_pin_sd_global_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_fwhm_pin_sd_global_extra_chart"

    if "vis_soxs_disp_solution_r_pin_median_global_ts_chart" in globals() and ((len(vis_soxs_disp_solution_r_pin_median_global_ts_chart.value) and not vis_soxs_disp_solution_r_pin_median_global_ts_chart.value.equals(vis_soxs_disp_solution_r_pin_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_r_pin_median_global_scat_chart.value) and not vis_soxs_disp_solution_r_pin_median_global_scat_chart.value.equals(vis_soxs_disp_solution_r_pin_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_r_pin_median_global_ts2_chart.value) and not vis_soxs_disp_solution_r_pin_median_global_ts2_chart.value.equals(vis_soxs_disp_solution_r_pin_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_r_pin_median_global_ts_chart"

    if "vis_soxs_disp_solution_r_pin_median_global_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_r_pin_median_global_extra_chart00.value) and not vis_soxs_disp_solution_r_pin_median_global_extra_chart00.value.equals(vis_soxs_disp_solution_r_pin_median_global_extra_chart_tab)) or (len(vis_soxs_disp_solution_r_pin_median_global_extra_chart01.value) and not vis_soxs_disp_solution_r_pin_median_global_extra_chart01.value.equals(vis_soxs_disp_solution_r_pin_median_global_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_r_pin_median_global_extra_chart"

    if "vis_soxs_disp_solution_r_pin_sd_global_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_r_pin_sd_global_extra_chart00.value) and not vis_soxs_disp_solution_r_pin_sd_global_extra_chart00.value.equals(vis_soxs_disp_solution_r_pin_sd_global_extra_chart_tab)) or (len(vis_soxs_disp_solution_r_pin_sd_global_extra_chart01.value) and not vis_soxs_disp_solution_r_pin_sd_global_extra_chart01.value.equals(vis_soxs_disp_solution_r_pin_sd_global_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_r_pin_sd_global_extra_chart"

    if "vis_soxs_disp_solution_x_diff_median_global_ts_chart" in globals() and ((len(vis_soxs_disp_solution_x_diff_median_global_ts_chart.value) and not vis_soxs_disp_solution_x_diff_median_global_ts_chart.value.equals(vis_soxs_disp_solution_x_diff_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_median_global_scat_chart.value) and not vis_soxs_disp_solution_x_diff_median_global_scat_chart.value.equals(vis_soxs_disp_solution_x_diff_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_median_global_ts2_chart.value) and not vis_soxs_disp_solution_x_diff_median_global_ts2_chart.value.equals(vis_soxs_disp_solution_x_diff_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_diff_median_global_ts_chart"

    if "vis_soxs_disp_solution_x_diff_median_global_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_x_diff_median_global_extra_chart00.value) and not vis_soxs_disp_solution_x_diff_median_global_extra_chart00.value.equals(vis_soxs_disp_solution_x_diff_median_global_extra_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_median_global_extra_chart01.value) and not vis_soxs_disp_solution_x_diff_median_global_extra_chart01.value.equals(vis_soxs_disp_solution_x_diff_median_global_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_diff_median_global_extra_chart"

    if "vis_soxs_disp_solution_x_diff_sd_global_ts_chart" in globals() and ((len(vis_soxs_disp_solution_x_diff_sd_global_ts_chart.value) and not vis_soxs_disp_solution_x_diff_sd_global_ts_chart.value.equals(vis_soxs_disp_solution_x_diff_sd_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_sd_global_scat_chart.value) and not vis_soxs_disp_solution_x_diff_sd_global_scat_chart.value.equals(vis_soxs_disp_solution_x_diff_sd_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_sd_global_ts2_chart.value) and not vis_soxs_disp_solution_x_diff_sd_global_ts2_chart.value.equals(vis_soxs_disp_solution_x_diff_sd_global_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_diff_sd_global_ts_chart"

    if "vis_soxs_disp_solution_x_diff_sd_global_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_x_diff_sd_global_extra_chart00.value) and not vis_soxs_disp_solution_x_diff_sd_global_extra_chart00.value.equals(vis_soxs_disp_solution_x_diff_sd_global_extra_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_sd_global_extra_chart01.value) and not vis_soxs_disp_solution_x_diff_sd_global_extra_chart01.value.equals(vis_soxs_disp_solution_x_diff_sd_global_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_diff_sd_global_extra_chart"

    if "vis_soxs_disp_solution_x_res_median_global_ts_chart" in globals() and ((len(vis_soxs_disp_solution_x_res_median_global_ts_chart.value) and not vis_soxs_disp_solution_x_res_median_global_ts_chart.value.equals(vis_soxs_disp_solution_x_res_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_res_median_global_scat_chart.value) and not vis_soxs_disp_solution_x_res_median_global_scat_chart.value.equals(vis_soxs_disp_solution_x_res_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_res_median_global_ts2_chart.value) and not vis_soxs_disp_solution_x_res_median_global_ts2_chart.value.equals(vis_soxs_disp_solution_x_res_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_res_median_global_ts_chart"

    if "vis_soxs_disp_solution_x_res_sd_global_ts_chart" in globals() and ((len(vis_soxs_disp_solution_x_res_sd_global_ts_chart.value) and not vis_soxs_disp_solution_x_res_sd_global_ts_chart.value.equals(vis_soxs_disp_solution_x_res_sd_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_res_sd_global_scat_chart.value) and not vis_soxs_disp_solution_x_res_sd_global_scat_chart.value.equals(vis_soxs_disp_solution_x_res_sd_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_res_sd_global_ts2_chart.value) and not vis_soxs_disp_solution_x_res_sd_global_ts2_chart.value.equals(vis_soxs_disp_solution_x_res_sd_global_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_res_sd_global_ts_chart"

    if "vis_soxs_disp_solution_xy_diff_median_global_ts_chart" in globals() and ((len(vis_soxs_disp_solution_xy_diff_median_global_ts_chart.value) and not vis_soxs_disp_solution_xy_diff_median_global_ts_chart.value.equals(vis_soxs_disp_solution_xy_diff_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_xy_diff_median_global_scat_chart.value) and not vis_soxs_disp_solution_xy_diff_median_global_scat_chart.value.equals(vis_soxs_disp_solution_xy_diff_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_xy_diff_median_global_ts2_chart.value) and not vis_soxs_disp_solution_xy_diff_median_global_ts2_chart.value.equals(vis_soxs_disp_solution_xy_diff_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_xy_diff_median_global_ts_chart"

    if "vis_soxs_disp_solution_xy_diff_median_global_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_xy_diff_median_global_extra_chart00.value) and not vis_soxs_disp_solution_xy_diff_median_global_extra_chart00.value.equals(vis_soxs_disp_solution_xy_diff_median_global_extra_chart_tab)) or (len(vis_soxs_disp_solution_xy_diff_median_global_extra_chart01.value) and not vis_soxs_disp_solution_xy_diff_median_global_extra_chart01.value.equals(vis_soxs_disp_solution_xy_diff_median_global_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_xy_diff_median_global_extra_chart"

    if "vis_soxs_disp_solution_xy_diff_sd_global_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_xy_diff_sd_global_extra_chart00.value) and not vis_soxs_disp_solution_xy_diff_sd_global_extra_chart00.value.equals(vis_soxs_disp_solution_xy_diff_sd_global_extra_chart_tab)) or (len(vis_soxs_disp_solution_xy_diff_sd_global_extra_chart01.value) and not vis_soxs_disp_solution_xy_diff_sd_global_extra_chart01.value.equals(vis_soxs_disp_solution_xy_diff_sd_global_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_xy_diff_sd_global_extra_chart"

    if "vis_soxs_disp_solution_xy_res_median_global_ts_chart" in globals() and ((len(vis_soxs_disp_solution_xy_res_median_global_ts_chart.value) and not vis_soxs_disp_solution_xy_res_median_global_ts_chart.value.equals(vis_soxs_disp_solution_xy_res_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_xy_res_median_global_scat_chart.value) and not vis_soxs_disp_solution_xy_res_median_global_scat_chart.value.equals(vis_soxs_disp_solution_xy_res_median_global_ts_chart_tab)) or (len(vis_soxs_disp_solution_xy_res_median_global_ts2_chart.value) and not vis_soxs_disp_solution_xy_res_median_global_ts2_chart.value.equals(vis_soxs_disp_solution_xy_res_median_global_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_xy_res_median_global_ts_chart"

    if "vis_soxs_disp_solution_y_diff_median_global_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_y_diff_median_global_extra_chart00.value) and not vis_soxs_disp_solution_y_diff_median_global_extra_chart00.value.equals(vis_soxs_disp_solution_y_diff_median_global_extra_chart_tab)) or (len(vis_soxs_disp_solution_y_diff_median_global_extra_chart01.value) and not vis_soxs_disp_solution_y_diff_median_global_extra_chart01.value.equals(vis_soxs_disp_solution_y_diff_median_global_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_y_diff_median_global_extra_chart"

    if "vis_soxs_disp_solution_y_diff_sd_global_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_y_diff_sd_global_extra_chart00.value) and not vis_soxs_disp_solution_y_diff_sd_global_extra_chart00.value.equals(vis_soxs_disp_solution_y_diff_sd_global_extra_chart_tab)) or (len(vis_soxs_disp_solution_y_diff_sd_global_extra_chart01.value) and not vis_soxs_disp_solution_y_diff_sd_global_extra_chart01.value.equals(vis_soxs_disp_solution_y_diff_sd_global_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_y_diff_sd_global_extra_chart"

    if "vis_soxs_mflat_coldpix_frac_global_ts_chart" in globals() and len(vis_soxs_mflat_coldpix_frac_global_ts_chart.value) and not vis_soxs_mflat_coldpix_frac_global_ts_chart.value.equals(vis_soxs_mflat_coldpix_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_mflat_coldpix_frac_global_ts_chart"

    if "vis_soxs_mflat_cpath_temp_global_ts_chart" in globals() and len(vis_soxs_mflat_cpath_temp_global_ts_chart.value) and not vis_soxs_mflat_cpath_temp_global_ts_chart.value.equals(vis_soxs_mflat_cpath_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_mflat_cpath_temp_global_ts_chart"

    if "vis_soxs_mflat_detector_temp_global_ts_chart" in globals() and len(vis_soxs_mflat_detector_temp_global_ts_chart.value) and not vis_soxs_mflat_detector_temp_global_ts_chart.value.equals(vis_soxs_mflat_detector_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_mflat_detector_temp_global_ts_chart"

    if "vis_soxs_mflat_inner_order_pix_mean_global_ts_chart" in globals() and len(vis_soxs_mflat_inner_order_pix_mean_global_ts_chart.value) and not vis_soxs_mflat_inner_order_pix_mean_global_ts_chart.value.equals(vis_soxs_mflat_inner_order_pix_mean_global_ts_chart_tab):
        update_uuid = "vis_soxs_mflat_inner_order_pix_mean_global_ts_chart"

    if "vis_soxs_mflat_ordexp10_global_ts_chart" in globals() and len(vis_soxs_mflat_ordexp10_global_ts_chart.value) and not vis_soxs_mflat_ordexp10_global_ts_chart.value.equals(vis_soxs_mflat_ordexp10_global_ts_chart_tab):
        update_uuid = "vis_soxs_mflat_ordexp10_global_ts_chart"

    if "vis_soxs_mflat_ordexp50_global_ts_chart" in globals() and len(vis_soxs_mflat_ordexp50_global_ts_chart.value) and not vis_soxs_mflat_ordexp50_global_ts_chart.value.equals(vis_soxs_mflat_ordexp50_global_ts_chart_tab):
        update_uuid = "vis_soxs_mflat_ordexp50_global_ts_chart"

    if "vis_soxs_mflat_ordexp90_global_ts_chart" in globals() and len(vis_soxs_mflat_ordexp90_global_ts_chart.value) and not vis_soxs_mflat_ordexp90_global_ts_chart.value.equals(vis_soxs_mflat_ordexp90_global_ts_chart_tab):
        update_uuid = "vis_soxs_mflat_ordexp90_global_ts_chart"

    if "vis_soxs_mflat_x_res_sd_global_ts_chart" in globals() and len(vis_soxs_mflat_x_res_sd_global_ts_chart.value) and not vis_soxs_mflat_x_res_sd_global_ts_chart.value.equals(vis_soxs_mflat_x_res_sd_global_ts_chart_tab):
        update_uuid = "vis_soxs_mflat_x_res_sd_global_ts_chart"

    if "vis_soxs_nod_std_badpix_frac_global_ts_chart" in globals() and len(vis_soxs_nod_std_badpix_frac_global_ts_chart.value) and not vis_soxs_nod_std_badpix_frac_global_ts_chart.value.equals(vis_soxs_nod_std_badpix_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_badpix_frac_global_ts_chart"

    if "vis_soxs_nod_std_cpath_temp_global_ts_chart" in globals() and len(vis_soxs_nod_std_cpath_temp_global_ts_chart.value) and not vis_soxs_nod_std_cpath_temp_global_ts_chart.value.equals(vis_soxs_nod_std_cpath_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_cpath_temp_global_ts_chart"

    if "vis_soxs_nod_std_detector_temp_global_ts_chart" in globals() and len(vis_soxs_nod_std_detector_temp_global_ts_chart.value) and not vis_soxs_nod_std_detector_temp_global_ts_chart.value.equals(vis_soxs_nod_std_detector_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_detector_temp_global_ts_chart"

    if "vis_soxs_nod_std_eff_median_global_ts_chart" in globals() and len(vis_soxs_nod_std_eff_median_global_ts_chart.value) and not vis_soxs_nod_std_eff_median_global_ts_chart.value.equals(vis_soxs_nod_std_eff_median_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_eff_median_global_ts_chart"

    if "vis_soxs_nod_std_inner_order_pix_mean_global_ts_chart" in globals() and len(vis_soxs_nod_std_inner_order_pix_mean_global_ts_chart.value) and not vis_soxs_nod_std_inner_order_pix_mean_global_ts_chart.value.equals(vis_soxs_nod_std_inner_order_pix_mean_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_inner_order_pix_mean_global_ts_chart"

    if "vis_soxs_nod_std_n_orders_global_ts_chart" in globals() and len(vis_soxs_nod_std_n_orders_global_ts_chart.value) and not vis_soxs_nod_std_n_orders_global_ts_chart.value.equals(vis_soxs_nod_std_n_orders_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_n_orders_global_ts_chart"

    if "vis_soxs_nod_std_samples_clip_frac_global_ts_chart" in globals() and len(vis_soxs_nod_std_samples_clip_frac_global_ts_chart.value) and not vis_soxs_nod_std_samples_clip_frac_global_ts_chart.value.equals(vis_soxs_nod_std_samples_clip_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_samples_clip_frac_global_ts_chart"

    if "vis_soxs_nod_std_samples_det_frac_global_ts_chart" in globals() and len(vis_soxs_nod_std_samples_det_frac_global_ts_chart.value) and not vis_soxs_nod_std_samples_det_frac_global_ts_chart.value.equals(vis_soxs_nod_std_samples_det_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_samples_det_frac_global_ts_chart"

    if "vis_soxs_nod_std_snr_median_global_ts_chart" in globals() and len(vis_soxs_nod_std_snr_median_global_ts_chart.value) and not vis_soxs_nod_std_snr_median_global_ts_chart.value.equals(vis_soxs_nod_std_snr_median_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_snr_median_global_ts_chart"

    if "vis_soxs_nod_std_x_res_median_global_ts_chart" in globals() and len(vis_soxs_nod_std_x_res_median_global_ts_chart.value) and not vis_soxs_nod_std_x_res_median_global_ts_chart.value.equals(vis_soxs_nod_std_x_res_median_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_x_res_median_global_ts_chart"

    if "vis_soxs_nod_std_x_res_sd_global_ts_chart" in globals() and len(vis_soxs_nod_std_x_res_sd_global_ts_chart.value) and not vis_soxs_nod_std_x_res_sd_global_ts_chart.value.equals(vis_soxs_nod_std_x_res_sd_global_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_x_res_sd_global_ts_chart"

    if "vis_soxs_mdark_cpath_temp_global_ts_chart" in globals() and len(vis_soxs_mdark_cpath_temp_global_ts_chart.value) and not vis_soxs_mdark_cpath_temp_global_ts_chart.value.equals(vis_soxs_mdark_cpath_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_mdark_cpath_temp_global_ts_chart"

    if "vis_soxs_mdark_detector_temp_global_ts_chart" in globals() and len(vis_soxs_mdark_detector_temp_global_ts_chart.value) and not vis_soxs_mdark_detector_temp_global_ts_chart.value.equals(vis_soxs_mdark_detector_temp_global_ts_chart_tab):
        update_uuid = "vis_soxs_mdark_detector_temp_global_ts_chart"

    if "vis_soxs_mdark_hotpix_frac_global_ts_chart" in globals() and len(vis_soxs_mdark_hotpix_frac_global_ts_chart.value) and not vis_soxs_mdark_hotpix_frac_global_ts_chart.value.equals(vis_soxs_mdark_hotpix_frac_global_ts_chart_tab):
        update_uuid = "vis_soxs_mdark_hotpix_frac_global_ts_chart"

    if "vis_soxs_mdark_hotpix_frac_global_extra_chart00" in globals() and ((len(vis_soxs_mdark_hotpix_frac_global_extra_chart00.value) and not vis_soxs_mdark_hotpix_frac_global_extra_chart00.value.equals(vis_soxs_mdark_hotpix_frac_global_extra_chart_tab)) or (len(vis_soxs_mdark_hotpix_frac_global_extra_chart01.value) and not vis_soxs_mdark_hotpix_frac_global_extra_chart01.value.equals(vis_soxs_mdark_hotpix_frac_global_extra_chart_tab))):
        update_uuid = "vis_soxs_mdark_hotpix_frac_global_extra_chart"

    if "vis_soxs_mdark_mdark_median_global_ts_chart" in globals() and len(vis_soxs_mdark_mdark_median_global_ts_chart.value) and not vis_soxs_mdark_mdark_median_global_ts_chart.value.equals(vis_soxs_mdark_mdark_median_global_ts_chart_tab):
        update_uuid = "vis_soxs_mdark_mdark_median_global_ts_chart"

    if "vis_soxs_mdark_mdark_median_global_extra_chart00" in globals() and ((len(vis_soxs_mdark_mdark_median_global_extra_chart00.value) and not vis_soxs_mdark_mdark_median_global_extra_chart00.value.equals(vis_soxs_mdark_mdark_median_global_extra_chart_tab)) or (len(vis_soxs_mdark_mdark_median_global_extra_chart01.value) and not vis_soxs_mdark_mdark_median_global_extra_chart01.value.equals(vis_soxs_mdark_mdark_median_global_extra_chart_tab))):
        update_uuid = "vis_soxs_mdark_mdark_median_global_extra_chart"

    if "vis_soxs_mdark_raw_ron_global_ts_chart" in globals() and len(vis_soxs_mdark_raw_ron_global_ts_chart.value) and not vis_soxs_mdark_raw_ron_global_ts_chart.value.equals(vis_soxs_mdark_raw_ron_global_ts_chart_tab):
        update_uuid = "vis_soxs_mdark_raw_ron_global_ts_chart"

    if "vis_soxs_mdark_raw_ron_global_extra_chart00" in globals() and ((len(vis_soxs_mdark_raw_ron_global_extra_chart00.value) and not vis_soxs_mdark_raw_ron_global_extra_chart00.value.equals(vis_soxs_mdark_raw_ron_global_extra_chart_tab)) or (len(vis_soxs_mdark_raw_ron_global_extra_chart01.value) and not vis_soxs_mdark_raw_ron_global_extra_chart01.value.equals(vis_soxs_mdark_raw_ron_global_extra_chart_tab))):
        update_uuid = "vis_soxs_mdark_raw_ron_global_extra_chart"

    if "nir_soxs_nod_snr_median_order_ts_chart" in globals() and len(nir_soxs_nod_snr_median_order_ts_chart.value) and not nir_soxs_nod_snr_median_order_ts_chart.value.equals(nir_soxs_nod_snr_median_order_ts_chart_tab):
        update_uuid = "nir_soxs_nod_snr_median_order_ts_chart"

    if "nir_soxs_spat_solution_fwhm_pin_median_order_ts_chart" in globals() and ((len(nir_soxs_spat_solution_fwhm_pin_median_order_ts_chart.value) and not nir_soxs_spat_solution_fwhm_pin_median_order_ts_chart.value.equals(nir_soxs_spat_solution_fwhm_pin_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_fwhm_pin_median_order_scat_chart.value) and not nir_soxs_spat_solution_fwhm_pin_median_order_scat_chart.value.equals(nir_soxs_spat_solution_fwhm_pin_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_fwhm_pin_median_order_ts2_chart.value) and not nir_soxs_spat_solution_fwhm_pin_median_order_ts2_chart.value.equals(nir_soxs_spat_solution_fwhm_pin_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_fwhm_pin_median_order_ts_chart"

    if "nir_soxs_spat_solution_fwhm_pin_median_order_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_fwhm_pin_median_order_extra_chart00.value) and not nir_soxs_spat_solution_fwhm_pin_median_order_extra_chart00.value.equals(nir_soxs_spat_solution_fwhm_pin_median_order_extra_chart_tab)) or (len(nir_soxs_spat_solution_fwhm_pin_median_order_extra_chart01.value) and not nir_soxs_spat_solution_fwhm_pin_median_order_extra_chart01.value.equals(nir_soxs_spat_solution_fwhm_pin_median_order_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_fwhm_pin_median_order_extra_chart"

    if "nir_soxs_spat_solution_fwhm_pin_sd_order_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_fwhm_pin_sd_order_extra_chart00.value) and not nir_soxs_spat_solution_fwhm_pin_sd_order_extra_chart00.value.equals(nir_soxs_spat_solution_fwhm_pin_sd_order_extra_chart_tab)) or (len(nir_soxs_spat_solution_fwhm_pin_sd_order_extra_chart01.value) and not nir_soxs_spat_solution_fwhm_pin_sd_order_extra_chart01.value.equals(nir_soxs_spat_solution_fwhm_pin_sd_order_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_fwhm_pin_sd_order_extra_chart"

    if "nir_soxs_spat_solution_r_pin_median_order_ts_chart" in globals() and ((len(nir_soxs_spat_solution_r_pin_median_order_ts_chart.value) and not nir_soxs_spat_solution_r_pin_median_order_ts_chart.value.equals(nir_soxs_spat_solution_r_pin_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_r_pin_median_order_scat_chart.value) and not nir_soxs_spat_solution_r_pin_median_order_scat_chart.value.equals(nir_soxs_spat_solution_r_pin_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_r_pin_median_order_ts2_chart.value) and not nir_soxs_spat_solution_r_pin_median_order_ts2_chart.value.equals(nir_soxs_spat_solution_r_pin_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_r_pin_median_order_ts_chart"

    if "nir_soxs_spat_solution_r_pin_median_order_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_r_pin_median_order_extra_chart00.value) and not nir_soxs_spat_solution_r_pin_median_order_extra_chart00.value.equals(nir_soxs_spat_solution_r_pin_median_order_extra_chart_tab)) or (len(nir_soxs_spat_solution_r_pin_median_order_extra_chart01.value) and not nir_soxs_spat_solution_r_pin_median_order_extra_chart01.value.equals(nir_soxs_spat_solution_r_pin_median_order_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_r_pin_median_order_extra_chart"

    if "nir_soxs_spat_solution_r_pin_sd_order_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_r_pin_sd_order_extra_chart00.value) and not nir_soxs_spat_solution_r_pin_sd_order_extra_chart00.value.equals(nir_soxs_spat_solution_r_pin_sd_order_extra_chart_tab)) or (len(nir_soxs_spat_solution_r_pin_sd_order_extra_chart01.value) and not nir_soxs_spat_solution_r_pin_sd_order_extra_chart01.value.equals(nir_soxs_spat_solution_r_pin_sd_order_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_r_pin_sd_order_extra_chart"

    if "nir_soxs_spat_solution_x_diff_median_order_ts_chart" in globals() and ((len(nir_soxs_spat_solution_x_diff_median_order_ts_chart.value) and not nir_soxs_spat_solution_x_diff_median_order_ts_chart.value.equals(nir_soxs_spat_solution_x_diff_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_median_order_scat_chart.value) and not nir_soxs_spat_solution_x_diff_median_order_scat_chart.value.equals(nir_soxs_spat_solution_x_diff_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_median_order_ts2_chart.value) and not nir_soxs_spat_solution_x_diff_median_order_ts2_chart.value.equals(nir_soxs_spat_solution_x_diff_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_diff_median_order_ts_chart"

    if "nir_soxs_spat_solution_x_diff_median_order_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_x_diff_median_order_extra_chart00.value) and not nir_soxs_spat_solution_x_diff_median_order_extra_chart00.value.equals(nir_soxs_spat_solution_x_diff_median_order_extra_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_median_order_extra_chart01.value) and not nir_soxs_spat_solution_x_diff_median_order_extra_chart01.value.equals(nir_soxs_spat_solution_x_diff_median_order_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_diff_median_order_extra_chart"

    if "nir_soxs_spat_solution_x_diff_sd_order_ts_chart" in globals() and ((len(nir_soxs_spat_solution_x_diff_sd_order_ts_chart.value) and not nir_soxs_spat_solution_x_diff_sd_order_ts_chart.value.equals(nir_soxs_spat_solution_x_diff_sd_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_sd_order_scat_chart.value) and not nir_soxs_spat_solution_x_diff_sd_order_scat_chart.value.equals(nir_soxs_spat_solution_x_diff_sd_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_sd_order_ts2_chart.value) and not nir_soxs_spat_solution_x_diff_sd_order_ts2_chart.value.equals(nir_soxs_spat_solution_x_diff_sd_order_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_diff_sd_order_ts_chart"

    if "nir_soxs_spat_solution_x_diff_sd_order_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_x_diff_sd_order_extra_chart00.value) and not nir_soxs_spat_solution_x_diff_sd_order_extra_chart00.value.equals(nir_soxs_spat_solution_x_diff_sd_order_extra_chart_tab)) or (len(nir_soxs_spat_solution_x_diff_sd_order_extra_chart01.value) and not nir_soxs_spat_solution_x_diff_sd_order_extra_chart01.value.equals(nir_soxs_spat_solution_x_diff_sd_order_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_diff_sd_order_extra_chart"

    if "nir_soxs_spat_solution_x_res_median_order_ts_chart" in globals() and ((len(nir_soxs_spat_solution_x_res_median_order_ts_chart.value) and not nir_soxs_spat_solution_x_res_median_order_ts_chart.value.equals(nir_soxs_spat_solution_x_res_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_res_median_order_scat_chart.value) and not nir_soxs_spat_solution_x_res_median_order_scat_chart.value.equals(nir_soxs_spat_solution_x_res_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_res_median_order_ts2_chart.value) and not nir_soxs_spat_solution_x_res_median_order_ts2_chart.value.equals(nir_soxs_spat_solution_x_res_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_res_median_order_ts_chart"

    if "nir_soxs_spat_solution_x_res_sd_order_ts_chart" in globals() and ((len(nir_soxs_spat_solution_x_res_sd_order_ts_chart.value) and not nir_soxs_spat_solution_x_res_sd_order_ts_chart.value.equals(nir_soxs_spat_solution_x_res_sd_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_res_sd_order_scat_chart.value) and not nir_soxs_spat_solution_x_res_sd_order_scat_chart.value.equals(nir_soxs_spat_solution_x_res_sd_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_x_res_sd_order_ts2_chart.value) and not nir_soxs_spat_solution_x_res_sd_order_ts2_chart.value.equals(nir_soxs_spat_solution_x_res_sd_order_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_x_res_sd_order_ts_chart"

    if "nir_soxs_spat_solution_xy_diff_median_order_ts_chart" in globals() and ((len(nir_soxs_spat_solution_xy_diff_median_order_ts_chart.value) and not nir_soxs_spat_solution_xy_diff_median_order_ts_chart.value.equals(nir_soxs_spat_solution_xy_diff_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_xy_diff_median_order_scat_chart.value) and not nir_soxs_spat_solution_xy_diff_median_order_scat_chart.value.equals(nir_soxs_spat_solution_xy_diff_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_xy_diff_median_order_ts2_chart.value) and not nir_soxs_spat_solution_xy_diff_median_order_ts2_chart.value.equals(nir_soxs_spat_solution_xy_diff_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_xy_diff_median_order_ts_chart"

    if "nir_soxs_spat_solution_xy_diff_median_order_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_xy_diff_median_order_extra_chart00.value) and not nir_soxs_spat_solution_xy_diff_median_order_extra_chart00.value.equals(nir_soxs_spat_solution_xy_diff_median_order_extra_chart_tab)) or (len(nir_soxs_spat_solution_xy_diff_median_order_extra_chart01.value) and not nir_soxs_spat_solution_xy_diff_median_order_extra_chart01.value.equals(nir_soxs_spat_solution_xy_diff_median_order_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_xy_diff_median_order_extra_chart"

    if "nir_soxs_spat_solution_xy_diff_sd_order_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_xy_diff_sd_order_extra_chart00.value) and not nir_soxs_spat_solution_xy_diff_sd_order_extra_chart00.value.equals(nir_soxs_spat_solution_xy_diff_sd_order_extra_chart_tab)) or (len(nir_soxs_spat_solution_xy_diff_sd_order_extra_chart01.value) and not nir_soxs_spat_solution_xy_diff_sd_order_extra_chart01.value.equals(nir_soxs_spat_solution_xy_diff_sd_order_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_xy_diff_sd_order_extra_chart"

    if "nir_soxs_spat_solution_xy_res_median_order_ts_chart" in globals() and ((len(nir_soxs_spat_solution_xy_res_median_order_ts_chart.value) and not nir_soxs_spat_solution_xy_res_median_order_ts_chart.value.equals(nir_soxs_spat_solution_xy_res_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_xy_res_median_order_scat_chart.value) and not nir_soxs_spat_solution_xy_res_median_order_scat_chart.value.equals(nir_soxs_spat_solution_xy_res_median_order_ts_chart_tab)) or (len(nir_soxs_spat_solution_xy_res_median_order_ts2_chart.value) and not nir_soxs_spat_solution_xy_res_median_order_ts2_chart.value.equals(nir_soxs_spat_solution_xy_res_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_xy_res_median_order_ts_chart"

    if "nir_soxs_spat_solution_y_diff_median_order_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_y_diff_median_order_extra_chart00.value) and not nir_soxs_spat_solution_y_diff_median_order_extra_chart00.value.equals(nir_soxs_spat_solution_y_diff_median_order_extra_chart_tab)) or (len(nir_soxs_spat_solution_y_diff_median_order_extra_chart01.value) and not nir_soxs_spat_solution_y_diff_median_order_extra_chart01.value.equals(nir_soxs_spat_solution_y_diff_median_order_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_y_diff_median_order_extra_chart"

    if "nir_soxs_spat_solution_y_diff_sd_order_extra_chart00" in globals() and ((len(nir_soxs_spat_solution_y_diff_sd_order_extra_chart00.value) and not nir_soxs_spat_solution_y_diff_sd_order_extra_chart00.value.equals(nir_soxs_spat_solution_y_diff_sd_order_extra_chart_tab)) or (len(nir_soxs_spat_solution_y_diff_sd_order_extra_chart01.value) and not nir_soxs_spat_solution_y_diff_sd_order_extra_chart01.value.equals(nir_soxs_spat_solution_y_diff_sd_order_extra_chart_tab))):
        update_uuid = "nir_soxs_spat_solution_y_diff_sd_order_extra_chart"

    if "nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart" in globals() and ((len(nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart.value) and not nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart.value.equals(nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_fwhm_pin_median_order_scat_chart.value) and not nir_soxs_disp_solution_fwhm_pin_median_order_scat_chart.value.equals(nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_fwhm_pin_median_order_ts2_chart.value) and not nir_soxs_disp_solution_fwhm_pin_median_order_ts2_chart.value.equals(nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_fwhm_pin_median_order_ts_chart"

    if "nir_soxs_disp_solution_fwhm_pin_median_order_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_fwhm_pin_median_order_extra_chart00.value) and not nir_soxs_disp_solution_fwhm_pin_median_order_extra_chart00.value.equals(nir_soxs_disp_solution_fwhm_pin_median_order_extra_chart_tab)) or (len(nir_soxs_disp_solution_fwhm_pin_median_order_extra_chart01.value) and not nir_soxs_disp_solution_fwhm_pin_median_order_extra_chart01.value.equals(nir_soxs_disp_solution_fwhm_pin_median_order_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_fwhm_pin_median_order_extra_chart"

    if "nir_soxs_disp_solution_fwhm_pin_sd_order_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_fwhm_pin_sd_order_extra_chart00.value) and not nir_soxs_disp_solution_fwhm_pin_sd_order_extra_chart00.value.equals(nir_soxs_disp_solution_fwhm_pin_sd_order_extra_chart_tab)) or (len(nir_soxs_disp_solution_fwhm_pin_sd_order_extra_chart01.value) and not nir_soxs_disp_solution_fwhm_pin_sd_order_extra_chart01.value.equals(nir_soxs_disp_solution_fwhm_pin_sd_order_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_fwhm_pin_sd_order_extra_chart"

    if "nir_soxs_disp_solution_r_pin_median_order_ts_chart" in globals() and ((len(nir_soxs_disp_solution_r_pin_median_order_ts_chart.value) and not nir_soxs_disp_solution_r_pin_median_order_ts_chart.value.equals(nir_soxs_disp_solution_r_pin_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_r_pin_median_order_scat_chart.value) and not nir_soxs_disp_solution_r_pin_median_order_scat_chart.value.equals(nir_soxs_disp_solution_r_pin_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_r_pin_median_order_ts2_chart.value) and not nir_soxs_disp_solution_r_pin_median_order_ts2_chart.value.equals(nir_soxs_disp_solution_r_pin_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_r_pin_median_order_ts_chart"

    if "nir_soxs_disp_solution_r_pin_median_order_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_r_pin_median_order_extra_chart00.value) and not nir_soxs_disp_solution_r_pin_median_order_extra_chart00.value.equals(nir_soxs_disp_solution_r_pin_median_order_extra_chart_tab)) or (len(nir_soxs_disp_solution_r_pin_median_order_extra_chart01.value) and not nir_soxs_disp_solution_r_pin_median_order_extra_chart01.value.equals(nir_soxs_disp_solution_r_pin_median_order_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_r_pin_median_order_extra_chart"

    if "nir_soxs_disp_solution_r_pin_sd_order_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_r_pin_sd_order_extra_chart00.value) and not nir_soxs_disp_solution_r_pin_sd_order_extra_chart00.value.equals(nir_soxs_disp_solution_r_pin_sd_order_extra_chart_tab)) or (len(nir_soxs_disp_solution_r_pin_sd_order_extra_chart01.value) and not nir_soxs_disp_solution_r_pin_sd_order_extra_chart01.value.equals(nir_soxs_disp_solution_r_pin_sd_order_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_r_pin_sd_order_extra_chart"

    if "nir_soxs_disp_solution_x_diff_median_order_ts_chart" in globals() and ((len(nir_soxs_disp_solution_x_diff_median_order_ts_chart.value) and not nir_soxs_disp_solution_x_diff_median_order_ts_chart.value.equals(nir_soxs_disp_solution_x_diff_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_median_order_scat_chart.value) and not nir_soxs_disp_solution_x_diff_median_order_scat_chart.value.equals(nir_soxs_disp_solution_x_diff_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_median_order_ts2_chart.value) and not nir_soxs_disp_solution_x_diff_median_order_ts2_chart.value.equals(nir_soxs_disp_solution_x_diff_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_diff_median_order_ts_chart"

    if "nir_soxs_disp_solution_x_diff_median_order_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_x_diff_median_order_extra_chart00.value) and not nir_soxs_disp_solution_x_diff_median_order_extra_chart00.value.equals(nir_soxs_disp_solution_x_diff_median_order_extra_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_median_order_extra_chart01.value) and not nir_soxs_disp_solution_x_diff_median_order_extra_chart01.value.equals(nir_soxs_disp_solution_x_diff_median_order_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_diff_median_order_extra_chart"

    if "nir_soxs_disp_solution_x_diff_sd_order_ts_chart" in globals() and ((len(nir_soxs_disp_solution_x_diff_sd_order_ts_chart.value) and not nir_soxs_disp_solution_x_diff_sd_order_ts_chart.value.equals(nir_soxs_disp_solution_x_diff_sd_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_sd_order_scat_chart.value) and not nir_soxs_disp_solution_x_diff_sd_order_scat_chart.value.equals(nir_soxs_disp_solution_x_diff_sd_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_sd_order_ts2_chart.value) and not nir_soxs_disp_solution_x_diff_sd_order_ts2_chart.value.equals(nir_soxs_disp_solution_x_diff_sd_order_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_diff_sd_order_ts_chart"

    if "nir_soxs_disp_solution_x_diff_sd_order_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_x_diff_sd_order_extra_chart00.value) and not nir_soxs_disp_solution_x_diff_sd_order_extra_chart00.value.equals(nir_soxs_disp_solution_x_diff_sd_order_extra_chart_tab)) or (len(nir_soxs_disp_solution_x_diff_sd_order_extra_chart01.value) and not nir_soxs_disp_solution_x_diff_sd_order_extra_chart01.value.equals(nir_soxs_disp_solution_x_diff_sd_order_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_diff_sd_order_extra_chart"

    if "nir_soxs_disp_solution_x_res_median_order_ts_chart" in globals() and ((len(nir_soxs_disp_solution_x_res_median_order_ts_chart.value) and not nir_soxs_disp_solution_x_res_median_order_ts_chart.value.equals(nir_soxs_disp_solution_x_res_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_res_median_order_scat_chart.value) and not nir_soxs_disp_solution_x_res_median_order_scat_chart.value.equals(nir_soxs_disp_solution_x_res_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_res_median_order_ts2_chart.value) and not nir_soxs_disp_solution_x_res_median_order_ts2_chart.value.equals(nir_soxs_disp_solution_x_res_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_res_median_order_ts_chart"

    if "nir_soxs_disp_solution_x_res_sd_order_ts_chart" in globals() and ((len(nir_soxs_disp_solution_x_res_sd_order_ts_chart.value) and not nir_soxs_disp_solution_x_res_sd_order_ts_chart.value.equals(nir_soxs_disp_solution_x_res_sd_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_res_sd_order_scat_chart.value) and not nir_soxs_disp_solution_x_res_sd_order_scat_chart.value.equals(nir_soxs_disp_solution_x_res_sd_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_x_res_sd_order_ts2_chart.value) and not nir_soxs_disp_solution_x_res_sd_order_ts2_chart.value.equals(nir_soxs_disp_solution_x_res_sd_order_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_x_res_sd_order_ts_chart"

    if "nir_soxs_disp_solution_xy_diff_median_order_ts_chart" in globals() and ((len(nir_soxs_disp_solution_xy_diff_median_order_ts_chart.value) and not nir_soxs_disp_solution_xy_diff_median_order_ts_chart.value.equals(nir_soxs_disp_solution_xy_diff_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_xy_diff_median_order_scat_chart.value) and not nir_soxs_disp_solution_xy_diff_median_order_scat_chart.value.equals(nir_soxs_disp_solution_xy_diff_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_xy_diff_median_order_ts2_chart.value) and not nir_soxs_disp_solution_xy_diff_median_order_ts2_chart.value.equals(nir_soxs_disp_solution_xy_diff_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_xy_diff_median_order_ts_chart"

    if "nir_soxs_disp_solution_xy_diff_median_order_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_xy_diff_median_order_extra_chart00.value) and not nir_soxs_disp_solution_xy_diff_median_order_extra_chart00.value.equals(nir_soxs_disp_solution_xy_diff_median_order_extra_chart_tab)) or (len(nir_soxs_disp_solution_xy_diff_median_order_extra_chart01.value) and not nir_soxs_disp_solution_xy_diff_median_order_extra_chart01.value.equals(nir_soxs_disp_solution_xy_diff_median_order_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_xy_diff_median_order_extra_chart"

    if "nir_soxs_disp_solution_xy_diff_sd_order_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_xy_diff_sd_order_extra_chart00.value) and not nir_soxs_disp_solution_xy_diff_sd_order_extra_chart00.value.equals(nir_soxs_disp_solution_xy_diff_sd_order_extra_chart_tab)) or (len(nir_soxs_disp_solution_xy_diff_sd_order_extra_chart01.value) and not nir_soxs_disp_solution_xy_diff_sd_order_extra_chart01.value.equals(nir_soxs_disp_solution_xy_diff_sd_order_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_xy_diff_sd_order_extra_chart"

    if "nir_soxs_disp_solution_xy_res_median_order_ts_chart" in globals() and ((len(nir_soxs_disp_solution_xy_res_median_order_ts_chart.value) and not nir_soxs_disp_solution_xy_res_median_order_ts_chart.value.equals(nir_soxs_disp_solution_xy_res_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_xy_res_median_order_scat_chart.value) and not nir_soxs_disp_solution_xy_res_median_order_scat_chart.value.equals(nir_soxs_disp_solution_xy_res_median_order_ts_chart_tab)) or (len(nir_soxs_disp_solution_xy_res_median_order_ts2_chart.value) and not nir_soxs_disp_solution_xy_res_median_order_ts2_chart.value.equals(nir_soxs_disp_solution_xy_res_median_order_ts_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_xy_res_median_order_ts_chart"

    if "nir_soxs_disp_solution_y_diff_median_order_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_y_diff_median_order_extra_chart00.value) and not nir_soxs_disp_solution_y_diff_median_order_extra_chart00.value.equals(nir_soxs_disp_solution_y_diff_median_order_extra_chart_tab)) or (len(nir_soxs_disp_solution_y_diff_median_order_extra_chart01.value) and not nir_soxs_disp_solution_y_diff_median_order_extra_chart01.value.equals(nir_soxs_disp_solution_y_diff_median_order_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_y_diff_median_order_extra_chart"

    if "nir_soxs_disp_solution_y_diff_sd_order_extra_chart00" in globals() and ((len(nir_soxs_disp_solution_y_diff_sd_order_extra_chart00.value) and not nir_soxs_disp_solution_y_diff_sd_order_extra_chart00.value.equals(nir_soxs_disp_solution_y_diff_sd_order_extra_chart_tab)) or (len(nir_soxs_disp_solution_y_diff_sd_order_extra_chart01.value) and not nir_soxs_disp_solution_y_diff_sd_order_extra_chart01.value.equals(nir_soxs_disp_solution_y_diff_sd_order_extra_chart_tab))):
        update_uuid = "nir_soxs_disp_solution_y_diff_sd_order_extra_chart"

    if "nir_soxs_nod_std_eff_median_order_ts_chart" in globals() and len(nir_soxs_nod_std_eff_median_order_ts_chart.value) and not nir_soxs_nod_std_eff_median_order_ts_chart.value.equals(nir_soxs_nod_std_eff_median_order_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_eff_median_order_ts_chart"

    if "nir_soxs_nod_std_snr_median_order_ts_chart" in globals() and len(nir_soxs_nod_std_snr_median_order_ts_chart.value) and not nir_soxs_nod_std_snr_median_order_ts_chart.value.equals(nir_soxs_nod_std_snr_median_order_ts_chart_tab):
        update_uuid = "nir_soxs_nod_std_snr_median_order_ts_chart"

    if "vis_soxs_nod_snr_median_order_ts_chart" in globals() and len(vis_soxs_nod_snr_median_order_ts_chart.value) and not vis_soxs_nod_snr_median_order_ts_chart.value.equals(vis_soxs_nod_snr_median_order_ts_chart_tab):
        update_uuid = "vis_soxs_nod_snr_median_order_ts_chart"

    if "vis_soxs_spat_solution_fwhm_pin_median_order_ts_chart" in globals() and ((len(vis_soxs_spat_solution_fwhm_pin_median_order_ts_chart.value) and not vis_soxs_spat_solution_fwhm_pin_median_order_ts_chart.value.equals(vis_soxs_spat_solution_fwhm_pin_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_fwhm_pin_median_order_scat_chart.value) and not vis_soxs_spat_solution_fwhm_pin_median_order_scat_chart.value.equals(vis_soxs_spat_solution_fwhm_pin_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_fwhm_pin_median_order_ts2_chart.value) and not vis_soxs_spat_solution_fwhm_pin_median_order_ts2_chart.value.equals(vis_soxs_spat_solution_fwhm_pin_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_fwhm_pin_median_order_ts_chart"

    if "vis_soxs_spat_solution_fwhm_pin_median_order_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_fwhm_pin_median_order_extra_chart00.value) and not vis_soxs_spat_solution_fwhm_pin_median_order_extra_chart00.value.equals(vis_soxs_spat_solution_fwhm_pin_median_order_extra_chart_tab)) or (len(vis_soxs_spat_solution_fwhm_pin_median_order_extra_chart01.value) and not vis_soxs_spat_solution_fwhm_pin_median_order_extra_chart01.value.equals(vis_soxs_spat_solution_fwhm_pin_median_order_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_fwhm_pin_median_order_extra_chart"

    if "vis_soxs_spat_solution_fwhm_pin_sd_order_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_fwhm_pin_sd_order_extra_chart00.value) and not vis_soxs_spat_solution_fwhm_pin_sd_order_extra_chart00.value.equals(vis_soxs_spat_solution_fwhm_pin_sd_order_extra_chart_tab)) or (len(vis_soxs_spat_solution_fwhm_pin_sd_order_extra_chart01.value) and not vis_soxs_spat_solution_fwhm_pin_sd_order_extra_chart01.value.equals(vis_soxs_spat_solution_fwhm_pin_sd_order_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_fwhm_pin_sd_order_extra_chart"

    if "vis_soxs_spat_solution_r_pin_median_order_ts_chart" in globals() and ((len(vis_soxs_spat_solution_r_pin_median_order_ts_chart.value) and not vis_soxs_spat_solution_r_pin_median_order_ts_chart.value.equals(vis_soxs_spat_solution_r_pin_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_r_pin_median_order_scat_chart.value) and not vis_soxs_spat_solution_r_pin_median_order_scat_chart.value.equals(vis_soxs_spat_solution_r_pin_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_r_pin_median_order_ts2_chart.value) and not vis_soxs_spat_solution_r_pin_median_order_ts2_chart.value.equals(vis_soxs_spat_solution_r_pin_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_r_pin_median_order_ts_chart"

    if "vis_soxs_spat_solution_r_pin_median_order_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_r_pin_median_order_extra_chart00.value) and not vis_soxs_spat_solution_r_pin_median_order_extra_chart00.value.equals(vis_soxs_spat_solution_r_pin_median_order_extra_chart_tab)) or (len(vis_soxs_spat_solution_r_pin_median_order_extra_chart01.value) and not vis_soxs_spat_solution_r_pin_median_order_extra_chart01.value.equals(vis_soxs_spat_solution_r_pin_median_order_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_r_pin_median_order_extra_chart"

    if "vis_soxs_spat_solution_r_pin_sd_order_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_r_pin_sd_order_extra_chart00.value) and not vis_soxs_spat_solution_r_pin_sd_order_extra_chart00.value.equals(vis_soxs_spat_solution_r_pin_sd_order_extra_chart_tab)) or (len(vis_soxs_spat_solution_r_pin_sd_order_extra_chart01.value) and not vis_soxs_spat_solution_r_pin_sd_order_extra_chart01.value.equals(vis_soxs_spat_solution_r_pin_sd_order_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_r_pin_sd_order_extra_chart"

    if "vis_soxs_spat_solution_x_diff_median_order_ts_chart" in globals() and ((len(vis_soxs_spat_solution_x_diff_median_order_ts_chart.value) and not vis_soxs_spat_solution_x_diff_median_order_ts_chart.value.equals(vis_soxs_spat_solution_x_diff_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_median_order_scat_chart.value) and not vis_soxs_spat_solution_x_diff_median_order_scat_chart.value.equals(vis_soxs_spat_solution_x_diff_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_median_order_ts2_chart.value) and not vis_soxs_spat_solution_x_diff_median_order_ts2_chart.value.equals(vis_soxs_spat_solution_x_diff_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_diff_median_order_ts_chart"

    if "vis_soxs_spat_solution_x_diff_median_order_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_x_diff_median_order_extra_chart00.value) and not vis_soxs_spat_solution_x_diff_median_order_extra_chart00.value.equals(vis_soxs_spat_solution_x_diff_median_order_extra_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_median_order_extra_chart01.value) and not vis_soxs_spat_solution_x_diff_median_order_extra_chart01.value.equals(vis_soxs_spat_solution_x_diff_median_order_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_diff_median_order_extra_chart"

    if "vis_soxs_spat_solution_x_diff_sd_order_ts_chart" in globals() and ((len(vis_soxs_spat_solution_x_diff_sd_order_ts_chart.value) and not vis_soxs_spat_solution_x_diff_sd_order_ts_chart.value.equals(vis_soxs_spat_solution_x_diff_sd_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_sd_order_scat_chart.value) and not vis_soxs_spat_solution_x_diff_sd_order_scat_chart.value.equals(vis_soxs_spat_solution_x_diff_sd_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_sd_order_ts2_chart.value) and not vis_soxs_spat_solution_x_diff_sd_order_ts2_chart.value.equals(vis_soxs_spat_solution_x_diff_sd_order_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_diff_sd_order_ts_chart"

    if "vis_soxs_spat_solution_x_diff_sd_order_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_x_diff_sd_order_extra_chart00.value) and not vis_soxs_spat_solution_x_diff_sd_order_extra_chart00.value.equals(vis_soxs_spat_solution_x_diff_sd_order_extra_chart_tab)) or (len(vis_soxs_spat_solution_x_diff_sd_order_extra_chart01.value) and not vis_soxs_spat_solution_x_diff_sd_order_extra_chart01.value.equals(vis_soxs_spat_solution_x_diff_sd_order_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_diff_sd_order_extra_chart"

    if "vis_soxs_spat_solution_x_res_median_order_ts_chart" in globals() and ((len(vis_soxs_spat_solution_x_res_median_order_ts_chart.value) and not vis_soxs_spat_solution_x_res_median_order_ts_chart.value.equals(vis_soxs_spat_solution_x_res_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_res_median_order_scat_chart.value) and not vis_soxs_spat_solution_x_res_median_order_scat_chart.value.equals(vis_soxs_spat_solution_x_res_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_res_median_order_ts2_chart.value) and not vis_soxs_spat_solution_x_res_median_order_ts2_chart.value.equals(vis_soxs_spat_solution_x_res_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_res_median_order_ts_chart"

    if "vis_soxs_spat_solution_x_res_sd_order_ts_chart" in globals() and ((len(vis_soxs_spat_solution_x_res_sd_order_ts_chart.value) and not vis_soxs_spat_solution_x_res_sd_order_ts_chart.value.equals(vis_soxs_spat_solution_x_res_sd_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_res_sd_order_scat_chart.value) and not vis_soxs_spat_solution_x_res_sd_order_scat_chart.value.equals(vis_soxs_spat_solution_x_res_sd_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_x_res_sd_order_ts2_chart.value) and not vis_soxs_spat_solution_x_res_sd_order_ts2_chart.value.equals(vis_soxs_spat_solution_x_res_sd_order_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_x_res_sd_order_ts_chart"

    if "vis_soxs_spat_solution_xy_diff_median_order_ts_chart" in globals() and ((len(vis_soxs_spat_solution_xy_diff_median_order_ts_chart.value) and not vis_soxs_spat_solution_xy_diff_median_order_ts_chart.value.equals(vis_soxs_spat_solution_xy_diff_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_xy_diff_median_order_scat_chart.value) and not vis_soxs_spat_solution_xy_diff_median_order_scat_chart.value.equals(vis_soxs_spat_solution_xy_diff_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_xy_diff_median_order_ts2_chart.value) and not vis_soxs_spat_solution_xy_diff_median_order_ts2_chart.value.equals(vis_soxs_spat_solution_xy_diff_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_xy_diff_median_order_ts_chart"

    if "vis_soxs_spat_solution_xy_diff_median_order_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_xy_diff_median_order_extra_chart00.value) and not vis_soxs_spat_solution_xy_diff_median_order_extra_chart00.value.equals(vis_soxs_spat_solution_xy_diff_median_order_extra_chart_tab)) or (len(vis_soxs_spat_solution_xy_diff_median_order_extra_chart01.value) and not vis_soxs_spat_solution_xy_diff_median_order_extra_chart01.value.equals(vis_soxs_spat_solution_xy_diff_median_order_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_xy_diff_median_order_extra_chart"

    if "vis_soxs_spat_solution_xy_diff_sd_order_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_xy_diff_sd_order_extra_chart00.value) and not vis_soxs_spat_solution_xy_diff_sd_order_extra_chart00.value.equals(vis_soxs_spat_solution_xy_diff_sd_order_extra_chart_tab)) or (len(vis_soxs_spat_solution_xy_diff_sd_order_extra_chart01.value) and not vis_soxs_spat_solution_xy_diff_sd_order_extra_chart01.value.equals(vis_soxs_spat_solution_xy_diff_sd_order_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_xy_diff_sd_order_extra_chart"

    if "vis_soxs_spat_solution_xy_res_median_order_ts_chart" in globals() and ((len(vis_soxs_spat_solution_xy_res_median_order_ts_chart.value) and not vis_soxs_spat_solution_xy_res_median_order_ts_chart.value.equals(vis_soxs_spat_solution_xy_res_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_xy_res_median_order_scat_chart.value) and not vis_soxs_spat_solution_xy_res_median_order_scat_chart.value.equals(vis_soxs_spat_solution_xy_res_median_order_ts_chart_tab)) or (len(vis_soxs_spat_solution_xy_res_median_order_ts2_chart.value) and not vis_soxs_spat_solution_xy_res_median_order_ts2_chart.value.equals(vis_soxs_spat_solution_xy_res_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_xy_res_median_order_ts_chart"

    if "vis_soxs_spat_solution_y_diff_median_order_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_y_diff_median_order_extra_chart00.value) and not vis_soxs_spat_solution_y_diff_median_order_extra_chart00.value.equals(vis_soxs_spat_solution_y_diff_median_order_extra_chart_tab)) or (len(vis_soxs_spat_solution_y_diff_median_order_extra_chart01.value) and not vis_soxs_spat_solution_y_diff_median_order_extra_chart01.value.equals(vis_soxs_spat_solution_y_diff_median_order_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_y_diff_median_order_extra_chart"

    if "vis_soxs_spat_solution_y_diff_sd_order_extra_chart00" in globals() and ((len(vis_soxs_spat_solution_y_diff_sd_order_extra_chart00.value) and not vis_soxs_spat_solution_y_diff_sd_order_extra_chart00.value.equals(vis_soxs_spat_solution_y_diff_sd_order_extra_chart_tab)) or (len(vis_soxs_spat_solution_y_diff_sd_order_extra_chart01.value) and not vis_soxs_spat_solution_y_diff_sd_order_extra_chart01.value.equals(vis_soxs_spat_solution_y_diff_sd_order_extra_chart_tab))):
        update_uuid = "vis_soxs_spat_solution_y_diff_sd_order_extra_chart"

    if "vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart" in globals() and ((len(vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart.value) and not vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart.value.equals(vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_fwhm_pin_median_order_scat_chart.value) and not vis_soxs_disp_solution_fwhm_pin_median_order_scat_chart.value.equals(vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_fwhm_pin_median_order_ts2_chart.value) and not vis_soxs_disp_solution_fwhm_pin_median_order_ts2_chart.value.equals(vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_fwhm_pin_median_order_ts_chart"

    if "vis_soxs_disp_solution_fwhm_pin_median_order_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_fwhm_pin_median_order_extra_chart00.value) and not vis_soxs_disp_solution_fwhm_pin_median_order_extra_chart00.value.equals(vis_soxs_disp_solution_fwhm_pin_median_order_extra_chart_tab)) or (len(vis_soxs_disp_solution_fwhm_pin_median_order_extra_chart01.value) and not vis_soxs_disp_solution_fwhm_pin_median_order_extra_chart01.value.equals(vis_soxs_disp_solution_fwhm_pin_median_order_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_fwhm_pin_median_order_extra_chart"

    if "vis_soxs_disp_solution_fwhm_pin_sd_order_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_fwhm_pin_sd_order_extra_chart00.value) and not vis_soxs_disp_solution_fwhm_pin_sd_order_extra_chart00.value.equals(vis_soxs_disp_solution_fwhm_pin_sd_order_extra_chart_tab)) or (len(vis_soxs_disp_solution_fwhm_pin_sd_order_extra_chart01.value) and not vis_soxs_disp_solution_fwhm_pin_sd_order_extra_chart01.value.equals(vis_soxs_disp_solution_fwhm_pin_sd_order_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_fwhm_pin_sd_order_extra_chart"

    if "vis_soxs_disp_solution_r_pin_median_order_ts_chart" in globals() and ((len(vis_soxs_disp_solution_r_pin_median_order_ts_chart.value) and not vis_soxs_disp_solution_r_pin_median_order_ts_chart.value.equals(vis_soxs_disp_solution_r_pin_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_r_pin_median_order_scat_chart.value) and not vis_soxs_disp_solution_r_pin_median_order_scat_chart.value.equals(vis_soxs_disp_solution_r_pin_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_r_pin_median_order_ts2_chart.value) and not vis_soxs_disp_solution_r_pin_median_order_ts2_chart.value.equals(vis_soxs_disp_solution_r_pin_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_r_pin_median_order_ts_chart"

    if "vis_soxs_disp_solution_r_pin_median_order_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_r_pin_median_order_extra_chart00.value) and not vis_soxs_disp_solution_r_pin_median_order_extra_chart00.value.equals(vis_soxs_disp_solution_r_pin_median_order_extra_chart_tab)) or (len(vis_soxs_disp_solution_r_pin_median_order_extra_chart01.value) and not vis_soxs_disp_solution_r_pin_median_order_extra_chart01.value.equals(vis_soxs_disp_solution_r_pin_median_order_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_r_pin_median_order_extra_chart"

    if "vis_soxs_disp_solution_r_pin_sd_order_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_r_pin_sd_order_extra_chart00.value) and not vis_soxs_disp_solution_r_pin_sd_order_extra_chart00.value.equals(vis_soxs_disp_solution_r_pin_sd_order_extra_chart_tab)) or (len(vis_soxs_disp_solution_r_pin_sd_order_extra_chart01.value) and not vis_soxs_disp_solution_r_pin_sd_order_extra_chart01.value.equals(vis_soxs_disp_solution_r_pin_sd_order_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_r_pin_sd_order_extra_chart"

    if "vis_soxs_disp_solution_x_diff_median_order_ts_chart" in globals() and ((len(vis_soxs_disp_solution_x_diff_median_order_ts_chart.value) and not vis_soxs_disp_solution_x_diff_median_order_ts_chart.value.equals(vis_soxs_disp_solution_x_diff_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_median_order_scat_chart.value) and not vis_soxs_disp_solution_x_diff_median_order_scat_chart.value.equals(vis_soxs_disp_solution_x_diff_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_median_order_ts2_chart.value) and not vis_soxs_disp_solution_x_diff_median_order_ts2_chart.value.equals(vis_soxs_disp_solution_x_diff_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_diff_median_order_ts_chart"

    if "vis_soxs_disp_solution_x_diff_median_order_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_x_diff_median_order_extra_chart00.value) and not vis_soxs_disp_solution_x_diff_median_order_extra_chart00.value.equals(vis_soxs_disp_solution_x_diff_median_order_extra_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_median_order_extra_chart01.value) and not vis_soxs_disp_solution_x_diff_median_order_extra_chart01.value.equals(vis_soxs_disp_solution_x_diff_median_order_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_diff_median_order_extra_chart"

    if "vis_soxs_disp_solution_x_diff_sd_order_ts_chart" in globals() and ((len(vis_soxs_disp_solution_x_diff_sd_order_ts_chart.value) and not vis_soxs_disp_solution_x_diff_sd_order_ts_chart.value.equals(vis_soxs_disp_solution_x_diff_sd_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_sd_order_scat_chart.value) and not vis_soxs_disp_solution_x_diff_sd_order_scat_chart.value.equals(vis_soxs_disp_solution_x_diff_sd_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_sd_order_ts2_chart.value) and not vis_soxs_disp_solution_x_diff_sd_order_ts2_chart.value.equals(vis_soxs_disp_solution_x_diff_sd_order_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_diff_sd_order_ts_chart"

    if "vis_soxs_disp_solution_x_diff_sd_order_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_x_diff_sd_order_extra_chart00.value) and not vis_soxs_disp_solution_x_diff_sd_order_extra_chart00.value.equals(vis_soxs_disp_solution_x_diff_sd_order_extra_chart_tab)) or (len(vis_soxs_disp_solution_x_diff_sd_order_extra_chart01.value) and not vis_soxs_disp_solution_x_diff_sd_order_extra_chart01.value.equals(vis_soxs_disp_solution_x_diff_sd_order_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_diff_sd_order_extra_chart"

    if "vis_soxs_disp_solution_x_res_median_order_ts_chart" in globals() and ((len(vis_soxs_disp_solution_x_res_median_order_ts_chart.value) and not vis_soxs_disp_solution_x_res_median_order_ts_chart.value.equals(vis_soxs_disp_solution_x_res_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_res_median_order_scat_chart.value) and not vis_soxs_disp_solution_x_res_median_order_scat_chart.value.equals(vis_soxs_disp_solution_x_res_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_res_median_order_ts2_chart.value) and not vis_soxs_disp_solution_x_res_median_order_ts2_chart.value.equals(vis_soxs_disp_solution_x_res_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_res_median_order_ts_chart"

    if "vis_soxs_disp_solution_x_res_sd_order_ts_chart" in globals() and ((len(vis_soxs_disp_solution_x_res_sd_order_ts_chart.value) and not vis_soxs_disp_solution_x_res_sd_order_ts_chart.value.equals(vis_soxs_disp_solution_x_res_sd_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_res_sd_order_scat_chart.value) and not vis_soxs_disp_solution_x_res_sd_order_scat_chart.value.equals(vis_soxs_disp_solution_x_res_sd_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_x_res_sd_order_ts2_chart.value) and not vis_soxs_disp_solution_x_res_sd_order_ts2_chart.value.equals(vis_soxs_disp_solution_x_res_sd_order_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_x_res_sd_order_ts_chart"

    if "vis_soxs_disp_solution_xy_diff_median_order_ts_chart" in globals() and ((len(vis_soxs_disp_solution_xy_diff_median_order_ts_chart.value) and not vis_soxs_disp_solution_xy_diff_median_order_ts_chart.value.equals(vis_soxs_disp_solution_xy_diff_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_xy_diff_median_order_scat_chart.value) and not vis_soxs_disp_solution_xy_diff_median_order_scat_chart.value.equals(vis_soxs_disp_solution_xy_diff_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_xy_diff_median_order_ts2_chart.value) and not vis_soxs_disp_solution_xy_diff_median_order_ts2_chart.value.equals(vis_soxs_disp_solution_xy_diff_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_xy_diff_median_order_ts_chart"

    if "vis_soxs_disp_solution_xy_diff_median_order_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_xy_diff_median_order_extra_chart00.value) and not vis_soxs_disp_solution_xy_diff_median_order_extra_chart00.value.equals(vis_soxs_disp_solution_xy_diff_median_order_extra_chart_tab)) or (len(vis_soxs_disp_solution_xy_diff_median_order_extra_chart01.value) and not vis_soxs_disp_solution_xy_diff_median_order_extra_chart01.value.equals(vis_soxs_disp_solution_xy_diff_median_order_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_xy_diff_median_order_extra_chart"

    if "vis_soxs_disp_solution_xy_diff_sd_order_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_xy_diff_sd_order_extra_chart00.value) and not vis_soxs_disp_solution_xy_diff_sd_order_extra_chart00.value.equals(vis_soxs_disp_solution_xy_diff_sd_order_extra_chart_tab)) or (len(vis_soxs_disp_solution_xy_diff_sd_order_extra_chart01.value) and not vis_soxs_disp_solution_xy_diff_sd_order_extra_chart01.value.equals(vis_soxs_disp_solution_xy_diff_sd_order_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_xy_diff_sd_order_extra_chart"

    if "vis_soxs_disp_solution_xy_res_median_order_ts_chart" in globals() and ((len(vis_soxs_disp_solution_xy_res_median_order_ts_chart.value) and not vis_soxs_disp_solution_xy_res_median_order_ts_chart.value.equals(vis_soxs_disp_solution_xy_res_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_xy_res_median_order_scat_chart.value) and not vis_soxs_disp_solution_xy_res_median_order_scat_chart.value.equals(vis_soxs_disp_solution_xy_res_median_order_ts_chart_tab)) or (len(vis_soxs_disp_solution_xy_res_median_order_ts2_chart.value) and not vis_soxs_disp_solution_xy_res_median_order_ts2_chart.value.equals(vis_soxs_disp_solution_xy_res_median_order_ts_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_xy_res_median_order_ts_chart"

    if "vis_soxs_disp_solution_y_diff_median_order_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_y_diff_median_order_extra_chart00.value) and not vis_soxs_disp_solution_y_diff_median_order_extra_chart00.value.equals(vis_soxs_disp_solution_y_diff_median_order_extra_chart_tab)) or (len(vis_soxs_disp_solution_y_diff_median_order_extra_chart01.value) and not vis_soxs_disp_solution_y_diff_median_order_extra_chart01.value.equals(vis_soxs_disp_solution_y_diff_median_order_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_y_diff_median_order_extra_chart"

    if "vis_soxs_disp_solution_y_diff_sd_order_extra_chart00" in globals() and ((len(vis_soxs_disp_solution_y_diff_sd_order_extra_chart00.value) and not vis_soxs_disp_solution_y_diff_sd_order_extra_chart00.value.equals(vis_soxs_disp_solution_y_diff_sd_order_extra_chart_tab)) or (len(vis_soxs_disp_solution_y_diff_sd_order_extra_chart01.value) and not vis_soxs_disp_solution_y_diff_sd_order_extra_chart01.value.equals(vis_soxs_disp_solution_y_diff_sd_order_extra_chart_tab))):
        update_uuid = "vis_soxs_disp_solution_y_diff_sd_order_extra_chart"

    if "vis_soxs_nod_std_eff_median_order_ts_chart" in globals() and len(vis_soxs_nod_std_eff_median_order_ts_chart.value) and not vis_soxs_nod_std_eff_median_order_ts_chart.value.equals(vis_soxs_nod_std_eff_median_order_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_eff_median_order_ts_chart"

    if "vis_soxs_nod_std_snr_median_order_ts_chart" in globals() and len(vis_soxs_nod_std_snr_median_order_ts_chart.value) and not vis_soxs_nod_std_snr_median_order_ts_chart.value.equals(vis_soxs_nod_std_snr_median_order_ts_chart_tab):
        update_uuid = "vis_soxs_nod_std_snr_median_order_ts_chart"

    timeDiff = (datetime.now(timezone.utc) - refreshTime).total_seconds()

    reload = False
    if update_uuid or timeDiff < 300:
        # print(timeDiff)
        globals()["qc_registry"] = globals()["qc_registry"].with_columns(
            pl.when(pl.col("uuid") == update_uuid)
            .then(random.randint(1, 100000))
            .otherwise(pl.col("update"))
            .alias("update")
        )
        reload = True

    mo.hstack(
        [build_arm_tabs(qc_registry, reload=reload)],
        justify="center",
        align="stretch",
        widths=[1],
    )
    return


@app.cell
def _():
    return


if __name__ == "__main__":
    app.run()
