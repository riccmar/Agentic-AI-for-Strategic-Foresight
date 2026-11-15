
from datetime import datetime

from scripts.api_keys import load_keys
from scripts.generation_methods import get_runs_dir, run_generation, validate_task


METHOD = '2x2matrix'

TASKS = {
    'task1': {
        'topic': 'Artificial intelligence on work',
        'stakeholder_set': 'ai_impacts_small',
        'model': 'gpt-6-luna',
        'reasoning_effort': 'none',
        'temperature': 1.0,
        'n_runs': 1,
        'repeat': True
    }
}


def main():
    load_keys()
    execution_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    for task_name, task in TASKS.items():
        print(f'--- Task: {task_name} ---')

        try:
            validate_task({**task, 'method': METHOD})

            runs_dir = get_runs_dir(METHOD)

            for i in range(task['n_runs']):
                print(f'Executing run {i + 1} of {task["n_runs"]}')

                savename = f'{task_name}_run{i + 1}_{execution_timestamp}'.replace('/', '-')

                existing_run = any(runs_dir.glob(f'{task_name}_run{i + 1}_*.json'))
                if existing_run and not task.get('repeat', False):
                    print(f'Skipping completed run {task_name}_run{i + 1}')
                    continue

                run_generation(
                    task_name,
                    METHOD,
                    task['topic'], task['stakeholder_set'],
                    savename,
                    task['model'], task['reasoning_effort'], task.get('temperature'),
                )

        except Exception as error:
            print(f'Task {task_name} failed: {error}')

        print()


if __name__ == '__main__':
    main()
