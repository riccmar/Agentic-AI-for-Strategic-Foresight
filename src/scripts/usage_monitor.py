"""Record LiteLLM response usage and cost estimates without admin credentials."""

import json
from pathlib import Path
from threading import Condition

from litellm.integrations.custom_logger import CustomLogger


USAGE_LOG = Path(__file__).resolve().parents[2] / 'data/runs/usage.jsonl'


def print_total_cost(log_path=USAGE_LOG):
    """Print known estimated costs across all runs recorded in the usage log."""
    log_path = Path(log_path)
    if not log_path.exists():
        print(f'No usage log found at {log_path}')
        return

    total_cost = 0.0
    unknown_costs = 0
    with log_path.open(encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
            record = json.loads(line)
            cost = record.get('estimated_cost_usd')
            if cost is None:
                unknown_costs += 1
            else:
                total_cost += cost

    print(f'Total recorded estimated cost: ${total_cost:.6f} USD')
    print(f'Records with unknown cost: {unknown_costs}')


class UsageMonitor:
    """One monitor per run; callbacks may arrive from several agent threads."""

    def __init__(self, phase, task_name, run_name, model, agent_ids, log_path=USAGE_LOG):
        self.context = {
            'phase': phase,
            'task': task_name,
            'run': run_name,
            'model': model,
            'currency': 'USD',
            'cost_source': 'litellm',
        }
        self.agent_ids = set(agent_ids)
        self.expected_callbacks = set()
        self.records = []
        self.condition = Condition()
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def expect_round(self, round_number=None):
        with self.condition:
            self.expected_callbacks.update((agent_id, round_number) for agent_id in self.agent_ids)

    def expect_request(self, agent_id, round_number=None):
        with self.condition:
            self.agent_ids.add(agent_id)
            self.expected_callbacks.add((agent_id, round_number))

    def record_success(self, agent_id, kwargs, response, start_time, end_time, round_number=None):
        self._record(agent_id, 'success', kwargs, response, start_time, end_time, round_number)

    def record_failure(self, agent_id, kwargs, response, start_time, end_time, round_number=None):
        # Keep partial usage if supplied; otherwise the cost remains unknown.
        self._record(agent_id, 'failed', kwargs, response, start_time, end_time, round_number)

    def _record(self, agent_id, status, kwargs, response, start_time, end_time, round_number):
        usage = getattr(response, 'usage', None)
        if usage is not None and not isinstance(usage, dict):
            usage = usage.model_dump(exclude_none=True)

        record = {
            **self.context,
            'agent': agent_id,
            'status': status,
            'request_id': kwargs.get('litellm_call_id'),
            'started_at': start_time.isoformat(),
            'ended_at': end_time.isoformat(),
            'response_model': getattr(response, 'model', None),
            'usage': usage,
            # LiteLLM prices the full response, including caching and reasoning.
            'estimated_cost_usd': kwargs.get('response_cost') if usage else None,
        }
        if round_number is not None:
            record['round'] = round_number
        with self.condition:
            self.records.append(record)
            try:
                # Persist each response, even if another agent later fails.
                # Store neither credentials nor prompts/responses in this log.
                with self.log_path.open('a', encoding='utf-8') as f:
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')
            finally:
                self.condition.notify_all()

    def wait_for_callbacks(self, timeout=5):
        # LiteLLM runs success/failure callbacks in background threads.
        with self.condition:
            return self.condition.wait_for(
                lambda: self.expected_callbacks <= {(r['agent'], r.get('round')) for r in self.records},
                timeout=timeout,
            )

    def summary(self, agent_id=None):
        with self.condition:
            records = [r for r in self.records if agent_id is None or r['agent'] == agent_id]
            expected_callbacks = {
                call for call in self.expected_callbacks if agent_id is None or call[0] == agent_id
            }

        missing_callbacks = expected_callbacks - {(r['agent'], r.get('round')) for r in records}

        expected_agents = self.agent_ids if agent_id is None else {agent_id}
        missing_agents = sorted(expected_agents - {r['agent'] for r in records})
        usages = [
            r['usage'] for r in records
            if r['usage'] and all(
                r['usage'].get(field) is not None
                for field in ('prompt_tokens', 'completion_tokens')
            )
        ]
        costs = [r['estimated_cost_usd'] for r in records if r['estimated_cost_usd'] is not None]

        # Cached input is part of input; reasoning is part of output. Do not add
        # either subset to the corresponding total a second time.
        totals = {
            'input_tokens': sum(u.get('prompt_tokens', 0) or 0 for u in usages),
            'output_tokens': sum(u.get('completion_tokens', 0) or 0 for u in usages),
            'total_tokens': sum(
                u.get('total_tokens') or u['prompt_tokens'] + u['completion_tokens']
                for u in usages
            ),
            'cached_input_tokens': sum(
                (u.get('prompt_tokens_details') or {}).get('cached_tokens', 0) or 0
                for u in usages
            ),
            'cache_write_input_tokens': sum(
                (u.get('prompt_tokens_details') or {}).get('cache_write_tokens', 0) or 0
                for u in usages
            ),
            'reasoning_tokens': sum(
                (u.get('completion_tokens_details') or {}).get('reasoning_tokens', 0) or 0
                for u in usages
            ),
        }

        return {
            'requests_recorded': len(records),
            'successful_requests': sum(r['status'] == 'success' for r in records),
            'failed_requests': sum(r['status'] == 'failed' for r in records),
            'agents_without_records': missing_agents,
            'callbacks_without_records': [
                {'agent': agent, 'round': round_number}
                for agent, round_number in sorted(missing_callbacks, key=lambda call: (call[0], str(call[1])))
            ],
            **{name: value if usages else None for name, value in totals.items()},
            'token_usage_complete': bool(records) and len(usages) == len(records) and not missing_callbacks,
            'estimated_cost_usd': round(sum(costs), 10) if costs else None,
            'cost_estimate_complete': bool(records) and len(costs) == len(records) and not missing_callbacks,
            'currency': 'USD',
            'cost_source': 'litellm',
        }

    def print_summary(self, round_number=None):
        usage = self.summary()
        cost = usage['estimated_cost_usd']
        cost_text = f'${cost:.6f}' if cost is not None else 'unavailable'
        if not usage['cost_estimate_complete']:
            cost_text += ' (incomplete estimate)'
        label = (
            f'    Cumulative usage after round {round_number}'
            if round_number is not None else '    Total usage'
        )
        print(
            f"{label} for {self.context['run']}: "
            f"input={usage['input_tokens']}, output={usage['output_tokens']}, "
            f"estimated cost={cost_text} USD"
        )


class AgentUsageCallback(CustomLogger):
    """Attach stakeholder IDs and optional round numbers to LiteLLM events."""

    def __init__(self, monitor, agent_id, round_number=None):
        super().__init__()
        self.monitor = monitor
        self.agent_id = agent_id
        self.round_number = round_number

    def log_success_event(self, kwargs, response_obj, start_time, end_time):
        self.monitor.record_success(
            self.agent_id, kwargs, response_obj, start_time, end_time, self.round_number,
        )

    def log_failure_event(self, kwargs, response_obj, start_time, end_time):
        self.monitor.record_failure(
            self.agent_id, kwargs, response_obj, start_time, end_time, self.round_number,
        )


if __name__ == '__main__':
    print_total_cost()
