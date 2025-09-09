import re
import pandas as pd
from bokeh.core.properties import value
from bokeh.plotting import figure
from bokeh.models import ColumnDataSource, Whisker, LabelSet
from bokeh.transform import factor_cmap, jitter
from bokeh.io import export_svg

# Load data
# spec_dict = {
#     "rq4-gpt-4o-mini-temp-2.0": "Conforming (Seq)",
#     "rq4-gpt-4o-mini-temp-i-2.0": "Conforming (Inc)",
#     "conforming-diff-comp-2.0": "Conforming Different\nComponents (Seq)",
#     "conforming-diff-comp-i-2.0": "Conforming Different\nComponents (Inc)",
#     "conforming-diff-leaf-2.0": "Conforming Different\nLeaves (Seq)",
#     "conforming-diff-leaf-i-2.0": "Conforming Different\nLeaves (Inc)",
#     "conforming-same-comp-diff-leaf-2.0": "Conforming Same\nComponent Different\nLeaves (Seq)",
#     "conforming-same-comp-diff-leaf-i-2.0": "Conforming Same\nComponent Different\nLeaves (Inc)",
#     "conforming-same-comp-same-leaf-2.0": "Conforming Same\nComponent Same\nLeaf (Seq)",
#     "conforming-same-comp-same-leaf-i-2.0": "Conforming Same\nComponent Same\nLeaf (Inc)",
#     "non-conforming-2.0": "Non-Conforming (Seq)",
#     "non-conforming-i-2.0": "Non-Conforming (Inc)",
#     "random-i-2.0": "Random (Inc)",
#     "random-i-2.0-improved": "Random Improved (Inc)",
# }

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

csv_list = [
    f"results/{spec}+{trial}-result.csv"
    for spec in spec_dict.keys()
    for trial in range(1, 4)
]

# Combine all CSV files into a single DataFrame
df_list = []
for csv_file in csv_list:
    try:
        df = pd.read_csv(csv_file, names=["Similarity"])
        df["Name"] = csv_file.split("/")[-1].replace("-result.csv", "")
        df_list.append(df)
    except FileNotFoundError:
        print(f"File not found: {csv_file}")

# Concatenate all DataFrames into a single DataFrame
df = pd.concat(df_list, ignore_index=True)

# Extract spec and Trial from the Name column
# Extract spec name without the trial number and map to descriptions
df["Config"] = df["Name"].str.extract(r"(.*?)\+")[0].map(spec_dict.get)
df["Trial"] = df["Name"].str.extract(r"\+(\d+)")

df = df.sort_values(by=["Config"])

df["ConfigStr"] = df["Config"].astype(str)
df["TrialStr"] = df["Trial"].astype(str)

g = df.groupby("Config")

upper = g["Similarity"].quantile(0.80)
upper_text = upper.apply(lambda x: f"{x:.3f}")
lower = g["Similarity"].quantile(0.20)
lower_text = lower.apply(lambda x: f"{x:.3f}")

specs = df["Config"].unique()

# Sort specs
specs = sorted(specs, key=lambda x: int(re.compile(r"(\d+)").search(x).group(1)))

# Create a ColumnDataSource
source = ColumnDataSource(
    data=dict(
        Config=specs,
        upper=upper,
        lower=lower,
        upper_text=upper_text,
        lower_text=lower_text,
    )
)

# Create figure
p = figure(
    x_axis_label="Config",
    y_axis_label="Similarity",
    tools="pan,wheel_zoom,box_zoom,reset,save",
    x_range=specs,
    width=1300,
    height=600,
    output_backend="svg",
)


error = Whisker(source=source, base="Config", upper="upper", lower="lower", line_width=2, level="annotation")
error.upper_head.line_width = 2
error.upper_head.size = 10
error.lower_head.line_width = 2
error.lower_head.size = 10
p.add_layout(error)

labels_up = LabelSet(
    source=source,
    x="Config",
    y="upper",
    text="upper_text",
    x_offset=2,
    y_offset=3,
    text_font = value("Roboto"),
)
p.add_layout(labels_up)

labels_low = LabelSet(
    source=source,
    x="Config",
    y="lower",
    text="lower_text",
    x_offset=2,
    y_offset=-15,
    text_font = value("Roboto"),
)
p.add_layout(labels_low)

# Select 100 samples
df = (
    df.groupby("Config")[["Config", "Similarity", "TrialStr"]]
    .apply(lambda x: x.sample(n=50, random_state=42))
    .reset_index(drop=True)
)

df = df.sort_values(by=["TrialStr"])

p.scatter(
    jitter("Config", width=0.3, range=p.x_range),
    "Similarity",
    source=df,
    size=10,
    color=factor_cmap("TrialStr", "Light6", factors=["1", "2", "3"]),
    alpha=0.6,
    legend_field="TrialStr",
)

p.legend.title = "Trial"
p.legend.background_fill_alpha = 0.5
p.xaxis.major_label_standoff = 11
p.legend.label_text_font = "Roboto"
p.legend.title_text_font = "Roboto"
p.legend.label_text_font_size = "15px"
p.legend.title_text_font_size = "15px"
p.axis.axis_label_text_font = "Roboto"
p.axis.major_label_text_font = "Roboto"
p.axis.axis_label_text_font_size = "16px"
p.axis.major_label_text_font_size = "16px"

export_svg(p, filename="config_vs_similarity.svg")
