import numpy as np
import altair as alt
import marimo as mo
import polars as pl


def get_qc_stats(qc_name_df, column="qc_value"):

    qc_name_df_stats = qc_name_df.group_by("product status").agg(
        [
            pl.col(column).median().alias("median"),
            pl.col(column)
            .map_batches(
                lambda x: np.median(np.abs(x - np.median(x))),
                return_dtype=pl.Float64,
                returns_scalar=True,
            )
            .alias("mad_std"),
            pl.col(column).mean().alias("mean"),
            pl.col(column).std().alias("std"),
            pl.col(column).min().alias("min"),
            pl.col(column).max().alias("max"),
        ]
    )

    # ROUND ALL FLOAT VALUES TO 3 DECIMAL PLACES
    qc_name_df_stats = qc_name_df_stats.with_columns(
        [
            pl.col("median").round(3),
            pl.col("mad_std").round(3),
            pl.col("mean").round(3),
            pl.col("std").round(3),
            pl.col("min").round(3),
            pl.col("max").round(3),
        ]
    )

    pass_stats = qc_name_df_stats.filter(pl.col("product status") == "pass")
    fail_stats = qc_name_df_stats.filter(pl.col("product status") == "fail")
    if len(pass_stats) > 0:
        pass_row = pass_stats.row(0, named=True)
        median = pass_row["median"]
        std = pass_row["std"]
        minn = pass_row["min"]
        maxx = pass_row["max"]
    elif len(fail_stats) > 0:
        fail_row = fail_stats.row(0, named=True)
        median = fail_row["median"]
        std = fail_row["std"]
        minn = fail_row["min"]
        maxx = fail_row["max"]

    return qc_name_df_stats, median, std, minn, maxx


def create_charts(
    df,
    recipeDF,
    median=None,
    std=None,
    minn=None,
    maxx=None,
    xaxis=False,
):

    first_row = df.row(0, named=True)
    qcName = first_row["qc_name"].upper()
    qcArm = first_row["eso seq arm"].upper()
    qcRecipe = first_row["soxspipe_recipe"].lower()
    lower_bound = first_row["qc_value_min"]
    upper_bound = first_row["qc_value_max"]
    groupTest = first_row["group"]
    if groupTest == "":
        scheme = "pastel1"
    else:
        scheme = "tableau20"

    bounds = False

    if lower_bound:
        bounds = True
        lower_bound = float(lower_bound)
        upper_bound = float(upper_bound)
        band = (
            alt.Chart(pl.DataFrame({"lower": [lower_bound], "upper": [upper_bound]}))
            .mark_rect(opacity=0.2, color="lightblue")
            .encode(
                y=alt.Y("lower:Q"),
                y2=alt.Y2("upper:Q"),
                tooltip=alt.value("Acceptable Data Region"),
            )
        )

        line_lower = (
            alt.Chart(pl.DataFrame({"y": [lower_bound]}))
            .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
            .encode(y="y:Q", tooltip=alt.value("Pipeline Lower Guardrail"))
        )

        line_upper = (
            alt.Chart(pl.DataFrame({"y": [upper_bound]}))
            .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
            .encode(y="y:Q", tooltip=alt.value("Pipeline Upper Guardrail"))
        )

    opposites = {
        "STRUCTX": "STRUCTY",
        "X DIFF MEDIAN": "Y DIFF MEDIAN",
        "X DIFF SD": "Y DIFF SD",
        "R PIN MEDIAN": "R PIN SD",
        "FWHM PIN MEDIAN": "FWHM PIN SD",
        "XY RES MAX": "XY RES MIN",
        "XY DIFF MEDIAN": "XY DIFF SD",
        "X RES MEDIAN": "Y RES MEDIAN",
        "X RES SD": "Y RES SD",
        "XY RES MEDIAN": "XY RES SD",
    }

    # REVERSE THE DICTIONARY TO CHECK IF THE QC NAME IS AN ANTI-QC
    opposites2 = {v: k for k, v in opposites.items()}

    if not xaxis and (qcName in opposites.values() and opposites2[qcName] in recipeDF):
        return None, None, None, None

    if xaxis:
        opposites = {}

    keepColumns = [
        "product",
        "mjd-obs",
        qcName,
        "exptime",
        "binning",
        "rospeed",
        "slit",
        "gain",
        "nir temp k",
        "vis temp c",
        "cp temp c",
        "absrot",
        "recipe_order",
        # "afc1 pos1",
        # "afc1 pos2",
        # "afc2 pos1",
        # "afc2 pos2",
        "qc_order",
        "qc_flag",
        "product status",
        "group",
    ]
    if qcArm == "NIR":
        keepColumns = [
            c
            for c in keepColumns
            if c
            not in (
                "binning",
                "rospeed",
                "vis temp c",
                "gain",
                # "afc1 pos1",
                # "afc1 pos2",
            )
        ]
    if qcRecipe in ["soxs-mbias", "soxs-mdark", "soxs-disp-sol"]:
        keepColumns = [c for c in keepColumns if c not in ("slit")]
    if qcArm == "VIS":
        keepColumns = [
            c
            for c in keepColumns
            if c
            not in (
                "binning",
                "rospeed",
                "nir temp k",
                # "afc2 pos1",
                # "afc2 pos2",
            )
        ]

    qcOrder = df["qc_order"][0]
    if qcOrder == "-1":
        keepColumns.remove("qc_order")
    df = df.rename({"qc_value": qcName})

    if qcName in opposites.keys() and opposites[qcName] in recipeDF:
        antiQcName = opposites[qcName]
    # elif qcName in opposites.values():
    #     antiQcName = next(key for key, value in opposites.items() if value == qcName)
    elif xaxis:
        antiQcName = xaxis
    else:
        antiQcName = "mjd-obs"

    if not std:
        std = median / 50.0

    if median - 5 * std < minn - 0.5 * std:
        ymin = minn - 0.5 * std
    else:
        ymin = median - 5 * std

    if median + 5 * std < maxx + 0.5 * std:
        ymax = maxx + 0.5 * std
    else:
        ymax = median + 5 * std

    # DETERMINE Y-AXIS LIMITS BASED ON THE MEDIAN AND STD OF THE QC VALUES
    if bounds:
        if lower_bound != 0:
            ymin = lower_bound - (upper_bound - lower_bound) * 0.15
            ymax = upper_bound + (upper_bound - lower_bound) * 0.15
        else:
            ymax = upper_bound + (upper_bound - ymin) * 0.15

    unit = df["qc_unit"][0]
    if unit and str(unit) != "nan":
        unit = f" ({unit})"
    else:
        unit = ""

    if antiQcName == "mjd-obs":
        label = "MJD"
        scatter_chart = None
        timeseries_chart2 = None
        antiQc = None
    elif xaxis:
        label = xaxis.upper()
        scatter_chart = None
        timeseries_chart2 = None
        antiQc = None

    else:
        antiQc = {}
        recipeDF = recipeDF[antiQcName]
        antiQc["name"] = antiQcName

        antiQc["comment"] = (
            recipeDF.row(0, named=True)["qc_comment"]
            if "qc_comment" in recipeDF.columns and recipeDF.height > 0
            else None
        )

        recipeDF = recipeDF.with_columns(
            [
                pl.col(pl.Float32).round(3),
                pl.col(pl.Float64).round(3),
            ]
        )

        df = df.join(
            recipeDF,
            on=["product", "qc_order"],
            how="inner",
            suffix="_merged",
        )

        qcNameDF_stats, median_anti, std_anti, minn_anti, maxx_anti = get_qc_stats(recipeDF)

        lower_bound2 = df["qc_value_min_merged"][0]
        upper_bound2 = df["qc_value_max_merged"][0]
        bounds2 = False
        if lower_bound2:
            bounds2 = True
            lower_bound2 = float(lower_bound2)
            upper_bound2 = float(upper_bound2)
            band2 = (
                alt.Chart(pl.DataFrame({"lower": [lower_bound2], "upper": [upper_bound2]}))
                .mark_rect(opacity=0.1, color="lightblue")
                .encode(
                    y=alt.Y("lower:Q"),
                    y2=alt.Y2("upper:Q"),
                    tooltip=alt.value("Acceptable Data Region"),
                )
            )

            line_lower2 = (
                alt.Chart(pl.DataFrame({"y": [lower_bound2]}))
                .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
                .encode(y="y:Q", tooltip=alt.value("Pipeline Lower Guardrail"))
            )

            line_upper2 = (
                alt.Chart(pl.DataFrame({"y": [upper_bound2]}))
                .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
                .encode(y="y:Q", tooltip=alt.value("Pipeline Upper Guardrail"))
            )

            line_lowerx = (
                alt.Chart(pl.DataFrame({"x": [lower_bound2]}))
                .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
                .encode(x="x:Q", tooltip=alt.value("Pipeline Lower Guardrail"))
            )

            line_upperx = (
                alt.Chart(pl.DataFrame({"x": [upper_bound2]}))
                .mark_rule(strokeDash=[5, 5], opacity=0.7, color="#dc322f")
                .encode(x="x:Q", tooltip=alt.value("Pipeline Upper Guardrail"))
            )

            if bounds:
                box = (
                    alt.Chart(
                        pl.DataFrame(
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
                box = (
                    alt.Chart(pl.DataFrame({"lower": [lower_bound2], "upper": [upper_bound2]}))
                    .mark_rect(opacity=0.1, color="lightblue")
                    .encode(
                        x=alt.X("lower:Q"),
                        x2=alt.X2("upper:Q"),
                        tooltip=alt.value("Acceptable Data Region"),
                    )
                )

        if not std_anti:
            std_anti = median_anti / 50.0
        if median_anti - 5 * std_anti < minn_anti - 0.5 * std_anti:
            xmin = minn_anti - 0.5 * std_anti
        else:
            xmin = median_anti - 5 * std_anti

        if median_anti + 5 * std_anti < maxx_anti + 0.5 * std_anti:
            xmax = maxx_anti + 0.5 * std_anti
        else:
            xmax = median_anti + 5 * std_anti

        if bounds2:
            if lower_bound2 != 0:
                xmin = lower_bound2 - (upper_bound2 - lower_bound2) * 0.15
                xmax = upper_bound2 + (upper_bound2 - lower_bound2) * 0.15
            else:
                xmax = upper_bound2 + (upper_bound2 - xmin) * 0.15

        df = df.rename({"qc_value": antiQcName})
        label = antiQcName

        keepColumns.insert(2, antiQcName)

        df = df.select(keepColumns)

        selection1a = alt.selection_point(
            fields=["group"],
            bind="legend",
        )
        selection1b = alt.selection_interval(
            name="top_layer_selection1",
            on="[mousedown[!(event.metaKey || event.ctrlKey)], mouseup] > mousemove",
            translate="[mousedown[!(event.metaKey || event.ctrlKey)], mouseup] > mousemove",
        )
        selection1c = alt.selection_point(name="selector1")
        panzoom1 = alt.selection_interval(
            bind="scales",
            on="[mousedown[event.metaKey || event.ctrlKey], mouseup] > mousemove",
            translate="[mousedown[event.metaKey || event.ctrlKey], mouseup] > mousemove",
            zoom="wheel![event.metaKey || event.ctrlKey]",
        )

        scatter_chart = (
            alt.Chart(df)
            .mark_point(clip=True, filled=True, size=55, strokeWidth=0.2)
            .encode(
                alt.X(
                    f"{antiQcName}:Q",
                    axis=alt.Axis(
                        title=f"{label}{unit}",
                        titleFontSize=16,
                        labelFontSize=14,
                        titlePadding=15,
                    ),
                ).scale(zero=False, domain=(xmin, xmax), clamp=True),
                alt.Y(
                    f"{qcName}:Q",
                    axis=alt.Axis(
                        title=f"{qcName}{unit}",
                        titleFontSize=16,
                        labelFontSize=14,
                        titlePadding=15,
                    ),
                ).scale(zero=False, domain=(ymin, ymax), clamp=True),
                color=alt.Color("group:N", scale=alt.Scale(scheme=scheme)),
                stroke=alt.Stroke("group:N", scale=alt.Scale(scheme=scheme)),
                shape=alt.Shape("product status:N").scale(domain=["pass", "fail"], range=["circle", "square"]),
                opacity=alt.condition(
                    selection1a & selection1b,
                    alt.value(0.75),
                    alt.value(0.05),
                ),
                fillOpacity=alt.Fill("product status:N").legend(None).scale(domain=["pass", "fail"], range=[0.75, 0.1]),
                tooltip=["group", "mjd-obs", "product"],
            )
            .add_params(selection1a, selection1b, panzoom1)
            .properties(width="container")
        )

        selection2a = alt.selection_point(
            fields=["group"],
            bind="legend",
        )
        selection2b = alt.selection_interval(
            name="top_layer_selection2",
            on="[mousedown[!(event.metaKey || event.ctrlKey)], mouseup] > mousemove",
            translate="[mousedown[!(event.metaKey || event.ctrlKey)], mouseup] > mousemove",
        )
        selection2c = alt.selection_point(name="selector2")
        panzoom2 = alt.selection_interval(
            bind="scales",
            on="[mousedown[event.metaKey || event.ctrlKey], mouseup] > mousemove",
            translate="[mousedown[event.metaKey || event.ctrlKey], mouseup] > mousemove",
            zoom="wheel![event.metaKey || event.ctrlKey]",
        )

        timeseries_chart2 = (
            alt.Chart(df)
            .mark_point(clip=True, filled=True, size=55, strokeWidth=0.2)
            .encode(
                alt.X(
                    f"mjd-obs:Q",
                    axis=alt.Axis(
                        title="MJD-OBS",
                        format="d",
                        titleFontSize=16,
                        labelFontSize=14,
                        titlePadding=15,
                    ),
                ).scale(zero=False),
                alt.Y(
                    f"{antiQcName}:Q",
                    axis=alt.Axis(
                        title=f"{antiQcName}{unit}",
                        titleFontSize=16,
                        labelFontSize=14,
                        titlePadding=15,
                    ),
                ).scale(zero=False, domain=(xmin, xmax), clamp=True),
                color=alt.Color("group:N", scale=alt.Scale(scheme=scheme)),
                stroke=alt.Stroke("group:N", scale=alt.Scale(scheme=scheme)),
                shape=alt.Shape("product status:N").scale(domain=["pass", "fail"], range=["circle", "square"]),
                opacity=alt.condition(
                    selection2a & selection2b,
                    alt.value(0.75),
                    alt.value(0.05),
                ),
                fillOpacity=alt.Fill("product status:N").legend(None).scale(domain=["pass", "fail"], range=[0.75, 0.1]),
                tooltip=["group", "mjd-obs", "product"],
            )
            .add_params(selection2a, selection2b, panzoom2)
            .properties(width="container")
        )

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
            scatter_chart = alt.layer(band, line_lower, line_upper, scatter_chart, data=df)
        elif bounds2:
            scatter_chart = alt.layer(box, line_lowerx, line_upperx, scatter_chart, data=df)

        if bounds2:
            timeseries_chart2 = alt.layer(band2, line_lower2, line_upper2, timeseries_chart2, data=df)

    df = df[keepColumns]

    condition1 = alt.condition(
        alt.datum["product status"] == "pass",
        alt.value(1),
        alt.value("transparent"),
    )

    selection3a = alt.selection_point(
        fields=["group"],
        bind="legend",
    )
    selection3b = alt.selection_interval(
        name="top_layer_selection3",
        on="[mousedown[!(event.metaKey || event.ctrlKey)], mouseup] > mousemove",
        translate="[mousedown[!(event.metaKey || event.ctrlKey)], mouseup] > mousemove",
    )
    selection3c = alt.selection_point(name="selector3")
    panzoom3 = alt.selection_interval(
        bind="scales",
        on="[mousedown[event.metaKey || event.ctrlKey], mouseup] > mousemove",
        translate="[mousedown[event.metaKey || event.ctrlKey || event.altKey], mouseup] > mousemove",
        zoom="wheel![event.metaKey || event.ctrlKey]",
    )

    if not xaxis:
        xaxis = "mjd-obs"
        label = xaxis.upper()
        formatt = "d"
    else:
        formatt = "f"

    _, median_anti, std_anti, minn_anti, maxx_anti = get_qc_stats(df, column=xaxis)

    timeseries_chart = (
        alt.Chart(df)
        .mark_point(clip=True, size=55, filled=True, strokeWidth=0.2)
        .encode(
            alt.X(
                f"{xaxis}:Q",
                axis=alt.Axis(
                    title=label,
                    format=formatt,
                    titleFontSize=16,
                    labelFontSize=14,
                    titlePadding=15,
                ),
            ).scale(
                zero=False,
                domain=(
                    minn_anti - (maxx_anti - minn_anti) / 10.0,
                    maxx_anti + (maxx_anti - minn_anti) / 10.0,
                ),
                clamp=True,
            ),
            alt.Y(
                f"{qcName}:Q",
                axis=alt.Axis(
                    title=f"{qcName}{unit}",
                    titleFontSize=16,
                    labelFontSize=14,
                    titlePadding=15,
                ),
            ).scale(zero=False, domain=(ymin, ymax), clamp=True),
            color=alt.Color("group:N", scale=alt.Scale(scheme=scheme)),
            stroke=alt.Stroke("group:N", scale=alt.Scale(scheme=scheme)),
            shape=alt.Shape("product status:N").scale(
                domain=["pass", "fail"],
                range=["circle", "square"],
            ),
            opacity=alt.condition(
                selection3a & selection3b,
                alt.value(1),
                alt.value(0.05),
            ),
            fillOpacity=alt.Fill("product status:N").legend(None).scale(domain=["pass", "fail"], range=[0.75, 0.1]),
            tooltip=["group", "mjd-obs", "product"],
        )
        .add_params(selection3a, selection3b, panzoom3)
        .properties(width="container")
    )

    if bounds:
        timeseries_chart = alt.layer(
            band,
            line_lower,
            line_upper,
            timeseries_chart,
            data=df,
        )

    if scatter_chart is None:
        return (
            mo.ui.altair_chart(timeseries_chart, chart_selection=False, legend_selection=False),
            None,
            None,
            None,
        )

    return (
        mo.ui.altair_chart(timeseries_chart, chart_selection=False, legend_selection=False),
        mo.ui.altair_chart(scatter_chart, chart_selection=False, legend_selection=False),
        mo.ui.altair_chart(timeseries_chart2, chart_selection=False, legend_selection=False),
        antiQc,
    )
