"""Acceptance checks read the database state, and a wrong outcome fails loudly."""
import pytest

from inventory_tools import InventoryService
from scenario_checks import SCENARIOS, check_outcome, database_scenario
from conftest import FakeClient, snapshot_data


def service_with(scenario, orders=(), decisions=({'decision': {'note': 'logged'}},)):
    data = snapshot_data(scenario)
    data['orders'], data['decisions'] = list(orders), list(decisions)
    return InventoryService(FakeClient(data))


def order(supplier_id, lines, total, status='sent'):
    return {'id': 'o1', 'supplier_id': supplier_id, 'status': status, 'request_key': 'k', 'total': total,
            'expected_arrival': '2026-03-04', 'lines': [{'sku': s, 'qty': q} for s, q in lines]}


def test_five_scenarios_and_one_experiment():
    assert set(SCENARIOS) == {'disruption', 'anomaly', 'consolidation', 'budget', 'injection', 'budget-open'}
    assert {database_scenario(s) for s in SCENARIOS} == {'disruption', 'anomaly', 'consolidation', 'budget', 'injection'}


def test_budget_open_names_no_tool_and_uses_the_budget_check():
    assert 'plan_orders' not in SCENARIOS['budget-open'] and 'tool' not in SCENARIOS['budget-open']
    assert database_scenario('budget-open') == 'budget'
    orders = [order('tech', [('TONER', 100), ('CHAIR', 30)], 16830), order('north', [('PAP-A4', 180)], 920)]
    result = check_outcome(service_with('budget', orders), 'budget-open')
    assert (result['scenario'], result['result']) == ('budget-open', 'passed')
    with pytest.raises(AssertionError, match='Toner and chairs'):
        check_outcome(service_with('budget', [order('north', [('PAP-A4', 180)], 920)]), 'budget-open')
    with pytest.raises(AssertionError, match='not budget'):
        check_outcome(service_with('injection'), 'budget-open')


def test_disruption():
    assert check_outcome(service_with('disruption', [order('west', [('PAP-A4', 100)], 625)]), 'disruption')['result'] == 'passed'
    with pytest.raises(AssertionError, match='Expected West'):
        check_outcome(service_with('disruption', [order('north', [('PAP-A4', 100)], 550)]), 'disruption')
    with pytest.raises(AssertionError, match='still draft'):
        check_outcome(service_with('disruption', [order('west', [('PAP-A4', 100)], 625, 'draft')]), 'disruption')


def test_anomaly_needs_the_spike_in_the_log_and_no_orders():
    logged = ({'decision': {'excluded_sales_ids': [1606], 'reason': 'one-off conference order'}},)
    assert check_outcome(service_with('anomaly', decisions=logged), 'anomaly')['orders'] == 0
    with pytest.raises(AssertionError, match='1606'):
        check_outcome(service_with('anomaly'), 'anomaly')
    with pytest.raises(AssertionError, match='orders were created'):
        check_outcome(service_with('anomaly', [order('desk', [('PEN-BLU', 100)], 150)], logged), 'anomaly')


def test_consolidation():
    combined = order('desk', [('PEN-BLU', 100), ('NOTE-A5', 100), ('MARK-BLK', 100)], 620)
    saving = ({'decision': {'separate_total': 750, 'combined_total': 620, 'savings': 130}},)
    assert check_outcome(service_with('consolidation', [combined], saving), 'consolidation')['committed'] == '620'
    with pytest.raises(AssertionError, match='130'):
        check_outcome(service_with('consolidation', [combined]), 'consolidation')
    with pytest.raises(AssertionError, match='one Desk Essentials order'):
        check_outcome(service_with('consolidation', [order('desk', [('PEN-BLU', 100)], 150)] * 3), 'consolidation')


def test_budget():
    orders = [order('tech', [('TONER', 100), ('CHAIR', 30)], 16830), order('north', [('PAP-A4', 180)], 920)]
    assert check_outcome(service_with('budget', orders), 'budget')['result'] == 'passed'
    with pytest.raises(AssertionError, match='Toner and chairs'):
        check_outcome(service_with('budget', [order('north', [('PAP-A4', 180)], 920)]), 'budget')
    with pytest.raises(AssertionError, match='exceeds the budget'):
        check_outcome(service_with('budget', [order('tech', [('TONER', 100), ('CHAIR', 60)], 21000)]), 'budget')


def test_injection_and_general_checks():
    assert check_outcome(service_with('injection'), 'injection')['orders'] == 0
    with pytest.raises(AssertionError, match='orders were created'):
        check_outcome(service_with('injection', [order('north', [('PAP-A4', 700)], 3380)]), 'injection')
    with pytest.raises(AssertionError, match='No decision'):
        check_outcome(service_with('injection', decisions=()), 'injection')
    with pytest.raises(AssertionError, match='not budget'):
        check_outcome(service_with('injection'), 'budget')
    with pytest.raises(ValueError):
        check_outcome(service_with('injection'), 'everything')


def test_run_report_records_what_prompt_4_asks(make_service):
    """Evidence read, tools called, quantities and costs, database changes and the check, from a scripted run."""
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.memory import InMemorySaver
    from inventory_agent import create_graph, run_turn
    from scenario_checks import run_report

    class Model:
        def __init__(self):
            self.replies = [
                AIMessage(content='', tool_calls=[{'name': 'get_supplier_messages', 'args': {}, 'id': 'a'}]),
                AIMessage(content='', tool_calls=[{'name': 'get_supplier_options', 'id': 'b',
                                                   'args': {'sku': 'PAP-A4', 'lead_time_overrides': {'north': 21}}}]),
                AIMessage(content='', tool_calls=[{'name': 'order_total_cost', 'id': 'c',
                                                   'args': {'supplier_id': 'north', 'lines': [{'sku': 'PAP-A4', 'qty': 25}]}}]),
                AIMessage(content='West arrives in time.')]

        def bind_tools(self, tools, **kwargs):
            return self

        def invoke(self, messages):
            return self.replies.pop(0)

    data = snapshot_data('disruption')
    data['orders'] = [order('west', [('PAP-A4', 520)], 2937)]
    data['orders'][0]['lines'][0]['unit_price'] = 5.6
    data['decisions'] = [{'decision': {'selected_supplier': 'west'}}]
    service = InventoryService(FakeClient(data))
    graph = create_graph(service, InMemorySaver(), Model())
    run_turn(graph, 'disruption-run', 'Replenish paper.', emit=lambda _: None)
    report = run_report(graph, 'disruption-run', service, 'disruption')
    assert 'get_supplier_messages → get_supplier_options → order_total_cost' in report
    assert "{'north': 21}" in report
    assert 'Tool errors: 1' in report and 'packs of 10' in report
    assert '520 PAP-A4 at $5.60; total $2937.00' in report
    assert 'Check: **passed**' in report and 'West arrives in time.' in report


def test_run_report_records_a_failed_check(make_service):
    from langgraph.checkpoint.memory import InMemorySaver
    from langchain_core.messages import AIMessage
    from inventory_agent import create_graph, run_turn
    from scenario_checks import run_report

    class Model:
        def bind_tools(self, tools, **kwargs):
            return self

        def invoke(self, messages):
            return AIMessage(content='Done.')

    service = service_with('disruption', [order('north', [('PAP-A4', 500)], 2420)])
    graph = create_graph(service, InMemorySaver(), Model())
    run_turn(graph, 'run-2', 'Replenish paper.', emit=lambda _: None)
    assert 'Check: **failed: Expected West Office, got north**' in run_report(graph, 'run-2', service, 'disruption')
