"""招式：eight ready-made ways to stage a sentence, in the channel's own colours, font, outline and motion.

  import moves            (after `from reels_lib import *`; 9:16 only)
  python moves.py out.png a contact sheet of all eight in the current channel's look (REELS_BRAND picks the channel)

Every move takes (c, t, lt, ...): the scene's local time drives it. `beats` = local seconds each item appears, best taken
from the words themselves: beats=[R.L("scene", 12.4), R.L("scene", 13.1)]. Without beats the items come at even steps.

  over whatever is already drawn (R.face, photo_scene, paper_bg ...):
    slam_words   大字逐字砸下      feeling, pain point, reversal, closing line
    callouts     重點詞浮標        one or two key terms in the sentence, pointing at something
    receipt      收據列印          what was spent / saved, items adding up
  on the channel's paper (bg=False: over your own background):
    stack_cards  卡片越疊越高      things piling up
    compare      前後對比加漲跌標  "it was X, now it is Y", two comparable numbers
  whole screen:
    same_word    同字異材快切      the one word to remember
    word_wall    情緒詞整面牆      a word said again and again; the speaker stands in front (needs 去背)
    breakout     破框而出          first line or emotional peak; the speaker leans out of a picture (needs 去背)

Numbers must be the ones said in the recording; an illustrative number needs note="數字為示意".
"""
import math, sys
from reels_lib import *            # noqa: F401,F403
from reels_lib import _lum, _plain, _tex_halftone

NIGHT = mix(INK, "#000000", 0.45)      # veil / dark backing in the channel's own ink
LEFT, RIGHT = 70, W - 70               # nothing important closer to the sides


if not PORTRAIT: print("[moves] 這些招式是 9:16 直式的版面，16:9 長片請不要用")


def _beat(beats, i, first, step):
    return beats[i] if beats is not None and i < len(beats) else (beats[-1] + step * (i + 1 - len(beats)) if beats else first + i * step)

def _on(bg):
    """the readable one of ink / white on a colour"""
    return WHITE if _lum(bg) < 0.5 else INK

def _mid(sz): return sz * 0.36         # baseline offset that centres a line of Chinese on y


# ---------------- 1. 大字逐字砸下 ----------------
def slam_words(c, t, lt, words, sub=None, beats=None, y=None, veil=0.5, step=0.13, size=270):
    """words: 2-8 big characters, '|' = new line, 【】 = accent colour; beats: one per character (or leave out).
    sub: a small line that follows. veil: how much the picture behind is dimmed (0 on plain paper)."""
    lines, k = [], 0
    for row in words.split("|"):
        out, key = [], False
        for ch in row:
            if ch in "【】": key = ch == "【"; continue
            out.append((ch, key, k)); k += 1
        lines.append(out)
    n = k
    if veil: c.drawRect(skia.Rect.MakeWH(W, H), P(NIGHT, veil * prog(lt, 0, 0.18)))
    base = WHITE if veil >= 0.3 else FG
    room = ILLU_BOTTOM - ILLU_TOP - (110 if sub else 0)
    sz = min([size, room / (len(lines) * 1.14)] + [fit("".join(ch for ch, _, _ in ln), size, RIGHT - LEFT) for ln in lines if ln])
    y = y or (ILLU_TOP + ILLU_BOTTOM) / 2
    top = y - (len(lines) - 1) * sz * 0.57 - (40 if sub else 0)
    fall = 0.16
    hit = lambda i: _beat(beats, i, 0.1, step) + fall
    # the whole line jolts a little on every landing
    jolt = sum(math.exp(-(lt - hit(i)) * 16) for i in range(n) if lt >= hit(i))
    with Xf(c, math.sin(lt * 90) * 5 * min(jolt, 1.4), 9 * min(jolt, 1.4)):
        for r, ln in enumerate(lines):
            ws = [font(sz).measureText(ch) for ch, _, _ in ln]
            x, cy = W / 2 - sum(ws) / 2, top + r * sz * 1.14
            for (ch, key, i), w in zip(ln, ws):
                q = prog(lt, hit(i) - fall, fall)
                if q > 0:
                    after = clamp((lt - hit(i)) / 0.16)
                    sc = lerp(2.5, 1.0, q ** 3) if q < 1 else 1 - 0.07 * math.sin(math.pi * after)
                    if 0 < after < 1:                       # short ticks thrown out by the landing
                        for a in (-150, -30, 30, 150):
                            dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
                            d0 = sz * (0.52 + 0.16 * after); d1 = d0 + sz * 0.14 * (1 - after)
                            c.drawLine(x + w / 2 + dx * d0, cy + dy * d0, x + w / 2 + dx * d1, cy + dy * d1,
                                       P(SUN, 1 - after, stroke=9, raw=True))
                    with Xf(c, x + w / 2, cy, sc, 0, clamp(q * 1.6)):
                        text(c, ch, 7, _mid(sz) + 9, sz, NIGHT, 0.45 if veil else 0.0, bold=sz * 0.03)
                        text(c, ch, 0, _mid(sz), sz, SUN if key and veil >= 0.3 else ACC if key else base, bold=sz * 0.03)
                x += w
        if sub:
            k = eo(prog(lt, hit(n - 1) + 0.12, 0.3))
            sy = top + (len(lines) - 1) * sz * 1.14 + sz * 0.5 + 84
            if k > 0:
                ss = fit(_plain(sub), 56, 820); w = font(ss).measureText(_plain(sub))
                rrect(c, W / 2 - (w / 2 + 34) * k, sy - 46, (w + 68) * k, 92, 46, P(ACC))
                text(c, _plain(sub), W / 2, sy + _mid(ss), ss, _on(ACC), prog(k, 0.6, 0.4))



# ---------------- 2. 卡片越疊越高 ----------------
def stack_cards(c, t, lt, items, title=None, beats=None, step=0.55, bg=True):
    """items: 2-7 short lines. Each lands on top of the pile; the taller the pile, the more it leans and sways."""
    if bg: paper_bg(c, t); deco(c, t, 0.5)
    n = len(items); top = ILLU_TOP + (110 if title else 0)
    if title: text(c, title, W / 2, ILLU_TOP + 46, fit(title, 64, 880), FG, eo(prog(lt, 0, 0.3)), bold=1.5)
    h = min(170, (ILLU_BOTTOM - top) / (n * 0.9 + 0.35)); w, pitch = 760, h * 0.9
    landed = sum(eo(prog(lt, _beat(beats, i, 0.25, step), 0.3)) for i in range(n))
    sway = math.sin(t * 2.3) * 0.55 * landed / n * (0.4 + landed / 5)
    cols = [WHITE, note_fill(PEACH), note_fill(SKY), note_fill(SUN), note_fill(ROSE), note_fill(SAGE), note_fill(LILAC)]
    foot = ILLU_BOTTOM - h * 0.62
    rrect(c, W / 2 - 440, foot + h / 2 + 4, 880, 12, 6, P(FG, 0.22))
    for i, s in enumerate(items):
        q = prog(lt, _beat(beats, i, 0.25, step), 0.32)
        if q <= 0: continue
        over = landed - i - 1                                 # cards above press this one
        squash = 1 - 0.05 * math.sin(math.pi * clamp((over % 1) if over > 0 else 0))
        lean = (i + 1) * sway
        x = W / 2 + lean * 9 + (14 if i % 2 else -14); y = lerp(-h, foot - i * pitch, eback(q, 1.2))
        with Xf(c, x, y, 1, (1.6 if i % 2 else -1.4) + lean * 0.5 + (1 - eo(q)) * 9):
            c.scale(1, squash)
            shadow(c, -w / 2, -h / 2, w, h, 20, 0.16)
            rrect(c, -w / 2, -h / 2, w, h, 20, P(cols[i % len(cols)])); rrect(c, -w / 2, -h / 2, w, h, 20, P(INK, stroke=6))
            c.drawCircle(-w / 2 + 74, 0, h * 0.25, P(ACC))
            text(c, str(i + 1), -w / 2 + 74, _mid(h * 0.3), h * 0.3, _on(ACC), bold=1)
            text(c, s, -w / 2 + 132, _mid(fit(s, h * 0.4, w - 180)), fit(s, h * 0.4, w - 180), INK, align="l", bold=1.5)


# ---------------- 3. 重點詞浮標 ----------------
def callouts(c, t, lt, tags, beats=None, step=0.45, hold=None):
    """tags: 1-4 of (text, (x, y)) or (text, (x, y), "l" / "r"): the point it refers to on the canvas, and the side the
    label sits on (default: alternating, starting left). Labels keep to the edges so a face in the middle stays clear.
    hold: local second everything leaves. The points do NOT follow a moving speaker: keep the scene under about 3 s."""
    leave = eo(prog(lt, hold, 0.25)) if hold else 0.0
    rows = {"l": [], "r": []}
    for i, tag in enumerate(tags):
        side = tag[2] if len(tag) > 2 else ("l" if i % 2 == 0 else "r")
        rows[side].append((tag[1][1], i, tag[0], tag[1]))
    for side, group in rows.items():
        last = -1e9
        for ay, i, s, (ax, _) in sorted(group):
            y = clamp(max(ay - 70, last + 132), ILLU_TOP + 50, ILLU_BOTTOM - 50); last = y
            q = prog(lt, _beat(beats, i, 0.15, step), 0.42)
            if q <= 0: continue
            sz = fit(s, 58, 330); w = font(sz).measureText(s) + 64; h = 100
            x = LEFT + w / 2 if side == "l" else RIGHT - w / 2
            edge = x + w / 2 if side == "l" else x - w / 2
            with Xf(c, 0, math.sin(t * 1.8 + i * 1.7) * 5, 1, 0, 1 - leave):
                ln = skia.Path(); ln.moveTo(ax, ay); ln.quadTo((ax + edge) / 2, y, edge, y)
                path_part(c, ln, eo(clamp(q * 2)), P(NIGHT, 0.35, stroke=11, raw=True))
                path_part(c, ln, eo(clamp(q * 2)), P(WHITE, stroke=5, raw=True))
                c.drawCircle(ax, ay, 24 + 5 * math.sin(t * 5), P(SUN, 0.45)); c.drawCircle(ax, ay, 12, P(ACC)); c.drawCircle(ax, ay, 12, P(WHITE, stroke=4, raw=True))
                k = eback(clamp(q * 2 - 1), 2.0)
                if k > 0:
                    with Xf(c, x, y, k):
                        shadow(c, -w / 2, -h / 2, w, h, h / 2, 0.2)
                        rrect(c, -w / 2, -h / 2, w, h, h / 2, P(WHITE)); rrect(c, -w / 2, -h / 2, w, h, h / 2, P(INK, stroke=6))
                        text(c, s, 0, _mid(sz), sz, INK, bold=1.8)


# ---------------- 4. 前後對比加漲跌標 ----------------
def _num(v, like):
    d = len(f"{like}".split(".")[1]) if isinstance(like, float) and not float(like).is_integer() else 0
    return f"{v:,.{d}f}"

def compare(c, t, lt, before, after, title=None, good="down", note=None, beats=None, bg=True):
    """before / after: (label, number, unit). Two columns in true proportion, then the change in percent.
    good: "down" / "up" = the direction that is good news (green, the other is the alert colour), None = neutral.
    beats: [first column, second column, the change]."""
    if bg: paper_bg(c, t); deco(c, t, 0.4)
    top = ILLU_TOP + (100 if title else 0); foot = ILLU_BOTTOM - (130 if note else 80)
    if title: text(c, title, W / 2, ILLU_TOP + 40, fit(title, 64, 900), FG, eo(prog(lt, 0, 0.3)), bold=1.5)
    a, b = before[1], after[1]; big = max(abs(a), abs(b)) or 1
    up = b > a; same = a == b
    tone = ACC if good is None or same else (GREEN if (good == "up") == up else RED)
    full = foot - top - 190
    c.drawLine(150, foot, W - 150, foot, P(FG, 0.5, stroke=6, raw=True))
    tops = []
    for j, ((lab, v, unit), x, col) in enumerate(((before, 330, GRAY), (after, 750, tone))):
        k = eio(prog(lt, _beat(beats, j, 0.2, 0.75), 0.6)); hh = max(14, full * abs(v) / big) * k
        tops.append(foot - max(14, full * abs(v) / big))
        if k <= 0: continue
        pth = skia.Path(); r = min(26, hh / 2)
        pth.addRoundRect(skia.Rect.MakeLTRB(x - 120, foot - hh, x + 120, foot), [r, r, r, r, 0, 0, 0, 0])
        c.drawPath(pth, P(col)); c.drawPath(pth, P(INK, stroke=6))
        s = _num(v * k, v); sz = fit(_num(v, v), 124, 330)
        text(c, s, x, foot - hh - 78, sz, FG if j == 0 else (tone if not DARK else FG), bold=3)
        text(c, unit, x, foot - hh - 28, 40, FG, 0.75)
        text(c, lab, x, foot + 58, fit(lab, 50, 380), FG, bold=1.2)
    q = prog(lt, _beat(beats, 2, 0.2, 0.75), 0.45)
    if q > 0:
        s = "一樣" if same else (f"{abs(b - a) / abs(a) * 100:.0f}%" if a else _num(abs(b - a), b))
        w = font(66).measureText(s) + (70 if same else 130)
        # above the shorter column when it is clearly shorter, else across the gap between the columns: never on a number
        if abs(tops[0] - tops[1]) >= 330: x, y = (750 if b < a else 330), max(tops) - 250
        else: x, y = 540, (max(tops) + foot) / 2
        with Xf(c, x, y, eback(q, 2.2), -3):
            shadow(c, -w / 2, -56, w, 112, 56, 0.2)
            rrect(c, -w / 2, -56, w, 112, 56, P(tone)); rrect(c, -w / 2, -56, w, 112, 56, P(INK, stroke=6))
            on = _on(tone)
            if not same:
                bob = math.sin(t * 5) * 4 * (-1 if up else 1); d = -1 if up else 1
                tri = skia.Path(); tri.moveTo(-w / 2 + 34, -15 * d + bob); tri.lineTo(-w / 2 + 78, -15 * d + bob); tri.lineTo(-w / 2 + 56, 19 * d + bob); tri.close()
                c.drawPath(tri, P(on))
            text(c, s, 0 if same else 28, _mid(66), 66, on, bold=2)
    if note: text(c, note, W / 2, ILLU_BOTTOM - 6, 34, FG, 0.7)


# ---------------- 5. 同字異材快切 ----------------
def _m_flat(c, t, s, sz):
    c.clear(hx(ACC)); text(c, s, 0, _mid(sz), sz, _on(ACC), bold=sz * 0.03)

def _m_print(c, t, s, sz):                                   # misregistered two-colour print on halftone dots
    c.clear(hx(SUN)); _tex_halftone(c, 330, 460, 420, ACC, 0.35, t, 3); _tex_halftone(c, -380, -520, 420, ACC, 0.35, t, 5)
    text(c, s, 12, _mid(sz) + 12, sz, ACC, 0.75, bold=sz * 0.03); text(c, s, 0, _mid(sz), sz, INK, bold=sz * 0.02)

def _m_line(c, t, s, sz):                                    # outline only, echoed
    c.clear(hx(NIGHT))
    for i in range(4, -1, -1):
        w = font(sz).measureText(s); c.drawString(s, -w / 2 + i * 14, _mid(sz) + i * 14, font(sz), P(WHITE if i == 0 else SUN, 1 if i == 0 else 0.5 - i * 0.09, stroke=5, raw=True))

def _m_chalk(c, t, s, sz):
    c.clear(hx(mix(GREEN, "#1E2622", 0.78)))
    with chalk_layer(c): text(c, s, 0, _mid(sz), sz, "#F6F3EA", bold=sz * 0.02)
    ln = skia.Path(); ln.moveTo(-300, sz * 0.72); ln.quadTo(0, sz * 0.62, 310, sz * 0.74); c.drawPath(ln, chalk_paint(SUN, 1, 12))

def _m_snips(c, t, s, sz):                                   # letters cut out of different papers
    c.clear(hx(mix(SKY, BG, 0.35))); cols = [WHITE, PEACH, SUN, ROSE, SAGE]
    ws = [font(sz * 0.86).measureText(ch) + 34 for ch in s]; x = -sum(ws) / 2
    for i, (ch, w) in enumerate(zip(s, ws)):
        with Xf(c, x + w / 2, (18 if i % 2 else -18), 1, (5 if i % 2 else -6)):
            hh = sz * 0.6; p = skia.Path(); p.moveTo(-w / 2, -hh); p.lineTo(w / 2 - 10, -hh - 14); p.lineTo(w / 2 + 6, hh); p.lineTo(-w / 2 + 12, hh + 12); p.close()
            c.save(); c.translate(8, 14); c.drawPath(p, P(INK, 0.22, blur=10)); c.restore()
            c.drawPath(p, P(cols[i % 5])); text(c, ch, 0, _mid(sz * 0.86), sz * 0.86, INK, bold=sz * 0.02)
        x += w

MATERIALS = {"flat": _m_flat, "print": _m_print, "line": _m_line, "chalk": _m_chalk, "snips": _m_snips}   # + "paper": the channel's own, drawn in same_word

def same_word(c, t, lt, word, every=0.36, order=("flat", "print", "line", "chalk", "snips", "paper"), size=330):
    """word: 1-5 characters, the same place and size in every material; the last material of `order` stays.
    every: seconds per material, never under 0.34 (at most three full-screen changes a second: safe for sensitive eyes)."""
    every = max(0.34, every); i = min(int(lt / every), len(order) - 1); k = clamp((lt - i * every) / 0.12)
    sz = fit(word, size, 880); cy = (ILLU_TOP + ILLU_BOTTOM) / 2
    c.save(); c.clipRect(skia.Rect.MakeWH(W, H))
    # materials paint a whole background around their own centre; paper_bg needs the canvas' real corner
    if order[i] == "paper": paper_bg(c, t); deco(c, t, 0.7)
    with Xf(c, W / 2, cy, lerp(1.06, 1.0, eo(k))):
        if order[i] == "paper":
            w = font(sz).measureText(word); rrect(c, -w / 2 - 26, sz * 0.12, w + 52, sz * 0.4, sz * 0.1, P(SUN, 0.7))
            text(c, word, 0, _mid(sz), sz, ACC if not DARK else FG, bold=sz * 0.03)
        else: MATERIALS[order[i]](c, t, word, sz)
    c.restore()


# ---------------- 6. 收據列印 ----------------
def receipt(c, t, lt, title, rows, total=None, sub=None, beats=None, step=0.5, x=None, y=None, w=640):
    """rows: 2-6 of (item, value as said, e.g. "38 刀"); total: (label, value) stamped at the end.
    x: centre (default the middle), y: the printer slot (default the top of the picture area). Beside a speaker: w=430."""
    x = x or W / 2; y = y or ILLU_TOP + 20; u = w / 640
    lh, head = 84 * u, (176 if sub else 128) * u
    marks = [_beat(beats, i, 0.5, step) for i in range(len(rows))]
    end = (_beat(beats, len(rows), 0.5, step) if beats and len(beats) > len(rows) else marks[-1] + step)
    # paper comes out line by line, in short pushes like a real printer
    out = head * eo(prog(lt, 0.1, 0.35)) + sum(lh * eo(prog(lt, m - 0.18, 0.2)) for m in marks) + (138 * u if total else 40 * u) * eo(prog(lt, end - 0.18, 0.25))
    full = head + lh * len(rows) + (138 if total else 40) * u
    with Xf(c, x, y):
        c.save(); c.clipRect(skia.Rect.MakeLTRB(-w, 0, w, full + 90))
        zig = 22 * u; p = skia.Path(); p.moveTo(-w / 2, -40); p.lineTo(w / 2, -40); p.lineTo(w / 2, out); m = 16
        for i in range(m): p.lineTo(w / 2 - w * (i + 0.5) / m, out + zig); p.lineTo(w / 2 - w * (i + 1) / m, out)
        p.close()
        c.save(); c.translate(6, 14); c.drawPath(p, P(NIGHT, 0.28, blur=16)); c.restore()
        c.drawPath(p, P("#FFFDF8")); c.drawPath(p, P(INK, stroke=4))
        c.clipPath(p, skia.ClipOp.kIntersect, True)            # each line shows as the paper reaches it: title first, total last
        ts = fit(title, 58 * u, w - 80 * u); text(c, title, 0, 82 * u, ts, INK, bold=1.8)
        if sub: text(c, sub, 0, 134 * u, fit(sub, 34 * u, w - 80 * u), INK, 0.65)
        c.drawLine(-w / 2 + 34 * u, head - 14 * u, w / 2 - 34 * u, head - 14 * u, P(INK, 0.5, stroke=3, dash=[10, 9], raw=True))
        for i, (a, b) in enumerate(rows):
            yy = head + lh * (i + 0.62); sb = fit(b, 46 * u, w * 0.4); wb = font(sb).measureText(b)
            sa = fit(a, 44 * u, w - 110 * u - wb); wa = font(sa).measureText(a)
            text(c, a, -w / 2 + 40 * u, yy, sa, INK, align="l", bold=0.8); text(c, b, w / 2 - 40 * u, yy, sb, INK, align="r", bold=1.6)
            x0, x1 = -w / 2 + 56 * u + wa, w / 2 - 56 * u - wb
            if x1 > x0 + 12: c.drawLine(x0, yy - 8 * u, x1, yy - 8 * u, P(INK, 0.35, stroke=3, dash=[2, 10], raw=True))
        if total:
            yy = head + lh * len(rows) + 20 * u
            c.drawLine(-w / 2 + 34 * u, yy, w / 2 - 34 * u, yy, P(INK, stroke=4, raw=True))
            sv = fit(total[1], 72 * u, w * 0.52); wv = font(sv).measureText(total[1]); k = eo(prog(lt, end + 0.1, 0.25))
            rrect(c, w / 2 - 52 * u - wv, yy + 22 * u, (wv + 24 * u) * k, 80 * u, 12, P(SUN, 0.8))
            text(c, total[0], -w / 2 + 40 * u, yy + 78 * u, fit(total[0], 48 * u, w * 0.36), INK, align="l", bold=1.6)
            text(c, total[1], w / 2 - 40 * u, yy + 86 * u, sv, ACC, align="r", bold=2.2)
        c.restore()
        rrect(c, -w / 2 - 36, -24, w + 72, 46, 23, P(NIGHT)); rrect(c, -w / 2 - 12, -4, w + 24, 8, 4, P("#000000", 0.6))
        c.drawCircle(w / 2 + 12, -1, 6, P(GREEN if out >= full - 1 else SUN))


# ---------------- 7. 情緒詞整面牆 ----------------
_TILES = {}
def _tile(s, size, col, strong):
    """one word of the wall as a picture: drawing thick outlined letters 40 times a frame is slow"""
    key = (s, size, col, strong)
    if key not in _TILES:
        pad = 12; sf = skia.Surface(int(font(size).measureText(s)) + pad * 2, int(size * 1.1) + pad * 2)
        cc = sf.getCanvas(); cc.clear(0)
        text(cc, s, pad, pad + size * 0.72 + size * 0.05, size, col, align="l", bold=size * 0.03 if strong else 0)
        _TILES[key] = sf.makeImageSnapshot(), pad
    return _TILES[key]

def word_wall(c, t, lt, word, person=None, other=None, color=None, size=190):
    """word: 1-5 characters filling the wall; other: a second word for every other row.
    person: draws whoever stands in front, e.g. person=lambda c: R.cutout(c, t, focus=FOCUS). None = a wall of type only."""
    col = color or ACC; on = _on(col); c.drawRect(skia.Rect.MakeWH(W, H), P(col))
    lh = size * 1.1; rows = int(H / lh) + 2
    for r in range(rows):
        s = other if other and r % 2 else word; strong = r % 2 == 0
        k = eo(prog(lt, 0.03 * r, 0.3))
        if k <= 0: continue
        pitch = font(size).measureText(s) + size * 0.42; d = 1 if r % 2 else -1
        x = ((lt * 55 * d + r * size * 0.7) % pitch) - pitch - (1 - k) * 500 * d
        img, pad = _tile(s, size, on, strong)
        while x < W + (1 - k) * 500:
            c.drawImage(img, x - pad, r * lh - pad, skia.SamplingOptions(skia.FilterMode.kLinear), skia.Paint(Alphaf=(0.95 if strong else 0.3) * k))
            x += pitch
    if person: person(c)
    g = P(col); g.setShader(skia.GradientShader.MakeLinear([skia.Point(0, SUB_Y - 230), skia.Point(0, SUB_Y + 230)],
                                                    [hx(NIGHT, a) for a in (0, 0.4, 0.4, 0)], [0, 0.35, 0.65, 1]))
    c.drawRect(skia.Rect.MakeLTRB(0, SUB_Y - 230, W, SUB_Y + 230), g)     # quiet strip behind the subtitles


# ---------------- 8. 破框而出 ----------------
def breakout(c, t, lt, who, focus=(0.5, 0.4), zoom=1.0, rect=None, rise=None, at=0.35, tilt=-3.5, bg=True):
    """who: the Reel (R). The speaker's footage in a white picture frame; from `at` on, head and shoulders come out over
    its top edge. rect: the frame (x, y, w, h); rise: how far above it the footage goes on. The top of the head must be
    inside the source picture with some room above it, and `focus` / `zoom` set so the frame's edge crosses the shoulders."""
    if bg:
        paper_bg(c, t, mix(BG, SUN, 0.35)); deco(c, t, 0.6)
    room = ILLU_BOTTOM - ILLU_TOP
    x, y, w, h = rect or (130, ILLU_TOP + room * 0.44, W - 260, room * 0.52)
    rise = min(rise or room * 0.42, y - SAFE_TOP); whole = (x, y - rise, w, h + rise)
    k = eback(prog(lt, 0, 0.35), 1.4); up = eback(prog(lt, at, 0.4), 1.6)
    if k <= 0: return
    with Xf(c, x + w / 2, y + h / 2, lerp(0.8, 1, k) + 0.012 * lt, tilt, clamp(k)):
        c.translate(-x - w / 2, -y - h / 2)
        shadow(c, x - 20, y - 20, w + 40, h + 40, 10, 0.28)
        rrect(c, x - 20, y - 20, w + 40, h + 40, 10, P(WHITE)); rrect(c, x - 20, y - 20, w + 40, h + 40, 10, P(INK, stroke=6))
        c.save(); c.clipRect(skia.Rect.MakeXYWH(x, y, w, h), True); who.face(c, t, rect=whole, focus=focus, zoom=zoom); c.restore()
        if up > 0:
            c.save(); c.clipRect(skia.Rect.MakeLTRB(x, y - rise * min(up, 1), x + w, y + h), True)
            who.cutout(c, t, rect=whole, focus=focus, zoom=zoom); c.restore()


# ---------------- contact sheet ----------------
NAMES = {"slam_words": "大字逐字砸下", "stack_cards": "卡片越疊越高", "callouts": "重點詞浮標", "compare": "前後對比加漲跌標",
         "same_word": "同字異材快切", "receipt": "收據列印", "word_wall": "情緒詞整面牆", "breakout": "破框而出"}

class _Vase:
    """stands in for the speaker on the contact sheet (nobody is drawn, STYLE.md rule 14)"""
    def _put(s, c, rect, full):
        import props
        x, y, w, h = rect; c.save(); c.clipRect(skia.Rect.MakeXYWH(x, y, w, h))
        if full: c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), P(SKY))
        with Xf(c, x + w / 2, y + h * 0.55, h / 620): props.vase(c, 1.2, 0.8)
        c.restore()
    def face(s, c, t, rect=(0, 0, W, H), **kw): s._put(c, rect, True)
    def cutout(s, c, t, rect=(0, 0, W, H), **kw): s._put(c, rect, False)

def demo(name, c, t, lt):
    v = _Vase(); back = lambda: v.face(c, t, rect=(0, 260, W, 1400)) if c.drawRect(skia.Rect.MakeWH(W, H), P(SKY)) is None else None
    if name == "slam_words": back(); slam_words(c, t, lt, "剪【好】了", sub="一支 Reels 剪完")
    elif name == "stack_cards": stack_cards(c, t, lt, ["回訊息", "改簡報", "剪影片", "寫文案", "訂便當"], title="今天的待辦")
    elif name == "callouts": back(); callouts(c, t, lt, [("剪停頓", (430, 640)), ("上字幕", (650, 760)), ("配音效", (440, 980))])
    elif name == "compare": compare(c, t, lt, ("以前", 180, "分鐘"), ("現在", 20, "分鐘"), title="剪一支 Reels", note="數字為示意")
    elif name == "same_word": same_word(c, t, lt, "剪片")
    elif name == "receipt": back(); receipt(c, t, lt, "這支影片", [("剪掉停頓", "38 刀"), ("上字幕", "24 句"), ("換畫面", "15 次")], total=("省下", "2 小時"), sub="數字為示意")
    elif name == "word_wall": word_wall(c, t, lt, "剪輯", other="自動剪", person=lambda c: v.cutout(c, t, rect=(0, 500, W, 1420)))
    elif name == "breakout": breakout(c, t, lt, v)

def sheet(path, times=(0.35, 1.0, 3.6), names=None):
    """one row per time, one column per move"""
    names = names or list(NAMES); tw, th = 270, 480
    sf = skia.Surface(tw * len(names), (th + 44) * len(times)); c = sf.getCanvas(); c.clear(hx("#22252A"))
    for r, lt in enumerate(times):
        for i, n in enumerate(names):
            with Xf(c, i * tw, r * (th + 44), 1):
                text(c, f"{NAMES[n]} {lt:g}s", tw / 2, 31, 22, WHITE)
                c.translate(0, 44); c.scale(tw / W, tw / W); c.clipRect(skia.Rect.MakeWH(W, H)); demo(n, c, lt, lt)
    sf.makeImageSnapshot().save(path); print("OK", path)

if __name__ == "__main__":
    if len(sys.argv) < 2: print(__doc__)
    else: sheet(sys.argv[1])
