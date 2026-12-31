"""Interactive Colab client for the same graph; one trusted synthetic chef session."""
import uuid
from course_agent import ask, review,turn_actions


def show_chat(graph, session, schedule_view=None,store=None):
    import ipywidgets as w
    from IPython.display import display
    state = {'thread': uuid.uuid4().hex, 'pending': False, 'busy': False,'review_token':None}
    message = w.Textarea(placeholder='למשל: מה חשוב לבדוק בדוקסל? ציין מקור.',
                         layout=w.Layout(width='100%', height='90px'))
    send = w.Button(description='שליחה לסוכן', button_style='primary')
    approve = w.Button(description='אישור ושמירה', button_style='success', disabled=True)
    reject = w.Button(description='דחייה', button_style='warning', disabled=True)
    new = w.Button(description='שיחה חדשה')
    out = w.Output(layout=w.Layout(border='1px solid #c9d4cd', padding='14px', width='100%'))
    schedule_out=w.Output(layout=w.Layout(border='1px solid #c9d4cd',padding='14px',width='100%'))
    refresh=w.Button(description='רענון סידור העבודה')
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
        state['review_token']=pending[0].value.get('review_token') if pending else None
        approve.description='אישור השף ושיבוץ' if state['review_token'] else 'אישור ושמירה'
        if pending:
            print('ממתין להחלטת השף:')
            for stop in pending:
                print(stop.value.get('notice',''))
                for proposal in stop.value.get('proposals', []):
                    print(names.get(proposal['name'], proposal['name']))
                    for key, value in proposal['args'].items():
                        print(f'  {labels.get(key,key)}: {value}')
        else:
            print('SousChef:', result['messages'][-1].content)
            for action in turn_actions(result):
                if action['status']=='blocked': print('בדיקת המערכת: השיבוץ לא בוצע —',action['error'])
                elif action['status']=='scheduled': print('בדיקת המערכת: המשמרת נוצרה בסידור העבודה')

    def refresh_schedule(_=None):
        if not schedule_view:
            return
        schedule_out.clear_output(wait=True)
        with schedule_out:
            print('סידור העבודה המעודכן — הרשומות התפעוליות של המערכת')
            try:
                rows=schedule_view()
                if not rows: print('עדיין אין משמרות.')
                for row in rows:
                    print(f"{row['employee_name']} | {row['department']} | {row['date']} | {row['start']}–{row['end']} | {row['status']}")
            except Exception:
                print('לא ניתן לטעון כרגע את סידור העבודה; נסו לרענן.')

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
            refresh_schedule()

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
        if store:
            from course_agent import finish_session
            try:finish_session(graph,store,session,state['thread'])
            except Exception:
                with out:print('לא ניתן לשמור את סיכום השיחה כרגע; נסו שוב לפני פתיחת שיחה חדשה.')
                return
        state['thread'] = uuid.uuid4().hex
        out.clear_output()
        with out:
            print('נפתחה שיחה חדשה. העדפות שנשמרו נשארות בזיכרון.')

    send.on_click(on_send)
    new.on_click(on_new)
    approve.on_click(lambda _: run(lambda: review(graph, session, state['thread'], True,state['review_token'])))
    reject.on_click(lambda _: run(lambda: review(graph, session, state['thread'], False,state['review_token'])))
    refresh.on_click(refresh_schedule)
    notice=('אישור הצעת משמרת יוצר משמרת בסידור העבודה, לאחר בדיקה חוזרת של הכשירות והחפיפות.'
            if schedule_view else 'לגרף זה לא חובר סידור תפעולי; הצעות המשמרת נשארות טיוטות בלבד.')
    display(w.HTML('<h3 dir="rtl">SousChef — העוזר של השף</h3><p dir="rtl">סביבת הדגמה עם מידע מומצא. שליחה מפעילה מודל בתשלום. '+notice+' אישור כשירות נעשה בידי אדם.</p>'),
            out, message, w.HBox([send, new, approve, reject]))
    if schedule_view:
        display(refresh,schedule_out)
        refresh_schedule()
    return state
