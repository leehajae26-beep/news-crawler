import os,json,smtplib,ssl,sys
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from email.message import EmailMessage
from concurrent.futures import ThreadPoolExecutor
from html import escape
from urllib.parse import urlsplit
import pandas as pd
from app import SITES,COLS,crawl,dedup,excel

ROOT=Path(__file__).parent
OUT=ROOT/'public'
OUT.mkdir(exist_ok=True)
STATE=ROOT/'state.json'
now=datetime.now(ZoneInfo('Asia/Seoul'))
today=now.date()

def render_html(rows):
    def e(value):
        return escape(str(value or ""), quote=True)

    cards=[]
    for r in rows:
        source,title,date,url,summary=r[:5]
        safe_url=str(url)
        if urlsplit(safe_url).scheme not in ("http","https"):
            safe_url="#"

        cards.append(f"""
        <article class="news-card" data-source="{e(source)}">
            <div class="meta">
                <span class="source">{e(source)}</span>
                <span>{e(date)}</span>
            </div>
            <h2>{e(title)}</h2>
            <div class="summary">
                <div class="summary-label">INDUSTRY SUMMARY</div>
                <p>{e(summary)}</p>
            </div>
            <div class="card-footer">
                <a href="{e(safe_url)}" target="_blank"
                   rel="noopener noreferrer">원문 보기 ↗</a>
            </div>
        </article>
        """)

    buttons='<button class="filter active" data-source="">전체</button>'
    for name in SITES:
        buttons+=f'<button class="filter" data-source="{e(name)}">{e(name)}</button>'

    html="""
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Industry Insight</title>
<style>
* { box-sizing:border-box; }

body {
    margin:0;
    background:#f3f6f4;
    color:#19352d;
    font-family:Pretendard,"Malgun Gothic",Arial,sans-serif;
    line-height:1.65;
}

.container {
    max-width:1120px;
    margin:32px auto;
    padding:0 24px;
}

.hero {
    background:#143d32;
    color:white;
    padding:42px;
    border-radius:18px;
}

.eyebrow {
    font-size:12px;
    letter-spacing:3px;
    color:#b6d3c5;
    font-weight:600;
}

.hero h1 {
    font-size:38px;
    margin:10px 0 4px;
    letter-spacing:-1px;
}

.subtitle {
    color:#d0e2d8;
    font-size:16px;
}

.date {
    margin-top:24px;
    color:#b6d3c5;
    font-size:13px;
}

.stats {
    display:grid;
    grid-template-columns:repeat(3,1fr);
    gap:16px;
    margin:20px 0;
}

.stat {
    background:white;
    border:1px solid #e1e8e3;
    border-radius:12px;
    padding:22px;
}

.stat-label {
    color:#718078;
    font-size:13px;
}

.stat-value {
    font-size:28px;
    font-weight:700;
    margin-top:6px;
}

.search {
    width:100%;
    padding:16px 20px;
    border:1px solid #d7e1da;
    border-radius:10px;
    background:white;
    font-size:15px;
    outline:none;
}

.search:focus {
    border-color:#347b61;
}

.filters {
    display:flex;
    flex-wrap:wrap;
    gap:8px;
    margin:18px 0;
}

.filter {
    border:1px solid #dce5df;
    background:white;
    color:#52675c;
    padding:9px 16px;
    border-radius:24px;
    cursor:pointer;
    font-size:13px;
    font-family:inherit;
}

.filter:hover {
    background:#e3eee7;
}

.filter.active {
    background:#143d32;
    color:white;
    border-color:#143d32;
}

.result-count {
    font-size:13px;
    color:#6b8074;
    margin:20px 0 12px;
}

.news-card {
    background:white;
    border:1px solid #e1e8e3;
    border-radius:14px;
    padding:26px;
    margin-bottom:16px;
    transition:border-color .2s;
}

.news-card:hover {
    border-color:#8fb7a2;
}

.meta {
    display:flex;
    align-items:center;
    flex-wrap:wrap;
    gap:12px;
    font-size:12px;
    color:#7b8981;
}

.source {
    color:#34785d;
    font-weight:700;
    background:#eaf3ed;
    border-radius:5px;
    padding:4px 9px;
}

.news-card h2 {
    font-size:20px;
    line-height:1.5;
    margin:14px 0 18px;
    letter-spacing:-.4px;
}

.summary {
    background:#f1f6f3;
    border-radius:8px;
    padding:18px 20px;
}

.summary-label {
    color:#608575;
    font-size:10px;
    font-weight:700;
    letter-spacing:1.8px;
}

.summary p {
    margin:8px 0 0;
    font-size:15px;
    color:#304a3e;
}

.card-footer {
    display:flex;
    justify-content:flex-end;
    margin-top:18px;
}

.card-footer a {
    color:#34785d;
    font-size:13px;
    font-weight:700;
    text-decoration:none;
}

.card-footer a:hover {
    text-decoration:underline;
}

.footer {
    border-top:1px solid #dce5df;
    margin-top:32px;
    padding:24px 0;
    text-align:center;
    color:#85948b;
    font-size:12px;
}

.notice {
    font-size:12px;
    color:#85948b;
    margin:10px 0 20px;
}

@media(max-width:600px) {
    .container {margin:16px auto;padding:0 14px;}
    .hero {padding:26px;}
    .hero h1 {font-size:28px;}
    .stats {gap:8px;}
    .stat {padding:12px;}
    .stat-value {font-size:21px;}
    .stat-label {font-size:11px;}
    .news-card {padding:18px;}
    .news-card h2 {font-size:17px;}
    .summary {padding:14px;}
}
</style>
</head>
<body>
<main class="container">

<header class="hero">
    <div class="eyebrow">PHARMA · BIO · HEALTHCARE</div>
    <h1>INDUSTRY INSIGHT</h1>
    <div class="subtitle">제약·바이오 산업 동향 브리핑</div>
    <div class="date">__DATE__</div>
</header>

<section class="stats">
    <div class="stat">
        <div class="stat-label">수집 기사</div>
        <div class="stat-value">__COUNT__건</div>
    </div>
    <div class="stat">
        <div class="stat-label">수집 대상</div>
        <div class="stat-value">__SOURCES__개사</div>
    </div>
    <div class="stat">
        <div class="stat-label">발송 목표</div>
        <div class="stat-value">08:30</div>
    </div>
</section>

<input type="search" class="search" id="search"
       placeholder="기사 제목 및 키워드 검색">

<div class="filters">
    __FILTERS__
</div>

<div class="result-count" id="resultCount">
    검색 결과 __COUNT__건
</div>

<div class="notice">
    무료 규칙 기반 요약 · 원문 확인 필요 · 수집 누락 가능
</div>

<section id="articles">
    __CARDS__
</section>

<footer class="footer">
    INDUSTRY INSIGHT<br>
    Daily Pharmaceutical &amp; Bio Industry Briefing
</footer>

</main>

<script>
let selectedSource = "";
const search = document.getElementById("search");
const filters = document.querySelectorAll(".filter");
const cards = document.querySelectorAll(".news-card");

function applyFilters() {
    const keyword = search.value.toLowerCase().trim();
    let count = 0;

    cards.forEach(card => {
        const sourceMatch =
            selectedSource === "" ||
            card.dataset.source === selectedSource;

        const textMatch =
            card.textContent.toLowerCase().includes(keyword);

        const visible = sourceMatch && textMatch;
        card.style.display = visible ? "" : "none";
        if (visible) count++;
    });

    document.getElementById("resultCount").textContent =
        "검색 결과 " + count + "건";
}

filters.forEach(button => {
    button.addEventListener("click", () => {
        filters.forEach(b => b.classList.remove("active"));
        button.classList.add("active");
        selectedSource = button.dataset.source;
        applyFilters();
    });
});

search.addEventListener("input", applyFilters);
</script>
</body>
</html>
"""

    return (
        html.replace("__DATE__",now.strftime("%Y.%m.%d %a"))
        .replace("__COUNT__",str(len(rows)))
        .replace("__SOURCES__",str(len(SITES)))
        .replace("__FILTERS__",buttons)
        .replace("__CARDS__","".join(cards))
    )


state=json.loads(STATE.read_text()) if STATE.exists() else {'sent':[]}

if '--send' in sys.argv:
    if state.get('sent_day')==str(today):
        print('Already sent today - skipped')
        sys.exit(0)

    if not (OUT/'index.html').exists() or state.get('prepared_day')!=str(today):
        sys.exit('No fresh briefing prepared')

    msg=EmailMessage()
    msg['Subject']=f'Industry Insight | {today}'
    msg['From']=os.environ['GMAIL_USER']
    msg['To']=os.environ['NEWS_RECIPIENT']

    msg.set_content(
        '오늘의 뉴스 브리핑입니다. '
        '첨부 HTML 또는 Excel을 확인하세요. '
        '무료 규칙 기반 요약은 원문 검토가 필요합니다.'
    )

    msg.add_attachment(
        (OUT/'index.html').read_bytes(),
        maintype='text',
        subtype='html',
        filename='newsletter.html'
    )

    msg.add_attachment(
        (ROOT/'newsletter.xlsx').read_bytes(),
        maintype='application',
        subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        filename='newsletter.xlsx'
    )

    with smtplib.SMTP_SSL(
        'smtp.gmail.com',465,
        context=ssl.create_default_context(),
        timeout=40
    ) as smtp:
        smtp.login(
            os.environ['GMAIL_USER'],
            os.environ['GMAIL_APP_PASSWORD']
        )
        smtp.send_message(msg)

    state['sent']=list(dict.fromkeys(
        state['sent']+state.get('pending',[])
    ))[-20000:]

    state['sent_day']=str(today)
    STATE.write_text(json.dumps(state,ensure_ascii=False))
    sys.exit()

with ThreadPoolExecutor(max_workers=6) as pool:
    results=list(pool.map(
        lambda item:crawl(
            *item,
            today-timedelta(days=2),
            today,
            5
        ),
        SITES.items()
    ))

rows=dedup([r for rs,ls in results for r in rs])
logs=[l for rs,ls in results for l in ls]

print('\n'.join(logs))

rows=sorted(
    [r for r in rows if r[3] not in state['sent']],
    key=lambda r:r[2],
    reverse=True
)

(OUT/'index.html').write_text(
    render_html(rows),
    encoding='utf-8'
)

(ROOT/'newsletter.xlsx').write_bytes(
    excel(pd.DataFrame(rows,columns=COLS),logs)
)

state.update(
    prepared_day=str(today),
    pending=[r[3] for r in rows]
)

STATE.write_text(json.dumps(state,ensure_ascii=False))
