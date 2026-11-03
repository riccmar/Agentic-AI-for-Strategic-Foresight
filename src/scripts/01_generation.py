from datetime import datetime

from scripts.api_keys import load_keys
from scripts.generation_method import get_runs_dir, run_generation


METHODS = ('brainstorming', 'futures_wheel')

GENERATION_TASKS = {
    'task1': {
        'method': 'brainstorming',
        'scenario': '1',
        'stakeholder_set': 'ai_impacts_v1',
        'model': 'gpt-6-luna',
        'temperature': 1.0,
        'n_runs': 1,
        'repeat': True
    },
    'task2': {
        'method': 'brainstorming',
        'scenario': '2',
        'stakeholder_set': 'local_communities_v1',
        'model': 'gpt-6-luna',
        'temperature': 1.0,
        'n_runs': 1,
        'repeat': True
    },
}


def main():
    load_keys()
    execution_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    required_fields = {'method', 'scenario', 'stakeholder_set', 'model', 'temperature', 'n_runs'}

    for task_name, task in GENERATION_TASKS.items():
        missing_fields = required_fields - task.keys()
        if missing_fields:
            raise ValueError(f'{task_name}: missing fields {sorted(missing_fields)}.')

        if task['method'] not in METHODS:
                raise ValueError(f'Unknown generation method {task['method']!r}. Choose one of {METHODS}.')

        runs_dir = get_runs_dir(task['method'])

        for i in range(task['n_runs']):
            print(f'--- TASK: {task_name} RUN: {i+1} ---')
            
            savename = f'{task_name}_run{i + 1}_{execution_timestamp}'.replace('/', '-')
            
            existing_run = any(runs_dir.glob(f'{task_name}_run{i + 1}_*.json'))
            if existing_run and not task.get('repeat', False):
                print(f'Skipping completed run {task_name}_run{i + 1}')
                continue

            run_generation(
                task_name,
                task['scenario'], task['stakeholder_set'], 
                task['model'], task['temperature'], 
                savename, method=task['method'],
            )

            print()


if __name__ == '__main__':
    main()
