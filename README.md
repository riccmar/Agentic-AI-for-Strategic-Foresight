# Agentic-AI-for-Strategic-Foresight

Master's thesis project on agentic AI for strategic foresight.

The current implementation creates stakeholder agents with Plurals and generates
candidate risks through independent brainstorming. Futures Wheel expansion,
scoring, deduplication, and results analysis are planned for later work.

## Repository structure

```text
Agentic-AI-for-Strategic-Foresight/
├── data/
│   ├── scenarios.json            # Scenario identifiers and descriptions
│   ├── stakeholder_sets.json     # Stakeholder-set definitions for each scenario
│   └── runs/
│       ├── generation/           # One <savename>.json per completed generation run
│       └── usage.jsonl           # Request usage and cost log, created during runs
├── src/
│   ├── prompts/
│   │   └── generation_prompts.json  # Brainstorming task, format, and input prompts
│   └── scripts/
│       ├── 01_generation.py      # Defines generation tasks and runs the generation method
│       ├── generation_method.py  # Loads factors, runs agents, and saves responses
│       ├── usage_monitor.py      # Shared token usage and estimated cost monitor
│       ├── api_keys.py           # Shared API key loader
│       └── utils.py              # Shared factor/prompt loaders and risk parser

├── .gitignore
├── keys.json         # Local API keys, ignored by Git
├── environment.yml   # Conda environment definition
├── requirements.txt  # External Python dependencies
└── README.md
```


## How to use

### Generation tasks

With the environment active and `keys.json` configured, edit `GENERATION_TASKS` in
`src/scripts/01_generation.py` to select the scenario, stakeholder set, model,
temperature, and number of repetitions (`n_runs`). Run from `src/scripts/`:

```sh
python 01_generation.py
```

Set `repeat=False` to skip repetitions that already have a result for the same task
name and run number. Set `repeat=True` to execute them again with a new timestamp.
Changing task parameters alone does not invalidate existing results.

Results are saved in `data/runs/generation/` as `<task_name>_run<number>_<timestamp>.json`. 
Each file contains the task name, scenario, stakeholder set, model settings, prompt,
and per-agent system instructions, usage, and a `risks` list. Each risk has
`risk-id`, `systemic-risk`, and `significant-impact` fields. 

## Environment setup

`environment.yml` defines the `agentic-foresight` Conda environment with Python 3.13 and installs the packages listed in `requirements.txt` using pip.

From the repository root, create the environment with:

```sh
conda env create --file environment.yml
```

Then activate it:

```sh
conda activate agentic-foresight
```

Check installed dependency consistency with:

```sh
python -m pip check
```

## API keys

Store your provider keys in `keys.json` at the repository root. The current
OpenAI tasks require `OPENAI_API_KEY`. Fill in `GEMINI_API_KEY` when using a Gemini
model. Additional providers can be added using their environment variable names.

```json
{
  "OPENAI_API_KEY": "",
  "GEMINI_API_KEY": ""
}
```

At startup, the runner calls `load_keys()` from `src/scripts/api_keys.py` once to
read this file and set each nonempty entry as an environment variable for LiteLLM.
Values in the file override existing environment variables with the same name.
Empty entries are skipped. You can run the pipeline directly
after filling in the file, without a separate `export` command.

`keys.json` is excluded by `.gitignore`. Create it locally when using a fresh clone.
