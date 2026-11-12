from datetime import datetime

from scripts.api_keys import load_keys
from scripts.generation_methods import get_runs_dir, run_generation, validate_task


GENERATION_TASKS = {
    # 'task1': {
    #     'method': 'futures_wheel',
    #     'scenario': '5',
    #     'stakeholder_set': 'ai_impacts_v1',
    #     'model': 'gpt-6-luna',
    #     'reasoning_effort': 'none',
    #     'temperature': 1.0,
    #     'n_runs': 1,
    #     'repeat': True
    # },

    # 'task2': {
    #     'method': 'futures_wheel',
    #     'scenario': '2',
    #     'stakeholder_set': 'local_communities_v1',
    #     'model': 'gpt-6-luna',
    #     'reasoning_effort': 'none',
    #     'temperature': 1.0,
    #     'n_runs': 1,
    #     'repeat': True
    # },

    # 'task1': {
    #     'method': 'brainstorming',
    #     'scenario': '1',
    #     'stakeholder_set': 'ai_impacts_v1',
    #     'model': 'gpt-6-luna',
    #     'reasoning_effort': 'none',
    #     'temperature': 1.0,
    #     'n_runs': 1,
    #     'repeat': True
    # },

    # 'task2': {
    #     'method': 'brainstorming',
    #     'scenario': '2',
    #     'stakeholder_set': 'local_communities_v1',
    #     'model': 'gpt-6-luna',
    #     'reasoning_effort': 'none',
    #     'temperature': 1.0,
    #     'n_runs': 1,
    #     'repeat': True
    # },

    'task1': {
        'method': '2x2matrix',
        'scenario': 'Artificial intelligence on work',
        'stakeholder_set': 'ai_impacts_small',
        'keydrivers': [1, 2],  # positions: X axis, Y axis.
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

    for task_name, task in GENERATION_TASKS.items():
        print(f'--- Task: {task_name} ---')

        problem = validate_task(task_name, task)
        if problem:
            print(f'Skipping {problem}')
            continue

        runs_dir = get_runs_dir(task['method'])

        for i in range(task['n_runs']):
            print(f'Executing run {i + 1} of {task["n_runs"]}')
            
            savename = f'{task_name}_run{i + 1}_{execution_timestamp}'.replace('/', '-')
            
            existing_run = any(runs_dir.glob(f'{task_name}_run{i + 1}_*.json'))
            if existing_run and not task.get('repeat', False):
                print(f'Skipping completed run {task_name}_run{i + 1}')
                continue

            run_generation(
                task_name,
                task['method'],
                task['scenario'], task['stakeholder_set'], 
                savename,
                task['model'], task['reasoning_effort'], task.get('temperature'), 
                keydrivers=task.get('keydrivers'),
            )

            print()


if __name__ == '__main__':
    main()
