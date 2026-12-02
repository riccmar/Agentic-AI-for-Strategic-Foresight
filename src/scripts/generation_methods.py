import json
from pathlib import Path

from listing.method import run_listing
from futures_wheel.method import run_futures_wheel
from scripts.usage_monitor import UsageMonitor


PROJECT_DIR = Path(__file__).resolve().parents[2]
RUNS_DIR = PROJECT_DIR / 'data/runs/generation'

METHODS = ('listing', 'futures_wheel')
REQUIRED_FIELDS = {'method', 'domain', 'stakeholder_set', 'quadrant_ids', 'model', 'reasoning_effort', 'n_runs'}


def validate_task(task):
    models_path = PROJECT_DIR/'data/models.json'
    with open(models_path, encoding='utf-8') as f:
        models = json.load(f)

    missing_fields = REQUIRED_FIELDS - task.keys()
    if missing_fields:
        raise ValueError(f'Missing fields {sorted(missing_fields)}.')

    if task['method'] not in METHODS:
        raise ValueError(f'Invalid generation method {task["method"]!r}. Choose one of {METHODS}.')

    if type(task['n_runs']) is not int or task['n_runs'] < 1:
        raise ValueError('n_runs must be a positive integer.')

    quadrant_ids = task['quadrant_ids']
    if (
        not isinstance(quadrant_ids, list) or not quadrant_ids
        or any(type(q) is not int or q not in (1, 2, 3, 4) for q in quadrant_ids)
        or len(set(quadrant_ids)) != len(quadrant_ids)
    ):
        raise ValueError('quadrant_ids must be a nonempty list of distinct integers from 1 to 4.')

    model = task['model']
    if not isinstance(model, str) or model not in models:
        raise ValueError(f'Model {model!r} is not defined in data/models.json.')
    model_config = models[model]

    reasoning_effort = task['reasoning_effort']
    if reasoning_effort not in model_config['effort']:
        raise ValueError(
            f'reasoning_effort {reasoning_effort!r} is not supported by {model}. '
            f'Choose one of {model_config["effort"]}.'
        )

    temperature = task.get('temperature')
    if temperature is not None:
        if type(temperature) not in (int, float) or not 0 <= temperature <= 2:
            raise ValueError('temperature must be a number between 0 and 2, or None.')
        if model_config['temperature'] != 'enabled':
            raise ValueError(f'{model} does not support temperature. Omit it or set it to None.')
        if model.startswith('gpt-6') and reasoning_effort != 'none':
            raise ValueError(f'{model} supports temperature only with reasoning_effort="none".')


def get_runs_dir(method):
    return RUNS_DIR / method


def save_responses(result, savename):
    runs_dir = get_runs_dir(result['method'])
    if result.get('status') == 'incomplete':
        runs_dir = runs_dir / 'incomplete'
    elif result.get('status') == 'failed':
        runs_dir = runs_dir / 'failures'
    runs_dir.mkdir(parents=True, exist_ok=True)
    output_path = runs_dir / f'{savename}.json'

    # Replace the target only after its JSON has been written successfully.
    temporary_path = output_path.with_suffix('.json.tmp')
    temporary_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
    temporary_path.replace(output_path)

    # Retain the last checkpoint until the completed wheel is safely written
    if result['method'] == 'futures_wheel' and result.get('status') == 'complete':
        (runs_dir / 'incomplete' / output_path.name).unlink(missing_ok=True)

    print(f'    Saved /{output_path.relative_to(PROJECT_DIR).as_posix()}')


def run_generation(taskname, task, factors, savename):
    method = task['method']
    model = task['model']
    reasoning_effort = task['reasoning_effort']
    temperature = task.get('temperature')
    print(f"  Running '{method}' method")

    metadata = {
        'task': taskname,
        'method': method,
        'domain': factors['domain'],
        'quadrant_id': factors['quadrant_id'],
        'scenario_name': factors['scenario_name'],
        'scenario': factors['scenario'],
        'endpoint_values': factors['endpoint_values'],
        'stakeholder_set': task['stakeholder_set'],
        'structure': 'Ensemble',
        'model': {
            'name': model,
            'reasoning_effort': reasoning_effort,
            'temperature': temperature,
        },
    }

    usage_monitor = UsageMonitor('generation', taskname, savename, model, factors['stakeholders'])
    usage_monitor.context['method'] = method
    usage_monitor.context['domain'] = factors['domain']
    usage_monitor.context['quadrant_id'] = factors['quadrant_id']

    def save_progress(generated):
        result = {
            **metadata, **generated,
            'agents': {
                stakeholder_id: {
                    **response,
                    'usage': usage_monitor.summary(stakeholder_id),
                }
                for stakeholder_id, response in generated['agents'].items()
            },
            'usage': usage_monitor.summary(),
        }
        if 'moderator' in generated:
            result['moderator'] = {**generated['moderator'], 'usage': usage_monitor.summary('moderator')}
        save_responses(result, savename)
        return result

    try:
        if method == 'listing':
            generated = run_listing(
                factors, model, reasoning_effort, temperature, usage_monitor,
                on_failed=save_progress,
            )
        elif method == 'futures_wheel':
            generated = run_futures_wheel(
                factors, model, reasoning_effort, temperature, usage_monitor,
                on_round_completed=save_progress,
                on_round_failed=save_progress,
            )
        else:
            raise NotImplementedError(f'Generation method {method!r} is not implemented.')
    finally:
        usage_monitor.wait_for_callbacks()
        usage_monitor.print_summary()

    # Refresh final usage in case a callback arrived during the final wait.
    return save_progress(generated)
