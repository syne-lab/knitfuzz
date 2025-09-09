import pandas as pd
from bokeh.core.properties import value
from bokeh.plotting import figure
from bokeh.models import ColumnDataSource, Whisker, LabelSet
from bokeh.transform import factor_cmap, jitter
from bokeh.io import export_svg

# Load data
spec_dict = {
    "gpt-4o-improved": "GPT-4o",
    "random-i-2.0-improved": "GPT-4o-mini",
    "claude-3.5-sonnet-improved": "Claude 3.5 Sonnet",
    "claude-3.5-haiku-improved": "Claude 3.5 Haiku",
    "gemini-2.0-flash-improved": "Gemini 2.0 Flash",
    "gemini-2.0-flash-lite-improved": "Gemini 2.0 Flash Lite",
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
df["Spec"] = df["Name"].str.extract(r"(.*?)\+")[0].map(spec_dict.get)
df["Trial"] = df["Name"].str.extract(r"\+(\d+)")

df["SpecStr"] = df["Spec"].astype(str)
df["TrialStr"] = df["Trial"].astype(str)

g = df.groupby("Spec")

upper = g["Similarity"].quantile(0.80)
upper_text = upper.apply(lambda x: f"{x:.2f}")
lower = g["Similarity"].quantile(0.20)
lower_text = lower.apply(lambda x: f"{x:.2f}")

specs = df["Spec"].unique()

# Create a ColumnDataSource
source = ColumnDataSource(
    data=dict(
        Spec=specs,
        upper=upper,
        lower=lower,
        upper_text=upper_text,
        lower_text=lower_text,
    )
)

# Create figure
p = figure(
    x_axis_label="Model",
    y_axis_label="Similarity",
    tools="pan,wheel_zoom,box_zoom,reset,save",
    x_range=specs,
    width=500,
    height=500,
    output_backend="svg"
)

error = Whisker(source=source, base="Spec", upper="upper", lower="lower", line_width=2, level="annotation")
error.upper_head.line_width = 2
error.upper_head.size = 10
error.lower_head.line_width = 2
error.lower_head.size = 10
p.add_layout(error)

labels_up = LabelSet(
    source=source,
    x="Spec",
    y="upper",
    text="upper_text",
    x_offset=2,
    y_offset=3,
    text_font = value("Roboto"),
)
p.add_layout(labels_up)

labels_low = LabelSet(
    source=source,
    x="Spec",
    y="lower",
    text="lower_text",
    x_offset=2,
    y_offset=-15,
    text_font = value("Roboto"),
)
p.add_layout(labels_low)

# Select 150 samples
df = (
    df.groupby("Spec")[["Spec", "Similarity", "TrialStr"]]
    .apply(lambda x: x.sample(n=50, random_state=42))
    .reset_index(drop=True)
)

df = df.sort_values(by=["TrialStr"])

p.scatter(
    jitter("Spec", width=0.3, range=p.x_range),
    "Similarity",
    source=df,
    size=10,
    color=factor_cmap("TrialStr", "Light6", factors=["1", "2", "3"]),
    alpha=0.6,
    legend_field="TrialStr",
)

p.legend.title = "Trial"
p.legend.background_fill_alpha = 0.5
p.legend.label_text_font = "Roboto"
p.legend.title_text_font = "Roboto"
p.legend.label_text_font_size = "15px"
p.legend.title_text_font_size = "15px"
p.axis.axis_label_text_font = "Roboto"
p.axis.major_label_text_font = "Roboto"
p.axis.axis_label_text_font_size = "16px"
p.axis.major_label_text_font_size = "16px"
p.xaxis.major_label_orientation = 0.35

export_svg(p, filename="model_vs_similarity.svg")
