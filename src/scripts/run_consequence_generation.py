from datetime import datetime

from scripts.api_keys import load_keys
from scripts.generation_methods import run_generation, validate_task
from scripts.utils import load_domain_data, prepare_scenario_data


# METHODS: 'listing', 'futures_wheel'
# DOMAINS: 'Artificial intelligence on work', 'Data centers on local communities'
# STAKEHOLDER_SETS: 'ai_impacts', 'local_communities'
# QUADRANT_IDS: 1, 2, 3, 4

TASKS = {
    'task1': {
        'method': 'futures_wheel',
        'domain': 'Artificial intelligence on work',
        'stakeholder_set': 'ai_impacts',
        'quadrant_ids': [2],
        'model': 'gpt-6-luna',
        'reasoning_effort': 'none',
        'temperature': 1.0,
        'n_runs': 1
    },

    # 'task2': {
    #     'method': 'futures_wheel',
    #     'domain': 'Data centers on local communities',
    #     'stakeholder_set': 'local_communities',
    #     'quadrant_ids': [1],
    #     'model': 'gpt-6-luna',
    #     'reasoning_effort': 'none',
    #     'temperature': 1.0,
    #     'n_runs': 1
    # },
}


def main():
    load_keys()
    execution_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    for task_name, task in TASKS.items():
        print(f'--- TASK: {task_name} ---')

        try:
            validate_task(task)
            domain_data = load_domain_data(task['domain'], task['stakeholder_set'])

            for quadrant_id in task['quadrant_ids']:
                try:
                    scenario_data = prepare_scenario_data(domain_data, quadrant_id)

                    for run in range(1, task['n_runs'] + 1):
                        print(f'QUADRANT {quadrant_id}, RUN {run} of {task["n_runs"]}: Executing')
                        savename = f'{task_name}_quadrant{quadrant_id}_run{run}_{execution_timestamp}'.replace('/', '-')

                        run_generation(task_name, task, scenario_data, savename)

                        print(f'QUADRANT {quadrant_id}, RUN {run} of {task["n_runs"]}: Completed successfully\n')
                except Exception as error:
                    print(f'QUADRANT {quadrant_id}, RUN {run} of {task["n_runs"]}: Failed:\n{error}\n')

        except Exception as error:
            print(f'TASK {task_name} failed:\n{error}')

        print()






if __name__ == '__main__':
    main()
