import os,json,smtplib,ssl,sys
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from email.message import EmailMessage
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from app import SITES,COLS,crawl,dedup,excel,render_html
ROOT=Path(__file__).parent
OUT=ROOT/'public'; OUT.mkdir(exist_ok=True)
STATE=ROOT/'state.json'
now=datetime.now(ZoneInfo('Asia/Seoul')); today=now.date()
state=json.loads(STATE.read_text()) if STATE.exists() else {'sent':[]}
if '--send' in sys.argv:
    if state.get('sent_day')==str(today):sys.exit('Already sent today')
    if not (OUT/'index.html').exists() or state.get('prepared_day')!=str(today):sys.exit('No fresh briefing prepared')
    msg=EmailMessage(); msg['Subject']=f'Industry Insight | {today}'; msg['From']=os.environ['GMAIL_USER'];msg['To']=os.environ['NEWS_RECIPIENT']
    msg.set_content('오늘의 뉴스 브리핑입니다. 첨부 HTML 또는 Excel을 확인하세요. 무료 규칙 기반 요약은 원문 검토가 필요합니다.')
    msg.add_attachment((OUT/'index.html').read_bytes(),maintype='text',subtype='html',filename='newsletter.html')
    msg.add_attachment((ROOT/'newsletter.xlsx').read_bytes(),maintype='application',subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename='newsletter.xlsx')
    with smtplib.SMTP_SSL('smtp.gmail.com',465,context=ssl.create_default_context(),timeout=40) as smtp:
        smtp.login(os.environ['GMAIL_USER'],os.environ['GMAIL_APP_PASSWORD']);smtp.send_message(msg)
    state['sent']=list(dict.fromkeys(state['sent']+state.get('pending',[])))[-20000:];state['sent_day']=str(today);STATE.write_text(json.dumps(state,ensure_ascii=False));sys.exit()
with ThreadPoolExecutor(max_workers=6) as pool:
    results=list(pool.map(lambda item:crawl(*item,today-timedelta(days=2),today,5),SITES.items()))
rows=dedup([r for rs,ls in results for r in rs]);logs=[l for rs,ls in results for l in ls];print('\n'.join(logs))
rows=sorted([r for r in rows if r[3] not in state['sent']],key=lambda r:r[2],reverse=True)
(OUT/'index.html').write_text(render_html(rows),encoding='utf-8');(ROOT/'newsletter.xlsx').write_bytes(excel(pd.DataFrame(rows,columns=COLS),logs))
state.update(prepared_day=str(today),pending=[r[3] for r in rows]);STATE.write_text(json.dumps(state,ensure_ascii=False))
