#!/usr/bin/env python3
"""Generate the dark "terminal" panel used by README.md and README-ES.md.

The panel is ONE continuous dark block built from strips of a 1000 px canvas.
Each strip is its own SVG (so every card and project line can be a link) and
the README glues them with no whitespace and align="top", which removes the
gaps GitHub would otherwise paint white in its light theme.

Usage:
    GITHUB_TOKEN=... python3 scripts/gen_assets.py   # live stars, followers, contributions
    python3 scripts/gen_assets.py --offline          # zeros, quick layout preview

Edit the PROJECT DATA section to add, remove or move projects, then run it.
It rewrites assets/readme/*.svg and the block between the panel markers.
"""
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

OWNER = "D4vRAM369"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "readme"

# ── palette (same as the old cards) ──────────────────────────────────────────
BG, PANEL, BORDER = "#0E0B16", "#120E1B", "#2A2238"
TEXT, SOFT, MUTED, DIM = "#F4E9D0", "#CFC3E0", "#A99BC0", "#8A7FA0"
AMBER, BRANCH = "#FFB000", "#4A3F60"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono','DejaVu Sans Mono',monospace"
ADV = 0.6  # monospace advance width, in em

# ── layout: a 1000 px canvas with 48 px side margins ─────────────────────────
W, M = 1000, 48
CARD_W, GAP = 292, 14
# three card strips (outer two carry the page margin): (strip width, card x)
CARD_STRIPS = [(347, M), (306, GAP // 2), (347, GAP // 2)]  # widths add up to 1000
HALF = 500  # tree lines and panels are split in two halves
HALF_X = {"l": M, "r": GAP // 2}  # content start inside each half
HALF_CW = HALF - M - GAP // 2  # content width inside a half (445)

# ── PROJECT DATA ─────────────────────────────────────────────────────────────
FEATURED = [
    # slug, repo, title, stack, {en, es}
    ("feedvault", "FeedVault", "FeedVault", "Kotlin · Compose · Room · WorkManager",
     {"en": "Save posts from 11 networks with a full offline copy: text, images and video. No account, no server.",
      "es": "Guarda posts de 11 redes con una copia offline completa: texto, imágenes y vídeo. Sin cuenta ni servidor."}),
    ("pillmate", "PillMate", "PillMate", "Kotlin · Compose · Room · Glance",
     {"en": "One-tap, as-needed medication log with a 24-hour clock, stats and a widget. No internet permission.",
      "es": "Registro de medicación a demanda en un toque, con reloj de 24 h, estadísticas y widget. Sin internet."}),
    ("museful", "Museful", "Museful", "Java · Android · Accessibility",
     {"en": "Cover WhatsApp's Meta AI and Muse buttons with encrypted notes, reminders or your own shortcuts. No root or internet.",
      "es": "Tapa Meta AI y Muse de WhatsApp con notas cifradas, recordatorios o tus propios accesos. Sin root ni internet."}),
    ("mirlo", "Mirlo-desktop", "Mirlo", "Rust · Tauri · Svelte · SQLite",
     {"en": "Local vault for your X/Twitter bookmarks: text, photos and videos on your disk, with tags.",
      "es": "Bóveda local para tus marcadores de X/Twitter: texto, fotos y vídeos en tu disco, con etiquetas."}),
    ("downloadthis", "DownloadThis", "DownloadThis", "Python · yt-dlp · ffmpeg · Tkinter",
     {"en": "Desktop GUI for yt-dlp: audio and MP4 video from YouTube, SoundCloud and 1000+ sites. Playlists, queue, cookies.",
      "es": "Interfaz de escritorio para yt-dlp: audio y vídeo MP4 de YouTube, SoundCloud y 1000+ webs. Playlists, cola y cookies."}),
    ("whatsmicfix", "WhatsMicFix-LSPosed", "WhatsMicFix", "Kotlin · LSPosed · Root",
     {"en": "LSPosed module that fixes WhatsApp's low mic volume on Pixel. My first open-source project.",
      "es": "Módulo LSPosed que arregla el micro bajo de WhatsApp en Pixel. Mi primer proyecto open source."}),
]
LICENSE_OVERRIDE = {"WhatsMicFix-LSPosed": "GPLv3"}

# Two blocks; each block is (left group, right group) shown side by side.
TREE = [
    (("android", [("TapTranslate", "TapTranslate"), ("ThreadsVault", "ThreadsVault"),
                  ("Fumitracking", "Fumitracking"), ("Allowance Privacy", "AllowancePrivacy"),
                  ("AhorrApp", "AhorrApp"), ("PsychoLogger", "PsychoLogger"),
                  ("SendWithMirlo for X", "sendwithmirlo-for-x-twitter"),
                  ("Bloqueo400", "Bloqueo400"),
                  ("D4vRAM-Updater", "D4vRAM-Updater")]),
     ("web+ext", [("RiffClick", "spicetify-riffclick"), ("Musical DNA", "musical-dna_spicetify"),
                  ("Listening Intelligence", "listening-intelligence_spicetify"),
                  ("Vibemusic", "spicetify-vibemusic"), ("Venice AI Exporter", "VeniceAI-exporter"),
                  ("AranceLess", "aranceless-userscript"), ("InSalud", "InSalud"), ("AI2IA", "AI2IA")])),
    (("desktop+cli", [("Nisaba", "Nisaba"), ("PlaudVault", "PlaudVault"), ("OurSecret-Linux", "OurSecret-Linux-port"),
                      ("Vaso de contexto", "vaso-de-contexto"), ("ThreadsVault desktop", "ThreadsVault-desktop"),
                      ("NowPlayingExporterPy", "NowPlayingExporterPy"), ("Anna's Archive Hub", "annas-archive-hub")]),
     ("games+ai", [("Sinapsis", "Sinapsis"), ("ProfesorIA", "ProfesorIA"), ("PBL Project Chronicler", "pbl-project-chronicler"),
                   ("Meta Debug PBL", "meta-debug-pbl-skill"), ("Debuggle", "Debuggle"),
                   ("Playmax → Showly", "playmax-to-showly"), ("GranCanMatch_bot", "GranCanMatch_bot")])),
]

TXT = {
    "en": {
        "tag1": "Self-taught dev with a neurodivergent mind. I see a problem,",
        "tag2": "I write the tool that fixes it.",
        "tag3": "Local, open source, tracking-free.",
        "chips": ["● open to work", "Android · Kotlin", "Python", "Rust · Tauri", "GNU/Linux"],
        "count": "public projects", "stars": "stars", "followers": "followers",
        "hire": ["Native Android apps (Kotlin + Compose)", "Python scripts and automations",
                 "Telegram bots", "Desktop apps (Tauri, Electron)"],
        "hire_cta": "Tell me your idea → Telegram",
        "months": "jan feb mar apr may jun jul aug sep oct nov dec",
        "warn": "Keep Android Open → d4vram369.github.io/keep-android-open",
    },
    "es": {
        "tag1": "Dev autodidacta con mente neurodivergente. Veo un problema,",
        "tag2": "escribo la herramienta que lo arregla.",
        "tag3": "Local, open source, sin rastreo.",
        "chips": ["● abierto a encargos", "Android · Kotlin", "Python", "Rust · Tauri", "GNU/Linux"],
        "count": "proyectos públicos", "stars": "estrellas", "followers": "seguidores",
        "hire": ["Apps Android nativas (Kotlin + Compose)", "Scripts y automatizaciones en Python",
                 "Bots de Telegram", "Apps de escritorio (Tauri, Electron)"],
        "hire_cta": "Cuéntame tu idea → Telegram",
        "months": "ene feb mar abr may jun jul ago sep oct nov dic",
        "warn": "Keep Android Open → d4vram369.github.io/keep-android-open",
    },
}


# ── helpers ──────────────────────────────────────────────────────────────────
def tw(s, size):
    """Approximate rendered width of monospace text."""
    return len(s) * size * ADV


def svg(w, h, body, style=""):
    st = f"<style>{style}</style>" if style else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'{st}<rect width="{w}" height="{h}" fill="{BG}"/><g font-family="{MONO}">{body}</g></svg>\n')


def t(x, y, s, size, fill, extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{escape(s)}</text>'


def prompt_text(x, y, cmd, args="", size=15):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{TEXT}"><tspan fill="{AMBER}">$</tspan> '
            f'{escape(cmd)} <tspan fill="{MUTED}">{escape(args)}</tspan></text>')


def wrap(s, width):
    lines, cur = [], ""
    for word in s.split():
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + [cur] if cur else lines


def badge(x, y, label, value, size=10):
    """Two-part badge in the shields style: dark label, amber value."""
    lw, vw = tw(label, size) + 10, tw(value, size) + 10
    return (f'<rect x="{x}" y="{y}" width="{lw}" height="18" fill="{BG}" stroke="{BORDER}"/>'
            f'<rect x="{x + lw}" y="{y}" width="{vw}" height="18" fill="{AMBER}"/>'
            + t(x + 5, y + 13, label, size, AMBER, 'font-weight="700"')
            + t(x + lw + 5, y + 13, value, size, BG, 'font-weight="700"')), lw + vw


# ── live data ────────────────────────────────────────────────────────────────
def api(url, body=None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "readme-assets"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:  # fail loudly: no half-baked commit
        return json.load(r)


def fetch(repos, offline):
    if offline:
        return {r: {"stars": 0, "pushed": "2026-01-01", "license": "—"} for r in repos}
    data = {}
    for r in repos:
        j = api(f"https://api.github.com/repos/{OWNER}/{r}")
        lic = (j.get("license") or {}).get("spdx_id") or "—"
        lic = {"GPL-3.0": "GPLv3", "NOASSERTION": "—"}.get(lic, lic)
        data[r] = {"stars": j["stargazers_count"], "pushed": j["pushed_at"][:10],
                   "license": LICENSE_OVERRIDE.get(r, lic)}
    return data


def fetch_profile(offline):
    """Followers, total stars (own non-fork repos) and the contribution calendar."""
    if offline:
        return {"followers": 0, "stars": 0, "weeks": [[0] * 7] * 53}
    user = api(f"https://api.github.com/users/{OWNER}")
    # ponytail: one page of 100 repos; paginate if the profile ever passes 100
    repos = api(f"https://api.github.com/users/{OWNER}/repos?per_page=100&type=owner")
    weeks = [[0] * 7] * 53
    if os.environ.get("GITHUB_TOKEN"):  # GraphQL needs a token
        q = ('{user(login:"%s"){contributionsCollection{contributionCalendar'
             '{weeks{contributionDays{contributionLevel}}}}}}' % OWNER)
        cal = api("https://api.github.com/graphql", {"query": q})
        lvl = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
        weeks = [[lvl[d["contributionLevel"]] for d in w["contributionDays"]]
                 for w in cal["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]]
    return {"followers": user["followers"],
            "stars": sum(r["stargazers_count"] for r in repos if not r["fork"]), "weeks": weeks}


# ── strips ───────────────────────────────────────────────────────────────────
def hero(lang, total, prof):
    L = TXT[lang]
    H = 372
    size, name = 92, "D4vRAM369"
    adv, x0, y0 = size * ADV, M, 196
    full = adv * len(name)
    steps = ";".join(str(round(adv * k, 1)) for k in range(len(name) + 1))
    moves = ";".join(f"{round(adv * k - full, 1)} 0" for k in range(len(name) + 1))
    b = [f'<path d="M14 0h{W - 28}a14 14 0 0 1 14 14v22H0V14A14 14 0 0 1 14 0z" fill="#16111F"/>',
         f'<rect y="36" width="{W}" height="1" fill="{BORDER}"/>',
         *(f'<circle cx="{22 + i * 16}" cy="18" r="5" fill="{c}"/>' for i, c in enumerate([BORDER, BORDER, AMBER])),
         t(W / 2, 23, "guest@d4vram: ~ — README.md", 12, MUTED, 'text-anchor="middle"'),
         t(x0, 76, "[  OK  ] Mounted /home/d4vram · [  OK  ] Started open-source.service · [  OK  ] Reached target build", 12, DIM),
         # typed name: a clip that grows one character at a time, then a blinking cursor
         f'<clipPath id="c"><rect x="{x0}" y="{y0 - size}" width="{full}" height="{size + 20}">'
         f'<animate attributeName="width" values="{steps}" dur="1.6s" calcMode="discrete" fill="freeze"/></rect></clipPath>',
         f'<text clip-path="url(#c)" x="{x0}" y="{y0}" font-size="{size}" font-weight="800" fill="{AMBER}" '
         f'textLength="{full}" lengthAdjust="spacingAndGlyphs">{name}</text>',
         f'<g><animateTransform attributeName="transform" type="translate" values="{moves}" dur="1.6s" '
         f'calcMode="discrete" fill="freeze"/>'
         f'<rect class="cur" x="{x0 + full + 6}" y="{y0 - 8}" width="{adv * 0.8}" height="9" fill="{TEXT}"/></g>',
         t(x0, 240, L["tag1"], 17, TEXT),
         f'<text x="{x0}" y="264" font-size="17" fill="{TEXT}">{escape(L["tag2"])} '
         f'<tspan fill="{AMBER}">{escape(L["tag3"])}</tspan></text>']
    x = x0
    for i, chip in enumerate(L["chips"]):
        w = tw(chip, 12) + 20
        b.append(f'<rect x="{x}" y="284" width="{w}" height="24" rx="4" fill="none" stroke="{AMBER if i == 0 else BORDER}"/>')
        b.append(t(x + 10, 300, chip, 12, AMBER if i == 0 else MUTED))
        x += w + 8
    # vim-style status bar with live metrics
    yb = 336
    b.append(f'<rect y="{yb}" width="{W}" height="36" fill="{AMBER}"/>')
    b.append(f'<rect y="{yb}" width="100" height="36" fill="#16111F"/>')
    b.append(t(22, yb + 23, "NORMAL", 12, AMBER, 'font-weight="700"'))
    seg = (f"{total} {L['count']}   │   ★ {prof['stars']} {L['stars']}   │   "
           f"{prof['followers']} {L['followers']}")
    b.append(t(120, yb + 23, seg, 12, BG, 'font-weight="700"'))
    b.append(t(W - 22, yb + 23, "EN | ES", 12, BG, 'font-weight="700" text-anchor="end"'))
    style = (".cur{animation:b 1s steps(1) 1.8s infinite}@keyframes b{50%{opacity:0}}"
             "@media (prefers-reduced-motion:reduce){.cur{animation:none}}")
    return svg(W, H, "".join(b), style)


def cmd(c, args=""):
    return svg(W, 78, prompt_text(M, 56, c, args, 16))


def spacer(h=40):
    return svg(W, h, "")


def card(lang, k, title, stack, desc, info):
    sw, cx = CARD_STRIPS[k % 3]
    H = 270
    months = TXT[lang]["months"].split()
    y, m = info["pushed"][:4], int(info["pushed"][5:7])
    x = cx + 16
    b = [f'<rect x="{cx + 0.5}" y="0.5" width="{CARD_W - 1}" height="255" rx="8" fill="{PANEL}" stroke="{BORDER}"/>',
         f'<text x="{x}" y="40" font-size="21" font-weight="700" fill="{TEXT}">{escape(title)} '
         f'<tspan fill="{AMBER}" font-size="15">↗</tspan></text>',
         t(x, 64, stack, 11, AMBER)]
    for i, line in enumerate(wrap(desc, 30)[:5]):
        b.append(t(x, 92 + i * 20, line, 13.5, SOFT))
    bx, by = x, 202
    for label, value in (("★ stars", str(info["stars"])), ("updated", f"{months[m - 1]} {y}"),
                         ("license", info["license"])):
        part, w = badge(0, 0, label, value)
        if bx + w > cx + CARD_W - 16:
            bx, by = x, by + 24
        b.append(f'<g transform="translate({bx} {by})">{part}</g>')
        bx += w + 6
    return svg(sw, H, "".join(b))


def tree_half(side, name="", stars=None, head=False, last=False):
    H = 40
    x0 = HALF_X[side]
    b = []
    if head:
        b.append(t(x0, 27, f"{name}/", 16, AMBER, 'font-weight="700"'))
    elif name:
        b.append(t(x0, 25, "└─" if last else "├─", 15, BRANCH))
        b.append(t(x0 + 30, 25, name, 15, SOFT))
        label = f"★ {stars}"
        bw = tw(label, 12) + 12
        bx = x0 + HALF_CW - bw
        x1 = x0 + 30 + tw(name, 15) + 8
        if bx - 8 > x1:
            b.append(f'<line x1="{x1}" y1="20" x2="{bx - 8}" y2="20" stroke="{BORDER}" stroke-dasharray="2 3"/>')
        b.append(f'<rect x="{bx}" y="10" width="{bw}" height="20" rx="3" fill="none" stroke="{BORDER}"/>')
        b.append(t(bx + 6, 24, label, 12, AMBER if stars else DIM))
    return svg(HALF, H, "".join(b))


def panel_half(side, title, lines, accent, cta=None):
    H = 232
    x0 = HALF_X[side]
    b = [f'<rect x="{x0 + 0.5}" y="8.5" width="{HALF_CW - 1}" height="211" rx="8" fill="none" stroke="{accent}"/>',
         prompt_text(x0 + 20, 44, title, "", 15)]
    for i, (s, col) in enumerate(lines):
        b.append(t(x0 + 20, 78 + i * 24, s, 13, col))
    if cta:
        w = tw(cta, 13) + 24
        b.append(f'<rect x="{x0 + 20}" y="174" width="{w}" height="30" rx="4" fill="{AMBER}"/>')
        b.append(t(x0 + 32, 194, cta, 13, BG, 'font-weight="700"'))
    return svg(HALF, H, "".join(b))


def grid(weeks):
    weeks = weeks[-53:]
    cell, g = 14, 3
    pal = ["#1A1424", "#3A2A10", "#7A5300", "#B87F00", AMBER]
    ox = (W - (len(weeks) * (cell + g) - g)) / 2
    b = [f'<rect x="{ox + wi * (cell + g)}" y="{4 + di * (cell + g)}" width="{cell}" height="{cell}" rx="2" fill="{pal[v]}"/>'
         for wi, w in enumerate(weeks) for di, v in enumerate(w)]
    return svg(W, 4 + 7 * (cell + g) + 10, "".join(b))


def footer(lang):
    H = 84
    b = [t(M, 40, "[WARN]", 13, "#FF5C5C", 'font-weight="700"'),
         t(M + 64, 40, TXT[lang]["warn"], 13, MUTED),
         t(W - M, 40, '"One day at a time" — 2Pac', 13, MUTED, 'text-anchor="end"')]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'<path d="M0 0h{W}v{H - 14}a14 14 0 0 1-14 14H14A14 14 0 0 1 0 {H - 14}z" fill="{BG}"/>'
            f'<g font-family="{MONO}">{"".join(b)}</g></svg>\n')


# ── mobile strips ────────────────────────────────────────────────────────────
# On a phone the 1000 px canvas shrinks to ~360 px and the text becomes unreadable. Each strip
# gets a twin in assets/readme/m/ that the README serves through <picture media="(max-width)">.
# Same width attribute as the desktop strip (HTML can't reflow), but drawn on a canvas scaled by
# S, so text is ~2.4x bigger and every strip keeps a rendered height above GitHub's 24 px line.
S = 0.42
MW, MM = round(W * S), 20
MHALF = MW // 2
MHALF_X = {"l": MM, "r": 3}
MHALF_CW = MHALF - MM - 3
MCARD_W = round(CARD_W * S)


def fit(x, y, s, size, fill, maxw, extra=""):
    """Text squeezed with textLength only when it would overflow maxw."""
    if tw(s, size) > maxw:
        extra += f' textLength="{maxw}" lengthAdjust="spacingAndGlyphs"'
    return t(x, y, s, size, fill, extra)


def hero_m(lang, total, prof):
    L = TXT[lang]
    size, name = 44, "D4vRAM369"
    adv, x0, y0 = size * ADV, MM, 112
    full = adv * len(name)
    steps = ";".join(str(round(adv * k, 1)) for k in range(len(name) + 1))
    moves = ";".join(f"{round(adv * k - full, 1)} 0" for k in range(len(name) + 1))
    b = [f'<path d="M10 0h{MW - 20}a10 10 0 0 1 10 10v18H0V10A10 10 0 0 1 10 0z" fill="#16111F"/>',
         f'<rect y="28" width="{MW}" height="1" fill="{BORDER}"/>',
         *(f'<circle cx="{16 + i * 12}" cy="14" r="4" fill="{c}"/>' for i, c in enumerate([BORDER, BORDER, AMBER])),
         t(MW / 2, 18, "~ — README.md", 10, MUTED, 'text-anchor="middle"'),
         t(x0, 54, "[  OK  ] Started open-source.service", 10, DIM),
         f'<clipPath id="c"><rect x="{x0}" y="{y0 - size}" width="{full}" height="{size + 10}">'
         f'<animate attributeName="width" values="{steps}" dur="1.6s" calcMode="discrete" fill="freeze"/></rect></clipPath>',
         f'<text clip-path="url(#c)" x="{x0}" y="{y0}" font-size="{size}" font-weight="800" fill="{AMBER}" '
         f'textLength="{full}" lengthAdjust="spacingAndGlyphs">{name}</text>',
         f'<g><animateTransform attributeName="transform" type="translate" values="{moves}" dur="1.6s" '
         f'calcMode="discrete" fill="freeze"/>'
         f'<rect class="cur" x="{x0 + full + 4}" y="{y0 - 5}" width="{adv * 0.8}" height="6" fill="{TEXT}"/></g>']
    y = 146
    chars = int((MW - 2 * MM) / (13 * ADV))
    for line in wrap(f"{L['tag1']} {L['tag2']}", chars):
        b.append(t(x0, y, line, 13, TEXT))
        y += 20
    b.append(t(x0, y, L["tag3"], 13, AMBER))
    x, y = x0, y + 16
    for i, chip in enumerate(L["chips"]):
        w = tw(chip, 11) + 16
        if x + w > MW - MM:
            x, y = x0, y + 28
        b.append(f'<rect x="{x}" y="{y}" width="{w}" height="22" rx="4" fill="none" stroke="{AMBER if i == 0 else BORDER}"/>')
        b.append(t(x + 8, y + 15, chip, 11, AMBER if i == 0 else MUTED))
        x += w + 6
    yb = y + 40
    b.append(f'<rect y="{yb}" width="{MW}" height="30" fill="{AMBER}"/>')
    b.append(f'<rect y="{yb}" width="66" height="30" fill="#16111F"/>')
    b.append(t(10, yb + 20, "NORMAL", 11, AMBER, 'font-weight="700"'))
    seg = f"{total} {L['count']} │ ★ {prof['stars']} │ {prof['followers']} {L['followers']}"
    b.append(fit(76, yb + 20, seg, 11, BG, MW - 86, 'font-weight="700"'))
    style = (".cur{animation:b 1s steps(1) 1.8s infinite}@keyframes b{50%{opacity:0}}"
             "@media (prefers-reduced-motion:reduce){.cur{animation:none}}")
    return svg(MW, yb + 30, "".join(b), style)


def cmd_m(c, args=""):
    return svg(MW, 44, prompt_text(MM, 29, c, args, 14))


def card_m(lang, k, title, info):
    sw, cx = CARD_STRIPS[k % 3]
    sw, cx = round(sw * S), round(cx * S)
    months = TXT[lang]["months"].split()
    y, m = info["pushed"][:4], int(info["pushed"][5:7])
    x = cx + 8
    b = [f'<rect x="{cx + 0.5}" y="0.5" width="{MCARD_W - 1}" height="78" rx="6" fill="{PANEL}" stroke="{BORDER}"/>',
         fit(x, 26, title, 13, TEXT, MCARD_W - 16, 'font-weight="700"'),
         t(x, 48, f"★ {info['stars']}", 12, AMBER if info["stars"] else DIM),
         t(x, 66, f"{months[m - 1]} {y}", 11, DIM)]
    return svg(sw, 90, "".join(b))


def tree_half_m(side, name="", stars=None, head=False, last=False):
    x0 = MHALF_X[side]
    if head:
        return svg(MHALF, 38, t(x0, 27, f"{name}/", 14, AMBER, 'font-weight="700"'))
    b = []
    if name:
        b.append(t(x0, 20, "└─" if last else "├─", 13, BRANCH))
        b.append(fit(x0 + 22, 20, name, 13, SOFT, MHALF_CW - 22))
        if not last:
            b.append(t(x0, 38, "│", 13, BRANCH))
        b.append(t(x0 + 22, 37, f"★ {stars}", 11, AMBER if stars else DIM))
    return svg(MHALF, 44, "".join(b))


def panel_lines_m(lines, cta=None):
    chars = int((MHALF_CW - 20) / (12 * ADV))
    out = [(part, col) for s, col in lines for part in wrap(s, chars)]
    return out, (wrap(cta, chars) if cta else [])


def panel_half_m(side, title, lines, accent, cta, H):
    x0 = MHALF_X[side]
    b = [f'<rect x="{x0 + 0.5}" y="6.5" width="{MHALF_CW - 1}" height="{H - 13}" rx="6" fill="none" stroke="{accent}"/>',
         prompt_text(x0 + 10, 32, title, "", 12)]
    y = 56
    for s, col in lines:
        b.append(t(x0 + 10, y, s, 12, col))
        y += 18
    if cta:
        h = 18 * len(cta) + 8
        b.append(f'<rect x="{x0 + 10}" y="{y - 6}" width="{MHALF_CW - 20}" height="{h}" rx="4" fill="{AMBER}"/>')
        for i, s in enumerate(cta):
            b.append(t(x0 + 16, y + 10 + i * 18, s, 12, BG, 'font-weight="700"'))
    return svg(MHALF, H, "".join(b))


def panel_h_m(lines, cta):
    return 56 + 18 * len(lines) + (18 * len(cta) + 10 if cta else 0) + 14


def grid_m(weeks):
    weeks = weeks[-26:]  # half a year fits a phone; a full year would be 5 px cells
    cell, g = 11, 3
    pal = ["#1A1424", "#3A2A10", "#7A5300", "#B87F00", AMBER]
    ox = (MW - (len(weeks) * (cell + g) - g)) / 2
    b = [f'<rect x="{ox + wi * (cell + g)}" y="{4 + di * (cell + g)}" width="{cell}" height="{cell}" rx="2" fill="{pal[v]}"/>'
         for wi, w in enumerate(weeks) for di, v in enumerate(w)]
    return svg(MW, 4 + 7 * (cell + g) + 10, "".join(b))


def footer_m(lang):
    H = 100
    warn, url = TXT[lang]["warn"].split(" → ")
    b = [t(MM, 30, "[WARN]", 12, "#FF5C5C", 'font-weight="700"'),
         t(MM + 54, 30, f"{warn} →", 12, MUTED),
         t(MM, 50, url, 12, DIM),
         t(MM, 76, '"One day at a time" — 2Pac', 12, MUTED)]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{MW}" height="{H}" viewBox="0 0 {MW} {H}">'
            f'<path d="M0 0h{MW}v{H - 10}a10 10 0 0 1-10 10H10A10 10 0 0 1 0 {H - 10}z" fill="{BG}"/>'
            f'<g font-family="{MONO}">{"".join(b)}</g></svg>\n')


# ── README panel (between the markers) ───────────────────────────────────────
START, END = "<!-- panel:start -->", "<!-- panel:end -->"
MOBILE = "(max-width: 640px)"


def img(src, width, alt, href=None):
    # align="top" + no whitespace: strips touch. Every strip is >= 40 px tall so it stays taller than
    # GitHub's 24 px line height down to ~600 px wide; a shorter strip would show a white seam.
    # Below 640 px the <source> swaps in the m/ twin (bigger text, taller strip).
    tag = (f'<picture><source media="{MOBILE}" srcset="assets/readme/m/{src}">'
           f'<img src="assets/readme/{src}" width="{width}" align="top" alt="{escape(alt)}"></picture>')
    return f'<a href="{href}">{tag}</a>' if href else tag


def gh(repo):
    return f"https://github.com/{OWNER}/{repo}"


def panel_markup(lang, tree_files):
    rows = [img(f"hero-{lang}.svg", "100%", "D4vRAM369"), img("cmd-featured.svg", "100%", "$ ls ~/projects --featured")]
    for i in range(0, len(FEATURED), 3):
        rows.append("".join(
            img(f"card-{s}-{lang}.svg", f"{CARD_STRIPS[k][0] / 10}%", f"{ti} — {d[lang]}", gh(r))
            for k, (s, r, ti, _, d) in enumerate(FEATURED[i:i + 3])))
    rows.append(img("cmd-tree.svg", "100%", "$ tree ~/public-projects -L 1"))
    rows += tree_files
    rows.append(img("spacer.svg", "100%", ""))
    rows.append(img("stack.svg", "50%", "Stack: Kotlin, Compose, Python, TypeScript, Rust, Tauri, Svelte, Godot, SQLite")
                + img(f"hire-{lang}.svg", "50%", "./hire-me — Telegram", "https://telegram.me/D4vRAM369"))
    rows.append(img("cmd-grid.svg", "100%", "$ ./contributions --last-year"))
    rows.append(img("grid.svg", "100%", "Contribution graph"))
    rows.append(img(f"footer-{lang}.svg", "100%", "[WARN] Keep Android Open", "https://d4vram369.github.io/keep-android-open"))
    return "\n".join([START, '<p align="center">' + "<br>\n".join(rows) + "</p>", END])


def update_readmes(tree_rows):
    for lang, fname in (("en", "README.md"), ("es", "README-ES.md")):
        path = ROOT / fname
        text = path.read_text(encoding="utf-8")
        if START in text and END in text:
            head, rest = text.split(START, 1)
            path.write_text(head + panel_markup(lang, tree_rows) + rest.split(END, 1)[1], encoding="utf-8")


# ── main ─────────────────────────────────────────────────────────────────────
def main():
    offline = "--offline" in sys.argv
    repos = [f[1] for f in FEATURED] + [r for blk in TREE for _, items in blk for _, r in items]
    info = fetch(repos, offline)
    prof = fetch_profile(offline)
    (OUT / "m").mkdir(parents=True, exist_ok=True)
    files = {}
    stack = [("Kotlin · Compose · Python · TypeScript", SOFT), ("Rust · Bash · Java · HTML/CSS", SOFT),
             ("Tauri · Svelte · Electron · React · Godot", SOFT), ("SQLite · Room · Supabase · Git", SOFT),
             ("ai: Claude · Codex · OpenCode", AMBER)]
    # mobile stack/hire sit side by side: both get the height of the tallest one (no white gap)
    m_stack = panel_lines_m(stack)
    m_hire = {lang: panel_lines_m([(f"· {s}", SOFT) for s in TXT[lang]["hire"]], TXT[lang]["hire_cta"])
              for lang in TXT}
    m_h = max(panel_h_m(*x) for x in [m_stack, *m_hire.values()])
    for lang in TXT:
        files[f"hero-{lang}.svg"] = hero(lang, len(repos), prof)
        files[f"m/hero-{lang}.svg"] = hero_m(lang, len(repos), prof)
        files[f"footer-{lang}.svg"] = footer(lang)
        files[f"m/footer-{lang}.svg"] = footer_m(lang)
        files[f"hire-{lang}.svg"] = panel_half("r", "./hire-me", [(f"· {s}", SOFT) for s in TXT[lang]["hire"]],
                                               AMBER, TXT[lang]["hire_cta"])
        files[f"m/hire-{lang}.svg"] = panel_half_m("r", "./hire-me", *m_hire[lang][:1], AMBER, m_hire[lang][1], m_h)
        for k, (slug, repo, title, stack_, desc) in enumerate(FEATURED):
            files[f"card-{slug}-{lang}.svg"] = card(lang, k, title, stack_, desc[lang], info[repo])
            files[f"m/card-{slug}-{lang}.svg"] = card_m(lang, k, title, info[repo])
    files["stack.svg"] = panel_half("l", "cat stack.txt", stack, BORDER)
    files["m/stack.svg"] = panel_half_m("l", "cat stack.txt", m_stack[0], BORDER, None, m_h)
    for name, c, a, ma in (("featured", "ls ~/projects", "--featured", "--featured"),
                           ("tree", "tree ~/public-projects", "-L 1", "-L 1"),
                           ("grid", "./contributions", "--last-year", "--last-6-months")):
        files[f"cmd-{name}.svg"] = cmd(c, a)
        files[f"m/cmd-{name}.svg"] = cmd_m(c, ma)
    files["spacer.svg"] = spacer()
    files["m/spacer.svg"] = svg(MW, 40, "")  # >= 24 px rendered down to 320 px screens
    files["grid.svg"] = grid(prof["weeks"])
    files["m/grid.svg"] = grid_m(prof["weeks"])
    for side in "lr":
        files[f"tree-blank-{side}.svg"] = tree_half(side)
        files[f"m/tree-blank-{side}.svg"] = tree_half_m(side)

    # tree rows: header pair, then item pairs (blank half where a column is shorter)
    tree_rows = []
    for bi, (left, right) in enumerate(TREE):
        if bi:
            tree_rows.append(img("spacer.svg", "100%", ""))
        pair = []
        for side, (group, _) in zip("lr", (left, right)):
            fname = f"tree-head-{group.replace('+', '-')}.svg"
            files[fname] = tree_half(side, group, head=True)
            files[f"m/{fname}"] = tree_half_m(side, group, head=True)
            pair.append(img(fname, "50%", f"{group}/"))
        tree_rows.append("".join(pair))
        for k in range(max(len(left[1]), len(right[1]))):
            pair = []
            for side, (_, items) in zip("lr", (left, right)):
                if k < len(items):
                    name, repo = items[k]
                    fname = f"tree-{repo.lower()}.svg"
                    files[fname] = tree_half(side, name, info[repo]["stars"], last=k == len(items) - 1)
                    files[f"m/{fname}"] = tree_half_m(side, name, info[repo]["stars"], last=k == len(items) - 1)
                    pair.append(img(fname, "50%", name, gh(repo)))
                else:
                    pair.append(img(f"tree-blank-{side}.svg", "50%", ""))
            tree_rows.append("".join(pair))

    for old in [*OUT.glob("*.svg"), *OUT.glob("m/*.svg")]:
        old.unlink()
    assert all(f"m/{f}" in files for f in files if not f.startswith("m/")), "every strip needs a mobile twin"
    for fname, content in files.items():
        ET.fromstring(content)  # self-check: every SVG must be valid XML
        (OUT / fname).write_text(content, encoding="utf-8")
    update_readmes(tree_rows)
    print(f"wrote {len(files)} SVGs to {OUT}")


if __name__ == "__main__":
    main()
