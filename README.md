# Agentic-AI-for-Strategic-Foresight

Thesis project of Agentic AI for Strategic Foresight.

## Repository structure

```text
Agentic-AI-for-Strategic-Foresight/
├── config/
│   ├── scenarios.json            # Scenario identifiers and descriptions
│   └── stakeholder_sets.json      # Stakeholder-set definitions for each scenario
├── src/
│   └── scripts/
│       ├── setup_tasks.ipynb     # Task configuration notebook
│       ├── generation_tasks.csv  # Generation tasks exported by the notebook
│       ├── 01_generation.py      # Generation runner placeholder
│       ├── 02_scoring.py         # Scoring runner placeholder
│       └── 03_deduplication.py   # Deduplication runner placeholder
├── .gitignore
├── environment.yml   # Conda environment definition
├── requirements.txt  # External Python dependencies
└── README.md
```

Run the notebook with `src/scripts/` as the working directory. \
Each nonempty phase produces its own `<phase>_tasks.csv` there.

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
