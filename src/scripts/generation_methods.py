import json
from pathlib import Path

from brainstorming.method import run_brainstorming
from futures_wheel.method import run_futures_wheel
from matrix2x2.method import run_2x2matrix
from scripts.usage_monitor import UsageMonitor
from scripts.utils import load_factors


PROJECT_DIR = Path(__file__).resolve().parents[2]
RUNS_DIR = PROJECT_DIR / 'data/runs/generation'

METHODS = ('brainstorming', 'futures_wheel', '2x2matrix')
REQUIRED_FIELDS = {'method', 'topic', 'stakeholder_set', 'model', 'reasoning_effort', 'n_runs'}


def validate_task(task, allowed_methods=METHODS):
    models_path = PROJECT_DIR/'data/models.json'
    with open(models_path, encoding='utf-8') as f:
        models = json.load(f)

    missing_fields = REQUIRED_FIELDS - task.keys()
    if missing_fields:
        raise ValueError(f'Missing fields {sorted(missing_fields)}.')

    if task['method'] not in allowed_methods:
        raise ValueError(f'Invalid generation method {task["method"]!r}. Choose one of {allowed_methods}.')

    if type(task['n_runs']) is not int or task['n_runs'] < 1:
        raise ValueError('n_runs must be a positive integer.')

    if task['method'] in ('brainstorming', 'futures_wheel'):
        if task.get('scenario_mode') not in ('original', 'generated'):
            raise ValueError('scenario_mode must be original or generated.')
        if task['scenario_mode'] == 'generated':
            quadrant_ids = task.get('quadrant_ids')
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

    print(f'Saved /{output_path.relative_to(PROJECT_DIR).as_posix()}')


def run_generation(taskname, method, topic, stakeholder_set, savename, model, reasoning_effort, temperature=None, factors=None, scenario_context=None):
    # factors are scenario, stakeholder set and key drivers (if applicable)
    if factors is None:
        factors = load_factors(topic, stakeholder_set, method)
    
    print(f"Running {method} with {len(factors['stakeholders'])} stakeholder agents")

    metadata = {
        'task': taskname,
        'method': method,
        'topic': factors['topic'],
        'stakeholder_set': stakeholder_set,
        'structure': 'Ensemble',
        'model': {
            'name': model,
            'reasoning_effort': reasoning_effort,
            'temperature': temperature,
        },
    }
    if scenario_context is not None:
        metadata.update(scenario_context)

    usage_monitor = UsageMonitor('generation', taskname, savename, model, factors['stakeholders'])
    usage_monitor.context['method'] = method
    usage_monitor.context['topic'] = factors['topic']
    if scenario_context is not None:
        usage_monitor.context.update(scenario_context)

    def save_progress(generated):
        result = {
            **metadata, **generated,
            'agents': {
                stakeholder_id: {
                    **response,
                    **({'scenario': factors['scenarios'][stakeholder_id]} if 'scenarios' in factors else {}),
                    'usage': usage_monitor.summary(stakeholder_id),
                }
                for stakeholder_id, response in generated['agents'].items()
            },
            'usage': usage_monitor.summary(),
        }
        save_responses(result, savename)
        return result

    try:
        if method == 'brainstorming':
            generated = run_brainstorming(
                factors, model, reasoning_effort, temperature, usage_monitor,
                on_failed=save_progress,
            )
        elif method == 'futures_wheel':
            generated = run_futures_wheel(
                factors, model, reasoning_effort, temperature, usage_monitor,
                on_round_completed=save_progress,
                on_round_failed=save_progress,
            )
        elif method == '2x2matrix':
            generated = run_2x2matrix(
                factors, model, reasoning_effort, temperature, usage_monitor,
                on_failed=save_progress,
            )
        else:
            raise NotImplementedError(f'Generation method {method!r} is not implemented.')
    finally:
        usage_monitor.wait_for_callbacks()
        usage_monitor.print_summary()

    # Refresh final usage in case a callback arrived during the final wait.
    return save_progress(generated)
