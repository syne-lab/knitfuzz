import json
import os
import dateutil.parser as dt
import pandas as pd
from bokeh.plotting import figure
from bokeh.models import ColumnDataSource
from bokeh.io import export_svg

petroff6 = ("#E42536", "#F89C20", "#5790FC", "#A96B59", "#7A21DD", "#9C9CA1")

markers = ["circle", "square", "triangle", "diamond", "inverted_triangle", "hex"]
markers_map = {}
petroff6_map = {}


# Load data
def collect():
    spec_dict = {
        "main": "KnitFuzz",
        "nodummy": "KnitFuzz (no endpoint)",
        "nomutate": "KnitFuzz (no mutate)",
    }

    df_cov = pd.DataFrame()
    df_signal = pd.DataFrame()

    for spec in spec_dict.keys():
        for iter in range(10):
            log_path = f"results/gemini-flash-lite/{spec}/{iter}/fuzz.log"
            if not os.path.exists(log_path):
                raise FileNotFoundError(f"Log file not found: {log_path}")
            start_time = 0
            with open(log_path, "r") as f:
                # Stream
                for line in f:
                    if (
                        ("overall_coverage" not in line)
                        and ("overall_signal" not in line)
                        and ("commit" not in line)
                    ):
                        continue
                    j = json.loads(line)
                    if j["log"]["type"] == "overall_coverage":
                        df_cov = pd.concat(
                            [
                                df_cov,
                                pd.DataFrame(
                                    {
                                        "time": [
                                            dt.parse(j["time"]).timestamp() - start_time
                                        ],
                                        "coverage": [j["log"]["count"]],
                                        "model": [spec_dict[spec]],
                                        "iteration": [iter],
                                    }
                                ),
                            ],
                            ignore_index=True,
                        )
                        continue
                    if j["log"]["type"] == "overall_signal":
                        df_signal = pd.concat(
                            [
                                df_signal,
                                pd.DataFrame(
                                    {
                                        "time": [
                                            dt.parse(j["time"]).timestamp() - start_time
                                        ],
                                        "coverage": [j["log"]["count"]],
                                        "model": [spec_dict[spec]],
                                        "iteration": [iter],
                                    }
                                ),
                            ],
                            ignore_index=True,
                        )
                        continue
                    if j["log"]["type"] == "commit":
                        start_time = dt.parse(j["time"]).timestamp()
                        df_cov = pd.concat(
                            [
                                df_cov,
                                pd.DataFrame(
                                    {
                                        "time": [0],
                                        "coverage": [0],
                                        "model": [spec_dict[spec]],
                                        "iteration": [iter],
                                    }
                                ),
                            ],
                            ignore_index=True,
                        )
                        df_signal = pd.concat(
                            [
                                df_signal,
                                pd.DataFrame(
                                    {
                                        "time": [0],
                                        "coverage": [0],
                                        "model": [spec_dict[spec]],
                                        "iteration": [iter],
                                    }
                                ),
                            ],
                            ignore_index=True,
                        )

    # syz and moonshine
    for spec in ["syz", "moonshine"]:
        for iter in range(10):
            log_path = f"results/{spec}/workdir{iter}/fuzz.log"
            if not os.path.exists(log_path):
                raise FileNotFoundError(f"Log file not found: {log_path}")
            start_time = 0
            with open(log_path, "r") as f:
                for line in f:
                    if ("candidates=" not in line) and ("serving rpc on" not in line):
                        continue
                    time_str = line.split()[0] + " " + line.split()[1]
                    if "serving rpc on" in line:
                        start_time = dt.parse(time_str).timestamp()
                        df_cov = pd.concat(
                            [
                                df_cov,
                                pd.DataFrame(
                                    {
                                        "time": [0],
                                        "coverage": [0],
                                        "model": [
                                            "Syzkaller"
                                            if spec == "syz"
                                            else "Moonshine"
                                        ],
                                        "iteration": [iter],
                                    }
                                ),
                            ],
                            ignore_index=True,
                        )
                        df_signal = pd.concat(
                            [
                                df_signal,
                                pd.DataFrame(
                                    {
                                        "time": [0],
                                        "coverage": [0],
                                        "model": [
                                            "Syzkaller"
                                            if spec == "syz"
                                            else "Moonshine"
                                        ],
                                        "iteration": [iter],
                                    }
                                ),
                            ],
                            ignore_index=True,
                        )
                        continue
                    if "candidates=" in line:
                        signal_str = line.split("signal=")[1].split(" ")[0]
                        coverage_str = line.split("coverage=")[1].split(" ")[0]
                        df_signal = pd.concat(
                            [
                                df_signal,
                                pd.DataFrame(
                                    {
                                        "time": [
                                            dt.parse(time_str).timestamp() - start_time
                                        ],
                                        "coverage": [int(signal_str)],
                                        "model": [
                                            "Syzkaller"
                                            if spec == "syz"
                                            else "Moonshine"
                                        ],
                                        "iteration": [iter],
                                    }
                                ),
                            ],
                            ignore_index=True,
                        )
                        df_cov = pd.concat(
                            [
                                df_cov,
                                pd.DataFrame(
                                    {
                                        "time": [
                                            dt.parse(time_str).timestamp() - start_time
                                        ],
                                        "coverage": [int(coverage_str)],
                                        "model": [
                                            "Syzkaller"
                                            if spec == "syz"
                                            else "Moonshine"
                                        ],
                                        "iteration": [iter],
                                    }
                                ),
                            ],
                            ignore_index=True,
                        )

    # Healer
    for iter in range(10):
        log_path = f"results/healer/{iter}/fuzz.log"
        if not os.path.exists(log_path):
            raise FileNotFoundError(f"Log file not found: {log_path}")
        start_time = 0
        with open(log_path, "r") as f:
            for line in f:
                if not line.startswith("["):
                    continue
                time_str = line.split("]")[0].split()[0][1:]
                if "ok, fuzzer-0 should be ready" in line:
                    start_time = dt.parse(time_str).timestamp()
                    df_signal = pd.concat(
                        [
                            df_signal,
                            pd.DataFrame(
                                {
                                    "time": [0],
                                    "coverage": [0],
                                    "model": ["Healer"],
                                    "iteration": [iter],
                                }
                            ),
                        ],
                        ignore_index=True,
                    )
                    continue
                if "cal/max cover" in line:
                    signal_str = (
                        line.split("cal/max cover ")[1].split(",")[0].split("/")[1]
                    )
                    df_signal = pd.concat(
                        [
                            df_signal,
                            pd.DataFrame(
                                {
                                    "time": [
                                        dt.parse(time_str).timestamp() - start_time
                                    ],
                                    "coverage": [int(signal_str)],
                                    "model": ["Healer"],
                                    "iteration": [iter],
                                }
                            ),
                        ],
                        ignore_index=True,
                    )

    return df_cov, df_signal


interval = 30


def refine_df_by_interval(df: pd.DataFrame):
    if df.empty:
        return df.copy()

    max_time = df["time"].max() // interval * interval
    plot_x_start = 60 // interval * interval
    time_points = range(plot_x_start, int(max_time + interval), interval)
    models = df["model"].unique()
    iterations = range(10)

    data_rows = []

    for i in time_points:
        mask = df["time"] < i + interval
        filtered_df = df[mask]

        for spec in models:
            spec_mask = filtered_df["model"] == spec
            spec_df = filtered_df[spec_mask]

            for iter_val in iterations:
                iter_mask = spec_df["iteration"] == iter_val
                temp_df = spec_df[iter_mask]

                coverage = temp_df["coverage"].max() if not temp_df.empty else 0

                data_rows.append(
                    {
                        "time": i / 3600,
                        "coverage": coverage,
                        "model": spec,
                        "iteration": iter_val,
                    }
                )

    return pd.DataFrame(data_rows)


if os.path.exists("df_cov.pickle") and os.path.exists("df_signal.pickle"):
    df_cov = pd.read_pickle("df_cov.pickle")
    df_signal = pd.read_pickle("df_signal.pickle")
else:
    df_cov, df_signal = collect()
    df_cov = refine_df_by_interval(df_cov)
    df_signal = refine_df_by_interval(df_signal)
    df_cov.to_pickle("df_cov.pickle")
    df_signal.to_pickle("df_signal.pickle")


for refined_df, name, y_range_min in (
    (df_cov, "coverage", 25000),
    (df_signal, "signal", 19000),
):
    sources = {}
    sources_markers = {}
    model_data = {}
    for model in refined_df["model"].unique():
        model_data[model] = {
            "top": [],
            "bottom": [],
            "mean": [],
            "left": [],
            "right": [],
        }
    g = refined_df.groupby(by=["model", "time"])
    for (model, time), group in g:
        model_data[model]["top"].append(group["coverage"].max())
        model_data[model]["bottom"].append(group["coverage"].min())
        model_data[model]["mean"].append(group["coverage"].mean())
        model_data[model]["left"].append(time)
        model_data[model]["right"].append(time + interval / 3600)

    statistic_df = pd.DataFrame()

    for model in refined_df["model"].unique():
        sources[model] = ColumnDataSource(
            data={
                "top": model_data[model]["top"],
                "bottom": model_data[model]["bottom"],
                "left": model_data[model]["left"],
                "right": model_data[model]["right"],
                "mean": model_data[model]["mean"],
            }
        )
        sources_markers[model] = ColumnDataSource(
            data={
                "top": model_data[model]["top"][::200],
                "bottom": model_data[model]["bottom"][::200],
                "left": model_data[model]["left"][::200],
                "right": model_data[model]["right"][::200],
                "mean": model_data[model]["mean"][::200],
            }
        )

        statistic_df = pd.concat(
            [
                statistic_df,
                pd.DataFrame(
                    {
                        "model": [model],
                        "top": [model_data[model]["top"][-1]],
                        "bottom": [model_data[model]["bottom"][-1]],
                        "mean": [model_data[model]["mean"][-1]],
                    }
                ),
            ],
            ignore_index=True,
        )

    print(statistic_df)

    improvement_metrics = pd.DataFrame()
    for model in refined_df["model"].unique():
        improvement_metrics = pd.concat(
            [
                improvement_metrics,
                pd.DataFrame(
                    {
                        "model": [model],
                        "improved-min": [
                            (
                                statistic_df.loc[
                                    statistic_df["model"] == "KnitFuzz", "bottom"
                                ].values[0]
                                - statistic_df.loc[
                                    statistic_df["model"] == model, "top"
                                ].values[0]
                            )
                            / statistic_df.loc[
                                statistic_df["model"] == model, "top"
                            ].values[0]
                            * 100
                        ],
                        "improved-max": [
                            (
                                statistic_df.loc[
                                    statistic_df["model"] == "KnitFuzz", "top"
                                ].values[0]
                                - statistic_df.loc[
                                    statistic_df["model"] == model, "bottom"
                                ].values[0]
                            )
                            / statistic_df.loc[
                                statistic_df["model"] == model, "bottom"
                            ].values[0]
                            * 100
                        ],
                        "average": [
                            (
                                statistic_df.loc[
                                    statistic_df["model"] == "KnitFuzz", "mean"
                                ].values[0]
                                - statistic_df.loc[
                                    statistic_df["model"] == model, "mean"
                                ].values[0]
                            )
                            / statistic_df.loc[
                                statistic_df["model"] == model, "mean"
                            ].values[0]
                            * 100
                        ],
                    }
                ),
            ],
            ignore_index=True,
        )

    print(improvement_metrics)

    for i, model in enumerate(refined_df["model"].unique()):
        markers_map[model] = markers[i]
        petroff6_map[model] = petroff6[i]

    # Create figure
    p = figure(
        x_axis_label="Time (hours)",
        y_axis_label="Branch Coverage" if name == "signal" else "Block Coverage",
        tools="pan,wheel_zoom,box_zoom,reset,save",
        width=500,
        height=360,
        output_backend="svg",
        y_range=(y_range_min, refined_df["coverage"].max() + 500),
    )

    # Total plot
    for model, source in sources.items():
        # if model in ["Syzkaller", "Moonshine", "Healer"]:
        #     continue
        source_markers = sources_markers[model]
        p.varea(
            source=source,
            y1="top",
            y2="bottom",
            x="left",
            fill_color=petroff6_map[model],
            fill_alpha=0.15,
        )
        p.line(
            x="left",
            y="mean",
            source=source,
            line_width=1.2,
            color=petroff6_map[model],
            legend_label=model,
        )
        p.scatter(
            x="left",
            y="mean",
            source=source_markers,
            size=4,
            color=petroff6_map[model],
            marker=markers_map[model],
            legend_label=model,
        )

    p.legend.location = "bottom_right"
    p.legend.label_text_font_size = "15px"
    p.legend.label_text_font = "Roboto"
    p.legend.title_text_font = "Roboto"
    p.axis.axis_label_text_font = "Roboto"
    p.axis.major_label_text_font = "Roboto"
    p.axis.axis_label_text_font_size = "16px"
    p.axis.major_label_text_font_size = "16px"

    # Save the plot

    export_svg(
        p,
        filename=f"fuzzer_vs_{name}.svg",
    )

    # Create figure
    p = figure(
        x_axis_label="Time (hours)",
        y_axis_label="Branch Coverage" if name == "signal" else "Block Coverage",
        tools="pan,wheel_zoom,box_zoom,reset,save",
        width=500,
        height=360,
        output_backend="svg",
        y_range=(y_range_min, refined_df["coverage"].max() + 500),
    )

    # Ablation plot
    for model, source in sources.items():
        if model in ["Syzkaller", "Moonshine", "Healer"]:
            continue
        source_markers = sources_markers[model]
        p.varea(
            source=source,
            y1="top",
            y2="bottom",
            x="left",
            fill_color=petroff6_map[model],
            fill_alpha=0.15,
        )
        p.line(
            x="left",
            y="mean",
            source=source,
            line_width=1.2,
            color=petroff6_map[model],
            legend_label=model,
        )
        p.scatter(
            x="left",
            y="mean",
            source=source_markers,
            size=4,
            color=petroff6_map[model],
            marker=markers_map[model],
            legend_label=model,
        )

    p.legend.location = "bottom_right"
    p.legend.label_text_font_size = "15px"
    p.legend.label_text_font = "Roboto"
    p.legend.title_text_font = "Roboto"
    p.axis.axis_label_text_font = "Roboto"
    p.axis.major_label_text_font = "Roboto"
    p.axis.axis_label_text_font_size = "16px"
    p.axis.major_label_text_font_size = "16px"

    # Save the plot

    export_svg(
        p,
        filename=f"ab_fuzzer_vs_{name}.svg",
    )

    # Create figure
    p = figure(
        x_axis_label="Time (hours)",
        y_axis_label="Branch Coverage" if name == "signal" else "Block Coverage",
        tools="pan,wheel_zoom,box_zoom,reset,save",
        width=500,
        height=360,
        output_backend="svg",
        y_range=(y_range_min, refined_df["coverage"].max() + 500),
    )

    # Related work plot
    for model, source in sources.items():
        if model in ["KnitFuzz (no endpoint)", "KnitFuzz (no mutate)"]:
            continue
        source_markers = sources_markers[model]
        p.varea(
            source=source,
            y1="top",
            y2="bottom",
            x="left",
            fill_color=petroff6_map[model],
            fill_alpha=0.15,
        )
        p.line(
            x="left",
            y="mean",
            source=source,
            line_width=1.2,
            color=petroff6_map[model],
            legend_label=model,
        )
        p.scatter(
            x="left",
            y="mean",
            source=source_markers,
            size=4,
            color=petroff6_map[model],
            marker=markers_map[model],
            legend_label=model,
        )

    p.legend.location = "bottom_right"
    p.legend.label_text_font_size = "15px"
    p.legend.label_text_font = "Roboto"
    p.legend.title_text_font = "Roboto"
    p.axis.axis_label_text_font = "Roboto"
    p.axis.major_label_text_font = "Roboto"
    p.axis.axis_label_text_font_size = "16px"
    p.axis.major_label_text_font_size = "16px"

    # Save the plot

    export_svg(
        p,
        filename=f"rw_fuzzer_vs_{name}.svg",
    )
