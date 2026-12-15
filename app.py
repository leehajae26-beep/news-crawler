
import requests, re, json, time, io
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode
from datetime import date, datetime
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from urllib.robotparser import RobotFileParser
from functools import lru_cache
import pandas as pd

SITES = {
    '한경바이오': 'https://www.hankyung.com/bioinsight',
    '매경헬스': 'https://www.mkhealth.co.kr/',
    '뉴스락': 'https://www.newslock.co.kr/news/articleList.html?sc_sub_section_code=S2N28&view_type=sm',
    '헬스동아': 'https://www.donga.com/news/Health/List/080169',
    '헬스코리아뉴스': 'https://www.hkn24.com/news/articleList.html?sc_sub_section_code=S2N160&view_type=sm',
    '팜뉴스': 'https://www.pharmnews.com/'
}

UA = 'NewsResearchReader/1.0'
COLS = ['언론사', '기사 제목', '작성일', '기사 URL', '기사 요약']


@lru_cache(maxsize=32)
def robots(origin):
    r = requests.get(
        origin + '/robots.txt',
        headers={'User-Agent': UA},
        timeout=15
    )

    if r.status_code == 404:
        return None

    r.raise_for_status()
    p = RobotFileParser()
    p.parse(r.text.splitlines())
    return p


def fetch(url):
    p = urlsplit(url)
    rp = robots(p.scheme + '://' + p.netloc)

    if rp and not rp.can_fetch(UA, url):
        raise RuntimeError('robots.txt 수집 제한')

    time.sleep(
        max(1, (rp.crawl_delay(UA) or 0) if rp else 0)
    )

    r = requests.get(
        url,
        headers={'User-Agent': UA},
        timeout=20
    )

    r.raise_for_status()

    return BeautifulSoup(r.content, 'html.parser')


def clean_url(url):
    p = urlsplit(url)

    q = [
        (k, v)
        for k, v in parse_qsl(p.query)
        if not k.startswith('utm_')
        and k not in ('fbclid', 'gclid')
    ]

    return urlunsplit(
        (p.scheme, p.netloc, p.path, urlencode(q), '')
    )


def article_link(url):
    return bool(re.search(
        r'/article/\d+|articleView\.html\?.*idxno=|/news/[^?]*?/article/all/|/news/article/all/',
        url,
        re.I
    ))


def parse_date(s):
    m = re.search(
        r'(20\d{2})[-./년\s]+(\d{1,2})[-./월\s]+(\d{1,2})',
        str(s)
    )

    if m:
        try:
            return date(*map(int, m.groups()))
        except ValueError:
            pass


def metadata(soup):

    def walk(o):

        if isinstance(o, dict):

            if 'datePublished' in o:
                yield o

            for v in o.values():
                yield from walk(v)

        elif isinstance(o, list):

            for v in o:
                yield from walk(v)

    for tag in soup.select(
        'script[type="application/ld+json"]'
    ):
        try:
            yield from walk(json.loads(tag.get_text()))
        except (ValueError, TypeError):
            pass


def meta(soup, *keys):

    for k in keys:

        t = (
            soup.find('meta', attrs={'property': k})
            or soup.find('meta', attrs={'name': k})
        )

        if t and t.get('content'):
            return t['content']

    return ''


def extract(soup):

    data = next(metadata(soup), {})
    h = soup.find('h1')

    title = (
        meta(soup, 'og:title')
        or data.get('headline')
        or (h.get_text(' ', strip=True) if h else '')
    )

    d = parse_date(
        data.get('datePublished', '')
        or meta(
            soup,
            'article:published_time',
            'datePublished',
            'pubdate',
            'date'
        )
    )

    if not d:

        for t in soup.select(
            'time, .info-text, .article-info, '
            '.article_info, .date, .view-info, '
            '.article-dates, .txt-date'
        ):

            d = parse_date(
                t.get('datetime', '')
                or t.get_text(' ', strip=True)
            )

            if d:
                break

    body = data.get('articleBody', '')

    if not body:

        for sel in [
            '#article-view-content-div',
            '#articletxt',
            '#articleBody',
            '#article-body',
            '.article-body',
            '.article_body',
            '.article_txt',
            '.article_view',
            '.article-view-content',
            'article'
        ]:

            t = soup.select_one(sel)

            if t:

                for bad in t.select(
                    'script,style,figure,aside,nav,footer'
                ):
                    bad.decompose()

                body = t.get_text(' ', strip=True)

                if len(body) > 100:
                    break

    body = body or meta(
        soup,
        'og:description',
        'description'
    )

    return (
        re.sub(r'\s+', ' ', str(title)).strip(),
        d,
        re.sub(r'\s+', ' ', str(body)).strip()
    )


STOP = set(
    '기자 뉴스 기사 관련 통해 대한 대해 위해 이번 지난 '
    '올해 내년 있는 있다 밝혔다 했다 한다 것으로 기업 '
    '국내 시장 이날 또한 그리고 및 등 수 것 말했다 '
    '제공 진행'.split()
)


def keywords(title, body):

    words = re.findall(
        r'[가-힣]{2,}|[A-Za-z][A-Za-z0-9-]{1,}',
        title + ' ' + title + ' ' + body[:5000]
    )

    c = Counter(
        w for w in words
        if w not in STOP
        and not w.endswith(
            ('했다', '한다', '이다', '있다',
             '으로', '에서', '하고', '하며')
        )
    )

    return ', '.join(
        w for w, n in c.most_common(6)
    )


TOPICS = [
    '신약 개발', '임상시험', '기술이전',
    '기술수출', '연구개발', '의약품',
    '바이오', '제약', '의료기기',
    '헬스케어', '화장품', '보험급여',
    '약가', '허가', '생산', '수출',
    '공급망', '투자', '디지털 헬스케어',
    '인공지능', '품질관리', '안전성',
    '유효성', '특허', '규제', '매출',
    '영업이익', '치료제', '백신',
    '진단', '유통', '시장'
]

ACTIONS = [
    '확대', '증가', '감소', '축소',
    '강화', '개선', '도입', '추진',
    '승인', '허가', '중단', '변경',
    '개정', '출시', '체결', '착수',
    '완료', '성장', '하락', '상승',
    '검토', '발표', '확보', '개발',
    '진행'
]


# ==========================================
# 기사 요약
# ==========================================

def summary(title, body):

    title = re.sub(
        r'\s+', ' ', str(title or '')
    ).strip()

    body = re.sub(
        r'\s+', ' ', str(body or '')
    ).strip()

    sentences = re.split(
        r'(?<=[.!?])\s+',
        body[:8000]
    )

    candidates = []

    for i, sentence in enumerate(sentences):

        sentence = sentence.strip()

        if not 25 <= len(sentence) <= 100:
            continue

        if re.search(
            r'무단전재|저작권|재배포|구독|'
            r'기자\s*=|사진=|제공=|'
            r'이메일|기사제보|ⓒ|Copyright',
            sentence,
            re.I
        ):
            continue

        if sentence == title:
            continue

        topic_score = sum(
            3 for topic in TOPICS
            if topic in sentence
        )

        action_score = sum(
            2 for action in ACTIONS
            if action in sentence
        )

        title_score = sum(
            1 for word in set(title.split())
            if len(word) >= 2
            and word in sentence
        )

        if topic_score == 0 and title_score < 2:
            continue

        score = (
            topic_score
            + action_score
            + title_score
            - abs(len(sentence) - 70) / 20
            - i * 0.1
        )

        candidates.append((score, sentence))

    if not candidates:
        return ''

    candidates.sort(
        key=lambda x: x[0],
        reverse=True
    )

    result = candidates[0][1]

    replacements = [
        (r'발표했다\.?$', '발표'),
        (r'밝혔다\.?$', '밝힘'),
        (r'하고 있다\.?$', '진행 중'),
        (r'추진한다\.?$', '추진'),
        (r'확대한다\.?$', '확대'),
        (r'강화한다\.?$', '강화'),
        (r'증가했다\.?$', '증가'),
        (r'감소했다\.?$', '감소'),
        (r'전망된다\.?$', '전망'),
        (r'했다\.?$', '함')
    ]

    for pattern, replacement in replacements:

        updated = re.sub(
            pattern,
            replacement,
            result
        )

        if updated != result:
            result = updated
            break

    result = result.strip(' .')

    if len(result) > 85:
        return ''

    return result


# ==========================================
# 뉴스 수집
# ==========================================

def page_url(base, n):

    p = urlsplit(base)
    q = dict(parse_qsl(p.query))
    q['page'] = str(n)

    return urlunsplit(
        (p.scheme, p.netloc, p.path, urlencode(q), '')
    )


def crawl(name, base, start, end, limit):

    rows = []
    logs = []
    seen = set()

    root = urlsplit(base).netloc.removeprefix('www.')

    queue = [base]
    visited = set()
    unknown = 0

    while queue and len(visited) < limit:

        page = queue.pop(0)

        if page in visited:
            continue

        visited.add(page)

        try:
            soup = fetch(page)

        except Exception as e:
            logs.append(f'{name} 목록: {e}')
            break

        links = []

        for a in soup.select('a[href]'):

            u = clean_url(
                urljoin(page, a['href'])
            )

            host = urlsplit(u).netloc.removeprefix('www.')

            if host != root and not host.endswith('.' + root):
                continue

            if article_link(u) and u not in seen:

                links.append(u)
                seen.add(u)

            elif not article_link(u) and (
                a.get_text(strip=True) in (
                    '다음', '다음 페이지',
                    'Next', '›', '»'
                )
                or a.get('rel') == ['next']
            ):

                if u not in visited and u not in queue:
                    queue.append(u)

        if not links:

            logs.append(
                f'{name}: 새 기사 링크 없음 ({page})'
            )

            break

        old = 0
        dated = 0

        for u in links:

            try:

                t, d, b = extract(fetch(u))

                if not d:
                    unknown += 1
                    continue

                dated += 1

                if d < start:
                    old += 1

                if not t or not start <= d <= end:
                    continue

                rows.append([
                    name,
                    t,
                    d.isoformat(),
                    u,
                    summary(t, b)
                ])

            except Exception as e:

                logs.append(
                    f'{name} 기사 {u}: {e}'
                )

        if dated and old == dated:
            break

        if not queue and 'articleList.html' in base:

            queue.append(
                page_url(base, len(visited) + 1)
            )

    logs.append(
        f'{name}: 목록 {len(visited)}개, '
        f'링크 {len(seen)}개, '
        f'기간 내 {len(rows)}개, '
        f'날짜 미확인 {unknown}개 제외'
    )

    return rows, logs


# ==========================================
# 중복 제거
# ==========================================

def dedup(rows):

    out = []
    titles = []
    urls = set()

    for r in rows:

        t = re.sub(
            r'[^가-힣a-z0-9]',
            '',
            r[1].lower()
        )

        if r[3] in urls or any(
            t == x or (
                min(len(t), len(x)) >= 15
                and SequenceMatcher(
                    None, t, x
                ).ratio() >= .93
            )
            for x in titles
        ):
            continue

        out.append(r)
        titles.append(t)
        urls.add(r[3])

    return out


# ==========================================
# Excel 생성
# ==========================================

def excel(df, logs):

    buf = io.BytesIO()

    with pd.ExcelWriter(
        buf,
        engine='openpyxl'
    ) as w:

        df.to_excel(
            w,
            index=False,
            sheet_name='뉴스 수집'
        )

        pd.DataFrame({
            '수집 기록': logs
        }).to_excel(
            w,
            index=False,
            sheet_name='수집 기록'
        )

        from openpyxl.styles import (
            Font, PatternFill, Alignment
        )

        from openpyxl.utils import get_column_letter

        for ws in w.book.worksheets:

            ws.freeze_panes = 'A2'
            ws.auto_filter.ref = ws.dimensions

            for c in ws[1]:

                c.font = Font(
                    bold=True,
                    color='FFFFFF'
                )

                c.fill = PatternFill(
                    'solid',
                    fgColor='176B52'
                )

            widths = (
                [18, 65, 15, 65, 65]
                if ws.title == '뉴스 수집'
                else [110]
            )

            for i, width in enumerate(widths, 1):

                ws.column_dimensions[
                    get_column_letter(i)
                ].width = width

            for row in ws.iter_rows(min_row=2):

                for c in row:

                    if c.data_type == 'f':
                        c.data_type = 's'

                    c.alignment = Alignment(
                        vertical='top',
                        wrap_text=True
                    )

    return buf.getvalue()


# ==========================================
# 수동 수집 프로그램
# ==========================================

def main():

    import streamlit as st

    st.set_page_config(
        page_title='NEWS CRAWLER',
        layout='wide'
    )

    st.title(
        'NEWS CRAWLER | 제약·바이오 뉴스 수집'
    )

    sites = st.multiselect(
        '언론사',
        list(SITES),
        default=list(SITES)
    )

    a, b = st.columns(2)

    start = a.date_input(
        '시작일',
        date.today()
    )

    end = b.date_input(
        '종료일',
        date.today()
    )

    inc = st.text_input(
        '포함 키워드 (쉼표 구분, 비우면 전체)'
    )

    exc = st.text_input(
        '제외 키워드 (쉼표 구분)'
    )

    remove = st.checkbox(
        '중복 제거',
        True
    )

    limit = st.number_input(
        '언론사별 최대 목록 페이지',
        1, 100, 20
    )

    st.info(
        '사이트별 접근 제한 및 목록 구조에 따라 '
        '일부 기사가 누락될 수 있습니다. '
        '날짜 미확인 기사는 제외하며 '
        '수집 기록을 확인하세요.'
    )

    if st.button(
        '뉴스 수집 시작',
        type='primary'
    ):

        if not sites or start > end:

            st.error(
                '언론사 및 기간을 확인하세요.'
            )

            return

        rows = []
        logs = []
        bar = st.progress(0)

        for i, name in enumerate(sites):

            with st.spinner(name + ' 수집 중'):

                r, l = crawl(
                    name,
                    SITES[name],
                    start,
                    end,
                    int(limit)
                )

                rows.extend(r)
                logs.extend(l)

            bar.progress(
                (i + 1) / len(sites)
            )

        def terms(s):

            return [
                x.strip().lower()
                for x in s.split(',')
                if x.strip()
            ]

        rows = [
            r for r in rows
            if (
                not terms(inc)
                or any(
                    x in ' '.join(r).lower()
                    for x in terms(inc)
                )
            )
            and not any(
                x in ' '.join(r).lower()
                for x in terms(exc)
            )
        ]

        if remove:
            rows = dedup(rows)

        df = pd.DataFrame(
            rows,
            columns=COLS
        ).sort_values(
            '작성일',
            ascending=False
        )

        st.session_state['result'] = (
            df,
            logs,
            excel(df, logs)
        )

    if 'result' in st.session_state:

        df, logs, data = st.session_state['result']

        st.metric('수집 기사', len(df))

        st.dataframe(
            df,
            use_container_width=True
        )

        st.download_button(
            'Excel 다운로드',
            data,
            '뉴스_수집.xlsx',
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )

        st.download_button(
            'HTML 다운로드',
            render_html(
                df.values.tolist(),
                logs
            ),
            'newsletter.html',
            'text/html'
        )

        st.text('\n'.join(logs))


def render_html(rows, logs=()):

    from html import escape

    e = lambda x: escape(str(x), quote=True)

    cards = []

    for source, title, day, url, brief in rows:

        if urlsplit(url).scheme not in ('https', 'http'):
            continue

        summary_html = (
            f'<p>{e(brief)}</p>'
            if brief and '요약 검토 필요' not in str(brief)
            else ''
        )

        cards.append(
            f'<article>'
            f'<small>{e(source)} · {e(day)}</small>'
            f'<h2>{e(title)}</h2>'
            f'{summary_html}'
            f'<a href="{e(url)}" '
            f'rel="noopener noreferrer" '
            f'target="_blank">기사 원문</a>'
            f'</article>'
        )

    return (
        '<!doctype html>'
        '<html lang="ko">'
        '<meta charset="utf-8">'
        '<meta name="viewport" '
        'content="width=device-width,initial-scale=1">'
        '<title>Industry Insight</title>'
        '<style>'
        'body{font:16px system-ui;margin:0;'
        'background:#f4f7f5;color:#18352a}'
        'header,main{max-width:900px;margin:auto;padding:24px}'
        'article{background:white;padding:20px;'
        'margin:12px 0;border-radius:8px}'
        'h2{font-size:19px}'
        'a{color:#176b52}'
        'small{color:#52685e}'
        '</style>'
        '<header>'
        '<h1>Industry Insight</h1>'
        '<p>제약 · 바이오 · 헬스케어 | '
        + str(len(rows)) +
        '건</p>'
        '<input id="q" placeholder="기사 검색" '
        'oninput="document.querySelectorAll(\'article\')'
        '.forEach(a=>a.hidden='
        '!a.textContent.toLowerCase()'
        '.includes(this.value.toLowerCase()))">'
        '</header>'
        '<main>'
        + (
            ''.join(cards)
            or '<p>표시할 기사가 없습니다.</p>'
        ) +
        '</main></html>'
    )


if __name__ == '__main__':
    main()
