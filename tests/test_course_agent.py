"""Real LangGraph execution with a scripted provider; no paid API calls."""
import sys
from pathlib import Path
import pytest
from langchain_core.messages import AIMessage
from langgraph.store.memory import InMemoryStore
from langgraph.checkpoint.memory import InMemorySaver
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from course_agent import Session, build_agent, ask, review, config_for
from retrieval import TrainingIndex


class ScriptedModel:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []
    def bind_tools(self, tools):
        self.tools = tools
        return self
    def invoke(self, messages):
        self.calls.append(messages)
        return self.responses.pop(0)


def call(name, args, id='tool-1'):
    return AIMessage(content='', tool_calls=[{'name': name, 'args': args, 'id': id}])


def setup(model, session=None, store=None, saver=None):
    store = store or InMemoryStore()
    saver = saver or InMemorySaver()
    session = session or Session()
    return build_agent(model, store, saver, session, lambda q: [
        {'source': 'wellington.md', 'section': 4, 'text': 'דוקסל', 'provenance': 'synthetic_demo'}]), store, session


def test_write_pauses_then_approval_saves_across_threads():
    model = ScriptedModel(call('save_preference', {'key': 'answer_style', 'value': 'short'}), AIMessage(content='נשמר'),
                          call('read_preferences', {}, 'read'), AIMessage(content='קצר'))
    graph, store, session = setup(model)
    result = ask(graph, session, 'one', 'תמיד ענה קצר')
    assert result['__interrupt__']
    assert not store.search(('chef', session.workspace, session.user, 'preferences'))
    with pytest.raises(ValueError):
        ask(graph, session, 'one', 'בקשה חדשה')
    review(graph, session, 'one', True)
    ask(graph, session, 'two', 'מה ההעדפה שלי?')
    assert 'short' in model.calls[-1][-1].content


def test_rejection_and_sensitive_memory_blocked():
    model = ScriptedModel(call('save_preference', {'key': 'allergy', 'value': 'nuts'}), AIMessage(content='אין שמירה'))
    graph, store, session = setup(model)
    ask(graph, session, 'one', 'שמור מידע')
    review(graph, session, 'one', True)
    assert not store.search(('chef', session.workspace, session.user, 'preferences'))
    assert 'error' in model.calls[-1][-1].content
    graph, store, session = setup(ScriptedModel(call('save_preference', {'key': 'language', 'value': 'he'}), AIMessage(content='נדחה')))
    ask(graph, session, 'one', 'שפה')
    review(graph, session, 'one', False)
    assert not store.search(('chef', session.workspace, session.user, 'preferences'))


def test_reviewed_draft_is_not_an_assignment():
    model = ScriptedModel(call('draft_shift', dict(employee_id='demo-1', department='מטבח חם', date='2027-01-05', start='08:00', end='16:00')), AIMessage(content='טיוטה'))
    graph, store, session = setup(model)
    ask(graph, session, 'one', 'הצע משמרת')
    assert not store.search(('chef', session.workspace, session.user, 'drafts'))
    review(graph, session, 'one', True)
    draft = store.search(('chef', session.workspace, session.user, 'drafts'))[0].value
    assert draft['status'] == 'reviewed_draft'
    with pytest.raises(ValueError):
        review(graph, session, 'one', True)


@pytest.mark.parametrize('role,start,end', [('cook','08:00','16:00'), ('chef','16:00','08:00'), ('trainer','08:00','16:00')])
def test_invalid_shift_or_role_cannot_write(role, start, end):
    graph, store, session = setup(ScriptedModel(call('draft_shift', dict(employee_id='x', department='hot', date='2027-01-05', start=start, end=end)), AIMessage(content='לא בוצע')), Session(role=role))
    ask(graph, session, 'one', 'משמרת')
    review(graph, session, 'one', True)
    assert not store.search(('chef', session.workspace, session.user, 'drafts'))


def test_scoped_threads_and_cook_cannot_read_team():
    assert config_for(Session(user='one'), 'same') != config_for(Session(user='two'), 'same')
    model = ScriptedModel(call('read_workspace', {}), AIMessage(content='אין הרשאה'))
    graph, store, session = setup(model, Session(role='cook'))
    ask(graph, session, 'one', 'הצג עובדים')
    assert 'error' in model.calls[-1][-1].content


def test_resume_after_rebuilding_graph_and_forget():
    store, saver, session = InMemoryStore(), InMemorySaver(), Session()
    graph, _, _ = setup(ScriptedModel(call('save_preference', {'key':'language','value':'he'})), session, store, saver)
    ask(graph, session, 'one', 'שמור שפה')
    graph, _, _ = setup(ScriptedModel(AIMessage(content='נשמר'), call('forget_preference', {'key':'language'}), AIMessage(content='נמחק')), session, store, saver)
    review(graph, session, 'one', True)
    assert store.get(('chef', session.workspace, session.user, 'preferences'), 'language')
    ask(graph, session, 'two', 'מחק את השפה')
    review(graph, session, 'two', True)
    assert store.get(('chef', session.workspace, session.user, 'preferences'), 'language') is None


def test_retrieval_is_versioned_and_returns_provenance(tmp_path):
    p = tmp_path / 'demo.md'
    p.write_text('דוקסל פטריות\n\nעבודת צוות', encoding='utf-8')
    index = TrainingIndex(InMemoryStore(), 'demo', tmp_path)
    assert index.index()['chunks'] == 2
    assert index.search('דוקסל')[0]['provenance'] == 'synthetic_demo'
    assert index.search('טמפרטורה חסרה') == []
    p.write_text('תפריט חדש', encoding='utf-8')
    index.index()
    assert index.search('דוקסל') == []


def test_semantic_cosine_uses_injected_vectors_without_claiming_live_api(tmp_path):
    class FakeEmbeddings:
        def embed_documents(self, texts): return [[1.,0.], [0.,1.]]
        def embed_query(self, text): return [1.,0.]
    (tmp_path/'demo.md').write_text('דוקסל\n\nצוות', encoding='utf-8')
    index = TrainingIndex(InMemoryStore(), 'demo', tmp_path, FakeEmbeddings())
    assert index.index()['mode'] == 'semantic'
    assert index.search('mushrooms')[0]['text'] == 'דוקסל'


def test_missing_training_source_cannot_be_accepted():
    model = ScriptedModel(call('draft_training', dict(employee_id='x', department='hot', goal='דוקסל', source='invented.pdf')), AIMessage(content='חסר מקור'))
    graph, store, session = setup(model)
    ask(graph, session, 'one', 'הדרכה')
    review(graph, session, 'one', True)
    assert not store.search(('chef',session.workspace,session.user,'drafts'))


def test_headings_do_not_crowd_out_actual_preparation_steps():
    from retrieval import split_document
    parts = split_document('# תרגיל וולינגטון\n\n## הכנה\n\n1. צריבת הבשר\n2. דוקסל: לצמצם עודפי נוזלים\n3. עטיפה בבצק')
    assert len(parts) == 3
    assert all(part.startswith('הכנה\n') for part in parts)
    assert not any(part == 'תרגיל וולינגטון' for part in parts)
