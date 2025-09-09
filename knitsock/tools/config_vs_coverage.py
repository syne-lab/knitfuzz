import os
import subprocess
import pandas as pd
from bokeh.plotting import figure
from bokeh.models import ColumnDataSource, Whisker
from bokeh.transform import factor_cmap
from bokeh.io import export_svg


class ProcessError(subprocess.CalledProcessError):
    def __init__(self, returncode, cmd, output: bytes = None, stderr: bytes = None):
        super().__init__(returncode, cmd, output=output, stderr=stderr)

    def __str__(self):
        if self.output is None:
            return super().__str__()
        if isinstance(self.output, bytes):
            output = self.output.decode("utf-8", errors="ignore")
        else:
            output = str(self.output)
        return f"{super().__str__()}\n\033[1mProcess Output\033[0m:\n{output}"


def sh(command) -> str:
    if isinstance(command, list):
        command = " ".join(command)
    p = subprocess.run(
        command,
        shell=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    if p.returncode != 0:
        raise ProcessError(p.returncode, command, output=p.stdout, stderr=p.stderr)
    return p.stdout.decode("utf-8").strip()


# Load data
spec_dict = {
    "rq4-gpt-4o-mini-temp-2.0": "Config 1",
    "rq4-gpt-4o-mini-temp-i-2.0": "Config 2",
    "conforming-diff-comp-2.0": "Config 3",
    "conforming-diff-comp-i-2.0": "Config 4",
    "conforming-diff-leaf-2.0": "Config 5",
    "conforming-diff-leaf-i-2.0": "Config 6",
    "conforming-same-comp-diff-leaf-2.0": "Config 7",
    "conforming-same-comp-diff-leaf-i-2.0": "Config 8",
    "conforming-same-comp-same-leaf-2.0": "Config 9",
    "conforming-same-comp-same-leaf-i-2.0": "Config 10",
    "non-conforming-2.0": "Config 11",
    "non-conforming-i-2.0": "Config 12",
    "random-i-2.0": "Config 13",
    "random-i-2.0-improved": "Config 14",
}

df = pd.DataFrame()

for spec in spec_dict.keys():
    folder = f"results/{spec}+1"
    for trial in range(1, 6):
        cov_file = f"{folder}/fuzz_results/results/{trial}/overall.cov"
        if not os.path.exists(cov_file):
            print(f"File not found: {cov_file}")
            raise FileNotFoundError(f"File not found: {cov_file}")
        cov = sh(f"wc -l {cov_file}").split()[0]
        cov = int(cov)
        df = pd.concat(
            [
                df,
                pd.DataFrame(
                    {"Config": [spec_dict[spec]], "Trial": [trial], "Coverage": [cov]}
                ),
            ],
            ignore_index=True,
        )

specs = df["Config"].unique()

grouper = df.groupby("Config")
qs = grouper["Coverage"].quantile([0.25, 0.5, 0.75]).unstack().reset_index()
qs.columns = ["Config", "q1", "q2", "q3"]

iqr = qs.q3 - qs.q1
qs["upper"] = qs.q3 + 1.5 * iqr
qs["lower"] = qs.q1 - 1.5 * iqr

for spec, group in grouper:
    qs_idx = qs.query(f"Config=={spec!r}").index[0]
    data = group["Coverage"]

    # the upper whisker is the maximum between p3 and upper
    q3 = qs.loc[qs_idx, "q3"]
    upper = qs.loc[qs_idx, "upper"]
    wiskhi = group[(q3 <= data) & (data <= upper)]["Coverage"]
    qs.loc[qs_idx, "upper"] = q3 if len(wiskhi) == 0 else wiskhi.max()

    # the lower whisker is the minimum between q1 and lower
    q1 = qs.loc[qs_idx, "q1"]
    lower = qs.loc[qs_idx, "lower"]
    wisklo = group[(lower <= data) & (data <= q1)]["Coverage"]
    qs.loc[qs_idx, "lower"] = q1 if len(wisklo) == 0 else wisklo.min()

df = pd.merge(df, qs, on="Config", how="left")

source = ColumnDataSource(qs)

p = figure(
    x_range=specs,
    tools="pan,wheel_zoom,box_zoom,reset,save",
    width=500,
    height=360,
    background_fill_color="#eaefef",
    y_axis_label="Coverage",
    output_backend="svg",
)

# outlier range
whisker = Whisker(base="Config", upper="upper", lower="lower", source=source)
whisker.upper_head.size = whisker.lower_head.size = 20
p.add_layout(whisker)

# quantile boxes
cmap = factor_cmap("Config", "TolRainbow15", specs)
p.vbar("Config", 0.7, "q2", "q3", source=source, color=cmap, line_color="black")
p.vbar("Config", 0.7, "q1", "q2", source=source, color=cmap, line_color="black")

# outliers
outliers = df[~df["Coverage"].between(df.lower, df.upper)]
r = p.scatter("Config", "Coverage", source=outliers, size=6, color="black", alpha=0.3)




p.xgrid.grid_line_color = None
p.xaxis.major_label_orientation = 1.05
p.xaxis.major_label_standoff = 11
p.axis.axis_label_text_font_size = "16px"
p.axis.major_label_text_font_size = "16px"
p.axis.axis_label_text_font = "Roboto"
p.axis.major_label_text_font = "Roboto"

export_svg(p, filename="config_vs_coverage.svg")
