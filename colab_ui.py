"""Interactive Colab client for the same graph; one trusted synthetic chef session."""
import uuid
from course_agent import ask, review


def show_chat(graph, session):
    import ipywidgets as w
    from IPython.display import display
    state = {'thread': uuid.uuid4().hex, 'pending': False, 'busy': False}
    message = w.Textarea(placeholder='למשל: מה חשוב לבדוק בדוקסל? ציין מקור.',
                         layout=w.Layout(width='100%', height='90px'))
    send = w.Button(description='שליחה לסוכן', button_style='primary')
    approve = w.Button(description='אישור ושמירה', button_style='success', disabled=True)
    reject = w.Button(description='דחייה', button_style='warning', disabled=True)
    new = w.Button(description='שיחה חדשה')
    out = w.Output(layout=w.Layout(border='1px solid #c9d4cd', padding='14px', width='100%'))
    labels = {'employee_id':'עובד','department':'מחלקה','date':'תאריך',
              'start':'התחלה','end':'סיום','goal':'מטרת ההדרכה','source':'מקור',
              'key':'העדפה','value':'ערך'}
    names = {'draft_training':'טיוטת הדרכה','draft_shift':'טיוטת משמרת',
             'save_preference':'שמירת העדפה','forget_preference':'מחיקת העדפה'}

    def controls():
        send.disabled = new.disabled = state['busy'] or state['pending']
        approve.disabled = reject.disabled = state['busy'] or not state['pending']

    def render(result):
        pending = result.get('__interrupt__', [])
        state['pending'] = bool(pending)
        if pending:
            print('ממתין להחלטת השף — אישור טיוטה בלבד, ללא שיבוץ בפועל:')
            for stop in pending:
                for proposal in stop.value.get('proposals', []):
                    print(names.get(proposal['name'], proposal['name']))
                    for key, value in proposal['args'].items():
                        print(f'  {labels.get(key,key)}: {value}')
        else:
            print('SousChef:', result['messages'][-1].content)

    def run(fn):
        state['busy'] = True
        controls()
        try:
            with out:
                render(fn())
        except Exception as error:
            with out:
                print('הפעולה לא הושלמה:', type(error).__name__, 'בדקו חיבור והגדרות; מפתחות אינם מוצגים.')
        finally:
            state['busy'] = False
            controls()

    def on_send(_):
        text = message.value.strip()
        if not text or state['pending'] or state['busy']:
            return
        message.value = ''
        with out:
            print('\nאת:', text)
        run(lambda: ask(graph, session, state['thread'], text))

    def on_new(_):
        if state['pending'] or state['busy']:
            return
        state['thread'] = uuid.uuid4().hex
        out.clear_output()
        with out:
            print('נפתחה שיחה חדשה. העדפות שנשמרו נשארות בזיכרון.')

    send.on_click(on_send)
    new.on_click(on_new)
    approve.on_click(lambda _: run(lambda: review(graph, session, state['thread'], True)))
    reject.on_click(lambda _: run(lambda: review(graph, session, state['thread'], False)))
    display(w.HTML('<h3 dir="rtl">SousChef — העוזר של השף</h3><p dir="rtl">סביבת הדגמה עם מידע מומצא. שליחה מפעילה מודל בתשלום. לפני שיבוץ וכשירות נדרשת בדיקה תפעולית ואישור אדם.</p>'),
            out, message, w.HBox([send, new, approve, reject]))
    return state
