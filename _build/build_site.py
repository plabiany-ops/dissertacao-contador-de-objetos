import os, re, copy, html, posixpath
from bs4 import BeautifulSoup, Tag, NavigableString
from PIL import Image

ROOT = os.path.expanduser('~/dissertacao-contador-de-objetos')
BUILD = os.path.join(ROOT, '_build')
WEB = os.path.join(BUILD, 'web')

CHAPTERS = [
    dict(slug='01-introducao', hid='introdução', num=1, title='Introdução'),
    dict(slug='02-revisao-bibliografica', hid='chap:am', num=2, title='Revisão Bibliográfica'),
    dict(slug='03-metodo-proposto', hid='sec:MetodoPrincipal', num=3, title='Método Proposto'),
    dict(slug='04-experimentos-e-resultados', hid='chap:experimentos', num=4, title='Experimentos e Resultados'),
    dict(slug='05-conclusoes', hid='chap:conclusoes', num=5, title='Conclusões'),
]

PDF2PNG = {
    'image/model.pdf': 'image/model.png',
    'image/VD.pdf': 'image/VD.png',
    'image/heatmap2.pdf': 'image/heatmap2.png',
    'image/VID06_frame000147.pdf': 'image/VID06_frame000147.png',
    'image/VE.pdf': 'image/VE.png',
}

def strip_comments(s):
    out = []
    for line in s.splitlines(True):
        res = ''
        i = 0
        while i < len(line):
            c = line[i]
            if c == '%' and (i == 0 or line[i-1] != '\\'):
                break
            res += c
            i += 1
        if '%' in line[i:i+1] and res.strip() == '':
            continue
        out.append(res.rstrip() + ('\n' if line.endswith('\n') else ''))
    return ''.join(out)

def parse_width(opts):
    m = re.search(r'width\s*=\s*([0-9.]+)\\(?:textwidth|columnwidth)', opts or '')
    if m:
        return max(8, min(100, int(round(float(m.group(1)) * 100))))
    return None

def inline_latex_to_html(t):
    t = (t or '').strip()
    t = re.sub(r'\\textit\{([^{}]*)\}', r'<em>\1</em>', t)
    t = re.sub(r'\\textbf\{([^{}]*)\}', r'<strong>\1</strong>', t)
    t = t.replace('$\\sigma = 1.5$', 'σ = 1.5').replace('$\\sigma = 2.5$', 'σ = 2.5')
    t = re.sub(r'\$([^$]*)\$', r'\1', t)
    t = re.sub(r'\\[a-zA-Z]+\s*', '', t)
    t = t.replace('{', '').replace('}', '')
    return t.strip()

def parse_labels():
    labels = {}
    for fn in os.listdir(BUILD):
        if not fn.endswith('.aux'):
            continue
        text = open(os.path.join(BUILD, fn), encoding='utf-8', errors='replace').read()
        for m in re.finditer(r'\\newlabel\{([^}]+)\}\{\{([^}]*)\}', text):
            labels[m.group(1)] = m.group(2)
    return labels

def parse_toc():
    toc = {}
    path = os.path.join(BUILD, 'tese.toc')
    current = None
    for line in open(path, encoding='utf-8', errors='replace'):
        m = re.search(r'\\contentsline \{(chapter|section|subsection|subsubsection)\}\{\\numberline \{([^}]*)\}', line)
        if not m:
            continue
        level, num = m.group(1), m.group(2)
        if level == 'chapter':
            current = int(num)
            toc[current] = {'sections': [], 'subsections': [], 'subsubsections': []}
        elif current is not None:
            if level == 'section':
                toc[current]['sections'].append(num)
            elif level == 'subsection':
                toc[current]['subsections'].append(num)
            elif level == 'subsubsection':
                toc[current]['subsubsections'].append(num)
    return toc

def parse_figmeta():
    meta = {}
    files = ['1_introducao.tex','2_am.tex','3_ranking.tex','4_roc.tex','5_calibracao.tex','7_conclusoes.tex']
    for fn in files:
        s = strip_comments(open(os.path.join(BUILD, fn), encoding='utf-8').read())
        for m in re.finditer(r'\\begin\{figure\*?\}(.*?)\\end\{figure\*?\}', s, re.S):
            block = m.group(1)
            lm = re.search(r'\\label\{([^}]+)\}', block)
            if not lm:
                continue
            label = lm.group(1)
            items = []
            for sm in re.finditer(r'\\subfloat(?:\[([^\]]*)\])?\s*\{\s*(\\includegraphics(?:\[([^\]]*)\])?\s*\{([^}]+)\})\s*\}', block, re.S):
                cap = sm.group(1) or ''
                opts = sm.group(3) or ''
                path = sm.group(4).strip()
                path = PDF2PNG.get(path, path)
                items.append(dict(path=path, width=parse_width(opts), cap=cap))
            if not items:
                for im in re.finditer(r'\\includegraphics(?:\[([^\]]*)\])?\s*\{([^}]+)\}', block, re.S):
                    opts = im.group(1) or ''
                    path = im.group(2).strip()
                    path = PDF2PNG.get(path, path)
                    items.append(dict(path=path, width=parse_width(opts), cap=''))
            meta[label] = items
    return meta

def append_html(tag, s):
    frag = BeautifulSoup(s, 'html.parser')
    for child in list(frag.contents):
        tag.append(child.extract())

LABELS = parse_labels()
TOC = parse_toc()
FIGMETA = parse_figmeta()

soup = BeautifulSoup(open(os.path.join(WEB, 'tese.html'), encoding='utf-8').read(), 'html.parser')

DEDICATION = ''
ded_path = os.path.join(BUILD, 'agradecimentos.tex')
if os.path.exists(ded_path):
    raw = open(ded_path, encoding='utf-8').read()
    m = re.search(r'\\begin\{flushright\}(.*?)\\end\{flushright\}', raw, re.S)
    if m:
        block = m.group(1)
        block = re.sub(r'\\vspace\{[^}]*\}', '\n\n', block)
        block = re.sub(r'\\it\b', '', block)
        block = block.replace('\\\\', '\n')
        lines = [re.sub(r'[ \t]+', ' ', ln).strip() for ln in block.splitlines()]
        out = []
        for ln in lines:
            if not ln and (not out or not out[-1]):
                continue
            out.append(ln)
        DEDICATION = '\n'.join(out).strip()

def section_nodes(h):
    nodes = []
    for s in h.next_siblings:
        if isinstance(s, Tag) and (s.name == 'h1' or s.get('id') == 'refs'):
            break
        nodes.append(copy.deepcopy(s))
    return nodes

def build_fragment(nodes):
    frag = BeautifulSoup('', 'html.parser')
    for n in nodes:
        frag.append(n)
    return frag

def number_headings(frag, cnum):
    secs = iter(TOC.get(cnum, {}).get('sections', []))
    subs = iter(TOC.get(cnum, {}).get('subsections', []))
    subsubs = iter(TOC.get(cnum, {}).get('subsubsections', []))
    outline = []
    for h in frag.find_all(['h2', 'h3', 'h4']):
        text = h.get_text(' ', strip=True)
        num = None
        try:
            if h.name == 'h2':
                num = next(secs)
            elif h.name == 'h3':
                num = next(subs)
            else:
                num = next(subsubs)
        except StopIteration:
            num = LABELS.get(h.get('id'))
        h['class'] = list(h.get('class', [])) + ['section-title']
        if num:
            span = frag.new_tag('span', class_='sec-num')
            span.string = str(num)
            h.insert(0, span)
            h.insert(1, NavigableString(' '))
        outline.append((h.name, h.get('id'), str(num) if num else '', text))
    return outline

def fix_class_attrs(frag):
    for el in frag.find_all(True):
        if 'class_' in el.attrs:
            val = el.attrs.pop('class_')
            if isinstance(val, str):
                val = val.split()
            el['class'] = val

def fix_equations(frag):
    for m in frag.find_all('math', attrs={'display': 'block'}):
        ann = m.find('annotation')
        if not ann:
            continue
        lm = re.search(r'\\label\{([^}]+)\}', ann.get_text())
        if not lm:
            continue
        label = lm.group(1)
        m['id'] = label
        num = LABELS.get(label)
        if not num:
            continue
        parent = m.parent
        if parent and parent.name == 'p':
            parent['class'] = list(parent.get('class', [])) + ['eq-line']
            span = frag.new_tag('span', class_='eq-num')
            span.string = f'({num})'
            parent.append(span)

def fix_missing_citations(frag):
    for span in frag.find_all('span', class_='citation'):
        if 'f1' not in (span.get('data-cites') or ''):
            continue
        prev = span.previous_sibling
        span.extract()
        if isinstance(prev, NavigableString) and prev.endswith('0 '):
            prev.replace_with(prev[:-1])

def restructure(frag):
    for fig in frag.find_all('figure'):
        label = fig.get('id')
        imgs = fig.find_all('img')
        items = FIGMETA.get(label, [])
        cap = fig.find('figcaption')
        if cap:
            cap.extract()
        for child in list(fig.children):
            child.extract()
        if imgs:
            subfigs = frag.new_tag('div', class_='subfigs')
            for i, img in enumerate(imgs):
                meta = items[i] if i < len(items) else None
                sub = frag.new_tag('div', class_='subfig')
                if meta and meta.get('width'):
                    w = meta['width']
                    sub['style'] = f'flex:0 1 {w}%;max-width:{w}%'
                img['class'] = list(img.get('class', [])) + ['figimg']
                img['loading'] = 'lazy'
                if meta and meta.get('cap'):
                    img['alt'] = inline_latex_to_html(meta['cap'])
                sub.append(img)
                if meta and meta.get('cap'):
                    capspan = frag.new_tag('span', class_='subcap')
                    append_html(capspan, inline_latex_to_html(meta['cap']))
                    sub.append(capspan)
                subfigs.append(sub)
            fig.append(subfigs)
        if cap:
            num = LABELS.get(label)
            if num:
                p = frag.new_tag('span', class_='fig-num')
                p.string = f'Figura {num}.'
                cap.insert(0, p)
                cap.insert(1, NavigableString(' '))
            fig.append(cap)
        fig['class'] = list(fig.get('class', [])) + ['figura']

    for table in frag.find_all('table'):
        tid = table.get('id')
        cap = table.find('caption')
        if cap and tid and LABELS.get(tid):
            p = frag.new_tag('span', class_='tab-num')
            p.string = f'Tabela {LABELS[tid]}.'
            cap.insert(0, p)
            cap.insert(1, NavigableString(' '))
        table['class'] = list(table.get('class', [])) + ['tabela']
        wrap = frag.new_tag('div', class_='table-wrap')
        table.wrap(wrap)

    for table in frag.find_all('table'):
        rows = table.find_all('tr')
        if len(rows) < 2:
            continue
        for tr in rows:
            for cell in tr.find_all(['th', 'td'], recursive=False):
                if re.fullmatch(r'\d+-\d+', cell.get_text(strip=True)):
                    cell.decompose()
        r0 = rows[0].find_all(['th', 'td'], recursive=False)
        r1 = rows[1].find_all(['th', 'td'], recursive=False)
        if r1 and not r1[0].get_text(strip=True):
            r1[0].decompose()
            r1 = rows[1].find_all(['th', 'td'], recursive=False)
        if r0 and r1 and len(r0) == len(r1) // 2 + 1:
            r0[0]['rowspan'] = '2'

def prepare_images():
    srcs = set()
    for img in soup.find_all('img'):
        src = img.get('src', '')
        if src.startswith('image/'):
            srcs.add(src)
    total = 0
    for src in sorted(srcs):
        srcpath = os.path.join(WEB, src)
        dst = os.path.join(ROOT, 'assets', 'figuras', src[len('image/'):])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        im = Image.open(srcpath)
        if im.width > 1600:
            h = round(im.height * 1600 / im.width)
            im = im.resize((1600, h), Image.LANCZOS)
        if dst.lower().endswith(('.jpg', '.jpeg')):
            im.convert('RGB').save(dst, quality=88, optimize=True, progressive=True)
        else:
            im.save(dst, optimize=True)
        total += os.path.getsize(dst)
    print(f'imagens: {len(srcs)} arquivos, {total/1024/1024:.2f} MB')

def collect_figures():
    entries = []
    for ch in CHAPTERS:
        h = soup.find('h1', id=ch['hid'])
        for s in h.next_siblings:
            if isinstance(s, Tag) and (s.name == 'h1' or s.get('id') == 'refs'):
                break
            if isinstance(s, Tag) and s.name == 'figure':
                label = s.get('id')
                cap = s.find('figcaption')
                cap_html = cap.decode_contents() if cap else ''
                imgs = s.find_all('img')
                items = FIGMETA.get(label, [])
                media = []
                for i, img in enumerate(imgs):
                    meta = items[i] if i < len(items) else None
                    media.append(dict(
                        src=img.get('src', ''),
                        width=meta.get('width') if meta else None,
                        cap=inline_latex_to_html(meta.get('cap', '')) if meta else '',
                    ))
                entries.append(dict(label=label, num=LABELS.get(label), caption=cap_html,
                                    media=media, chapter=ch))
    return entries

FIGURE_ENTRIES = collect_figures()

def build_chapter(ch):
    h = soup.find('h1', id=ch['hid'])
    frag = build_fragment(section_nodes(h))
    outline = number_headings(frag, ch['num'])
    fix_equations(frag)
    fix_missing_citations(frag)
    restructure(frag)
    header = frag.new_tag('header', class_='chapter-header')
    kicker = frag.new_tag('p', class_='chapter-kicker')
    kicker.string = f'Capítulo {ch["num"]}'
    title = frag.new_tag('h1', class_='chapter-title')
    title['id'] = ch['hid']
    title.string = ch['title']
    header.append(kicker)
    header.append(title)
    frag.insert(0, header)
    ch['outline'] = outline
    fix_class_attrs(frag)
    return frag

def build_preliminares():
    frag = BeautifulSoup('', 'html.parser')
    h = frag.new_tag('h1', class_='chapter-title')
    h.string = 'Preliminares'
    frag.append(h)
    if DEDICATION:
        block = frag.new_tag('blockquote', class_='dedicatoria')
        block.string = DEDICATION
        frag.append(block)
    for hid, title in [('agradecimentos', 'Agradecimentos'), ('resumo', 'Resumo'), ('abstract', 'Abstract')]:
        src = soup.find('h1', id=hid)
        h2 = frag.new_tag('h2', class_='section-title')
        h2['id'] = hid
        h2.string = title
        frag.append(h2)
        for n in section_nodes(src):
            frag.append(n)
    fix_class_attrs(frag)
    return frag

def clean_references(frag):
    for el in frag.find_all(string=True):
        t = str(el)
        if not t.strip():
            continue
        n = re.sub(r'\s+([,.;:])', r'\1', t)
        n = re.sub(r'<\s+', '<', n)
        n = re.sub(r'\s+>', '>', n)
        n = re.sub(r'\.\s*,', '.', n)
        n = re.sub(r'\s{2,}', ' ', n)
        if n != t:
            el.replace_with(n)

def build_referencias():
    frag = BeautifulSoup('', 'html.parser')
    h = frag.new_tag('h1', class_='chapter-title')
    h.string = 'Referências'
    frag.append(h)
    p = frag.new_tag('p')
    p.string = 'Referências citadas nesta dissertação, geradas a partir do arquivo BibTeX do trabalho.'
    frag.append(p)
    refs = soup.find(id='refs')
    if refs:
        rc = copy.deepcopy(refs)
        rc['class'] = list(rc.get('class', [])) + ['referencias']
        frag.append(rc)
    clean_references(frag)
    fix_class_attrs(frag)
    return frag

def build_figuras():
    frag = BeautifulSoup('', 'html.parser')
    h = frag.new_tag('h1', class_='chapter-title')
    h.string = 'Figuras'
    frag.append(h)
    p = frag.new_tag('p')
    p.string = 'Todas as figuras da dissertação, organizadas por capítulo.'
    frag.append(p)
    for ch in CHAPTERS:
        entries = [e for e in FIGURE_ENTRIES if e['chapter']['slug'] == ch['slug']]
        if not entries:
            continue
        sec = frag.new_tag('section', class_='gallery-chapter')
        h2 = frag.new_tag('h2', class_='section-title')
        h2.string = f'Capítulo {ch["num"]} — {ch["title"]}'
        sec.append(h2)
        grid = frag.new_tag('div', class_='gallery-grid')
        for e in entries:
            item = frag.new_tag('article', class_='gallery-item')
            item['id'] = 'galeria-' + (e['label'] or '')
            media = frag.new_tag('div', class_='subfigs gallery-media')
            for m in e['media']:
                sub = frag.new_tag('div', class_='subfig')
                if m['width']:
                    sub['style'] = f'flex:0 1 {m["width"]}%;max-width:{m["width"]}%'
                img = frag.new_tag('img', class_='figimg')
                img['src'] = 'assets/figuras/' + m['src'][len('image/'):]
                img['loading'] = 'lazy'
                img['alt'] = BeautifulSoup(m['cap'], 'html.parser').get_text(' ', strip=True) if m['cap'] else ''
                sub.append(img)
                if m['cap']:
                    capspan = frag.new_tag('span', class_='subcap')
                    append_html(capspan, m['cap'])
                    sub.append(capspan)
                media.append(sub)
            item.append(media)
            capdiv = frag.new_tag('div', class_='gallery-caption')
            caption = frag.new_tag('p')
            if e['num']:
                num = frag.new_tag('span', class_='fig-num')
                num.string = f'Figura {e["num"]}.'
                caption.append(num)
                caption.append(NavigableString(' '))
            append_html(caption, e['caption'])
            capdiv.append(caption)
            link = frag.new_tag('a', href=f'capitulos/{ch["slug"]}.html#{e["label"]}')
            link.string = 'Ver no capítulo →'
            capdiv.append(link)
            item.append(capdiv)
            grid.append(item)
        sec.append(grid)
        frag.append(sec)
    fix_class_attrs(frag)
    return frag

def rewrite_links(pages):
    id_to_page = {}
    for rel, p in pages.items():
        for el in p['content'].find_all(id=True):
            id_to_page.setdefault(el['id'], rel)
    for rel, p in pages.items():
        base = posixpath.dirname(rel)
        for a in p['content'].find_all('a', href=True):
            href = a['href']
            if href.startswith('#') and len(href) > 1:
                target = href[1:]
                tpage = id_to_page.get(target)
                if tpage and tpage != rel:
                    a['href'] = posixpath.relpath(tpage, base or '.') + '#' + target

def rewrite_images(frag, prefix):
    for img in frag.find_all('img'):
        src = img.get('src', '')
        if src.startswith('image/'):
            img['src'] = prefix + 'assets/figuras/' + src[len('image/'):]

def link_from(rel, target):
    return posixpath.relpath(target, posixpath.dirname(rel) or '.')

def sidebar_html(rel, current_chapter=None):
    def L(t):
        return link_from(rel, t)
    active_prelim = ' active' if rel == 'preliminares.html' else ''
    active_fig = ' active' if rel == 'figuras.html' else ''
    active_ref = ' active' if rel == 'capitulos/referencias.html' else ''
    active_home = ' active' if rel == 'index.html' else ''
    out = [f'''<aside class="sidebar" id="sidebar">
  <div class="sidebar-inner">
    <a class="brand" href="{L('index.html')}">
      <strong>Contador de objetos em vídeos</strong>
      <span>Dissertação · Plabiany R. Acosta</span>
    </a>
    <nav class="toc" aria-label="Sumário">
      <a class="toc-chapter{active_home}" href="{L('index.html')}">Capa</a>
      <a class="toc-chapter{active_prelim}" href="{L('preliminares.html')}">Preliminares</a>
      <div class="toc-sep"></div>''']
    for ch in CHAPTERS:
        page = f'capitulos/{ch["slug"]}.html'
        active = ' active' if current_chapter == ch['slug'] else ''
        out.append(f'      <a class="toc-chapter{active}" href="{L(page)}"><span class="toc-num">{ch["num"]}.</span> {html.escape(ch["title"])}</a>')
        if current_chapter == ch['slug']:
            for level, hid, num, text in ch.get('outline', []):
                cls = 'toc-sub' if level == 'h2' else 'toc-subsub'
                numtxt = f'<span class="toc-num">{num}</span> ' if num else ''
                out.append(f'      <a class="{cls}" href="{L(page)}#{hid}">{numtxt}{html.escape(text)}</a>')
    out.append(f'''      <div class="toc-sep"></div>
      <a class="toc-chapter{active_fig}" href="{L('figuras.html')}">Figuras</a>
      <a class="toc-chapter{active_ref}" href="{L('capitulos/referencias.html')}">Referências</a>
      <a class="pdf-link" href="{L('assets/dissertacao.pdf')}">Baixar PDF</a>
    </nav>
  </div>
</aside>
<button class="menu-toggle" type="button" aria-label="Abrir sumário" aria-controls="sidebar">☰</button>
<div class="overlay" aria-hidden="true"></div>''')
    return '\n'.join(out)

def pager_html(rel):
    order = ['preliminares.html'] + [f'capitulos/{c["slug"]}.html' for c in CHAPTERS] + ['capitulos/referencias.html', 'figuras.html']
    if rel not in order:
        return ''
    i = order.index(rel)
    prev = order[i-1] if i > 0 else None
    nxt = order[i+1] if i+1 < len(order) else None
    labels = {
        'preliminares.html': 'Preliminares',
        'capitulos/referencias.html': 'Referências',
        'figuras.html': 'Figuras',
    }
    for c in CHAPTERS:
        labels[f'capitulos/{c["slug"]}.html'] = f'Capítulo {c["num"]} — {c["title"]}'
    parts = ['<nav class="pager" aria-label="Navegação entre páginas">']
    if prev:
        parts.append(f'<a class="prev" href="{link_from(rel, prev)}"><span class="label">Anterior</span>{html.escape(labels.get(prev, "Anterior"))}</a>')
    else:
        parts.append('<span></span>')
    if nxt:
        parts.append(f'<a class="next" href="{link_from(rel, nxt)}"><span class="label">Próximo</span>{html.escape(labels.get(nxt, "Próximo"))}</a>')
    else:
        parts.append('<span></span>')
    parts.append('</nav>')
    return '\n'.join(parts)

def render_page(rel, title, content_html, current_chapter=None, layout='sheet'):
    prefix = '../' if rel.startswith('capitulos/') else ''
    pager = pager_html(rel)
    body = content_html
    if layout == 'sheet':
        body = f'''<article class="sheet">
{content_html}
{pager}
<footer class="site-footer">
  <p>Plabiany Rodrigo Acosta · Dissertação de Mestrado · FACOM/UFMS · 2021</p>
  <p><a href="{link_from(rel, 'assets/dissertacao.pdf')}">Versão em PDF</a></p>
</footer>
</article>'''
    else:
        body = f'<div class="landing">{content_html}</div>'
    extra_head = ''
    extra_script = ''
    if layout == 'landing':
        extra_head = f'''
<meta property="og:title" content="Contador de objetos em vídeos usando redes neurais convolucionais — Dissertação de Plabiany R. Acosta">
<meta property="og:description" content="Como contar centenas de alevinos num vídeo sem contar um por um: mapas de densidade, vetores de deslocamento e F-measure de 98%. Leia a dissertação ou baixe o PDF (52 páginas).">
<meta property="og:type" content="article">
<meta property="og:image" content="assets/img-landing/densidade-peixes.jpg">
<link rel="stylesheet" href="{prefix}assets/css/landing.css">'''
        extra_script = f'''
<script src="{prefix}assets/js/landing.js"></script>'''
    return f'''<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="Dissertação de mestrado de Plabiany Rodrigo Acosta: contador de objetos em vídeos usando redes neurais convolucionais.">
<link rel="stylesheet" href="{prefix}assets/css/site.css">{extra_head}
</head>
<body>
{sidebar_html(rel, current_chapter)}
<main class="page">
{body}
</main>
<script src="{prefix}assets/js/site.js"></script>{extra_script}
</body>
</html>
'''

def index_content():
    resumo = build_fragment(section_nodes(soup.find('h1', id='resumo')))
    abstract = build_fragment(section_nodes(soup.find('h1', id='abstract')))
    toc_items = []
    for ch in CHAPTERS:
        sub = []
        for level, hid, num, text in ch.get('outline', []):
            if level == 'h2':
                numtxt = f'<span class="toc-num">{num}</span> ' if num else ''
                sub.append(f'<li><a href="capitulos/{ch["slug"]}.html#{hid}">{numtxt}{html.escape(text)}</a></li>')
        subhtml = f'<ul>{"".join(sub)}</ul>' if sub else ''
        toc_items.append(f'<li><a href="capitulos/{ch["slug"]}.html"><span class="sum-num">{ch["num"]}.</span> {html.escape(ch["title"])}</a>{subhtml}</li>')
    return f'''<section class="d-hero" id="inicio">
  <div>
    <p class="d-selo">Dissertação de Mestrado · FACOM/UFMS · 2021</p>
    <h1>Contador de objetos em <em>vídeos</em> usando redes neurais convolucionais</h1>
    <p class="d-lead">Como contar centenas de peixinhos num vídeo sem contar um por um?
      A resposta do trabalho: transformar cada peixe num ponto, aprender um mapa de densidade
      e deixar o movimento entre quadros revelar onde cada objeto está.</p>
    <p class="d-autor">Plabiany Rodrigo Acosta</p>
    <p class="d-meta">Orientador: Prof. Dr. Wesley Nunes Gonçalves<br>Universidade Federal de Mato Grosso do Sul · Campo Grande · 2021</p>
    <div class="d-acoes">
      <a class="d-botao principal" href="capitulos/01-introducao.html">Ler a dissertação</a>
      <a class="d-botao secundario" href="assets/dissertacao.pdf">Baixar o PDF (52 páginas)</a>
    </div>
    <ul class="d-numeros" aria-label="Principais números do trabalho">
      <li><strong>98,1%</strong><span>F-measure com σ = 1,1</span></li>
      <li><strong>0,11</strong><span>erro médio de peixes por quadro</span></li>
      <li><strong>5.040</strong><span>quadros na base FISHCV155V</span></li>
    </ul>
  </div>
  <figure class="d-fig">
    <img src="assets/img-landing/densidade-peixes.jpg" alt="Ilustração do mapa de densidade: três picos coloridos (azul, verde e vermelho) ligados por setas aos três alevinos fotografados na imagem abaixo">
    <figcaption><strong>Cada pico é um peixe.</strong> As setas ligam os alevinos da foto aos picos do mapa de densidade (Figura 4.3).</figcaption>
  </figure>
</section>

<section class="d-section" id="problema">
  <p class="d-olho">1 · O problema</p>
  <h2>Contar peixes pequenos, rápidos e aos montes</h2>
  <div class="d-split">
    <div>
      <p class="d-intro">A contagem foi testada na base <strong>FISHCV155V</strong>, desenvolvida pelo grupo
        INOVISÃO (UCDB) em parceria com o IFMS e a empresa Projeto Pacu. São vídeos de alevinos —
        peixes recém-nascidos, minúsculos e em movimento constante — nos quais contar objeto por
        objeto, quadro por quadro, não é viável.</p>
      <p class="d-intro">A base reúne <strong>15 vídeos e 5.040 quadros</strong>: 2.730 de treino,
        1.230 de validação e 1.080 de teste. O desafio é duplo: <strong>contar</strong> quantos são
        e <strong>localizar</strong> cada um, mesmo quando há muitos peixes no mesmo quadro.</p>
    </div>
    <figure>
      <img src="assets/img-landing/estrutura-captura.jpg" alt="Desenho em 3D da estrutura de captura: equipamento com câmera sobre uma calha por onde os peixes passam">
      <figcaption>Estrutura usada para capturar os vídeos dos experimentos.</figcaption>
    </figure>
  </div>
</section>

<section class="d-section" id="como-funciona">
  <p class="d-olho">2 · Como funciona</p>
  <h2>Um ponto por peixe, um mapa de calor, um vetor de movimento</h2>
  <div class="d-grid3">
    <article class="d-card">
      <span class="d-card-num">1</span>
      <h3>Cada objeto vira um ponto</h3>
      <p>Em vez de desenhar o contorno de cada peixe, marca-se apenas um ponto por objeto. Sobre
         cada ponto aplica-se um núcleo gaussiano — nasce o <strong>mapa de densidade</strong> esperado.</p>
    </article>
    <article class="d-card">
      <span class="d-card-num">2</span>
      <h3>A rede aprende o mapa</h3>
      <p>Uma CNN extrai as características dos quadros nos instantes <em>t</em> e <em>t−1</em> e aprende a
         estimar o mapa de densidade: onde há um pico, há um peixe.</p>
    </article>
    <article class="d-card">
      <span class="d-card-num">3</span>
      <h3>O movimento refina</h3>
      <p>Os <strong>vetores de deslocamento temporal</strong> — para onde cada peixe foi de um quadro
         ao outro — refinam o mapa em estágios sucessivos até a contagem final.</p>
    </article>
  </div>

  <h3 style="margin-top:2.2rem">Arraste e compare: localizações × vetores estimados</h3>
  <div class="d-slider" id="slider-dissertacao">
    <img src="assets/img-landing/vetores.jpg" alt="Quadro de vídeo com os vetores de deslocamento estimados para cada pixel dos peixes">
    <div class="d-slider-topo" aria-hidden="true">
      <img src="assets/img-landing/trajetorias.jpg" alt="">
    </div>
    <span class="d-rotulo d-rotulo-esq">Localizações nos vetores</span>
    <span class="d-rotulo d-rotulo-dir">Vetores por pixel</span>
    <div class="d-handle" aria-hidden="true"><span>⇔</span></div>
    <input type="range" min="0" max="100" value="50" step="1" aria-label="Arraste para comparar as localizações nos vetores com os vetores estimados por pixel">
  </div>
  <p class="d-slider-legenda">Duas visualizações do mesmo quadro 89 (Figuras 3.6 e 3.7 do capítulo 3),
    como aparecem na dissertação.</p>

  <figure class="d-diagrama">
    <img src="assets/img-landing/modelo-rede.jpg" alt="Diagrama completo do método: quadros t e t−1 com vetores entram na VGG-19, que gera o mapa de características, os mapas de densidade e os vetores de deslocamento em estágios">
    <figcaption><strong>Arquitetura do método (figura do Cap. 3):</strong> entrada com os dois quadros e os
      vetores → extração de características (VGG-19) → estágios de refinamento que produzem o mapa de
      densidade e os vetores de deslocamento.</figcaption>
  </figure>

  <details class="tecnico-det">
    <summary>Para quem quer ir além: o mapa de confiança e os picos</summary>
    <p>Localizar cada peixe é procurar os <strong>picos de máxima confiança</strong> no mapa estimado:
      na ilustração do capítulo 3 (δ = 10, τ = 0,2), os pontos vermelhos no topo de cada morro são
      exatamente as posições detectadas. É o mesmo princípio da foto do topo desta página —
      cada pico equivale a um alevino presente no quadro.</p>
    <p><img src="assets/img-landing/localizar-picos.jpg" alt="Gráfico tridimensional do mapa de confiança com três morros coloridos e pontos vermelhos nos picos, indicando a distância mínima δ e o limiar τ" style="border-radius:12px;margin-top:1rem"></p>
  </details>
</section>

<section class="d-section" id="resultado">
  <p class="d-olho">3 · O resultado</p>
  <h2>Erra, em média, pouco mais de um décimo de peixe por quadro</h2>
  <p class="d-intro">Nos experimentos (treinos de 100 épocas), o melhor equilíbrio foi obtido com
    <strong>σ = 1,1</strong> (raio do núcleo gaussiano) e <strong>E = 4 estágios</strong> de refinamento:
    MAE de <strong>0,116</strong> — o método erra em média apenas 0,11 peixes por quadro — e F-measure
    de <strong>98,1%</strong>, considerando todos os quadros de teste.</p>
  <div class="d-barras" id="barras-resultado">
    <div class="d-barra-linha">
      <div class="d-barra-rotulo"><span>F-measure · σ = 0,7</span><strong><span class="contador" data-contador="93.3" data-decimais="1">0</span>%</strong></div>
      <div class="d-trilha"><div class="d-preenchida" data-largura="93.3"></div></div>
    </div>
    <div class="d-barra-linha">
      <div class="d-barra-rotulo"><span>F-measure · σ = 0,9</span><strong><span class="contador" data-contador="97.5" data-decimais="1">0</span>%</strong></div>
      <div class="d-trilha"><div class="d-preenchida" data-largura="97.5"></div></div>
    </div>
    <div class="d-barra-linha">
      <div class="d-barra-rotulo"><span>F-measure · σ = 1,1 (melhor MAE)</span><strong><span class="contador" data-contador="98.1" data-decimais="1">0</span>%</strong></div>
      <div class="d-trilha"><div class="d-preenchida destaque" data-largura="98.1"></div></div>
    </div>
    <div class="d-barra-linha">
      <div class="d-barra-rotulo"><span>F-measure · σ = 1,3</span><strong><span class="contador" data-contador="98.2" data-decimais="1">0</span>%</strong></div>
      <div class="d-trilha"><div class="d-preenchida" data-largura="98.2"></div></div>
    </div>
    <p class="d-resultado-nota">Valores da Tabela 4.2 (todos os quadros de teste). Aumentar os estágios de
      refinamento de 1 para 4 reduziu o MAE de 0,227 para 0,116. A tabela completa, por quantidade de
      peixes no quadro, está no Capítulo 4:
      <a href="capitulos/04-experimentos-e-resultados.html#sec:resultados">ler os resultados</a>.</p>
  </div>
</section>

<section class="d-section" id="capitulos">
  <p class="d-olho">4 · Leia a dissertação</p>
  <h2>Capítulos</h2>
  <div class="d-chapters">
    <a class="d-chapter" href="preliminares.html"><span class="d-num">·</span><h3>Preliminares</h3><p>Folha de rosto, resumos e textos iniciais do trabalho.</p></a>
    <a class="d-chapter" href="capitulos/01-introducao.html"><span class="d-num">1</span><h3>Introdução</h3><p>Motivação, lacuna, aplicação em contagem de peixes e objetivos.</p></a>
    <a class="d-chapter" href="capitulos/02-revisao-bibliografica.html"><span class="d-num">2</span><h3>Revisão Bibliográfica</h3><p>O panorama da contagem de peixes e das técnicas relacionadas.</p></a>
    <a class="d-chapter" href="capitulos/03-metodo-proposto.html"><span class="d-num">3</span><h3>Método Proposto</h3><p>Pré-processamento, mapa de características, densidade, vetores e localização.</p></a>
    <a class="d-chapter" href="capitulos/04-experimentos-e-resultados.html"><span class="d-num">4</span><h3>Experimentos e Resultados</h3><p>A base FISHCV155V e as tabelas de σ, estágios e vetores.</p></a>
    <a class="d-chapter" href="capitulos/05-conclusoes.html"><span class="d-num">5</span><h3>Conclusões</h3><p>Resumo dos objetivos, principais resultados, limitações e trabalhos futuros.</p></a>
  </div>
  <p class="d-resultado-nota" style="margin-top:1.2rem">Também disponíveis:
    <a href="figuras.html">galeria de figuras</a> ·
    <a href="capitulos/referencias.html">referências</a> ·
    <a href="assets/dissertacao.pdf">PDF completo (52 páginas)</a>.</p>

  <div class="d-citacao-box">
    <div class="d-citacao-head">
      <h3>Como citar</h3>
      <button type="button" id="btn-copiar-citacao">Copiar citação (BibTeX)</button>
    </div>
    <pre id="citacao-dissertacao">@mastersthesis{{acosta2021,
  author = {{Plabiany Rodrigo Acosta}},
  title  = {{Contador de objetos em vídeos usando redes neurais convolucionais}},
  school = {{Faculdade de Computação, Universidade Federal de Mato Grosso do Sul}},
  address = {{Campo Grande}},
  year   = {{2021}}
}}</pre>
  </div>
</section>
<div class="resumo-grid">
  <article class="card"><h2>Resumo</h2>{str(resumo)}</article>
  <article class="card"><h2>Abstract</h2>{str(abstract)}</article>
</div>
<section class="sumario">
  <h2>Sumário</h2>
  <ol class="sumario-list">
    <li><a href="preliminares.html">Preliminares</a></li>
    {''.join(toc_items)}
    <li><a href="capitulos/referencias.html">Referências</a></li>
    <li><a href="figuras.html">Figuras</a></li>
  </ol>
</section>
<section class="about">
  <h2>Sobre</h2>
  <div class="about-grid">
    <div><h3>Autor</h3><p>Plabiany Rodrigo Acosta</p></div>
    <div><h3>Orientação</h3><p>Prof. Dr. Wesley Nunes Gonçalves</p></div>
    <div><h3>Instituição</h3><p>Faculdade de Computação — FACOM<br>Universidade Federal de Mato Grosso do Sul</p></div>
    <div><h3>Ano</h3><p>2021</p></div>
  </div>
</section>'''

def main():
    prepare_images()
    pages = {}
    for ch in CHAPTERS:
        frag = build_chapter(ch)
        rel = f'capitulos/{ch["slug"]}.html'
        pages[rel] = dict(content=frag, title=f'Capítulo {ch["num"]} — {ch["title"]}', chapter=ch['slug'])
    pages['preliminares.html'] = dict(content=build_preliminares(), title='Preliminares', chapter=None)
    pages['capitulos/referencias.html'] = dict(content=build_referencias(), title='Referências', chapter=None)
    pages['figuras.html'] = dict(content=build_figuras(), title='Figuras', chapter=None)

    rewrite_links(pages)
    for rel, p in pages.items():
        prefix = '../' if rel.startswith('capitulos/') else ''
        rewrite_images(p['content'], prefix)
        outpath = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(outpath), exist_ok=True)
        content_html = str(p['content'])
        html_doc = render_page(rel, p['title'], content_html, p['chapter'])
        open(outpath, 'w', encoding='utf-8').write(html_doc)
        print('escrito', rel, f'{len(html_doc)/1024:.1f} KB')

    index_html = render_page('index.html', 'Contador de objetos em vídeos usando redes neurais convolucionais', index_content(), None, layout='landing')
    open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(index_html)
    print('escrito index.html', f'{len(index_html)/1024:.1f} KB')

if __name__ == '__main__':
    main()
