from datetime import datetime

from scripts.api_keys import load_keys
from scripts.generation_methods import run_generation, validate_task
from scripts.utils import prepare_scenario_inputs

TASKS = {
    'task1': {
        'method': 'futures_wheel',
        'topic': 'Artificial intelligence on work',
        'stakeholder_set': 'ai_impacts_v1',
        'scenario_mode': 'original',
        'model': 'gpt-6-luna',
        'reasoning_effort': 'none',
        'temperature': 1.0,
        'n_runs': 1
    },

    'task2': {
        'method': 'brainstorming',
        'topic': 'Artificial intelligence on work',
        'stakeholder_set': 'ai_impacts_small',
        'scenario_mode': 'generated',
        'scenario_run': 'task1_run1_20261115_184135.json',
        'quadrant_ids': [1, 2, 3, 4],  # Use [2] for only quadrant 2.
        'model': 'gpt-6-luna',
        'reasoning_effort': 'none',
        'temperature': 1.0,
        'n_runs': 1
    },
}


def main():
    load_keys()
    execution_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    for task_name, task in TASKS.items():
        print(f'--- Task: {task_name} ---')

        try:
            validate_task(task, allowed_methods=('brainstorming', 'futures_wheel'))
            
            quadrant_ids = [None] if task['scenario_mode'] == 'original' else task['quadrant_ids']
            for quadrant_id in quadrant_ids:
                label = 'original' if quadrant_id is None else f'quadrant{quadrant_id}'

                try:
                    factors, scenario_context = prepare_scenario_inputs(task, quadrant_id)

                    for i in range(task['n_runs']):
                        print(f'Executing {label}, run {i + 1} of {task["n_runs"]}')
                        savename = f'{task_name}_{label}_run{i + 1}_{execution_timestamp}'.replace('/', '-')

                        run_generation(
                            task_name,
                            task['method'],
                            task['topic'], task['stakeholder_set'],
                            savename,
                            task['model'], task['reasoning_effort'], task.get('temperature'),
                            factors=factors,
                            scenario_context=scenario_context,
                        )
                except Exception as error:
                    print(f'Task {task_name}, {label} failed:\n{error}')

        except Exception as error:
            print(f'Task {task_name} failed:\n{error}')

        print()


if __name__ == '__main__':
    main()
