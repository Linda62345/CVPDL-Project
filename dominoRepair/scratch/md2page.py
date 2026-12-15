"""README.md -> 單頁 HTML（只處理 README 用到的語法），並在各節後面插入開會用的圖。"""
import html, os, re, shutil, sys
SRC = '/home/yoyo/Desktop/Albert/cv_Final/CVPDL-Project/dominoRepair/README.md'
FIG = '/home/yoyo/Desktop/Albert/cv_Final/CVPDL-Project/dominoRepair/review/meeting'
OUT = sys.argv[1]
os.makedirs(os.path.join(OUT, 'fig'), exist_ok=True)
FIGS = {  # 插在哪一節標題之後的內容結尾
    '### 1.': [('1_原版_足球_換seed.jpg', 'f1a.jpg', '原版：踢足球換 seed'), ('1_原版_燈泡_換seed.jpg', 'f1b.jpg', '原版：吊燈泡換 seed')],
    '### 2.': [('2_鎖住目標物_燈泡.jpg', 'f2a.jpg', '鎖住目標物：吊燈泡'), ('2_鎖住目標物_撞球.jpg', 'f2b.jpg', '鎖住目標物：球桿撞球')],
    '### 3.': [('3_直接接續_三回合.jpg', 'f3a.jpg', '直接接續：每回合結束的畫面'), ('3_直接接續_西洋棋第三回合.jpg', 'f3b.jpg', '直接接續：西洋棋第三回合')],
    '### 4.': [('4_第一層記憶_起始圖.jpg', 'f4.jpg', '第一層：下一回合起始圖怎麼來')],
    '### 5.': [('11_走樣隨回合累積.png', 'f11.png', '背景走樣隨回合累積（第 1～4 回合）'), ('5_第二回合_直接接續_vs_第一層.jpg', 'f5.jpg', '第二回合結束：直接接續 vs 第一層')],
    '### 7.': [('9_新場景_第2回合.jpg', 'f9.jpg', '新場景：第 2 回合結束'), ('10_擺錘失敗分析_seed0.jpg', 'f10a.jpg', '擺錘第 3 回合失敗分析（seed 0）'), ('10_擺錘失敗分析_seed1.jpg', 'f10b.jpg', '擺錘第 3 回合失敗分析（seed 1）')],
    '### 6.': [('6_第二層_物體清單.jpg', 'f6.jpg', '第二層：物體清單'), ('7_第二層_找出清單外的東西.jpg', 'f7.jpg', '第二層：找出多出來的東西（直接接續版）'), ('8_第二層_哈密瓜第3回合.jpg', 'f8.jpg', '第二層的生成結果：哈密瓜第 3 回合')],
}
for figs in FIGS.values():
    for src, dst, _ in figs:
        shutil.copy(os.path.join(FIG, src), os.path.join(OUT, 'fig', dst))

def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r'`([^`]+)`', lambda m: '<code>' + m.group(1) + '</code>', t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', lambda m: m.group(1) if not m.group(2).startswith('http') else f'<a href="{m.group(2)}">{m.group(1)}</a>', t)
    return t

lines = open(SRC, encoding='utf-8').read().split('\n')
out, i, toc, pending = [], 0, [], None
hcount = [0]
def flush_figs():
    global pending
    if pending:
        for _, dst, cap in FIGS[pending]:
            out.append(f'<figure><img src="fig/{dst}" alt="{cap}" loading="lazy"><figcaption>{cap}</figcaption></figure>')
        pending = None
appendix = False
while i < len(lines):
    l = lines[i]
    if l.startswith('```'):
        j = i + 1; buf = []
        while j < len(lines) and not lines[j].startswith('```'):
            buf.append(lines[j]); j += 1
        out.append('<div class="scroll"><pre><code>' + html.escape('\n'.join(buf)) + '</code></pre></div>'); i = j + 1; continue
    m = re.match(r'^(#{1,4}) (.*)', l)
    if m:
        flush_figs()
        lvl, text = len(m.group(1)), m.group(2)
        if lvl == 1 and i > 0:
            appendix = True
            out.append('<details class="appendix"><summary>' + inline(text) + '</summary>')
            i += 1; continue
        if lvl == 1:
            out.append('<h1>' + inline(text) + '</h1>'); i += 1; continue
        hcount[0] += 1; hid = 'h%d' % hcount[0]
        if lvl == 2 and not appendix:
            toc.append((hid, text))
        out.append(f'<h{lvl} id="{hid}">' + inline(text) + f'</h{lvl}>')
        for key in FIGS:
            if l.startswith(key):
                pending = key
        i += 1; continue
    if l.startswith('|'):
        rows = []
        while i < len(lines) and lines[i].startswith('|'):
            rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')]); i += 1
        h, body = rows[0], [r for r in rows[2:]]
        t = '<div class="scroll"><table><thead><tr>' + ''.join('<th>' + inline(c) + '</th>' for c in h) + '</tr></thead><tbody>'
        t += ''.join('<tr>' + ''.join('<td>' + inline(c) + '</td>' for c in r) + '</tr>' for r in body) + '</tbody></table></div>'
        out.append(t); continue
    if l.startswith('>'):
        buf = []
        while i < len(lines) and lines[i].startswith('>'):
            buf.append(lines[i].lstrip('> ').rstrip()); i += 1
        out.append('<aside class="note">' + '<br>'.join(inline(b) for b in buf) + '</aside>'); continue
    if re.match(r'^\s*(- |\d+\. )', l):
        items = []
        while i < len(lines) and (re.match(r'^\s*(- |\d+\. )', lines[i]) or (lines[i].startswith('   ') and lines[i].strip())):
            items.append(lines[i]); i += 1
        def build(items, base):
            ordered = bool(re.match(r'^\s*\d+\. ', items[0]))
            tag = 'ol' if ordered else 'ul'
            res, k = [f'<{tag}>'], 0
            while k < len(items):
                ind = len(items[k]) - len(items[k].lstrip())
                txt = re.sub(r'^\s*(- |\d+\. )', '', items[k])
                k += 1; sub = []
                while k < len(items) and len(items[k]) - len(items[k].lstrip()) > ind:
                    sub.append(items[k]); k += 1
                cont = [s for s in sub if not re.match(r'^\s*(- |\d+\. )', s)]
                subl = [s for s in sub if re.match(r'^\s*(- |\d+\. )', s)]
                res.append('<li>' + inline(txt) + ''.join(' ' + inline(c.strip()) for c in cont) + (build(subl, ind + 1) if subl else '') + '</li>')
            return ''.join(res) + f'</{tag}>'
        out.append(build(items, 0)); continue
    if l.strip() == '---':
        flush_figs(); i += 1; continue
    if l.strip():
        buf = []
        while i < len(lines) and lines[i].strip() and not re.match(r'^(#|\||>|```|\s*- |\s*\d+\. )', lines[i]):
            buf.append(lines[i].strip()); i += 1
        out.append('<p>' + inline(' '.join(buf)) + '</p>'); continue
    i += 1
flush_figs()
if appendix:
    out.append('</details>')
nav = '<nav class="toc" aria-label="目錄"><p class="toc-h">目錄</p><ol>' + ''.join(f'<li><a href="#{h}">{inline(t)}</a></li>' for h, t in toc) + '</ol></nav>'
body = '\n'.join(out)
body = body.replace('</h1>', '</h1>' + '', 1)
tpl = open(os.path.join(os.path.dirname(__file__), 'page_tpl.html'), encoding='utf-8').read()
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(tpl.replace('%%NAV%%', nav).replace('%%BODY%%', body))
print('ok', len(toc), 'sections')
