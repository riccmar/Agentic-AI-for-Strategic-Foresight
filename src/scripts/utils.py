import json
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[2]


def load_factors(scenario, stakeholder_set):
    with open(PROJECT_DIR / 'data/scenarios.json', encoding='utf-8') as f:
        scenarios = json.load(f)
    with open(PROJECT_DIR / 'data/stakeholder_sets.json', encoding='utf-8') as f:
        stakeholder_sets = json.load(f)

    stakeholders = stakeholder_sets[stakeholder_set]
    if not stakeholders:
        raise ValueError(f'Stakeholder set {stakeholder_set} is empty.')

    return {
        'scenario': scenarios[scenario],
        'stakeholders': stakeholders,
    }


def load_prompts(filename):
    with open(PROJECT_DIR / 'src/prompts' / filename, encoding='utf-8') as f:
        prompts = json.load(f)
    return {name: ' '.join(parts) for name, parts in prompts.items()}


def parse_risks(response):
    """Parse the shared JSONL format for systemic risks and significant impacts."""
    risks = []
    expected_fields = {'risk-id', 'systemic-risk', 'significant-impact'}
    for line_number, line in enumerate(response.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            risk = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f'Line {line_number} is not valid JSON: {error.msg}.') from error

        if not isinstance(risk, dict) or set(risk) != expected_fields:
            raise ValueError(
                f'Line {line_number} must contain only risk-id, systemic-risk, and significant-impact.'
            )
        if type(risk['risk-id']) is not int or risk['risk-id'] != len(risks) + 1:
            raise ValueError(f'Line {line_number} must have integer risk-id {len(risks) + 1}.')
        for field in ('systemic-risk', 'significant-impact'):
            if not isinstance(risk[field], str) or not risk[field].strip():
                raise ValueError(f'Line {line_number} must have a nonempty {field} string.')

        risks.append(risk)

    if not risks:
        raise ValueError('The response contains no risks.')

    return risks
