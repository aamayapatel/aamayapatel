"""Draws the profile cards as animated SVGs and writes README.md.

Everything you'd want to edit is in config.json.
    python scripts/build.py             real numbers if GH_TOKEN is set
    python scripts/build.py --sample    made-up numbers, for previewing only
Add portrait.jpg or portrait.png to the repo root to replace the padlock.
"""
import base64, datetime as dt, hashlib, json, math, os, random, sys, urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "scripts"
OUT = ROOT / "cards"
CFG = json.loads((ROOT / "config.json").read_text())
ICONS = json.loads((HERE / "icons.json").read_text())
USER = CFG["username"]
W = 840
LOOP = 18  # seconds: squares build, hold, clear, build again

# ramp goes from "empty square" to "strongest square"
THEMES = {
    "dark": dict(bg="#0d1117", line="#30363d", text="#e6e4df", muted="#9a978f", tile="#14181e",
                 ramp=["#1b2027", "#403f3c", "#6f6c66", "#a7a298", "#e0dacd"]),
    "light": dict(bg="#ffffff", line="#d1d9e0", text="#24231f", muted="#66625a", tile="#f7f6f3",
                  ramp=["#eceae5", "#cdc8be", "#a09a8e", "#6b665c", "#2d2b27"]),
}

FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01111 10000 10000 10000 10000 10000 01111", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01111 10000 10000 10011 10001 10001 01111", "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "11111 00100 00100 00100 00100 00100 11111", "J": "00111 00001 00001 00001 10001 10001 01110",
    "K": "10001 10010 10100 11000 10100 10010 10001", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "N": "10001 11001 10101 10101 10011 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110", "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110", "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 11011 10001", "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100", "Z": "11111 00001 00010 00100 01000 10000 11111",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}


# ---------- svg helpers ----------

def font_css():
    css = ""
    for weight in (400, 700):
        data = base64.b64encode((HERE / f"mono-{weight}.woff2").read_bytes()).decode()
        css += (f"@font-face{{font-family:M;font-weight:{weight};"
                f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")
    return css


def svg(theme, height, body, label, width=W):
    t = THEMES[theme]
    ramp = "".join(f".r{i}{{fill:{c}}}" for i, c in enumerate(t["ramp"]))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{escape(label, True)}">
<style>{font_css()}
text{{font-family:M,ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:14px;fill:{t['text']}}}
.b{{font-weight:700}}.m{{fill:{t['muted']}}}.s{{font-size:12px}}{ramp}
.q{{animation:q {LOOP}s infinite backwards;transform-box:fill-box;transform-origin:center}}
.n{{opacity:0;animation:n {LOOP}s infinite backwards}}
.g{{opacity:0;fill:{t['text']};animation:g {LOOP}s infinite backwards}}
.p{{animation:p 2.4s ease-in-out infinite}}
@keyframes q{{0%{{opacity:0;transform:scale(.2)}}2.5%,92%{{opacity:1;transform:none}}95%,100%{{opacity:0;transform:scale(.2)}}}}
@keyframes n{{0%{{opacity:0}}2%{{opacity:.8}}4%{{opacity:.25}}6%{{opacity:.7}}9%,100%{{opacity:0}}}}
@keyframes g{{0%,100%{{opacity:0}}2%{{opacity:.55}}7%{{opacity:0}}}}
@keyframes p{{50%{{opacity:.3}}}}
@media(prefers-reduced-motion:reduce){{.q,.n,.g,.p{{animation:none}}}}
</style>
<rect x=".5" y=".5" width="{width-1}" height="{height-1}" rx="6" fill="{t['bg']}" stroke="{t['line']}"/>
{body}
</svg>
"""


def sq(x, y, size, level, delay=None, cls="q", fill=None, h=None):
    style = f' style="animation-delay:{delay:.2f}s"' if delay is not None else ""
    paint = f' fill="{fill}"' if fill else ""
    names = " ".join(n for n in (cls if delay is not None else "", "" if fill or cls == "g" else f"r{level}") if n)
    return (f'<rect class="{names}" x="{x:g}" y="{y:g}" width="{size:g}" height="{h or size:g}" '
            f'rx="{min(size, h or size) * .18:.1f}"{paint}{style}/>')


def text(x, y, s, cls="", anchor=""):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x:g}" y="{y:g}" class="{cls}"{a}>{escape(str(s))}</text>'


def title(x, y, name, cmd=""):
    out = sq(x, y - 9, 9, 4) + text(x + 17, y, name, "b")
    return out + (text(x + 17 + len(name) * 8.4 + 12, y, cmd, "m s") if cmd else "")


def mix(a, b, k):
    ca, cb = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(p + (q - p) * k):02x}" for p, q in zip(ca, cb))


def shade(theme, v):
    """0..1 ink strength to a colour on the ramp."""
    ramp = THEMES[theme]["ramp"]
    v = max(0, min(.999, v)) * (len(ramp) - 1)
    return mix(ramp[int(v)], ramp[int(v) + 1], v % 1)


def wrap(s, width):
    lines = [""]
    for word in s.split():
        if len(lines[-1]) + len(word) + 1 > width:
            lines.append("")
        lines[-1] = (lines[-1] + " " + word).strip()
    return lines


# ---------- header ----------

def portrait(n, theme):
    """n x n grid of ink strengths, None where there's no square."""
    photo = next((p for p in sorted(ROOT.glob("portrait.*"))
                  if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")), None)
    if photo:
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(photo)).convert("RGBA")
        alpha = ImageOps.fit(im.getchannel("A"), (n, n))
        grey = ImageOps.fit(im.convert("RGB").convert("L"), (n, n), Image.LANCZOS)
        grey = ImageOps.autocontrast(grey, cutoff=2)
        dark = theme == "dark"
        return [[None if alpha.getpixel((x, y)) < 100 else
                 .08 + .92 * (grey.getpixel((x, y)) / 255 if dark else 1 - grey.getpixel((x, y)) / 255)
                 for x in range(n)] for y in range(n)]
    rng = random.Random(4)
    grid = [[None] * n for _ in range(n)]
    for y in range(n):
        for x in range(n):
            u, v = (x + .5) / n, (y + .5) / n
            d = math.hypot(u - .5, v - .34) if v < .34 else abs(u - .5)
            body = .16 < u < .84 and .46 < v < .95
            shackle = .17 < d < .28 and v <= .46
            hole = math.hypot(u - .5, v - .64) < .075 or (abs(u - .5) < .035 and .64 < v < .81)
            if body and not hole:
                k = .95 - .45 * (u - .16) - .55 * (v - .46)
            elif hole:
                k = .04
            elif shackle:
                k = .75 - .5 * (u - .2)
            else:
                continue
            grid[y][x] = max(.03, min(1, k + (0 if hole else rng.uniform(-.09, .09))))
    return grid


def header(theme, _):
    rng = random.Random(7)
    out, n, pitch = [], 30, 8
    for y, row in enumerate(portrait(n, theme)):
        for x, v in enumerate(row):
            if v is not None:
                out.append(sq(28 + x * pitch, 28 + y * pitch, pitch - 1.2, 0, rng.uniform(0, 1.5), fill=shade(theme, v)))
    left, top = 316, 34
    cols = max(len(line) * 6 - 1 for line in CFG["name"])
    p = min(16, (W - left - 30) / cols)
    for li, line in enumerate(CFG["name"]):
        for r in range(7):
            bits = "0".join(FONT.get(c, FONT[" "]).split()[r] for c in line.upper()).ljust(cols, "0")
            for c, bit in enumerate(bits):
                x, y = left + c * p, top + (li * 8 + r) * p * .8
                w, h = p - 2, p * .8 - 2
                if rng.random() < .6:
                    out.append(sq(x, y, w, rng.randint(1, 3), rng.uniform(0, 1), "n", h=h))
                if bit == "1":
                    out.append(sq(x, y, w, rng.choice([4, 4, 4, 3]), .9 + c * .03 + rng.uniform(0, .5), h=h))
    base = top + (len(CFG["name"]) * 8 - 1) * p * .8
    out += [text(left, base + 30, CFG["tagline"], "b"),
            sq(left, base + 43, 8, 3), text(left + 16, base + 52, CFG["place"], "m")]
    return svg(theme, 304, "\n".join(out), f"{' '.join(CFG['name']).title()}. {CFG['tagline']}, {CFG['place']}.")


# ---------- about, stack ----------

def about(theme, _):
    t, rows, step = THEMES[theme], CFG["log"], 32
    y0 = 72
    out = [title(28, 36, "about", "git log --graph"),
           f'<path d="M36 {y0}V{y0 + step * (len(rows) - 1)}" stroke="{t["ramp"][2]}" stroke-width="2"/>']
    for i, (msg, when) in enumerate(rows):
        y = y0 + i * step
        if i == 0:
            out.append(f'<rect x="30" y="{y-6}" width="12" height="12" rx="2" fill="{t["bg"]}" stroke="{t["ramp"][4]}" stroke-width="2"/>'
                       + sq(33.5, y - 2.5, 5, 4).replace('class="', 'class="p '))
        else:
            out.append(sq(30, y - 6, 12, 3))
        sha, x = hashlib.sha1(msg.encode()).hexdigest()[:7], 58
        out.append(text(x, y + 5, sha, "m"))
        x += 8 * 8.4
        if i == 0:
            out.append(text(x, y + 5, "(HEAD)", "b"))
            x += 7 * 8.4
        out += [text(x, y + 5, msg), text(W - 28, y + 5, when, "m s", "end")]
    return svg(theme, y0 + step * len(rows), "\n".join(out), "About: " + "; ".join(m for m, _ in rows))


def stack(theme, _):
    t, items, per = THEMES[theme], CFG["stack"], 8
    gap = 10
    w = (W - 56 - gap * (per - 1)) / per
    out = [title(28, 36, "stack", f"ls ~/stack | wc -l  {len(items)}")]
    for i, name in enumerate(items):
        x, y = 28 + i % per * (w + gap), 56 + i // per * 92
        out.append(f'<rect x="{x:g}" y="{y}" width="{w:g}" height="82" rx="6" fill="{t["tile"]}" stroke="{t["line"]}"/>'
                   f'<g class="q" style="animation-delay:{i * .07:.2f}s"><path transform="translate({x + w / 2 - 13:g} {y + 16}) scale(1.0833)" fill="{t["ramp"][4]}" d="{ICONS[name]}"/></g>'
                   + text(x + w / 2, y + 66, name, "s", "middle"))
    rows = math.ceil(len(items) / per)
    return svg(theme, 56 + rows * 92 + 16, "\n".join(out), "Stack: " + ", ".join(items))


# ---------- live data ----------

QUERY = """query($u:String!){user(login:$u){
 contributionsCollection{totalCommitContributions totalPullRequestContributions totalIssueContributions
  contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false){totalCount nodes{name stargazerCount
  languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}"""
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"u": USER}}).encode(),
        {"Authorization": f"Bearer {os.environ['GH_TOKEN']}", "User-Agent": USER})
    with urllib.request.urlopen(req, timeout=30) as r:
        reply = json.load(r)
    if reply.get("errors") or not (reply.get("data") or {}).get("user"):
        sys.exit(f"GitHub API error: {reply.get('errors')}")
    return parse(reply["data"]["user"])


def parse(u):
    c, repos, langs = u["contributionsCollection"], u["repositories"], {}
    for repo in repos["nodes"]:
        if repo["name"].lower() != USER.lower():  # this generator would skew the numbers
            for e in repo["languages"]["edges"]:
                langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    days = [(d["date"], d["contributionCount"], LEVELS.index(d["contributionLevel"]))
            for w in c["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    return dict(total=c["contributionCalendar"]["totalContributions"], days=days, langs=langs,
                bars=[("commits", c["totalCommitContributions"]), ("PRs", c["totalPullRequestContributions"]),
                      ("issues", c["totalIssueContributions"]),
                      ("stars", sum(r["stargazerCount"] for r in repos["nodes"])), ("repos", repos["totalCount"])])


def sample():
    rng, today = random.Random(3), dt.date(2026, 12, 15)
    start = today - dt.timedelta(days=364 + (today.weekday() + 1) % 7)
    days = []
    for i in range((today - start).days + 1):
        n = max(0, int(rng.gauss(1.2 + 2 * math.sin(i / 45) ** 2, 2.2)))
        days.append((str(start + dt.timedelta(days=i)), n, min(4, (n + 1) // 2)))
    return dict(total=sum(d[1] for d in days), days=days,
                langs=dict(TypeScript=56, Python=24, CSS=9, PLpgSQL=7, Dockerfile=4),
                bars=[("commits", 412), ("PRs", 38), ("issues", 18), ("stars", 0), ("repos", 9)])


def streaks(days):
    best = run = 0
    for _, n, _ in days:
        run = run + 1 if n else 0
        best = max(best, run)
    if run == 0 and days and days[-1][1] == 0:  # today isn't over yet
        for _, n, _ in reversed(days[:-1]):
            if not n:
                break
            run += 1
    return run, best


def plural(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def stats(theme, data):
    out = [title(28, 36, "stats", "past 12 months"), title(500, 36, "languages")]
    if not data:
        out += [sq(28 + i * 84, 196, 52, 0, h=8) for i in range(5)]
        out += [sq(500 + c * 16, 56 + r * 16, 13, 0) for r in range(10) for c in range(10)]
        out.append(text(28, 130, "Fills in on the first workflow run.", "m"))
        return svg(theme, 240, "\n".join(out), "GitHub stats, not loaded yet")
    bars = [b for b in data["bars"] if b[1]]
    top = max([v for _, v in bars] or [1])
    step = min(112, 440 / max(1, len(bars)))
    for i, (name, v) in enumerate(bars):
        x = 28 + i * step
        blocks = max(1, round(12 * math.sqrt(v / top)))  # sqrt, so small bars stay readable
        for b in range(blocks):
            out.append(sq(x, 196 - b * 10, 52, 4 if b == blocks - 1 else 3, i * .15 + b * .07, h=8))
        out += [text(x + 26, 196 - blocks * 10 + 1, f"{v:,}", "b", "middle"), text(x + 26, 223, name, "m s", "middle")]
    langs = sorted(data["langs"].items(), key=lambda kv: -kv[1])
    if len(langs) > 5:
        langs = langs[:4] + [("Other", sum(v for _, v in langs[4:]))]
    total = sum(v for _, v in langs) or 1
    order = [4, 2, 3, 1, 0]
    exact = [v / total * 100 for _, v in langs]
    cells = [int(e) for e in exact]
    for i in sorted(range(len(cells)), key=lambda i: cells[i] - exact[i])[:100 - sum(cells)]:
        cells[i] += 1
    flat = [order[i] for i, n in enumerate(cells) for _ in range(n)]
    for i, lv in enumerate(flat):
        out.append(sq(500 + i % 10 * 16, 56 + i // 10 * 16, 13, lv, (i % 10 + i // 10) * .07))
    for i, (name, _) in enumerate(langs):
        y = 70 + i * 28
        out += [sq(682, y - 10, 11, order[i]), text(701, y, name[:11], "s"),
                text(W - 28, y, f"{exact[i]:.0f}%" if exact[i] >= 1 else "<1%", "m s", "end")]
    return svg(theme, 240, "\n".join(out), "Past 12 months: " + ", ".join(f"{v:,} {n}" for n, v in bars)
               + ". Languages: " + ", ".join(f"{n} {e:.0f}%" for (n, _), e in zip(langs, exact)))


def streak(theme, data):
    out, p, x0, y0 = [title(28, 36, "streak")], 11.5, 62, 78
    for r, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(text(28, y0 + r * p + 9, name, "m s"))
    if not data:
        out += [sq(x0 + c * p, y0 + r * p, p - 2, 0) for c in range(53) for r in range(7)]
        out.append(text(x0, 62, "Fills in on the first workflow run.", "m s"))
        return svg(theme, 182, "\n".join(out), "Contribution calendar, not loaded yet")
    first = dt.date.fromisoformat(data["days"][0][0])
    lead, month, last_x = (first.weekday() + 1) % 7, first.month, -99
    for i, (date, _, lv) in enumerate(data["days"]):
        c, r = divmod(i + lead, 7)
        x, y = x0 + c * p, y0 + r * p
        d = dt.date.fromisoformat(date)
        if d.month != month:
            month = d.month
            if x - last_x > 30:
                out.append(text(x, 68, d.strftime("%b"), "m s"))
                last_x = x
        out.append(sq(x, y, p - 2, 0))
        if lv:
            out.append(sq(x, y, p - 2, lv, c * .03 + r * .04))
        out.append(sq(x, y, p - 2, 4, 5 + c * .06 + r * .03, "g"))
    now, best = streaks(data["days"])
    facts = [(f"{data['total']:,}", "contributions"), (plural(best, "day"), "longest streak"),
             (plural(now, "day"), "current streak") if now > 1
             else (plural(sum(1 for d in data["days"] if d[1]), "day"), "with activity")]
    for i, (big, small) in enumerate(facts):
        out += [text(692, 62 + i * 42, big, "b"), text(692, 78 + i * 42, small, "m s")]
    return svg(theme, 182, "\n".join(out), "Past 12 months: " + ", ".join(f"{a} {b}" for a, b in facts))


# ---------- projects, links, footer ----------

REPO_ICON = "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8Z"


def project(theme, item):
    t, w = THEMES[theme], 412
    out = [f'<path transform="translate(22 23)" fill="{t["muted"]}" d="{REPO_ICON}"/>', text(46, 36, item["repo"], "b")]
    out += [sq(w - 58 + i * 12, 26, 9, 2 + i % 3, i * .25) for i in range(3)]
    out += [text(22, 64 + i * 20, line, "m s") for i, line in enumerate(wrap(item["text"], 50))]
    x = 22
    for tag in item["tags"]:
        tw = len(tag) * 7.2 + 18
        out.append(f'<rect x="{x:g}" y="112" width="{tw:g}" height="24" rx="4" fill="{t["tile"]}" stroke="{t["line"]}"/>'
                   + text(x + tw / 2, 128, tag, "s", "middle"))
        x += tw + 8
    return svg(theme, 156, "\n".join(out), f"{item['repo']}: {item['text']}", w)


def link(theme, name):
    w, t = 200, THEMES[theme]
    return svg(theme, 48, sq(22, 19, 10, 4) + text(44, 29, name, "b") + text(w - 22, 29, "->", "m", "end"), name, w)


def push(theme, data):
    count = f" ({data['total']:,}/{data['total']:,})" if data else ""
    n, p = 56, (W - 56) / 56
    out = [text(28, 34, "$ git push origin main", "b"), text(28, 58, f"Writing objects: 100%{count}, done.", "m s")]
    out += [sq(28 + i * p, 72, p - 3, 4 if i > n - 5 else 3, i * .05) for i in range(n)]
    return svg(theme, 104, "\n".join(out), "git push origin main, done.")


# ---------- output ----------

def main():
    data = sample() if "--sample" in sys.argv else fetch() if os.environ.get("GH_TOKEN") else None
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()

    def card(name, draw, arg, alt, width="100%", href=""):
        for theme in THEMES:
            (OUT / f"{name}-{theme}.svg").write_text(draw(theme, arg))
        pic = (f'<picture><source media="(prefers-color-scheme: dark)" srcset="./cards/{name}-dark.svg">'
               f'<img src="./cards/{name}-light.svg" width="{width}" alt="{escape(alt, True)}"></picture>')
        return f'<a href="{escape(href, True)}">{pic}</a>' if href else pic

    blocks = [
        card("header", header, data, f"{' '.join(CFG['name']).title()}. {CFG['tagline']}, {CFG['place']}."),
        card("about", about, data, "About me: " + "; ".join(m for m, _ in CFG["log"])),
        card("stack", stack, data, "Stack: " + ", ".join(CFG["stack"])),
        card("stats", stats, data, "GitHub stats and languages"),
        card("streak", streak, data, "Contribution calendar"),
    ]
    blocks.append("\n".join(card(f"project-{i + 1}", project, p, f"{p['repo']}: {p['text']}", "49%",
                                 f"https://github.com/{USER}/{p['repo']}") for i, p in enumerate(CFG["projects"])))
    links = {k: v for k, v in CFG["links"].items() if v}
    if links:
        blocks.append("\n".join(card(f"link-{k.lower()}", link, k, k, "24%", v) for k, v in links.items()))
    blocks.append(card("push", push, data, "git push origin main, done."))
    (ROOT / "README.md").write_text("<!-- Generated by scripts/build.py. Edit config.json instead. -->\n\n"
                                    + "\n\n".join(f'<p align="center">\n{b}\n</p>' for b in blocks) + "\n")


if __name__ == "__main__":
    main()
