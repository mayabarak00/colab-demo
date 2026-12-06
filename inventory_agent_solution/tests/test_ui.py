"""UI callbacks with a scripted graph; no keys, live database or model charges."""
from uuid import uuid4
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from inventory_agent import create_graph
from inventory_ui import InventoryUI, build_inventory_ui
from test_agent import ScriptedModel, call


def test_chat_and_reload_restore_same_thread(make_service):
    service = make_service()
    graph = create_graph(service, InMemorySaver(), ScriptedModel(call('list_inventory'), AIMessage(content='Read.')))
    ui = InventoryUI(graph, service)
    saved = ui.load({})[0]
    results = list(ui.chat('Read only.', saved))
    assert 'עובד' in results[0][5]
    assert results[-1][1][-1]['content'] == 'Read.'
    assert 'list_inventory' in results[-1][6]
    restored = InventoryUI(graph, service).load(saved)
    assert restored[0] == saved and restored[1] == results[-1][1]
    assert all(name == 'inventory_snapshot' for name, _ in service.client.calls)


def test_reset_requires_ack_and_changes_thread(make_service):
    service = make_service()
    ui = InventoryUI(create_graph(service, InMemorySaver(), ScriptedModel()), service)
    saved = ui.load(None)[0]
    assert ui.reset('disruption', False, saved)[0] == saved
    assert not any(n == 'inventory_reset_scenario' for n, _ in service.client.calls)
    assert ui.reset('disruption', True, saved)[0]['thread_id'] != saved['thread_id']
    assert any(n == 'inventory_reset_scenario' for n, _ in service.client.calls)


def test_changed_run_invalidates_thread(make_service):
    service = make_service()
    ui = InventoryUI(create_graph(service, InMemorySaver(), ScriptedModel()), service)
    saved = ui.load(None)[0]
    service.client.data['state']['run_id'] = str(uuid4())
    assert ui.load(saved)[0]['thread_id'] != saved['thread_id']


def test_clock_utility_rejects_backwards_dates(make_service):
    service = make_service()
    ui = InventoryUI(create_graph(service, InMemorySaver(), ScriptedModel()), service)
    saved = ui.load(None)[0]
    ui.advance('2026-02-28', saved)
    assert not any(n == 'inventory_receive_due' for n, _ in service.client.calls)
    ui.advance('2026-03-08', saved)
    assert ('inventory_receive_due', {'p_new_date': '2026-03-08'}) in service.client.calls


def test_dashboard_and_ui_configuration(make_service):
    service = make_service()
    graph = create_graph(service, InMemorySaver(), ScriptedModel())
    ui = InventoryUI(graph, service)
    _, _, summary, stock, orders, _, _ = ui.load(None)
    assert '2026-03-01' in summary and '20,000.00' in summary
    assert stock[0][0] == 'PAP-A4' and stock[0][2] == 160 and orders == []
    demo = build_inventory_ui(graph, service)
    config = demo.get_config_file()
    assert any(c['type'] == 'browserstate' for c in config['components'])
    assert not any('SUPABASE' in str(c.get('props', {}).get('label', '')) for c in config['components'])
    demo.close()


def test_lesson7_notebook_inline_and_cleared():
    import nbformat
    from conftest import ROOT
    from scripts.validate_notebook import validate
    path = ROOT / 'inventory_agent_lesson7.ipynb'
    assert validate(path) > 0
    nb = nbformat.read(path, as_version=4)
    assert any('gradio==6.0.2' in c.source for c in nb.cells)
    namespace = {'__name__': 'notebook'}
    for c in nb.cells:
        if c.cell_type == 'code' and c.metadata.get('inventory_source'):
            assert 'from inventory_ui import' not in c.source
            exec(compile(c.source, '<inline>', 'exec'), namespace)
    assert callable(namespace['build_inventory_ui'])


def test_error_does_not_show_connection_or_secret(make_service, monkeypatch):
    import inventory_ui
    service = make_service()
    graph = create_graph(service, InMemorySaver(), ScriptedModel())
    ui = InventoryUI(graph, service)
    def fail(*args):
        raise RuntimeError('TEST_ONLY_PRIVATE_CONNECTION_DETAILS')
        yield
    monkeypatch.setattr(inventory_ui, 'stream_turn', fail)
    last = list(ui.chat('Read.', ui.load(None)[0]))[-1]
    assert 'RuntimeError' in last[5]
    assert 'TEST_ONLY_PRIVATE_CONNECTION_DETAILS' not in str(last)
