# Agentic-AI-for-Strategic-Foresight

Master's thesis project on agentic AI for strategic foresight, using Plurals to
represent stakeholders as independent agents.

The pipeline has two stages:

1. **Scenario generation:** each stakeholder uses a 2×2 matrix to create four
   alternative futures over a 20-year horizon.
2. **Consequence generation:** each stakeholder uses a three-round Futures Wheel
   or directly lists consequences for an original or previously generated scenario.

The stages run separately. Consequence generation on an original scenario can run
without the first stage. Agents do not exchange outputs or use a moderator.
Generated futures and consequences are hypothetical possibilities, not predictions.


## Domains and stakeholders

`data/domains.json` defines the two domains, their framing fields, original scenarios,
and fixed matrix drivers. `data/stakeholder_sets.json` defines stakeholder personas.

| Domain key                          | Full stakeholder set   | Agents |
| ----------------------------------- | ---------------------- | ------ |
| `Artificial intelligence on work`   | `ai_impacts_v1`        | 9      |
| `Data centers on local communities` | `local_communities_v1` | 9      |

Both domains have an original scenario and two fixed matrix drivers. Candidate drivers 
and their scores are listed in `data/candidate_drivers.json`. Matrix generation reads 
the selected drivers from `data/domains.json`.

Each domain includes `guiding_question`, `time_horizon`, `intended_user`, and
`geographic_scope`. The matrix prompt uses the guiding question and time horizon
from the selected domain. Both domains currently use `20 years` and leave the
intended user and geographic scope unset.


## Repository structure

```text
Agentic-AI-for-Strategic-Foresight/
├── data/
│   ├── domains.json             # Domain framing, original scenarios, and fixed matrix drivers
│   ├── stakeholder_sets.json    # Stakeholder personas and test subsets
│   ├── candidate_drivers.json   # Other candidate drivers preserved for future use
│   ├── models.json              # Model names and allowed generation parameters
│   └── runs/
│       ├── generation/
│       │   ├── 2x2matrix/       # Scenario results; validation diagnostics in failures/
│       │   ├── listing/         # Direct consequence lists; diagnostics in failures/
│       │   ├── futures_wheel/   # Completed wheels, incomplete/ checkpoints, failures/
│       │   └── old/             # Archived earlier outputs
│       └── usage.jsonl          # Request usage and estimated costs, created during runs
├── src/
│   ├── matrix2x2/
│   │   ├── method.py            # Quadrant construction, scenario generation, and parsing
│   │   └── prompt.json          # Matrix task, scenario template, and output format
│   ├── listing/
│   │   ├── method.py            # Direct consequence generation and JSONL validation
│   │   └── prompts.json         # Listing task, output format, and scenario input
│   ├── futures_wheel/
│   │   ├── method.py            # Three-round consequence generation and validation
│   │   └── prompts.json         # Task, format, and input prompts for each round
│   └── scripts/
│       ├── 01_run_scenario_generation.py    # Stage 1 tasks and runner
│       ├── 02_run_consequence_generation.py # Stage 2 tasks and scenario selection
│       ├── generation_methods.py           # Validation, dispatch, and result saving
│       ├── utils.py                        # Factor, driver, prompt, and scenario loaders
│       ├── usage_monitor.py                # Token usage and estimated cost monitoring
│       └── api_keys.py                     # Local API key loader
├── .gitignore
├── keys.json                    # Local API keys, ignored by Git
├── environment.yml              # Conda environment definition
├── requirements.txt             # External Python dependencies
└── README.md
```


## How to use

With the environment active and `keys.json` configured, edit `TASKS` in the relevant
runner. Required fields for every task are: `domain`, `stakeholder_set`, `model`,
`reasoning_effort`, `temperature`, and `n_runs`.

Model parameters are validated before generation. Omit `temperature` or set it to
`None` when unsupported; currently, temperature-enabled models require
`reasoning_effort='none'` to use it.

### Stage 1: scenario generation

Edit `src/scripts/01_run_scenario_generation.py`. Its fixed `METHOD` is `2x2matrix`.

The selected domain must define exactly two `keydrivers` in X, Y order. Each driver
needs `low` and `high` endpoints containing a label and description. All agents use
the same drivers and endpoint combinations:

| Quadrant ID | X endpoint | Y endpoint |
| ----------- | ---------- | ---------- |
| 1           | low        | low        |
| 2           | low        | high       |
| 3           | high       | low        |
| 4           | high       | high       |

Each agent returns four JSONL objects with the fields `quadrant-id`, `name`, and
`scenario`. A full nine-agent run produces 36 stakeholder-specific scenarios.

**Scenario template.** Give each quadrant a short name and write its narrative as one
string with three present-tense paragraphs. Open with one sentence locating the future
at the time horizon and naming a defining feature. Describe how the two fixed driver
values together shape what people or organizations do. Close with plausible benefits
and harms, who experiences them, and why.

From the repository's `src/` directory, run:

```sh
python -m scripts.01_run_scenario_generation
```

### Stage 2: consequence generation

Edit `src/scripts/02_run_consequence_generation.py`. In addition to the common
fields, each task sets `method` to `listing` or `futures_wheel` and chooses a
`scenario_mode`:

- **`original`:** every agent receives the same original `scenario` from the domain
  definition. No matrix result is needed.
- **`generated`:** set `scenario_run` to a completed matrix result filename relative
  to `data/runs/generation/2x2matrix/`, and `quadrant_ids` to a nonempty list of
  distinct integers from 1 to 4.

Generated mode requires a matching `domain`, stakeholder set, and exact stakeholder
IDs. Each selected quadrant uses **each stakeholder's own narrative** from the
matrix run. Selecting all four produces four consequence sets per repetition.
Agents are recreated with the same personas, while the saved scenarios provide
continuity between stages.

The consequence methods are:

- **`listing`:** one round directly generates systemic consequences and significant
  impacts.
- **`futures_wheel`:** three rounds generate first-order implications, second-order
  implications, then systemic consequences and significant impacts. Each round
  uses fresh agents with the same personas. Later rounds receive the input scenario
  and only that stakeholder's own prior causal paths. Results form a nested tree,
  with child IDs restarting from 1 under each parent.

Both methods use the same systemic-consequence definition and present-certainty
wording for the consequence and impact fields, without a negative-only restriction.
The outputs remain hypothetical and are not classified as risks or benefits.

From the repository's `src/` directory, run:

```sh
python -m scripts.02_run_consequence_generation
```

## Results and diagnostics

Results are saved in `data/runs/generation/<method>/`:

| Run | Filename |
| --- | --- |
| Scenario generation | `<task_name>_run<number>_<timestamp>.json` |
| Original-scenario consequences | `<task_name>_original_run<number>_<timestamp>.json` |
| Generated-scenario consequences | `<task_name>_quadrant<id>_run<number>_<timestamp>.json` |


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

Each runner calls `load_keys()` from `src/scripts/api_keys.py` once at startup.
It sets every nonempty entry as an environment variable for LiteLLM, overriding
existing values with the same name. Empty entries are skipped. Additional provider
keys can be added when configuring a corresponding model in `data/models.json`.

`keys.json` is excluded by `.gitignore`. Create it locally when using a fresh clone.
