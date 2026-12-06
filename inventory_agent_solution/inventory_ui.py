"""Lesson 7 task 1: a manager UI over the existing graph and database.

Browser storage holds only run/thread IDs. Credentials stay on the Python server.
This is a single-manager demonstration: every UI event shares one queue.
"""
from datetime import date
from uuid import UUID

from inventory_agent import new_thread_id, stream_turn


class InventoryUI:
    """Small callbacks that are also testable without a browser or API keys."""

    def __init__(self, graph, service, initial_thread=None):
        self.graph, self.service = graph, service
        self.initial_thread = initial_thread

    def state(self, saved=None):
        snapshot = self.service.snapshot()
        run_id = str(snapshot.state['run_id'])
        saved = saved if isinstance(saved, dict) else {}
        thread = saved.get('thread_id', '')
        try:
            UUID(thread[-36:])
            valid = thread.startswith(snapshot.scenario + '-')
        except (ValueError, TypeError, AttributeError):
            valid = False
        if saved.get('run_id') != run_id or not valid:
            thread = self.initial_thread or new_thread_id(snapshot.scenario)
            self.initial_thread = None
        return {'run_id': run_id, 'thread_id': thread}

    def history(self, saved):
        messages = self.graph.get_state({'configurable': {'thread_id': saved['thread_id']}}).values.get('messages', [])
        return [{'role': 'user' if m.type == 'human' else 'assistant', 'content': m.content}
                for m in messages if m.type in ('human', 'ai') and m.content and not getattr(m, 'tool_calls', None)]

    def view(self, saved, status='מוכן', trace=''):
        data = self.service.list_inventory()
        summary = (f"**תאריך:** {data['as_of']} · **תרחיש:** {data['scenario']} · "
                   f"**תקציב שנותר:** ${float(data['remaining_budget']):,.2f}")
        stock = [[p['sku'], p['name'], p['on_hand'], p['on_order']] for p in data['active_items']]
        orders = [[o['id'], o['supplier_id'], o['status'], str(o['expected_arrival'] or ''),
                   ', '.join(f"{l['sku']}: {l['qty']}" for l in o['lines']), float(o['total'])]
                  for o in data['existing_orders']]
        return saved, self.history(saved), summary, stock, orders, status, trace

    def load(self, saved):
        return self.view(self.state(saved))

    def chat(self, text, saved):
        saved = self.state(saved)
        if not text.strip():
            yield self.view(saved, 'כתבי בקשה לפני השליחה.')
            return
        # Yield immediately; long model/tool calls then have a visible working indicator.
        initial = list(self.view(saved, 'הסוכן עובד — בודק נתונים ומפעיל כלים.'))
        initial[1] = initial[1] + [{'role': 'user', 'content': text}]
        yield tuple(initial)
        trace = []
        try:
            for message in stream_turn(self.graph, saved['thread_id'], text):
                calls = getattr(message, 'tool_calls', [])
                trace.extend('בקשת כלי: ' + c['name'] for c in calls)
                if message.type == 'tool':
                    trace.append('התקבלה תוצאת כלי: ' + str(message.name or 'tool'))
                yield self.view(saved, 'הסוכן עובד…', '\n'.join(trace))
            yield self.view(saved, 'הפעולה הסתיימה. הנתונים עודכנו.', '\n'.join(trace))
        except Exception as error:
            # Never display a raw database URI, credential or SDK exception in the page.
            yield self.view(saved, f'הריצה נעצרה ({type(error).__name__}). בדקי את ההזמנות לפני ניסיון נוסף.',
                            '\n'.join(trace))

    def reset(self, scenario, confirmed, saved):
        if not confirmed:
            return self.load(saved)[:-2] + ('סמני אישור לפני איפוס נתוני ההדגמה.', '')
        self.service.reset_scenario(scenario)
        self.initial_thread = None
        return self.view(self.state(), 'התרחיש אופס ונפתחה שיחה חדשה.')

    def advance(self, new_date, saved):
        saved = self.state(saved)
        try:
            chosen = date.fromisoformat(new_date.strip())
            today = date.fromisoformat(str(self.service.list_inventory()['as_of']))
            if chosen < today:
                raise ValueError('backward clock')
            self.service.receive_due(chosen.isoformat())
            return self.view(saved, 'תאריך הסימולציה עודכן.')
        except Exception as error:
            return self.view(saved, f'עדכון הזמן לא הושלם ({type(error).__name__}). בדקי את התאריך לפני ניסיון נוסף.')

    def seed(self, seed, saved):
        try:
            self.service.set_message_seed(int(seed))
            return self.view(self.state(saved), 'זרע ההודעות עודכן. הוא נשמר עד האיפוס הבא.')
        except Exception as error:
            return self.view(self.state(saved), f'שינוי הזרע נכשל ({type(error).__name__}). יש לשנות מיד אחרי איפוס.')


def build_inventory_ui(graph, service, initial_thread=None):
    """Reuse the exact notebook graph/service; never create a second agent."""
    import os
    os.environ.setdefault('GRADIO_ANALYTICS_ENABLED', 'False')
    import gradio as gr
    controller = InventoryUI(graph, service, initial_thread)
    with gr.Blocks(title='מנהל המלאי — שיעור 7') as demo:
        gr.Markdown('# מנהל המלאי\nכל הנתונים וההזמנות בסימולציה. איפוס משפיע על כל מי שמשתמש בפרויקט ההדגמה.')
        saved = gr.BrowserState({}, storage_key='inventory-lesson7-conversation')
        summary = gr.Markdown()
        chat = gr.Chatbot(label='שיחה עם הסוכן', rtl=True)
        text = gr.Textbox(label='הבקשה שלך', placeholder='בדוק אם צריך להזמין נייר והסבר את ההחלטה')
        send = gr.Button('שליחה', variant='primary')
        status = gr.Textbox(label='מצב הפעולה', interactive=False)
        with gr.Accordion('הכלים שהופעלו', open=True):
            trace = gr.Textbox(label='מה קורה במהלך הריצה', lines=5, interactive=False)
        stock = gr.Dataframe(headers=['מק״ט', 'מוצר', 'במלאי', 'בהזמנות שנשלחו'], interactive=False, label='מלאי')
        orders = gr.Dataframe(headers=['הזמנה', 'ספק', 'מצב', 'הגעה צפויה', 'מוצרים וכמויות', 'עלות בדולר'],
                              interactive=False, label='הזמנות הריצה הנוכחית')
        with gr.Accordion('ניהול הסימולציה — פעולות שלך', open=False):
            scenario = gr.Dropdown(['disruption', 'anomaly', 'consolidation', 'budget', 'injection'],
                                   value='disruption', label='תרחיש לאיפוס')
            confirmed = gr.Checkbox(label='אני מאשרת מחיקת הזמנות והחלטות של נתוני ההדגמה באיפוס')
            reset = gr.Button('איפוס התרחיש ופתיחת שיחה חדשה')
            new_date = gr.Textbox(label='תאריך חדש (YYYY-MM-DD)', value='2026-03-08')
            advance = gr.Button('קידום תאריך הסימולציה')
            refresh = gr.Button('רענון הנתונים')
            seed = gr.Number(value=7, precision=0, label='זרע הודעות לשחזור הריצה — מיד אחרי איפוס')
            set_seed = gr.Button('שמירת זרע ההודעות')
            gr.Markdown('קידום הזמן מוכר עד היום הקודם, מקבל משלוחים ומייצר הודעות ספקים. התאריך החדש עדיין לא נמכר.')
        outputs = [saved, chat, summary, stock, orders, status, trace]
        event = dict(outputs=outputs, concurrency_id='inventory-demo', concurrency_limit=1)
        demo.load(controller.load, inputs=[saved], **event)
        send.click(controller.chat, inputs=[text, saved], **event)
        text.submit(controller.chat, inputs=[text, saved], **event)
        reset.click(controller.reset, inputs=[scenario, confirmed, saved], **event)
        advance.click(controller.advance, inputs=[new_date, saved], **event)
        refresh.click(controller.load, inputs=[saved], **event)
        set_seed.click(controller.seed, inputs=[seed, saved], **event)
    return demo.queue(default_concurrency_limit=1)
