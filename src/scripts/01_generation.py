from datetime import datetime

from api_keys import load_keys
from generation_method import RUNS_DIR, run_generation


GENERATION_TASKS = {
    'task1': {
        'scenario': '1',
        'stakeholder_set': 'ai_impacts_v1',
        'model': 'gpt-6-luna',
        'temperature': 1.0,
        'n_runs': 1,
        'repeat': True
    },
    'task2': {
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
    required_fields = {'scenario', 'stakeholder_set', 'model', 'temperature', 'n_runs'}

    for task_name, task in GENERATION_TASKS.items():
        missing_fields = required_fields - task.keys()
        if missing_fields:
            raise ValueError(f'{task_name}: missing fields {sorted(missing_fields)}.')

        for i in range(task['n_runs']):
            print(f'--- TASK: {task_name} RUN: {i+1} ---')
            
            savename = f'{task_name}_run{i + 1}_{execution_timestamp}'.replace('/', '-')
            
            existing_run = any(RUNS_DIR.glob(f'{task_name}_run{i + 1}_*.json'))
            if existing_run and not task.get('repeat', False):
                print(f'Skipping completed run {task_name}_run{i + 1}')
                continue

            run_generation(
                task_name,
                task['scenario'], task['stakeholder_set'], 
                task['model'], task['temperature'], 
                savename,
            )

            print()


if __name__ == '__main__':
    main()
