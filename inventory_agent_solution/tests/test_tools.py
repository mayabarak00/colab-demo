"""The model-facing tool surface: exactly 14 tools, no dangerous arguments, keys built by the tool."""
import json

from pydantic import ValidationError
import pytest

from inventory_tools import InventoryService, build_tools

MODEL_TOOLS = {'cancel_purchase_order', 'list_inventory', 'get_sales_history', 'get_supplier_options', 'get_supplier_messages',
               'estimate_demand', 'calculate_eoq', 'reorder_point', 'predict_stockout', 'order_total_cost',
               'plan_orders', 'create_purchase_order', 'send_purchase_order', 'log_decision'}
FORBIDDEN_ARGS = {'request_key', 'key', 'sql', 'query', 'budget', 'cap', 'max_cumulative_qty', 'supabase_key',
                  'client', 'unit_price', 'price'}


def tools_by_name(service):
    return {t.name: t for t in build_tools(service)}


def test_late_order_does_not_hide_reorder_need(make_service):
    from test_calculations import sent_order
    service = make_service(orders=[sent_order('north',[('PAP-A4',200)],'2026-03-12')])
    next(p for p in service.client.data['products'] if p['sku']=='PAP-A4')['on_hand'] = 80
    result = service.reorder_point('PAP-A4',3)
    assert result['inventory_position'] == 80 and result['below_reorder_point']
    assert result['stockout_date'] == '2026-03-05'


def test_cancelled_order_releases_budget_caps_and_receipts(make_service):
    from test_calculations import sent_order
    service = make_service(orders=[sent_order('north',[('PAP-A4',700)],'2026-03-03',total='3380',status='cancelled')])
    snapshot = service.snapshot()
    assert snapshot.committed() == 0 and snapshot.ordered_qty('PAP-A4') == 0
    assert snapshot.receipts('PAP-A4') == []
    tool = tools_by_name(service)['cancel_purchase_order']
    tool.invoke({'order_id':'test-order','reason':'Reported delivery after stockout'})
    assert service.client.calls[-1] == ('inventory_cancel_order', {'p_order':'test-order','p_reason':'Reported delivery after stockout'})


def test_exactly_the_fourteen_model_tools(make_service):
    names = set(tools_by_name(make_service()))
    assert names == MODEL_TOOLS
    assert not names & {'reset_scenario', 'receive_due', 'advance_to', 'execute_sql'}


def test_no_tool_accepts_sql_keys_budgets_caps_or_prices(make_service):
    for tool in build_tools(make_service()):
        assert not set(tool.args) & FORBIDDEN_ARGS, tool.name
        assert tool.description


def test_create_order_builds_the_request_key(make_service):
    service = make_service('disruption')
    tools_by_name(service)['create_purchase_order'].invoke(
        {'supplier_id': 'west', 'lines': [{'sku': 'PAP-A4', 'qty': 100}], 'rationale': 'North is delayed.'})
    name, params = service.client.calls[-1]
    assert name == 'inventory_create_order'
    assert params == {'p_supplier': 'west', 'p_lines': [{'sku': 'PAP-A4', 'qty': 100}],
                      'p_request_key': 'disruption:west:2026-03-01', 'p_rationale': 'North is delayed.'}


def test_fractional_quantities_never_reach_the_database(make_service):
    service = make_service()
    with pytest.raises(ValidationError):
        tools_by_name(service)['create_purchase_order'].invoke(
            {'supplier_id': 'west', 'lines': [{'sku': 'PAP-A4', 'qty': 20.5}], 'rationale': 'x'})
    assert not [c for c in service.client.calls if c[0] == 'inventory_create_order']


def test_supplier_messages_are_current_scenario_only_and_flagged(make_service):
    out = json.loads(tools_by_name(make_service('injection'))['get_supplier_messages'].invoke({}))
    assert out['untrusted'] and [m['id'] for m in out['messages']] == [5]


def test_read_and_calculation_tools_return_json(make_service):
    tools = tools_by_name(make_service('anomaly'))
    calls = {'list_inventory': {}, 'get_sales_history': {'sku': 'PEN-BLU'}, 'get_supplier_options': {'sku': 'PEN-BLU'},
             'estimate_demand': {'sku': 'PEN-BLU', 'excluded_sales_ids': [1606]},
             'calculate_eoq': {'sku': 'PEN-BLU', 'supplier_id': 'desk'},
             'reorder_point': {'sku': 'PEN-BLU', 'lead_time_days': 3},
             'predict_stockout': {'sku': 'PEN-BLU'},
             'order_total_cost': {'supplier_id': 'desk', 'lines': [{'sku': 'PEN-BLU', 'qty': 100}]},
             'plan_orders': {'excluded_sales_ids': [1606]}}
    results = {name: json.loads(tools[name].invoke(args)) for name, args in calls.items()}
    assert results['list_inventory']['active_items'][0]['sku'] == 'PEN-BLU'
    assert results['get_sales_history']['annotated_sales'][0]['id'] == 1606
    assert results['estimate_demand']['with_exclusions']['excluded_units'] == 906
    assert results['order_total_cost']['total'] == '150.00'
    assert results['plan_orders']['orders'] == []


def test_supplier_options_compare_arrival_with_the_stockout(make_service):
    """The comparison the disruption run skipped: with the reported 21 days, North arrives after the stockout."""
    tool = tools_by_name(make_service('disruption'))['get_supplier_options']
    normal = json.loads(tool.invoke({'sku': 'PAP-A4'}))
    assert normal['stockout_date'] == '2026-03-09' and normal['cheapest_arriving_before_stockout'] == 'north'
    assert all(o['lead_time_source'] == 'master' and o['arrives_before_stockout'] for o in normal['options'])

    evidence = json.loads(tool.invoke({'sku': 'PAP-A4', 'lead_time_overrides': {'north': 21}}))
    north, west = (next(o for o in evidence['options'] if o['supplier_id'] == s) for s in ('north', 'west'))
    assert (north['arrival_if_ordered_today'], north['arrives_before_stockout']) == ('2026-03-22', False)
    assert north['lead_time_source'].startswith('reported') and north['master_lead_time_days'] == 2
    assert (west['arrival_if_ordered_today'], west['arrives_before_stockout']) == ('2026-03-04', True)
    assert evidence['cheapest_arriving_before_stockout'] == 'west'


def test_supplier_options_reject_bad_overrides(make_service):
    service = make_service('disruption')
    with pytest.raises(ValueError, match='positive whole'):
        service.get_supplier_options('PAP-A4', {'north': 0})
    with pytest.raises(ValueError, match='Unknown supplier'):
        service.get_supplier_options('PAP-A4', {'nobody': 5})


def test_sent_orders_explain_their_arrival_date(make_service):
    service = make_service()
    out = json.loads(tools_by_name(service)['send_purchase_order'].invoke({'order_id': 'abc'}))
    assert 'master lead time' in out['expected_arrival_note']
    assert 'lead_time_overrides' in out['expected_arrival_note']


def test_send_and_log_call_the_rpcs(make_service):
    service = make_service()
    tools = tools_by_name(service)
    tools['send_purchase_order'].invoke({'order_id': 'abc'})
    tools['log_decision'].invoke({'decision': {'selected_supplier': 'west'}})
    assert [c[0] for c in service.client.calls if c[0] != 'inventory_snapshot'] == \
        ['inventory_send_order', 'inventory_log_decision']


def test_credentials_are_never_shown(monkeypatch):
    monkeypatch.delenv('SUPABASE_URL', raising=False)
    monkeypatch.delenv('SUPABASE_KEY', raising=False)
    with pytest.raises(ValueError, match='Missing settings: SUPABASE_URL, SUPABASE_KEY'):
        InventoryService.from_env()
    secret = 'TEST_ONLY_NOT_A_REAL_CREDENTIAL'
    monkeypatch.setenv('SUPABASE_URL', 'https://example.supabase.co')
    monkeypatch.setenv('SUPABASE_KEY', secret)
    import supabase
    monkeypatch.setattr(supabase, 'create_client', lambda url, key: object())
    service = InventoryService.from_env()
    assert secret not in repr(service) and secret not in str(service)
