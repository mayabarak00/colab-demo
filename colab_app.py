"""Run the same complete web interface behind Colab's authenticated kernel proxy."""
from pathlib import Path
import os,threading,uuid
from http.server import ThreadingHTTPServer
from urllib.parse import urlparse

def start_demo(store,saver,index,model,database=None,session=None):
    import app,course_service
    from course_agent import Session,build_agent
    from scheduling import ScheduleBridge
    from kitchen_mcp_client import KitchenMCPClient
    app.DB=Path(database or Path(__file__).parent/'data'/'interactive-demo.sqlite3')
    app.init()
    if not app.records('employee'):
        for name,qualified in [('נועם — טבח דמו',True),('דניאל — בהדרכה',False)]:
            e=app.operation('employee',dict(name=name,department='מטבח חם',experience='נתונים סינתטיים להדגמת תוכנה בלבד'))
            if qualified:
                for topic in app.TOPICS:app.operation('observe',dict(id=e['id'],topic=topic,result='הודגם בהצלחה',observer='מדריך דמו',notes='תצפית בדיקה מומצאת; אינה הסמכת אדם אמיתי'))
                app.operation('approve_employee',dict(id=e['id'],chef='שף דמו — נתונים סינתטיים בלבד'))
    # The trusted caller may isolate a recording; ordinary reruns keep the same
    # demo chef so Store memory remains reachable after a Python restart.
    session=session or Session(user='colab-chef-demo')
    kitchen=KitchenMCPClient(app.DB)
    graph=build_agent(model,store,saver,session,index.search,kitchen.read_workspace,ScheduleBridge(session))
    course_service.SESSION=session;course_service.RUNTIME=(graph,store,'OpenAI · MCP · Supabase · LangSmith')
    if not getattr(app,'_demo_server',None):
        app._demo_server=ThreadingHTTPServer(('127.0.0.1',8765),app.Handler)
        threading.Thread(target=app._demo_server.serve_forever,daemon=True).start()
    from google.colab import output
    proxy=output.eval_js('google.colab.kernel.proxyPort(8765)')
    parsed=urlparse(proxy)
    if parsed.scheme!='https' or not parsed.hostname or not parsed.hostname.endswith(('.colab.googleusercontent.com','.colab.dev')):
        raise RuntimeError('Unexpected Colab proxy origin')
    os.environ['CHEF_COLAB_ORIGIN']=f'{parsed.scheme}://{parsed.netloc}'
    url=proxy.rstrip('/')+'/course'
    from IPython.display import Markdown,display
    display(Markdown(f'### המערכת מוכנה\n[פתיחת SousChef — שיחה, אישור וסידור עבודה]({url})\n\nנתוני דמו מומצאים בלבד. קריאות המודל בתשלום.'))
    return {'url':url,'session':session,'graph':graph,'mcp':kitchen,'database':str(app.DB)}
