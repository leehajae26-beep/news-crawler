
import os, json, smtplib, ssl, sys
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from email.message import EmailMessage
from concurrent.futures import ThreadPoolExecutor
from html import escape
from urllib.parse import urlsplit
import pandas as pd
from app import SITES, COLS, crawl, dedup, excel


ROOT = Path(__file__).parent
OUT = ROOT / 'public'
OUT.mkdir(exist_ok=True)
STATE = ROOT / 'state.json'

now = datetime.now(ZoneInfo('Asia/Seoul'))
today = now.date()
target_date = today - timedelta(days=1)


# ==========================================
# HTML 뉴스레터 생성
# ==========================================

def render_html(rows):

    def e(value):
        return escape(
            str(value or ""),
            quote=True
        )

    cards = []

    for r in rows:

        source, title, date, url, summary = r[:5]

        safe_url = str(url)

        if urlsplit(safe_url).scheme not in (
            "http", "https"
        ):
            safe_url = "#"

        summary_html = ""

        if (
            summary
            and str(summary).strip()
            and '요약 검토 필요' not in str(summary)
        ):

            summary_html = f"""
            <div class="summary">

                <div class="summary-label">
                    INDUSTRY SUMMARY
                </div>

                <p>{e(summary)}</p>

            </div>
            """

        cards.append(f"""
        <article class="news-card"
                 data-source="{e(source)}">

            <div class="meta">

                <span class="source">
                    {e(source)}
                </span>

                <span>{e(date)}</span>

            </div>

            <h2>{e(title)}</h2>

            {summary_html}

            <div class="card-footer">

                <a href="{e(safe_url)}"
                   target="_blank"
                   rel="noopener noreferrer">

                    원문 보기 ↗

                </a>

            </div>

        </article>
        """)

    buttons = (
        '<button class="filter active" '
        'data-source="">전체</button>'
    )

    for name in SITES:

        buttons += (
            f'<button class="filter" '
            f'data-source="{e(name)}">'
            f'{e(name)}</button>'
        )

    html = """
<!DOCTYPE html>
<html lang="ko">

<head>

<meta charset="UTF-8">

<meta name="viewport"
      content="width=device-width, initial-scale=1">

<title>Industry Insight</title>

<style>

* {
    box-sizing:border-box;
}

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
    font-size:14px;
}

.updated {
    color:#b6d3c5;
    font-size:12px;
    margin-top:5px;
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
    margin:20px 0 16px;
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

.empty {
    padding:40px;
    text-align:center;
    background:white;
    border-radius:12px;
    color:#718078;
}

.empty[hidden] {
    display:none;
}

@media(max-width:600px) {

    .container {
        margin:16px auto;
        padding:0 14px;
    }

    .hero {
        padding:26px;
    }

    .hero h1 {
        font-size:28px;
    }

    .stats {
        gap:8px;
    }

    .stat {
        padding:12px;
    }

    .stat-value {
        font-size:21px;
    }

    .stat-label {
        font-size:11px;
    }

    .news-card {
        padding:18px;
    }

    .news-card h2 {
        font-size:17px;
    }

    .summary {
        padding:14px;
    }

}

</style>

</head>

<body>

<main class="container">

<header class="hero">

    <div class="eyebrow">
        PHARMA · BIO · HEALTHCARE
    </div>

    <h1>INDUSTRY INSIGHT</h1>

    <div class="subtitle">
        제약·바이오 산업 동향 브리핑
    </div>

    <div class="date">
        기사 기준일 : __DATE__
    </div>

    <div class="updated">
        업데이트 : __UPDATED__
    </div>

</header>

<section class="stats">

    <div class="stat">

        <div class="stat-label">
            수집 기사
        </div>

        <div class="stat-value">
            __COUNT__건
        </div>

    </div>

    <div class="stat">

        <div class="stat-label">
            수집 대상
        </div>

        <div class="stat-value">
            __SOURCES__개사
        </div>

    </div>

    <div class="stat">

        <div class="stat-label">
            발송 목표
        </div>

        <div class="stat-value">
            08:30
        </div>

    </div>

</section>

<input type="search"
       class="search"
       id="search"
       placeholder="기사 제목 및 키워드 검색">

<div class="filters">

    __FILTERS__

</div>

<div class="result-count" id="resultCount">

    검색 결과 __COUNT__건

</div>

<section id="articles">

    __CARDS__

</section>

<div class="empty" id="empty" hidden>

    표시할 기사가 없습니다.

</div>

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

    document.getElementById("empty").hidden =
        count !== 0;

}

filters.forEach(button => {

    button.addEventListener("click", () => {

        filters.forEach(
            b => b.classList.remove("active")
        );

        button.classList.add("active");

        selectedSource = button.dataset.source;

        applyFilters();

    });

});

search.addEventListener("input", applyFilters);

applyFilters();

</script>

</body>

</html>
"""

    return (
        html.replace(
            "__DATE__",
            target_date.strftime("%Y.%m.%d")
        )
        .replace(
            "__UPDATED__",
            datetime.now(
                ZoneInfo('Asia/Seoul')
            ).strftime("%Y.%m.%d %H:%M KST")
        )
        .replace(
            "__COUNT__",
            str(len(rows))
        )
        .replace(
            "__SOURCES__",
            str(len(SITES))
        )
        .replace(
            "__FILTERS__",
            buttons
        )
        .replace(
            "__CARDS__",
            "".join(cards)
        )
    )


# ==========================================
# 발송 이력 불러오기
# ==========================================

state = (
    json.loads(
        STATE.read_text(encoding='utf-8')
    )
    if STATE.exists()
    else {'sent': []}
)


# ==========================================
# 이메일 발송
# ==========================================

if '--send' in sys.argv:

    if state.get('sent_day') == str(today):

        print(
            'Already sent today - skipped',
            flush=True
        )

        sys.exit(0)

    if (
        not (OUT / 'index.html').exists()
        or not (ROOT / 'newsletter.xlsx').exists()
        or state.get('prepared_day') != str(today)
        or state.get('target_date') != str(target_date)
    ):

        sys.exit('No fresh briefing prepared')

    msg = EmailMessage()

    msg['Subject'] = (
        f'Industry Insight | {target_date}'
    )

    msg['From'] = os.environ['GMAIL_USER']

    msg['To'] = os.environ['NEWS_RECIPIENT']

    msg.set_content(
        f'{target_date} 제약·바이오 산업 동향 브리핑입니다.\n\n'
        '전일 주요 산업 뉴스를 수집하여 제공합니다.\n\n'
        '첨부 HTML 또는 Excel 파일을 확인해 주세요.\n\n'
        '웹페이지 바로가기:\n'
        'https://leehajae26-beep.github.io/news-crawler/'
    )

    msg.add_attachment(
        (OUT / 'index.html').read_bytes(),
        maintype='text',
        subtype='html',
        filename=f'Industry_Insight_{target_date}.html'
    )

    msg.add_attachment(
        (ROOT / 'newsletter.xlsx').read_bytes(),
        maintype='application',
        subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        filename=f'Industry_Insight_{target_date}.xlsx'
    )

    with smtplib.SMTP_SSL(
        'smtp.gmail.com',
        465,
        context=ssl.create_default_context(),
        timeout=40
    ) as smtp:

        smtp.login(
            os.environ['GMAIL_USER'],
            os.environ['GMAIL_APP_PASSWORD']
        )

        smtp.send_message(msg)

    state['sent'] = list(dict.fromkeys(
        state.get('sent', [])
        + state.get('pending', [])
    ))[-20000:]

    state['sent_day'] = str(today)

    STATE.write_text(
        json.dumps(
            state,
            ensure_ascii=False
        ),
        encoding='utf-8'
    )

    print(
        'Email sent successfully',
        flush=True
    )

    sys.exit(0)


# ==========================================
# 전일 뉴스 수집
# ==========================================

print(
    f'Collection date: {target_date}',
    flush=True
)

with ThreadPoolExecutor(max_workers=6) as pool:

    results = list(pool.map(

        lambda item: crawl(
            *item,
            target_date,
            target_date,
            5
        ),

        SITES.items()

    ))


# ==========================================
# 중복 제거 및 날짜 확인
# ==========================================

rows = dedup([
    r
    for rs, ls in results
    for r in rs
])

logs = [
    l
    for rs, ls in results
    for l in ls
]

print(
    '\n'.join(logs),
    flush=True
)


def is_target_date(value):

    try:

        stamp = pd.to_datetime(
            value,
            errors='coerce'
        )

        if pd.isna(stamp):
            return False

        if stamp.tzinfo is not None:

            stamp = stamp.tz_convert(
                'Asia/Seoul'
            )

        return stamp.date() == target_date

    except (ValueError, TypeError):

        return False


rows = sorted(

    [
        r for r in rows
        if is_target_date(r[2])
    ],

    key=lambda r: str(r[2]),

    reverse=True

)


# ==========================================
# 요약 실패 문구 제거
# ==========================================

for r in rows:

    if (
        not r[4]
        or '요약 검토 필요' in str(r[4])
        or '원문 확인 필요' in str(r[4])
    ):

        r[4] = ''


print(
    f'Total collected: {len(rows)}',
    flush=True
)


# ==========================================
# HTML 및 Excel 생성
# ==========================================

(OUT / 'index.html').write_text(

    render_html(rows),

    encoding='utf-8'

)

(ROOT / 'newsletter.xlsx').write_bytes(

    excel(
        pd.DataFrame(
            rows,
            columns=COLS
        ),
        logs
    )

)


# ==========================================
# 발송 준비 상태 저장
# ==========================================

state.update(

    prepared_day=str(today),

    target_date=str(target_date),

    pending=[r[3] for r in rows]

)

STATE.write_text(

    json.dumps(
        state,
        ensure_ascii=False
    ),

    encoding='utf-8'

)

print(
    'Newsletter prepared successfully',
    flush=True
)
