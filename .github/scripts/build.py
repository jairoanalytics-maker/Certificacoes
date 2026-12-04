"""Gera o README e as imagens do repositório de certificações.

Como funciona
- Os arquivos ficam em certificados/<categoria>/ (PDF, PNG ou JPG).
- Os dados de cada um (título, instituição, data, horas) ficam em certificados.yml.
- Um arquivo que ainda não está no YAML entra mesmo assim, com o nome do arquivo
  como título — dá para completar os dados depois.
- Rode: python .github/scripts/build.py   (a Action faz isso sozinha a cada push)
"""
import base64, hashlib, html, io, math, os, re, subprocess, sys, tempfile
from datetime import date

import yaml
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CERT_DIR = os.path.join(ROOT, "certificados")
ASSETS = os.path.join(ROOT, "assets")
CARDS = os.path.join(ASSETS, "cards")
DATA = os.path.join(ROOT, "certificados.yml")
PROFILE = "https://github.com/jairoanalytics-maker"
EXTS = (".pdf", ".png", ".jpg", ".jpeg", ".webp")

CATEGORIAS = {
    # pasta: (título nas letras HUD, nome normal, cor, ícone)
    "ti":         ("CERTIFICADOS DE TI", "Certificados de TI", "#22d3ee", "chip"),
    "engenharia": ("ENGENHARIA DE PRODUÇÃO", "Engenharia de Produção", "#fbbf24", "gear"),
    "internacional": ("CERTIFICADOS INTERNACIONAIS", "Certificados Internacionais", "#a78bfa", "globe"),
    "outros":     ("OUTROS CURSOS", "Outros cursos", "#94a3b8", "star"),
}

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
SANS = "'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif"

# ------------------------------------------------------------------ letras HUD
G = 0.10


def poly(pts):
    return "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in pts)


def arc(cx, cy, r, a0, a1, n=40):
    return [(cx + r * math.cos(math.radians(t)), cy + r * math.sin(math.radians(t)))
            for t in [a0 + (a1 - a0) * k / (n - 1) for k in range(n)]]


BASE = {
    "A": (0.92, [poly([(0, 1), (0.46, 0), (0.92, 1)]), poly([(0.30, 0.70), (0.62, 0.70)])]),
    "B": (0.74, [poly([(0, 0), (0, 1)]), poly([(G, 0), (0.46, 0)] + arc(0.46, 0.24, 0.24, -90, 90)[1:] + [(G, 0.48)]),
                 poly([(G, 0.48), (0.48, 0.48)] + arc(0.48, 0.74, 0.26, -90, 90)[1:] + [(G, 1)])]),
    "C": (0.88, [poly(arc(0.5, 0.5, 0.5, -40, -320))]),
    "D": (0.92, [poly([(0, 0), (0, 1)]), poly([(G, 0), (0.42, 0)] + arc(0.42, 0.5, 0.5, -90, 90)[1:] + [(G, 1)])]),
    "E": (0.70, [poly([(0, 0), (0.70, 0)]), poly([(0, 0.5), (0.58, 0.5)]), poly([(0, 1), (0.70, 1)])]),
    "F": (0.66, [poly([(0.66, 0), (0, 0), (0, 1)]), poly([(0, 0.5), (0.56, 0.5)])]),
    "G": (0.96, [poly(arc(0.5, 0.5, 0.5, -40, -360) + [(0.6, 0.5)])]),
    "H": (0.80, [poly([(0, 0), (0, 1)]), poly([(0.8, 0), (0.8, 1)]), poly([(G, 0.5), (0.8 - G, 0.5)])]),
    "I": (0.0, [poly([(0, 0), (0, 1)])]),
    "J": (0.72, [poly([(0.72, 0), (0.72, 0.64)] + arc(0.36, 0.64, 0.36, 0, 180)[1:])]),
    "K": (0.74, [poly([(0, 0), (0, 1)]), poly([(0.74, 0), (0.16, 0.5), (0.74, 1)])]),
    "L": (0.66, [poly([(0, 0), (0, 1 - G)]), poly([(G, 1), (0.66, 1)])]),
    "M": (0.92, [poly([(0, 1), (0, 0), (0.46, 0.62), (0.92, 0), (0.92, 1)])]),
    "N": (0.82, [poly([(0, 1), (0, G)]), poly([(G * 0.4, 0), (0.82 - G * 0.4, 1)]), poly([(0.82, 1 - G), (0.82, 0)])]),
    "O": (1.0, [poly(arc(0.5, 0.5, 0.5, 0, 360, 72))]),
    "P": (0.76, [poly([(0, 0), (0, 1)]), poly([(G, 0), (0.5, 0)] + arc(0.5, 0.26, 0.26, -90, 90)[1:] + [(G, 0.52)])]),
    "Q": (1.0, [poly(arc(0.5, 0.5, 0.5, 0, 360, 72)), poly([(0.66, 0.74), (0.98, 1.04)])]),
    "R": (0.78, [poly([(0, 0), (0, 1)]), poly([(G, 0), (0.5, 0)] + arc(0.5, 0.25, 0.25, -90, 90)[1:] + [(G, 0.5)]),
                 poly([(0.42, 0.5 + G * 0.6), (0.78, 1)])]),
    "S": (0.74, [poly(arc(0.37, 0.25, 0.25, -20, -270) + arc(0.37, 0.75, 0.25, -90, 160)[1:])]),
    "T": (0.82, [poly([(0, 0), (0.82, 0)]), poly([(0.41, G * 1.4), (0.41, 1)])]),
    "U": (0.80, [poly([(0, 0), (0, 0.6)] + arc(0.4, 0.6, 0.4, 180, 0)[1:] + [(0.8, 0)])]),
    "V": (0.92, [poly([(0, 0), (0.46, 1), (0.92, 0)])]),
    "Y": (0.84, [poly([(0, 0), (0.42, 0.5)]), poly([(0.84, 0), (0.42, 0.5)]), poly([(0.42, 0.5 + G), (0.42, 1)])]),
    " ": (0.6, []),
    "·": (0.0, [poly([(0, 0.5), (0, 0.52)])]),
    "0": (0.74, [poly([(0.37 + 0.37 * math.cos(math.radians(t)), 0.5 + 0.5 * math.sin(math.radians(t)))
                       for t in range(0, 361, 6)])]),
    "1": (0.36, [poly([(0, 0.2), (0.36, 0), (0.36, 1)])]),
    "2": (0.72, [poly(arc(0.36, 0.3, 0.32, 200, 360) + [(0.68, 0.36), (0, 1), (0.72, 1)])]),
    "3": (0.70, [poly(arc(0.33, 0.25, 0.25, 200, 450) + [(0.30, 0.5)]),
                 poly([(0.30, 0.5)] + arc(0.33, 0.75, 0.25, -90, 160)[1:])]),
    "4": (0.74, [poly([(0.56, 1), (0.56, 0), (0, 0.68), (0.74, 0.68)])]),
    "5": (0.70, [poly([(0.66, 0), (0.06, 0), (0.02, 0.44)] + arc(0.33, 0.70, 0.30, -120, 160)[1:])]),
    "6": (0.72, [poly([(0.62, 0.02), (0.10, 0.58)]), poly(arc(0.36, 0.68, 0.32, 0, 360, 60))]),
    "7": (0.70, [poly([(0, 0), (0.70, 0), (0.24, 1)])]),
    "8": (0.70, [poly(arc(0.35, 0.25, 0.25, 0, 360, 48)), poly(arc(0.35, 0.74, 0.26, 0, 360, 48))]),
    "9": (0.72, [poly(arc(0.36, 0.32, 0.32, 0, 360, 60)), poly([(0.66, 0.42), (0.14, 0.98)])]),
}


def _acc(base, kind):
    w, ps = BASE[base]
    c = w / 2
    marks = {
        "acute": [poly([(c - 0.06, -0.14), (c + 0.12, -0.30)])],
        "circ": [poly([(c - 0.18, -0.14), (c, -0.30), (c + 0.18, -0.14)])],
        "tilde": [poly([(c - 0.24, -0.16), (c - 0.08, -0.27), (c + 0.08, -0.17), (c + 0.24, -0.28)])],
        "cedil": [poly([(c, 1.04), (c, 1.13), (c - 0.12, 1.24)])],
    }[kind]
    return (w, ps + marks)


ACCENTS = {"Á": ("A", "acute"), "Â": ("A", "circ"), "Ã": ("A", "tilde"), "É": ("E", "acute"),
           "Ê": ("E", "circ"), "Í": ("I", "acute"), "Ó": ("O", "acute"), "Ô": ("O", "circ"),
           "Õ": ("O", "tilde"), "Ú": ("U", "acute"), "Ç": ("C", "cedil")}
GLYPHS = dict(BASE)
for k, (b, kind) in ACCENTS.items():
    GLYPHS[k] = _acc(b, kind)


def hud(s, x, y, cap, track, extra="", nse=True):
    """devolve (lista de <path>, largura). y = topo das letras."""
    out, cx = [], x
    for i, ch in enumerate(s):
        gw, ps = GLYPHS.get(ch, GLYPHS[" "])
        ve = ' vector-effect="non-scaling-stroke"' if nse else ""
        out += [f'<path transform="translate({cx:.2f},{y:.2f}) scale({cap})" d="{p}"{ve}{extra}/>' for p in ps]
        cx += gw * cap + (track * cap if i < len(s) - 1 else 0)
    return out, cx - x


def hud_w(s, cap, track):
    return hud(s, 0, 0, cap, track)[1]


# ------------------------------------------------------------------ ícones (24x24, traço)
ICONS = {
    "chip": '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="9.5" width="5" height="5" rx="1"/>'
            '<path d="M9 2.5v3M15 2.5v3M9 18.5v3M15 18.5v3M2.5 9h3M2.5 15h3M18.5 9h3M18.5 15h3"/>',
    "chart": '<path d="M3.5 20.5h17"/><path d="M6.5 17v-5M11 17V8M15.5 17v-7M20 17V5"/>',
    "gear": '<circle cx="12" cy="12" r="3.2"/><path d="M12 2.8v2.6M12 18.6v2.6M2.8 12h2.6M18.6 12h2.6'
            'M5.5 5.5l1.9 1.9M16.6 16.6l1.9 1.9M5.5 18.5l1.9-1.9M16.6 7.4l1.9-1.9"/>',
    "shield": '<path d="M12 2.8l7.5 3v5.6c0 4.6-3.1 8.4-7.5 9.8-4.4-1.4-7.5-5.2-7.5-9.8V5.8z"/><path d="M8.6 12.2l2.3 2.3 4.6-4.8"/>',
    "code": '<path d="M8.5 7L3.5 12l5 5M15.5 7l5 5-5 5M13.5 4.5l-3 15"/>',
    "star": '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>',
    "cal": '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "globe": '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.6 2.4 3.8 5.2 3.8 8.5s-1.2 6.1-3.8 8.5'
             'M12 3.5C9.4 5.9 8.2 8.7 8.2 12s1.2 6.1 3.8 8.5"/>',
    "inst": '<path d="M3 9.5L12 4l9 5.5"/><path d="M5.5 10v8M10 10v8M14 10v8M18.5 10v8M3.5 20.5h17"/>',
}


def icon(kind, x, y, size, color, sw=1.8):
    return (f'<g transform="translate({x:.1f},{y:.1f}) scale({size / 24:.4f})" fill="none" stroke="{color}" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{ICONS[kind]}</g>')


# ------------------------------------------------------------------ dados
def slugify(s):
    s = s.lower()
    for a, b in zip("áàâãéêíóôõúüç", "aaaaeeiooouuc"):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def titulo_do_arquivo(fn):
    base = os.path.splitext(os.path.basename(fn))[0]
    base = re.sub(r"^\d{4}[-_.]\d{2}([-_.]\d{2})?[-_ ]*", "", base)
    t = re.sub(r"[_\-]+", " ", base).strip()
    return t[:1].upper() + t[1:]


def carregar():
    dados = []
    if os.path.exists(DATA):
        dados = yaml.safe_load(open(DATA, encoding="utf-8")) or []
    usados = set()
    certs = []
    for d in dados:
        arq = d.get("arquivo", "")
        usados.add(os.path.normpath(arq))
        cat = d.get("categoria") or (arq.split("/")[1] if arq.count("/") >= 2 else "outros")
        certs.append({**d, "categoria": cat if cat in CATEGORIAS else "outros"})
    # arquivos que ainda não estão no YAML
    for cat in os.listdir(CERT_DIR) if os.path.isdir(CERT_DIR) else []:
        pasta = os.path.join(CERT_DIR, cat)
        if not os.path.isdir(pasta):
            continue
        for fn in sorted(os.listdir(pasta)):
            rel = os.path.normpath(os.path.join("certificados", cat, fn))
            if fn.lower().endswith(EXTS) and rel not in usados:
                certs.append({"arquivo": rel.replace(os.sep, "/"), "titulo": titulo_do_arquivo(fn),
                              "categoria": cat if cat in CATEGORIAS else "outros"})
    for c in certs:
        c["slug"] = slugify(c.get("titulo", "") or c["arquivo"])[:60] or hashlib.md5(c["arquivo"].encode()).hexdigest()[:8]
    return certs


def data_fmt(d):
    if not d:
        return ""
    m = re.match(r"(\d{4})-(\d{1,2})", str(d))
    if not m:
        return str(d)
    return f"{MESES[int(m.group(2)) - 1]} {m.group(1)}"


def data_key(c):
    m = re.match(r"(\d{4})-(\d{1,2})(?:-(\d{1,2}))?", str(c.get("data", "")))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else (0, 0, 0)


# ------------------------------------------------------------------ miniatura
def miniatura(path):
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        return None
    try:
        if full.lower().endswith(".pdf"):
            with tempfile.TemporaryDirectory() as td:
                subprocess.run(["pdftoppm", "-png", "-r", "60", "-f", "1", "-l", "1", full, os.path.join(td, "p")],
                               check=True, capture_output=True)
                f = [x for x in os.listdir(td) if x.endswith(".png")][0]
                im = Image.open(os.path.join(td, f)).convert("RGB")
        else:
            im = Image.open(full).convert("RGB")
    except Exception as e:  # noqa: BLE001
        print("sem miniatura:", path, e, file=sys.stderr)
        return None
    w, h = im.size
    if h > w:  # certificado em pé: a parte de cima é a que identifica
        im = im.crop((0, 0, w, int(w / 1.42)))
    im.thumbnail((360, 360))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=72)
    return im.size, "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


# ------------------------------------------------------------------ SVGs
DEFS = '''<defs>
  <linearGradient id="glass" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#14263b"/><stop offset="1" stop-color="#0a1320"/>
  </linearGradient>
  <linearGradient id="shine" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ffffff" stop-opacity="0.10"/><stop offset="0.5" stop-color="#ffffff" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="sw" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#a5f3fc" stop-opacity="0"/><stop offset="0.5" stop-color="#e0fbff" stop-opacity="0.16"/>
    <stop offset="1" stop-color="#a5f3fc" stop-opacity="0"/>
  </linearGradient>
  <filter id="halo" x="-10%" y="-20%" width="120%" height="140%"><feGaussianBlur stdDeviation="3"/></filter>
  <filter id="soft" x="-20%" y="-40%" width="140%" height="180%">
    <feGaussianBlur stdDeviation="1.3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>'''


def enter(t):
    ks = 'calcMode="spline" keyTimes="0;1" keySplines="0.22 0.8 0.3 1"'
    return (f'<g opacity="0" transform="translate(0 14)">'
            f'<animate attributeName="opacity" from="0" to="1" begin="{t:.2f}s" dur="0.8s" fill="freeze" {ks}/>'
            f'<animateTransform attributeName="transform" type="translate" from="0 14" to="0 0" begin="{t:.2f}s" '
            f'dur="0.8s" fill="freeze" {ks}/>')


def wrap(text, maxc):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= maxc:
            cur = (cur + " " + w).strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > 2:
        lines = lines[:2]
        lines[1] = lines[1][: maxc - 1].rstrip() + "…"
    return lines


def card_svg(c, delay):
    W, H, M = 600, 176, 6
    cw, ch = W - 2 * M, H - 2 * M
    _, _, color, ic = CATEGORIAS[c["categoria"]]
    thumb = miniatura(c["arquivo"])
    tx = M + 18
    th_w, th_h = 176, 124
    parts = [f'<rect x="{M}" y="{M}" width="{cw}" height="{ch}" rx="14" fill="none" stroke="{color}" stroke-width="2.2" opacity="0.45" filter="url(#halo)"/>',
             f'<rect x="{M}" y="{M}" width="{cw}" height="{ch}" rx="14" fill="url(#glass)"/>',
             f'<rect x="{M}" y="{M}" width="{cw}" height="{ch}" rx="14" fill="url(#shine)"/>',
             f'<clipPath id="cc"><rect x="{M}" y="{M}" width="{cw}" height="{ch}" rx="14"/></clipPath>',
             f'<g clip-path="url(#cc)"><rect x="-80" y="0" width="80" height="{H}" fill="url(#sw)">'
             f'<animate attributeName="x" values="-80;{W + 10};{W + 10}" keyTimes="0;0.3;1" dur="7s" begin="{delay + 1.5:.2f}s" repeatCount="indefinite"/></rect></g>',
             f'<rect x="{M}" y="{M}" width="{cw}" height="{ch}" rx="14" fill="none" stroke="{color}" stroke-opacity="0.85" stroke-width="1.4"/>',
             f'<rect x="{M}" y="{M + 22}" width="3" height="{ch - 44}" rx="1.5" fill="{color}"/>']
    ty = M + (ch - th_h) / 2
    if thumb:
        (iw, ih), uri = thumb
        parts.append(f'<clipPath id="tc"><rect x="{tx}" y="{ty}" width="{th_w}" height="{th_h}" rx="8"/></clipPath>')
        parts.append(f'<rect x="{tx}" y="{ty}" width="{th_w}" height="{th_h}" rx="8" fill="#0d1b2a"/>')
        parts.append(f'<image href="{uri}" x="{tx}" y="{ty}" width="{th_w}" height="{th_h}" '
                     f'preserveAspectRatio="xMidYMid slice" clip-path="url(#tc)"/>')
    else:
        parts.append(f'<rect x="{tx}" y="{ty}" width="{th_w}" height="{th_h}" rx="8" fill="#0d1b2a" stroke="{color}" stroke-opacity="0.4"/>')
        parts.append(icon(ic, tx + th_w / 2 - 22, ty + th_h / 2 - 22, 44, color, 1.4))
    parts.append(f'<rect x="{tx}" y="{ty}" width="{th_w}" height="{th_h}" rx="8" fill="none" stroke="#ffffff" stroke-opacity="0.18"/>')

    x2 = tx + th_w + 22
    label = CATEGORIAS[c["categoria"]][1].upper()
    parts.append(icon(ic, x2, M + 20, 14, color, 2))
    parts.append(f'<text x="{x2 + 20}" y="{M + 31.5}" fill="{color}" font-family="{SANS}" font-size="11" '
                 f'font-weight="700" letter-spacing="1.6">{html.escape(label)}</text>')
    lines = wrap(c.get("titulo", ""), 30)
    y = M + 62
    for ln in lines:
        parts.append(f'<text x="{x2}" y="{y}" fill="#f1f9ff" font-family="{SANS}" font-size="19.5" font-weight="700">{html.escape(ln)}</text>')
        y += 24
    inst = c.get("instituicao", "")
    if inst:
        parts.append(icon("inst", x2, y - 12, 14, "#7dd3fc", 1.8))
        parts.append(f'<text x="{x2 + 20}" y="{y}" fill="#9fc6dd" font-family="{SANS}" font-size="13.5">{html.escape(inst)}</text>')
    # rodapé
    fy = M + ch - 20
    fx = x2
    if c.get("data"):
        parts.append(icon("cal", fx, fy - 11, 13, "#7dd3fc", 1.8))
        s = data_fmt(c["data"])
        parts.append(f'<text x="{fx + 18}" y="{fy}" fill="#cfe7f5" font-family="{SANS}" font-size="12.5">{s}</text>')
        fx += 18 + len(s) * 7 + 18
    if c.get("horas") or c.get("carga"):
        parts.append(icon("clock", fx, fy - 11, 13, "#7dd3fc", 1.8))
        s = c.get("carga") or f'{c["horas"]} h'
        parts.append(f'<text x="{fx + 18}" y="{fy}" fill="#cfe7f5" font-family="{SANS}" font-size="12.5">{s}</text>')
    parts.append(f'<text x="{M + cw - 20}" y="{fy}" text-anchor="end" fill="{color}" font-family="{SANS}" '
                 f'font-size="12" font-weight="700" letter-spacing="1.2">VER CERTIFICADO →</text>')
    title = html.escape(c.get("titulo", ""))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{title}">\n'
            f'{DEFS}\n{enter(0.15 + delay)}\n' + "\n".join(parts) + '\n</g>\n</svg>\n')


def header_svg():
    W, H = 1200, 300
    title = "CERTIFICAÇÕES"
    cap, tr = 58, 0.40
    tw = hud_w(title, cap, tr)
    tpaths, _ = hud(title, (W - tw) / 2, 112, cap, tr, f' pathLength="1" stroke-width="{2.8 / cap:.4f}"', nse=False)
    # desenho do traço letra a letra
    drawn = []
    for i, p in enumerate(tpaths):
        b = 0.2 + i * 0.07
        drawn.append(p.replace("/>", f' stroke-dasharray="1" stroke-dashoffset="1"><animate attributeName="stroke-dashoffset" '
                                      f'from="1" to="0" begin="{b:.2f}s" dur="1.1s" fill="freeze" calcMode="spline" keyTimes="0;1" '
                                      f'keySplines="0.4 0 0.2 1"/></path>'))
    kick = "JAIRO NATANAEL"
    kw = hud_w(kick, 15, 0.9)
    kp, _ = hud(kick, (W - kw) / 2, 70, 15, 0.9)
    sub = "TECNOLOGIA DA INFORMAÇÃO · ENGENHARIA DE PRODUÇÃO"
    sw_ = hud_w(sub, 13, 0.62)
    sp, _ = hud(sub, (W - sw_) / 2, 222, 13, 0.62)
    # rede de pontos ao fundo
    import random
    rnd = random.Random(7)
    nodes = [(rnd.uniform(0, W), rnd.uniform(10, H - 10)) for _ in range(46)]
    nodes = [n for n in nodes if not (260 < n[0] < 940 and 50 < n[1] < 250)]
    lines = []
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            d = math.dist(a, b)
            if d < 150:
                lines.append(f'<line x1="{a[0]:.0f}" y1="{a[1]:.0f}" x2="{b[0]:.0f}" y2="{b[1]:.0f}" stroke="#38bdf8" '
                             f'stroke-opacity="{0.22 * (1 - d / 150):.2f}" stroke-width="1"/>')
    dots = []
    for i, (x, y) in enumerate(nodes):
        r = rnd.uniform(1.2, 2.6)
        dur = rnd.uniform(2.5, 5)
        dots.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.1f}" fill="#7dd3fc"><animate attributeName="opacity" '
                    f'values="0.25;0.9;0.25" dur="{dur:.1f}s" begin="{rnd.uniform(0, 3):.1f}s" repeatCount="indefinite"/></circle>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Certificações — Jairo Natanael">
<defs>
  <radialGradient id="bg" cx="0.5" cy="0.45" r="0.75">
    <stop offset="0" stop-color="#0f2236"/><stop offset="0.6" stop-color="#081321"/><stop offset="1" stop-color="#040910"/>
  </radialGradient>
  <linearGradient id="tg" gradientUnits="userSpaceOnUse" x1="300" y1="0" x2="900" y2="0">
    <stop offset="0" stop-color="#e8fbff"/><stop offset="0.55" stop-color="#9eeaff"/><stop offset="1" stop-color="#38bdf8"/>
  </linearGradient>
  <linearGradient id="ln" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#22d3ee" stop-opacity="0"/><stop offset="0.5" stop-color="#67e8f9"/><stop offset="1" stop-color="#22d3ee" stop-opacity="0"/>
  </linearGradient>
  <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
    <path d="M40 0H0V40" fill="none" stroke="#1e3a5f" stroke-opacity="0.35" stroke-width="1"/>
  </pattern>
  <filter id="glow" x="-10%" y="-40%" width="120%" height="180%">
    <feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <clipPath id="r"><rect width="{W}" height="{H}" rx="18"/></clipPath>
</defs>
<g clip-path="url(#r)">
  <rect width="{W}" height="{H}" fill="url(#bg)"/>
  <rect width="{W}" height="{H}" fill="url(#grid)"/>
  {"".join(lines)}
  {"".join(dots)}
  <rect x="0" y="0" width="{W}" height="{H}" rx="18" fill="none" stroke="#38bdf8" stroke-opacity="0.35" stroke-width="2"/>
</g>
<g fill="none" stroke="#67e8f9" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" opacity="0">
  {"".join(kp)}
  <animate attributeName="opacity" from="0" to="1" begin="0.1s" dur="0.8s" fill="freeze"/>
</g>
<g fill="none" stroke="url(#tg)" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" filter="url(#glow)">
  {"".join(drawn)}
</g>
<rect x="{W / 2 - 260}" y="196" width="520" height="1.5" fill="url(#ln)" opacity="0">
  <animate attributeName="opacity" from="0" to="1" begin="1.3s" dur="0.8s" fill="freeze"/>
</rect>
<g fill="none" stroke="#bfe9ff" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" opacity="0">
  {"".join(sp)}
  <animate attributeName="opacity" from="0" to="1" begin="1.6s" dur="0.9s" fill="freeze"/>
</g>
</svg>
'''


def stats_svg(n, horas, areas):
    W, H = 1200, 96
    items = [(str(n), "CERTIFICAÇÕES" if n != 1 else "CERTIFICAÇÃO", "star"),
             (str(horas), "HORAS", "clock"),
             (str(areas), "ÁREAS" if areas != 1 else "ÁREA", "chip")]
    pw, gap = 360, 30
    x0 = (W - (3 * pw + 2 * gap)) / 2
    out = []
    for i, (num, lab, ic) in enumerate(items):
        x = x0 + i * (pw + gap)
        nw = hud_w(num, 30, 0.35)
        lw = hud_w(lab, 11, 0.6)
        inner = 30 + 16 + nw + 18 + lw
        sx = x + (pw - inner) / 2
        npaths, _ = hud(num, sx + 46, 32, 30, 0.35)
        lpaths, _ = hud(lab, sx + 46 + nw + 18, 42, 11, 0.6)
        out.append(enter(0.2 + i * 0.25) + f'''
  <rect x="{x}" y="8" width="{pw}" height="{H - 16}" rx="14" fill="none" stroke="#5ee7f9" stroke-width="2" opacity="0.45" filter="url(#halo)"/>
  <rect x="{x}" y="8" width="{pw}" height="{H - 16}" rx="14" fill="url(#glass)"/>
  <rect x="{x}" y="8" width="{pw}" height="{H - 16}" rx="14" fill="url(#shine)"/>
  <rect x="{x}" y="8" width="{pw}" height="{H - 16}" rx="14" fill="none" stroke="#7ff0ff" stroke-opacity="0.8" stroke-width="1.4"/>
  {icon(ic, sx, 33, 30, "#67e8f9", 1.6)}
  <g fill="none" stroke="#67e8f9" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" filter="url(#soft)">{"".join(npaths)}</g>
  <g fill="none" stroke="#e6f6ff" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">{"".join(lpaths)}</g>
</g>''')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{n} certificações, {horas} horas, {areas} áreas">\n{DEFS}\n' + "\n".join(out) + "\n</svg>\n")


def section_svg(cat, count):
    W, H = 1200, 64
    hud_label, _, color, ic = CATEGORIAS[cat]
    lp, lw = hud(hud_label, 54, 24, 17, 0.5)
    chip = f"{count} CERTIFICADO" + ("S" if count != 1 else "")
    cw_ = hud_w(chip, 10, 0.6) + 28
    cx = W - cw_ - 4
    cp, _ = hud(chip, cx + 14, 27, 10, 0.6)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{CATEGORIAS[cat][1]}">
<defs>
  <linearGradient id="l" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{color}"/><stop offset="1" stop-color="{color}" stop-opacity="0"/></linearGradient>
  <filter id="soft" x="-10%" y="-60%" width="120%" height="220%"><feGaussianBlur stdDeviation="1.4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<rect x="4" y="14" width="36" height="36" rx="10" fill="{color}" fill-opacity="0.12" stroke="{color}" stroke-opacity="0.6"/>
{icon(ic, 12, 22, 20, color, 1.8)}
<g fill="none" stroke="#eef9ff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" filter="url(#soft)">{"".join(lp)}</g>
<rect x="{cx}" y="17" width="{cw_}" height="30" rx="15" fill="{color}" fill-opacity="0.12" stroke="{color}" stroke-opacity="0.6"/>
<g fill="none" stroke="{color}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">{"".join(cp)}</g>
<rect x="54" y="58" width="{W - 58}" height="1.5" fill="url(#l)"/>
</svg>
'''


# ------------------------------------------------------------------ README
def main():
    os.makedirs(CARDS, exist_ok=True)
    certs = carregar()
    open(os.path.join(ASSETS, "header.svg"), "w").write(header_svg())
    horas = sum(int(c.get("horas") or 0) for c in certs)
    cats = [k for k in CATEGORIAS if any(c["categoria"] == k for c in certs)]
    open(os.path.join(ASSETS, "stats.svg"), "w").write(stats_svg(len(certs), horas, len(cats)))
    for f in os.listdir(CARDS):
        os.remove(os.path.join(CARDS, f))
    seen = set()
    md = ['<div align="center">', "",
          '<img src="./assets/header.svg" width="100%" alt="Certificações — Jairo Natanael"/>', "",
          '<img src="./assets/stats.svg" width="100%" alt="Resumo das certificações"/>', "", "</div>", ""]
    if not certs:
        md += ['<div align="center">', "", "<sub>Em breve: certificações sendo adicionadas.</sub>", "", "</div>", ""]
    for cat in cats:
        items = sorted([c for c in certs if c["categoria"] == cat], key=data_key, reverse=True)
        open(os.path.join(ASSETS, f"secao-{cat}.svg"), "w").write(section_svg(cat, len(items)))
        md += ["<br/>", "", f'<img src="./assets/secao-{cat}.svg" width="100%" alt="{CATEGORIAS[cat][1]}"/>', "",
               '<div align="center">', ""]
        row = []
        for i, c in enumerate(items):
            slug = c["slug"]
            while slug in seen:
                slug += "-2"
            seen.add(slug)
            open(os.path.join(CARDS, f"{slug}.svg"), "w").write(card_svg(c, (i % 2) * 0.25 + (i // 2) * 0.2))
            link = "./" + c["arquivo"].replace(" ", "%20")
            row.append(f'<a href="{link}"><img src="./assets/cards/{slug}.svg" width="49%" '
                       f'alt="{html.escape(c.get("titulo", ""))} — {html.escape(c.get("instituicao", ""))}"/></a>')
        md += row + ["", "</div>", ""]
    if certs:
        md += ["<br/>", "", "<details>", "<summary><b>📋 Lista completa e links de verificação</b></summary>", "",
               "| Certificado | Instituição | Conclusão | Carga | Links |", "|---|---|---|---|---|"]
        for cat in cats:
            for c in sorted([c for c in certs if c["categoria"] == cat], key=data_key, reverse=True):
                carga = c.get("carga") or (f'{c["horas"]} h' if c.get("horas") else "—")
                links = f'[certificado](./{c["arquivo"].replace(" ", "%20")})'
                if c.get("link_validacao"):
                    links += f' · [verificar]({c["link_validacao"]})'
                md.append(f'| {c.get("titulo", "")} | {c.get("instituicao", "—")} | {data_fmt(c.get("data")) or "—"} '
                          f'| {carga} | {links} |')
        md += ["", "</details>", ""]
    md += ["<br/>", "", '<div align="center">', "",
           f'<a href="{PROFILE}"><img src="./assets/voltar.svg" width="34%" alt="Voltar ao perfil"/></a>', "",
           f"<sub>Atualizado automaticamente · {date.today().strftime('%d/%m/%Y')}</sub>", "", "</div>", ""]
    open(os.path.join(ASSETS, "voltar.svg"), "w").write(voltar_svg())
    open(os.path.join(ROOT, "README.md"), "w", encoding="utf-8").write("\n".join(md))
    print(f"{len(certs)} certificados, {horas} h, {len(cats)} áreas")


def voltar_svg():
    W, H, M = 420, 64, 6
    lab = "VOLTAR AO PERFIL"
    lw = hud_w(lab, 12, 0.6)
    x = (W - (lw + 30)) / 2
    lp, _ = hud(lab, x + 30, 26, 12, 0.6)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Voltar ao perfil">
{DEFS}
<rect x="{M}" y="{M}" width="{W - 2 * M}" height="{H - 2 * M}" rx="12" fill="none" stroke="#5ee7f9" stroke-width="2" opacity="0.45" filter="url(#halo)"/>
<rect x="{M}" y="{M}" width="{W - 2 * M}" height="{H - 2 * M}" rx="12" fill="url(#glass)"/>
<rect x="{M}" y="{M}" width="{W - 2 * M}" height="{H - 2 * M}" rx="12" fill="none" stroke="#7ff0ff" stroke-opacity="0.8" stroke-width="1.4"/>
<path d="M{x + 12},{H / 2 - 6} l-7,6 7,6 M{x + 5},{H / 2} h14" fill="none" stroke="#67e8f9" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
<g fill="none" stroke="#e6f6ff" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{"".join(lp)}</g>
</svg>
'''


if __name__ == "__main__":
    main()
