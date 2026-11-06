# Agentic-AI-for-Strategic-Foresight

Master's thesis project on agentic AI for strategic foresight.

The current implementation creates stakeholder agents with Plurals and supports
independent consequence brainstorming and the three-round Futures Wheel.


## Repository structure

```text
Agentic-AI-for-Strategic-Foresight/
├── data/
│   ├── scenarios.json            # Scenario identifiers and descriptions
│   ├── stakeholder_sets.json     # Stakeholder-set definitions for each scenario
│   └── runs/
│       ├── generation/           # Generation results grouped by method
│       │   ├── brainstorming/    # Direct consequence brainstorming results
│       │   └── futures_wheel/    # Completed wheels; round snapshots in incomplete/
│       └── usage.jsonl           # Request usage and cost log, created during runs
├── src/
│   ├── brainstorming/
│   │   ├── __init__.py           # Brainstorming package
│   │   ├── method.py             # Independent consequence generation and response parsing
│   │   └── prompts.json          # Brainstorming task, format, and input prompts
│   ├── futures_wheel/
│   │   ├── __init__.py           # Futures Wheel package
│   │   ├── method.py             # Three-round generation and JSONL validation
│   │   └── prompts.json          # Task, format, and input prompts for each round
│   └── scripts/
│       ├── __init__.py           # Shared scripts package
│       ├── run_generation.py     # Defines generation tasks and runs the generation method
│       ├── generation_methods.py # Selects the method, monitors usage, and saves results
│       ├── usage_monitor.py      # Shared token usage and estimated cost monitor
│       ├── api_keys.py           # Shared API key loader
│       └── utils.py              # Shared factor and prompt loaders
│
├── .gitignore
├── keys.json         # Local API keys, ignored by Git
├── environment.yml   # Conda environment definition
├── requirements.txt  # External Python dependencies
└── README.md
```


## How to use

### Generation tasks

With the environment active and `keys.json` configured, edit `GENERATION_TASKS` in
`src/scripts/run_generation.py` to select the task to execute. Each task is defined by: a method name, a scenario identifier, a stakeholder set identifier, a model name, a temperature value, and the number of runs to perform.

Run as a module from `src/`:

```sh
conada activate agentic-foresight
python -m scripts.run_generation
```

Set `repeat=False` to skip runs that already have a result for the same task. Set `repeat=True` to execute them again.

Results are saved in `data/runs/generation/<method>/` as
`<task_name>_run<number>_<timestamp>.json`, including configuration, prompts,
per-agent outputs, token usage, and estimated costs.

The following methods are currently implemented:
- **`brainstorming`**: independent stakeholders generate lists of systemic
  consequences and significant impacts in one round.
- **`futures_wheel`**: three rounds generate first-order implications, second-order
  implications, then systemic consequences and significant impacts. Each round uses
  fresh agents with the same personas and only their own previous causal paths.
  Results form a nested tree, with child IDs restarting from 1 under each parent.

Both methods request systemic consequences and significant impacts without a
negative-only restriction, using the same systemic definition and present-certainty
wording. Consequences remain hypothetical and are not classified as risks or benefits.

Futures Wheel snapshots are saved after validated rounds 1 and 2 in
`futures_wheel/incomplete/`, with `status='incomplete'` and `completed_round`.
After round 3, the completed result has `status='complete'` and `completed_round=3`,
and its snapshot is removed. A failed round preserves the last validated snapshot.
Reruns start fresh; incomplete snapshots do not trigger the completed-run skip check.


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

Store your provider keys in `keys.json` at the repository root. The OpenAI models require an `OPENAI_API_KEY`, and the Gemini models require a `GEMINI_API_KEY`. Additional providers can be added using their environment variable names.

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
