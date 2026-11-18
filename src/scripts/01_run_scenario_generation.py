
from datetime import datetime

from scripts.api_keys import load_keys
from scripts.generation_methods import run_generation, validate_task


METHOD = '2x2matrix'

TASKS = {
    'task1': {
        'domain': 'Artificial intelligence on work',
        'stakeholder_set': 'ai_impacts_small',
        'model': 'gpt-6-luna',
        'reasoning_effort': 'none',
        'temperature': 1.0,
        'n_runs': 1
    },

    'task2': {
        'domain': 'Data centers on local communities',
        'stakeholder_set': 'local_communities_small',
        'model': 'gpt-6-luna',
        'reasoning_effort': 'none',
        'temperature': 1.0,
        'n_runs': 1
    }
}


def main():
    load_keys()
    execution_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    for task_name, task in TASKS.items():
        print(f'--- Task: {task_name} ---')

        try:
            validate_task({**task, 'method': METHOD}, allowed_methods=('2x2matrix',))

            for i in range(task['n_runs']):
                print(f'Executing run {i + 1} of {task["n_runs"]}')

                savename = f'{task_name}_run{i + 1}_{execution_timestamp}'.replace('/', '-')

                run_generation(
                    task_name,
                    METHOD,
                    task['domain'], task['stakeholder_set'],
                    savename,
                    task['model'], task['reasoning_effort'], task.get('temperature'),
                )

        except Exception as error:
            print(f'Task {task_name} failed:\n{error}')

        print()


if __name__ == '__main__':
    main()
