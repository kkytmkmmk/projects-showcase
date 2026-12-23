"""Build the three static reading pages from Markdown using only Python's stdlib.

Run from the repository: python scripts/build.py
No services, credentials, app data or external network are used.
"""
from html import escape
from pathlib import Path
import re
import struct
import unicodedata
from diagram_assets import write_svgs, render_diagram

ROOT = Path(__file__).resolve().parent.parent
write_svgs(ROOT)
PAGES = [
    ('README.md', 'index.html', 'つくったもの', '概要', '日常の道具と趣味のアプリ'),
    ('development-notes.md', 'notes.html', '開発メモ', '開発メモ', 'つくってわかったこと'),
    ('technical-notes.md', 'technical.html', '技術と無料枠', '技術メモ', '構成と運用の考え方'),
]
ROUTES = {source: target for source, target, *_ in PAGES}
CATEGORIES = {
    'Daily Brief': '情報をまとめる', 'YouTube Checker': '情報をまとめる',
    'Sports Calendar': '情報をまとめる', 'Idea Box': '記録を整理する',
    'Anime Note': '趣味を記録する', 'MF Dashboard': '暮らしを確かめる',
    '雀卓ノート': '遊ぶ・練習する', 'Quiz Note': '遊ぶ・学ぶ',
    '住まいウォッチ': '暮らしを確かめる',
    'Cooking Note': '料理と食費を整える',
    'Home Twin': '住まいの構想を育てる',
    '車いすバスケ 映像レビュー': 'スポーツを振り返る',
    'OSS Log': '取り組みを振り返る',
}


def inline(text):
    text = escape(text)

    def link(match):
        label, url = match.groups()
        assert url in ROUTES or url.startswith('https://'), url
        target = ROUTES.get(url, url)
        rel = ' rel="noreferrer"' if url.startswith('https://') else ''
        return f'<a href="{escape(target, quote=True)}"{rel}>{label}</a>'

    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', link, text)
    return re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)


def section_id(title):
    text = unicodedata.normalize('NFKC', title).lower()
    return 'section-' + re.sub(r'[^\w\u3040-\u30ff\u3400-\u9fff]+', '-', text).strip('-')


def figure(line):
    diagram = re.fullmatch(r'!\[([^\]]+)\]\((diagrams/[a-z-]+\.svg)\)', line)
    if diagram:
        return render_diagram(ROOT, diagram[2], diagram[1])
    match = re.fullmatch(r'!\[([^\]]+)\]\((images/[A-Za-z0-9._-]+)\)', line)
    assert match, line
    caption, path = match.groups()
    data = (ROOT / path).read_bytes()
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    width, height = struct.unpack('>II', data[16:24])
    return (f'<figure class="screen"><a class="screen-link" href="{path}" aria-label="画像を拡大して表示">'
            '<span class="screen-bar" aria-hidden="true"><span>紹介用の画面</span><span>拡大 ↗</span></span>'
            f'<img src="{path}" alt="{escape(caption, quote=True)}" width="{width}" height="{height}" loading="lazy"></a></figure>')


def parse(text):
    blocks, paragraph = [], []
    lines, i = text.splitlines(), 0

    def flush():
        if paragraph:
            blocks.append(('p', ' '.join(paragraph)))
            paragraph.clear()

    while i < len(lines):
        line = lines[i]
        if not line:
            flush(); i += 1; continue
        if line.startswith('```'):
            flush(); rows = []; i += 1
            while i < len(lines) and not lines[i].startswith('```'):
                rows.append(lines[i]); i += 1
            assert i < len(lines), 'Unclosed code block'
            blocks.append(('code', '\n'.join(rows))); i += 1; continue
        if line.startswith('| '):
            flush(); rows = []
            while i < len(lines) and lines[i].startswith('| '):
                rows.append([x.strip() for x in lines[i].strip().strip('|').split('|')]); i += 1
            assert len(rows) >= 2 and all(re.fullmatch(r':?-+:?', x) for x in rows[1])
            blocks.append(('table', rows)); continue
        if line.startswith('- '):
            flush(); rows = []
            while i < len(lines) and lines[i].startswith('- '):
                rows.append(lines[i][2:]); i += 1
            blocks.append(('list', rows)); continue
        if line.startswith('!['):
            flush(); blocks.append(('image', line))
        elif line.startswith('#'):
            flush(); match = re.fullmatch(r'(#{1,3}) (.+)', line); assert match
            blocks.append(('h' + str(len(match[1])), match[2]))
        else:
            paragraph.append(line)
        i += 1
    flush()
    return blocks


def render(blocks, overview=False):
    html, number = [], 0
    for kind, value in blocks:
        if kind == 'p':
            html.append('<p>' + inline(value) + '</p>')
        elif kind == 'h2':
            number += 1
            html.append(f'<h2 id="{section_id(value)}"><span class="section-number" aria-hidden="true">{number:02}</span>{inline(value)}</h2>')
        elif kind == 'h3':
            html.append('<h3>' + inline(value) + '</h3>')
        elif kind == 'list' and overview and all('：' in row and row.split('：', 1)[0] in CATEGORIES for row in value):
            html.append('<div class="project-grid">')
            for row in value:
                title, description = row.split('：', 1)
                html.append('<article class="project"><p class="project-category">' + CATEGORIES[title] + '</p><h3>' + escape(title) + '</h3><p>' + inline(description) + '</p></article>')
            html.append('</div>')
        elif kind == 'list':
            html.append('<ul>' + ''.join('<li>' + inline(row) + '</li>' for row in value) + '</ul>')
        elif kind == 'image':
            html.append(figure(value))
        elif kind == 'code':
            html.append('<pre><code>' + escape(value) + '</code></pre>')
        elif kind == 'table':
            html.append('<div class="table-wrap"><table><thead><tr>' + ''.join('<th scope="col">' + inline(c) + '</th>' for c in value[0]) + '</tr></thead><tbody>')
            for row in value[2:]:
                html.append('<tr>' + ''.join('<td>' + inline(c) + '</td>' for c in row) + '</tr>')
            html.append('</tbody></table></div>')
        else:
            raise ValueError(kind)
    return ''.join(html)


for source, target, label, kind, subtitle in PAGES:
    blocks = parse((ROOT / source).read_text(encoding='utf-8'))
    assert blocks[0][0] == 'h1'
    title = blocks.pop(0)[1]
    intro = []
    while blocks and blocks[0][0] == 'p':
        intro.append(blocks.pop(0))
    headings = [text for key, text in blocks if key == 'h2']
    toc_items = ''.join(f'<a href="#{section_id(text)}"><span aria-hidden="true">{index:02}</span>{inline(text)}</a>' for index, text in enumerate(headings, 1))
    nav = ''.join(f'<a href="{href}"' + (' aria-current="page"' if href == target else '') + f'>{name}</a>' for _, href, name, *_ in PAGES)
    current = [p[1] for p in PAGES].index(target)
    following = PAGES[(current + 1) % len(PAGES)]
    hero_image = ''
    if target == 'index.html':
        # Reuse the existing approved figure once, at the top of the overview.
        index = next(i for i, block in enumerate(blocks) if block[0] == 'image' and '01-showcase-demo.png' in block[1])
        image = blocks.pop(index)
        caption = blocks.pop(index) if index < len(blocks) and blocks[index][0] == 'p' else None
        hero_image = '<div class="hero-image">' + figure(image[1]).replace('loading="lazy"', 'loading="eager"') + ('<p class="image-caption">' + inline(caption[1]) + '</p>' if caption else '') + '</div>'
    hero = '<div class="hero-copy"><p class="eyebrow">' + escape(subtitle) + '</p><h1>' + escape(title) + '</h1>' + render(intro) + '</div>'
    page_class = 'overview' if target == 'index.html' else 'reading-page'
    hero = '<section class="hero ' + ('hero-overview' if hero_image else '') + '" aria-label="ページの紹介">' + hero + hero_image + '</section>'
    toc = '<aside class="toc" aria-label="目次"><p>このページの内容</p>' + toc_items + '</aside>'
    mobile_toc = '<details class="toc-mobile"><summary>このページの目次</summary><nav aria-label="目次">' + toc_items + '</nav></details>'
    if target == 'index.html':
        content = '<div class="overview-body">' + render(blocks, True) + '</div>'
    else:
        content = '<div class="reading-layout">' + toc + '<article class="article-body">' + mobile_toc + render(blocks) + '</article></div>'
    pager = '<a class="next-page" href="' + following[1] + '"><span>続けて読む</span><strong>' + following[2] + '</strong><span aria-hidden="true">↗</span></a>'
    page = '<!doctype html>\n<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta name="robots" content="noindex,nofollow,noarchive,noimageindex"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src \'self\'; style-src \'self\'; base-uri \'none\'; form-action \'none\'"><title>' + escape(title) + '</title><meta name="description" content="個人用Webアプリの紹介と開発メモ。無料枠、AI APIに依存しない処理、テストや配信の考え方をまとめています。"><link rel="stylesheet" href="style.css"></head><body class="' + page_class + '"><a class="skip" href="#content">本文へ</a><header class="masthead"><a class="site-name" href="index.html"><span class="site-mark" aria-hidden="true">つ</span><span>自作アプリと<br>開発の記録</span></a><nav class="page-nav" aria-label="ページ移動">' + nav + '</nav></header><main id="content">' + hero + content + pager + '</main><footer><p>掲載画像と数値は紹介・検証用のデモです。</p><a href="https://github.com/kkytmkmmk/projects-showcase#readme" rel="noreferrer">GitHubで原稿を読む <span aria-hidden="true">↗</span></a></footer></body></html>\n'
    (ROOT / target).write_text(page, encoding='utf-8', newline='\n')
print('Built overview, development notes, technical notes and local diagram SVGs.')
