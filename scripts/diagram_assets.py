"""Render public diagram data as accessible HTML and standalone, local SVGs."""
from html import escape
import json
import re
from pathlib import Path
import unicodedata


def read_diagrams(root):
    return json.loads((root / 'diagrams' / 'content.json').read_text(encoding='utf-8'))


def render_diagram(root, path, description):
    key = Path(path).stem
    data = read_diagrams(root)[key]
    label = 'diagram-' + key
    parts = [f'<figure class="diagram" aria-labelledby="{label}">',
             f'<figcaption id="{label}"><span class="diagram-label">{escape(data["label"])}</span><strong>{escape(data["title"])}</strong></figcaption>']
    for lane in data['lanes']:
        parts.append('<div class="diagram-lane">')
        if lane.get('label'):
            parts.append('<p class="lane-label">' + escape(lane['label']) + '</p>')
        parts.append('<ol class="flow-steps" role="list">')
        for index, step in enumerate(lane['steps'], 1):
            parts.append('<li><span class="step-index" aria-hidden="true">' + f'{index:02}' + '</span><strong>' + escape(step['title']) + '</strong><span class="step-detail">' + escape(step['detail']) + '</span></li>')
        parts.append('</ol></div>')
    if data.get('return'):
        parts.append('<p class="diagram-return"><span aria-hidden="true">↶</span> ' + escape(data['return']) + '</p>')
    parts.append('<p class="diagram-note">' + escape(data['note']) + '</p>')
    parts.append('<div class="diagram-links"><a href="' + path + '" aria-label="' + escape(description, quote=True) + 'を図だけで表示">図だけ表示<span aria-hidden="true"> ↗</span></a><a href="diagrams/' + key + '.png" download aria-label="' + escape(description, quote=True) + 'を画像として保存">画像を保存<span aria-hidden="true"> ↓</span></a></div></figure>')
    return ''.join(parts)


def wrap(text, limit):
    lines, line, width = [], '', 0
    for char in text:
        size = 2 if unicodedata.east_asian_width(char) in ('W', 'F', 'A') else 1
        if width + size > limit and line:
            lines.append(line); line, width = '', 0
        line += char; width += size
    return lines + ([line] if line else [])


def svg_text(x, y, text, size=17, color='#233648', weight=400, limit=90):
    lines = wrap(text, limit)
    spans = ''.join(f'<tspan x="{x}" dy="{0 if i == 0 else size * 1.6}">{escape(line)}</tspan>' for i, line in enumerate(lines))
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}">{spans}</text>'


def write_svgs(root):
    for key, data in read_diagrams(root).items():
        assert re.fullmatch(r'[a-z]+(?:-[a-z]+)*', key), key
        assert data['lanes'] and all(2 <= len(lane['steps']) <= 5 for lane in data['lanes'])
        width, margin, gap, node_height = 1200, 44, 30, 154
        lane_height = 218
        extra = 40 if data.get('return') else 0
        note_lines = wrap(data['note'], 118)
        height = 150 + len(data['lanes']) * lane_height + extra + 32 * len(note_lines) + 25
        description = '。'.join((lane.get('label', '') + '：' if lane.get('label') else '') + ' → '.join(step['title'] + '：' + step['detail'] for step in lane['steps']) for lane in data['lanes']) + '。' + data['note']
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
                 '<title id="title">' + escape(data['title']) + '</title><desc id="desc">' + escape(description) + '</desc>',
                 '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Yu Gothic",Meiryo,sans-serif}svg{background:#f6f4ee}</style>',
                 f'<rect width="{width}" height="{height}" fill="#f6f4ee"/>',
                 '<path d="M44 30h30" stroke="#a7552d"/>',
                 svg_text(85, 36, data['label'], 15, '#a7552d'),
                 svg_text(margin, 88, data['title'], 29, weight=650)]
        for lane_index, lane in enumerate(data['lanes']):
            y = 142 + lane_index * lane_height
            if lane.get('label'):
                parts.append(svg_text(margin, y - 15, lane['label'], 16, '#a7552d', 600))
            steps = lane['steps']
            node_width = (width - margin * 2 - gap * (len(steps) - 1)) / len(steps)
            for index, step in enumerate(steps):
                x = margin + index * (node_width + gap)
                parts.append('<g data-step="true">')
                parts.append(f'<rect x="{x}" y="{y}" width="{node_width}" height="{node_height}" rx="5" fill="#fffef9" stroke="#cbd2c8"/>')
                parts.append(svg_text(x + 17, y + 27, f'{index + 1:02}', 13, '#a7552d', 600))
                parts.append(svg_text(x + 17, y + 58, step['title'], 20, weight=650, limit=int((node_width - 34) / 10.5)))
                title_rows = len(wrap(step['title'], int((node_width - 34) / 10.5)))
                parts.append(svg_text(x + 17, y + 90 + (title_rows - 1) * 23, step['detail'], 16, '#59645f', limit=int((node_width - 34) / 8.3)))
                parts.append('</g>')
                if index < len(steps) - 1:
                    ax, ay = x + node_width + 6, y + node_height / 2
                    parts.append(f'<path d="M{ax} {ay}h18m-6-5 6 5-6 5" fill="none" stroke="#a7552d" stroke-width="1.6"/>')
        end_y = 142 + len(data['lanes']) * lane_height - 30
        if data.get('return'):
            parts.append(f'<path d="M{width-margin} {end_y-15}v9H{margin}m7-5-7 5 7 5" fill="none" stroke="#a7552d" stroke-width="1.5"/>')
            parts.append(svg_text(margin, end_y + 22, data['return'], 16, '#a7552d', 600))
            end_y += 40
        parts.append(svg_text(margin, end_y + 38, data['note'], 16, '#59645f', limit=118))
        parts.append('</svg>')
        (root / 'diagrams' / (key + '.svg')).write_text(''.join(parts), encoding='utf-8', newline='\n')
