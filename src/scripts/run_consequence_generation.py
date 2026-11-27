from datetime import datetime

from scripts.api_keys import load_keys
from scripts.generation_methods import run_generation, validate_task
from scripts.utils import load_tasks, load_domain_data, prepare_scenario_data


def main():
    tasks = load_tasks()

    load_keys()
    execution_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    for task_name, task in tasks.items():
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
