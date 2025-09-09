import pandas as pd
from bokeh.core.properties import value
from bokeh.plotting import figure
from bokeh.models import ColumnDataSource, Whisker, LabelSet
from bokeh.transform import factor_cmap, jitter
from bokeh.io import export_svg

# Load data
csv_list = (
    [f"results/rq4-gpt-4o-mini-temp-0.5+{i}-result.csv" for i in range(1, 4)]
    + [f"results/rq4-gpt-4o-mini-temp-1.0+{i}-result.csv" for i in range(1, 4)]
    + [f"results/rq4-gpt-4o-mini-temp-1.5+{i}-result.csv" for i in range(1, 4)]
    + [f"results/rq4-gpt-4o-mini-temp-2.0+{i}-result.csv" for i in range(1, 4)]
)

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

# Filter GPT-4o-Mini experiments with temperature
df = df[df["Name"].str.contains("rq4-gpt-4o-mini-temp")].copy()

# Remove unwanted columns with improved and -i-
df = df[~df["Name"].str.contains("improved")]
df = df[~df["Name"].str.contains("-i-")]

# Extract temperature and Trial from the Name column
df["Temperature"] = df["Name"].str.extract(r"temp-(\d+\.\d+)")
df["Trial"] = df["Name"].str.extract(r"\+(\d+)")

# Convert to numeric
df["Temperature"] = pd.to_numeric(df["Temperature"], errors="coerce")

df = df.sort_values(by=["Temperature"])

df["TemperatureStr"] = df["Temperature"].astype(str)
df["TrialStr"] = df["Trial"].astype(str)

g = df.groupby("Temperature")

upper = g["Similarity"].quantile(0.80)
upper_text = upper.apply(lambda x: f"{x:.2f}")
lower = g["Similarity"].quantile(0.20)
lower_text = lower.apply(lambda x: f"{x:.2f}")

temps = [str(t) for t in sorted(df["Temperature"].unique())]

# Create a ColumnDataSource
source = ColumnDataSource(
    data=dict(
        Temperature=temps,
        upper=upper,
        lower=lower,
        upper_text=upper_text,
        lower_text=lower_text,
    )
)

# Create figure
p = figure(
    x_axis_label="Temperature",
    y_axis_label="Similarity",
    tools="pan,wheel_zoom,box_zoom,reset,save",
    output_backend="svg",
    x_range=temps,
    width=500,
    height=520,
)

error = Whisker(
    source=source, base="Temperature", upper="upper", lower="lower", line_width=2, level="annotation"
)
error.upper_head.line_width = 2
error.upper_head.size = 10
error.lower_head.line_width = 2
error.lower_head.size = 10
p.add_layout(error)

labels_up = LabelSet(
    source=source,
    x="Temperature",
    y="upper",
    text="upper_text",
    x_offset=2,
    y_offset=3,
    text_font = value("Roboto"),
)
p.add_layout(labels_up)

labels_low = LabelSet(
    source=source,
    x="Temperature",
    y="lower",
    text="lower_text",
    x_offset=2,
    y_offset=-15,
    text_font = value("Roboto"),
)
p.add_layout(labels_low)

# Select 150 samples
df = (
    df.groupby("Temperature")[
        ["Temperature", "Similarity", "TemperatureStr", "TrialStr"]
    ]
    .apply(lambda x: x.sample(n=50, random_state=42))
    .reset_index(drop=True)
)

df = df.sort_values(by=["TrialStr"])

p.scatter(
    jitter("TemperatureStr", width=0.3, range=p.x_range),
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

export_svg(p, filename="temp_vs_similarity.svg")
