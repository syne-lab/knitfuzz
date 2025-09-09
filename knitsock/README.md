# KnitSock

## Prerequisites

Dependencies name may vary depending on the distribution you are using. Consult your distribution's package list for the exact names.

- `python3 >= 3.12`
- `Docker` or `Podman`
- `make`
- `gcc`
- `clang`
- `uv` (for managing the virtual environment)

## Quick start

```bash
git clone <repository_url>
cd knitsock
```

### Install dependencies

`knitsock` uses [uv](https://docs.astral.sh/uv/getting-started/installation/) to manage the virtual environment and dependencies.

```bash
uv sync
```

### Activate the virtual environment

```bash
source .venv/bin/activate
```

### Create the config file

```toml
# Target program count for each domain
tcount = 300
# Change according to your usage tiers of the LLM service
# batch_size of 1 needs at most 5 RPM, 10000 TPM
# but always smaller than tcount
batch_size = 50
# LLM model to use, must be compatible with the OpenAI API
llm = "gpt-5-mini"
```

### Set the environment variable

```bash
export OPENAI_API_KEY="your_openai_api_key"
export OPENAI_BASE_URL="https://api.example.com/v1"
```

### Run the knitsock code generator

```bash
python src/knitsock/main.py
```
