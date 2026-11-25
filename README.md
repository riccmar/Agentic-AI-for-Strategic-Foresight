# Agentic-AI-for-Strategic-Foresight

Master's thesis project on agentic AI for Strategic Foresight. 
Independent Plurals agents explore the possible systemic consequences of a fixed 
scenario from different stakeholder perspectives. All agents receive the same 
narrative for a given quadrant, so both foresight methods can be applied to the 
same hypothetical future.

## Pipeline overview

```mermaid
---
config:
    markdownAutoWrap: false
---
flowchart LR
    Domains("`**Domains**
    • AI and work
    • Data centers and local communities`")
    Stakeholders("`**Stakeholders**
    • Roles relevant to the domain`")
    Agents("`**🤖 Plurals Agents**
    • 1 per stakeholder
    • Independent`")
    Drivers("`**Key Drivers**
    • 2 per domain`")
    Matrix("`**2×2 Matrix**
    • 4 scenarios per domain`")
    Run("`**Consequence generation**
    • Agents + one shared scenario`")
    Listing("`**Listing**
    • 1 round`")
    Wheel("`**Futures Wheel**
    • 3 rounds`")
    RAG("`**RAG (To be implemented)**
    • Domain data`")

    Domains --> Stakeholders --> Agents --> Run
    Domains --> Drivers --> Matrix -->|Selected quadrant| Run
    Run --> Listing
    Run --> Wheel
    RAG -.-> Run

    classDef default stroke:#737373,stroke-width:1.5px
    style RAG stroke-dasharray:5 5
```

## Domains, scenarios, and stakeholders

Each domain in [domains.json](data/domains.json) has a guiding question, a 20-year
time horizon, and two key drivers. The low and high endpoints of the drivers define
four quadrants, using 2x2 matrix. Each quadrant has one scenario, defined in advance
and reused across stakeholders, methods, and repetitions.

| Quadrant ID | First driver | Second driver |
| ----------- | ------------ | ------------- |
| 1           | low          | low           |
| 2           | low          | high          |
| 3           | high         | low           |
| 4           | high         | high          |

The `keydrivers` field describes the drivers and their endpoints. Each entry in
`scenarios` records its `quadrant-id`, `endpoint-values`, `name`, and `scenario`
narrative. The prompts use the domain's `guiding_question` and the selected narrative.

[stakeholder_sets.json](data/stakeholder_sets.json) defines the agent personas.
Each full set contains stakeholder roles relevant to its domain. Each test set contains one role.
Each role’s `impact_score` is a fixed qualitative estimate from 1 to 5 of how many
people in that role are affected within the domain.

| Domain key                          | Full stakeholder set   | Test set                  |
| ----------------------------------- | ---------------------- | ------------------------- |
| `Artificial intelligence on work`   | `ai_impacts`           | `ai_impacts_small`        |
| `Data centers on local communities` | `local_communities`    | `local_communities_small` |

## Consequence methods

- **Listing** (`listing`) takes one round. Each stakeholder directly lists possible
  systemic consequences of the scenario and one significant impact per consequence.
- **Futures Wheel** (`futures_wheel`) takes three rounds. Each stakeholder identifies
  first-order implications, follows those to second-order implications, then derives
  systemic consequences and their significant impacts. Each round uses fresh agents
  with the same personas. Later rounds receive the shared scenario and only that
  stakeholder's own prior causal paths. The result is a nested tree.

Both methods use the same definition of a systemic consequence and ask agents to
express consequences and impacts in the present tense. The outputs describe
hypothetical possibilities.

## How to use

With the [environment active](#environment-setup) and [API keys configured](#api-keys),
edit `TASKS` in [run_consequence_generation.py](src/scripts/run_consequence_generation.py).
For example, this task runs Listing twice for quadrant 1 and twice for quadrant 3.

```python
TASKS = {
    'ai_listing': {
        'method': 'listing',
        'domain': 'Artificial intelligence on work',
        'stakeholder_set': 'ai_impacts',
        'quadrant_ids': [1, 3],
        'model': 'gpt-6-luna',
        'reasoning_effort': 'none',
        'temperature': 1.0,
        'n_runs': 2,
    },
}
```

- `quadrant_ids` is a nonempty list of distinct integers from 1 to 4. The runner
  processes them in the given order. Use `[1]` for a single quadrant.
- `n_runs` is a positive integer giving the number of repetitions **per quadrant**.
- The runner validates `model` and `reasoning_effort` against [models.json](data/models.json).
  All fields shown above are required except `temperature`. Omit it or set it to
  `None` to use the model default. The currently configured models that support
  an explicit temperature accept values from 0 to 2 with `reasoning_effort='none'`.

From the repository's `src/` directory, run the configured tasks with

```sh
python -m scripts.run_consequence_generation
```

## Results and diagnostics

Each completed quadrant and repetition produces one JSON file containing all
stakeholders' responses. The example above produces four files on a successful run.
The output path follows this pattern.

```text
data/runs/generation/<method>/<task_name>_quadrant<id>_run<number>_<timestamp>.json
```

Each file records the domain, quadrant ID, scenario name, narrative, and endpoint
values once for the run, alongside the stakeholder set, model settings, individual
agent results, and usage totals.

Both methods save response-validation diagnostics in their `failures/` directory.
The Futures Wheel saves the latest validated round in `incomplete/` after rounds
one and two, and removes that checkpoint once the completed wheel is saved.

## Repository structure

```text
Agentic-AI-for-Strategic-Foresight/
├── data/
│   ├── domains.json             # Domain framing, key drivers, and four scenarios per domain
│   ├── stakeholder_sets.json    # Stakeholder personas and test subsets
│   ├── models.json              # Models and allowed parameters
│   └── runs/
│       ├── generation/
│       │   ├── listing/         # Completed lists and validation diagnostics
│       │   └── futures_wheel/   # Completed wheels, checkpoints, and validation diagnostics
│       └── usage.jsonl          # Request usage and estimated costs
├── src/
│   ├── listing/
│   │   ├── method.py            # Direct consequence generation and JSONL validation
│   │   └── prompts.json         # Listing task, output format, and scenario input
│   ├── futures_wheel/
│   │   ├── method.py            # Three-round generation and response validation
│   │   └── prompts.json         # Task, format, and input for each round
│   └── scripts/
│       ├── run_consequence_generation.py  # Task configuration and runner
│       ├── generation_methods.py          # Task validation, dispatch, and result saving
│       ├── utils.py                       # Domain loading, scenario selection, and prompts
│       ├── usage_monitor.py               # Token usage and estimated costs
│       └── api_keys.py                    # Local API key loader
├── old/                         # Local Git-ignored archive of earlier code and data
├── .gitignore
├── keys.json                    # Local API keys, ignored by Git
├── environment.yml              # Conda environment definition
├── requirements.txt             # External Python dependencies
└── README.md
```

## Environment setup

`environment.yml` defines the `agentic-foresight` Conda environment with Python 3.13
and installs the packages listed in `requirements.txt` using pip.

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

Store provider keys in `keys.json` at the repository root, using their environment
variable names. For example:

```json
{
  "OPENAI_API_KEY": ""
}
```

The runner calls `load_keys()` from `src/scripts/api_keys.py` once at startup.
It sets every nonempty entry as an environment variable for LiteLLM, overriding
existing values with the same name. Empty entries are skipped. Additional provider
keys can be added when configuring a corresponding model in `data/models.json`.

`keys.json` is excluded by `.gitignore`. Create it locally when using a fresh clone.
