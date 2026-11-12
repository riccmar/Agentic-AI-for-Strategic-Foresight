import json
from pathlib import Path

from brainstorming.method import run_brainstorming
from futures_wheel.method import run_futures_wheel
from matrix2x2.method import run_2x2matrix
from scripts.usage_monitor import UsageMonitor
from scripts.utils import load_factors, load_keydrivers


PROJECT_DIR = Path(__file__).resolve().parents[2]
RUNS_DIR = PROJECT_DIR / 'data/runs/generation'

METHODS = ('brainstorming', 'futures_wheel', '2x2matrix')
REQUIRED_FIELDS = {'method', 'scenario', 'stakeholder_set', 'model', 'reasoning_effort', 'n_runs'}


def validate_task(task_name, task):
    models_path = PROJECT_DIR/'data/models.json'
    with open(models_path, encoding='utf-8') as f:
        models = json.load(f)

    missing_fields = REQUIRED_FIELDS - task.keys()
    if missing_fields:
        return f'{task_name}: missing fields {sorted(missing_fields)}.'

    if task['method'] not in METHODS:
        return f'{task_name}: unknown generation method {task["method"]!r}. Choose one of {METHODS}.'

    if task['method'] == '2x2matrix':
        try:
            load_keydrivers(task['scenario'], task.get('keydrivers'))
        except (ValueError, OSError) as error:
            return f'{task_name}: {error}'
    elif 'keydrivers' in task:
        return f'{task_name}: keydrivers is only supported by the 2x2matrix method.'

    model = task['model']
    if not isinstance(model, str) or model not in models:
        return f'{task_name}: model {model!r} is not defined in data/models.json.'
    model_config = models[model]

    reasoning_effort = task['reasoning_effort']
    if reasoning_effort not in model_config['effort']:
        return (
            f'{task_name}: reasoning_effort {reasoning_effort!r} is not supported by {model}. '
            f'Choose one of {model_config["effort"]}.'
        )

    temperature = task.get('temperature')
    if temperature is not None:
        if type(temperature) not in (int, float) or not 0 <= temperature <= 2:
            return f'{task_name}: temperature must be a number between 0 and 2, or None.'
        if model_config['temperature'] != 'enabled':
            return f'{task_name}: {model} does not support temperature. Omit it or set it to None.'
        if model.startswith('gpt-6') and reasoning_effort != 'none':
            return f'{task_name}: {model} supports temperature only with reasoning_effort="none".'

    return None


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


def run_generation(taskname, method, scenario, stakeholder_set, savename, model, reasoning_effort, temperature=None, keydrivers=None):
    if method not in METHODS:
        raise NotImplementedError(f'Generation method {method!r} is not implemented.')

    factors = load_factors(scenario, stakeholder_set) # factors are scenario and stakeholder set
    if method == '2x2matrix':
        factors['keydrivers'] = load_keydrivers(scenario, keydrivers)
    elif keydrivers is not None:
        raise ValueError('keydrivers is only supported by the 2x2matrix method.')
    
    print(f"Running {method} with {len(factors['stakeholders'])} stakeholder agents")

    metadata = {
        'task': taskname,
        'method': method,
        'scenario': factors['scenario_name'],
        'stakeholder_set': stakeholder_set,
        'structure': 'Ensemble',
        'model': {
            'name': model,
            'reasoning_effort': reasoning_effort,
            'temperature': temperature,
        },
    }

    usage_monitor = UsageMonitor('generation', taskname, savename, model, factors['stakeholders'])
    usage_monitor.context['method'] = method
    usage_monitor.context['scenario'] = factors['scenario_name']

    def save_progress(generated):
        result = {
            **metadata, **generated,
            'agents': {
                stakeholder_id: {**response, 'usage': usage_monitor.summary(stakeholder_id)}
                for stakeholder_id, response in generated['agents'].items()
            },
            'usage': usage_monitor.summary(),
        }
        save_responses(result, savename)
        return result

    try:
        if method == 'brainstorming':
            generated = run_brainstorming(factors, model, reasoning_effort, temperature, usage_monitor)
        elif method == 'futures_wheel':
            generated = run_futures_wheel(
                factors, model, reasoning_effort, temperature, usage_monitor,
                on_round_completed=save_progress,
                on_round_failed=save_progress,
            )
        else:
            generated = run_2x2matrix(
                factors, model, reasoning_effort, temperature, usage_monitor,
                on_failed=save_progress,
            )
    finally:
        usage_monitor.wait_for_callbacks()
        usage_monitor.print_summary()

    # Refresh final usage in case a callback arrived during the final wait.
    return save_progress(generated)
