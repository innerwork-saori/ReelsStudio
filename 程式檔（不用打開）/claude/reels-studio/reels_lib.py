"""Reels engine (Reels Studio): Skia drawing -> PyAV H.264/AAC, 1080x1920 @30fps.

A clip script (see TEMPLATE_clip.py) only defines: the edit (KEEPS), subtitles, scene functions and the
scene list, then calls Reel(...).cli().  Everything shared lives here so every Reel looks like one series:
palette, font, decorations, subtitle box, top tag, title card, transitions, end card, audio build, encode.
With style preset "free" these built-ins are only a fallback: the clip script may draw its own title, subtitles
(Reel(..., subtitle=fn)), backgrounds and transitions (TRANS value = fn) following the channel's BRAND.md.

The channel's look comes from brand.json (see BRAND_DIR below; written by the reels-studio setup interview):
name, palette preset + colour overrides, font, end card, layout look (style) and layout rules (layout).
Without a brand.json the defaults below are used, with the "free" layout look.

Two picture modes, freely mixed inside one clip:
  illustrated  scenes drawn with shapes / props.py / Pexels media (audio-only sources)
  face         the speaker's own footage, frame-synced to the audio edit: Reel(..., source_video=...) + R.face()

CLI of a clip script:
  python clip.py audio            build clip_audio.wav from seg.wav + KEEPS (prints dB at every cut)
  python clip.py sheet            preview frame at 70% of every scene -> sheet_*.png contact sheets (read them!)
  python clip.py preview 3.2 7.5  specific seconds -> preview_XX.XX.png
  python clip.py render           full MP4 (+ verify), then deletes the sheet / preview images (remake them to check again)
  python clip.py render --parts 4 the same, rendered in 4 processes at once (long videos; default = half the CPU cores)
  python clip.py srt              <out>.srt subtitles + <out>_章節.txt chapter times (YouTube long-form)
  python clip.py subs             list every subtitle (source second, output second, text) to proofread

Canvas: 9:16 1080x1920 (Reels / Shorts) unless the clip script sets os.environ["REELS_ASPECT"] = "16:9" BEFORE
importing this module (TEMPLATE_youtube_clip.py does): then 1920x1080 for YouTube long-form, with lower-third
subtitles (draw_subtitle_lower), chapter_card(), podcast_bg() for audio-only recordings, and the title / end cards
laid out for a landscape screen. Nothing changes for 9:16.
"""
import math, os, sys, random, glob, json, re, bisect
import numpy as np, skia, av, soundfile as sf

ASPECT = os.environ.get("REELS_ASPECT", "9:16").strip()
if ASPECT not in ("9:16", "16:9"):
    print(f"[reels_lib] REELS_ASPECT={ASPECT!r} is not 9:16 or 16:9, using 9:16"); ASPECT = "9:16"
PORTRAIT = ASPECT == "9:16"
W, H, FPS = (1080, 1920, 30) if PORTRAIT else (1920, 1080, 30)
# decoration coordinates are written for 1080x1920; KX / KY move them onto the canvas (exactly 1.0 on 9:16)
KX, KY = W / 1080, H / 1920
KS = min(KX, KY) ** 0.5                     # size of corner decorations (ferns ...) on a landscape canvas
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------- brand (brand.json) ----------------
def _project_file():
    """<material folder>\\_reels_studio.json (written by the Reels Studio panel), looked up from the running script's
    folder (clip.py lives in <material>\\_reels_work\\clipN\\) and the working folder, a few levels up"""
    starts = [os.path.dirname(os.path.abspath(sys.argv[0])) if sys.argv and sys.argv[0] else None, os.getcwd()]
    for d in filter(None, starts):
        for _ in range(4):
            p = os.path.join(d, "_reels_studio.json")
            if os.path.exists(p): return p
            if os.path.dirname(d) == d: break
            d = os.path.dirname(d)
    return None

def _project():
    p = _project_file()
    try: return json.load(open(p, encoding="utf-8")) if p else {}
    except Exception: return {}

def _project_brand():
    """channel picked in the Reels Studio panel: "brand" in _reels_studio.json"""
    b = _project().get("brand")
    if b:
        b = b if os.path.isabs(b) else os.path.join(HERE, b)
        if os.path.isdir(b): return b
        print(f"[reels_lib] channel folder {b} (from {_project_file()}) not found, using my-brand")
    return None

BRAND_DIR = os.environ.get("REELS_BRAND") or _project_brand() or os.path.join(HERE, "my-brand")
PALETTES = {   # bg may be light or dark; text straight on the background uses FG (INK on light, fg on dark)
    "cream": dict(bg="#FFF6EC", ink="#3D2C29", accent="#EF6F3C", highlight="#F7B538", peach="#F9C9B0", rose="#E98A7E",
                  sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CBC2BA"),
    "mint":  dict(bg="#F3FAF6", ink="#23413A", accent="#2E9E83", highlight="#F6C445", peach="#FBD3B9", rose="#EE8F84",
                  sage="#A6D3B8", sky="#9ED2E6", lilac="#CBC6EE", alert="#E2533B", ok="#5DAE7E", gray="#C3CCC7"),
    "sky":   dict(bg="#F2F7FC", ink="#1F3350", accent="#3A7BD5", highlight="#FFC94A", peach="#F8CDB6", rose="#EF8E9C",
                  sage="#A9CFB0", sky="#A9D3F0", lilac="#C9C3F0", alert="#E2533B", ok="#5DAE7E", gray="#C2CAD4"),
    "blush": dict(bg="#FFF3F3", ink="#4A2C3A", accent="#E2587A", highlight="#F7C04A", peach="#FAC8B4", rose="#F0A0B0",
                  sage="#A8CFA8", sky="#AAD4E4", lilac="#D8C6EE", alert="#D9433B", ok="#6FB28A", gray="#D2C3C8"),
    "mono":  dict(bg="#F7F6F3", ink="#222222", accent="#FF5A36", highlight="#FFD23F", peach="#EDE6DF", rose="#F2B5A7",
                  sage="#C8D5C0", sky="#CFDDE6", lilac="#DAD5EA", alert="#E0412F", ok="#5FA777", gray="#CCCAC5"),
    # dark paper: props keep their light fills + dark outlines (sticker-like), FG is the text colour on the background
    "night": dict(bg="#1C2233", ink="#141824", fg="#F3EFE7", accent="#FF8A5B", highlight="#FFD166", peach="#F6C3A8",
                  rose="#F08FA0", sage="#9FD3B4", sky="#8EC5F0", lilac="#C3B8F2", alert="#FF6B57", ok="#6CCB8E", gray="#5A6378"),
    "cocoa": dict(bg="#2B211D", ink="#1A1311", fg="#F7EDE2", accent="#F2A541", highlight="#F6D06F", peach="#F1C2A2",
                  rose="#E79A8C", sage="#B5CFA0", sky="#A7CBE0", lilac="#CDBBE6", alert="#F06A4F", ok="#8CC98F", gray="#6B5A52"),
    # botanical: rice paper, fern green, terracotta keywords; deep = the forest-green end card (style end "deep")
    "leaf":  dict(bg="#F1F0EA", ink="#2B3428", accent="#9E4E2A", highlight="#E6CBB0", peach="#EED9C4", rose="#D49A84",
                  sage="#A9C19B", sky="#B9CFD3", lilac="#CFC8DA", alert="#B5462B", ok="#5E8F55", gray="#CFCDC2", deep="#2D5A26"),
    # tech: cool white, electric blue, cyan highlighter (tech preset)
    "tech":  dict(bg="#F5F8FF", ink="#0E1B33", accent="#2563EB", highlight="#22D3EE", peach="#FFD6C2", rose="#FF8FA3",
                  sage="#9BE3C4", sky="#A9D8FF", lilac="#C9C2FF", alert="#FF4D4F", ok="#16B981", gray="#C5CDDB", deep="#0B1B3F"),
    # film: warm near-black, cream type, brass-gold keywords (cinema preset); deep = the credits page
    "film":  dict(bg="#17130F", ink="#0B0907", fg="#F1E7D6", accent="#D8A657", highlight="#E9C98A", peach="#E8C2A0", rose="#D98C7A",
                  sage="#A7BFA0", sky="#9EB8C9", lilac="#BDB1D6", alert="#E05A44", ok="#8FBF8A", gray="#5E554A", deep="#0B0907"),
    # memo: warm cream paper, pastel sticky notes, coral keywords, butter-yellow punch note (memo preset)
    "memo":  dict(bg="#F6F1E7", ink="#2A2420", accent="#C8553D", highlight="#F7DE96", peach="#F6D5C0", rose="#EDCFC4",
                  sage="#CFDEC3", sky="#C9DCE6", lilac="#DCD0E6", alert="#B8432F", ok="#7FA07A", gray="#A39C94", deep="#3B342E"),
    # chalk: dark green-slate board, chalk-white type, yellow chalk keywords (chalk preset); deep = a darker board
    "chalk": dict(bg="#2E3A33", ink="#1B211E", fg="#EEEDE6", accent="#F3C75A", highlight="#F6DC94", peach="#F2BBA3", rose="#EE9A9A",
                  sage="#A9D3A6", sky="#9FCDE8", lilac="#CDBDEA", alert="#F07A68", ok="#8FCB93", gray="#6F7C74", deep="#1F2924"),
    # clash pairs (8組經典撞色 + 16 more): the deeper colour is the accent, the brighter one the highlight
    "berry": dict(bg="#EEFBFC", ink="#3A0106", accent="#65020A", highlight="#18D5E7", peach="#F9C9B0", rose="#E98A7E",
                   sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CAC9CB"),
    "rouge": dict(bg="#141214", ink="#0A0A0A", fg="#FFF1F5", accent="#FF7CA2", highlight="#FFC2D4", peach="#F6C3A8", rose="#F08FA0",
                   sage="#9FD3B4", sky="#8EC5F0", lilac="#C3B8F2", alert="#FF6B57", ok="#6CCB8E", gray="#5A5558"),
    "violet": dict(bg="#F5F4FF", ink="#25226B", accent="#615EDE", highlight="#FF7EC1", peach="#F9C9B0", rose="#E98A7E",
                    sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CBCAE1"),
    "periwinkle": dict(bg="#F2F4FC", ink="#3B2720", accent="#6D483B", highlight="#7B8AD7", peach="#F9C9B0", rose="#E98A7E",
                        sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CDCBD0"),
    "nude": dict(bg="#F3F6F1", ink="#263628", accent="#465C47", highlight="#FACBC6", peach="#F9C9B0", rose="#E98A7E",
                  sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CAD0C9"),
    "fuchsia": dict(bg="#F0FCF8", ink="#3A0F24", accent="#F31383", highlight="#8AEED1", peach="#F9C9B0", rose="#E98A7E",
                     sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CCCDCE"),
    "pine": dict(bg="#FFF9EC", ink="#1F3B2C", accent="#2E9E63", highlight="#FFC44F", peach="#F9C9B0", rose="#E98A7E",
                  sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#D2D3C6"),
    "persimmon": dict(bg="#FFF7EA", ink="#3E2210", accent="#B85516", highlight="#EAAE35", peach="#F9C9B0", rose="#E98A7E",
                       sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#D8CCBE"),
    "wine": dict(bg="#FBF5E9", ink="#3A0E15", accent="#7A1E2C", highlight="#E3B23C", peach="#F9C9B0", rose="#E98A7E",
                  sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#D4C7BF"),
    "midnight": dict(bg="#1B2A4A", ink="#101828", fg="#FFF3EC", accent="#FF7F50", highlight="#FFB491", peach="#F6C3A8", rose="#F08FA0",
                      sage="#9FD3B4", sky="#8EC5F0", lilac="#C3B8F2", alert="#FF6B57", ok="#6CCB8E", gray="#5F667B"),
    "forest": dict(bg="#FFF5F2", ink="#173A2C", accent="#1F4D3A", highlight="#F7B2A1", peach="#F9C9B0", rose="#E98A7E",
                    sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#D1D0CA"),
    "klein": dict(bg="#FFFCE6", ink="#0F1E4D", accent="#002FA7", highlight="#F4E04D", peach="#F9C9B0", rose="#E98A7E",
                   sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CFD0C7"),
    "lavender": dict(bg="#F6F2FD", ink="#2F3518", accent="#6B7B3A", highlight="#B8A1E3", peach="#F9C9B0", rose="#E98A7E",
                      sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CECCCF"),
    "tomato": dict(bg="#F1FAEE", ink="#3B1114", accent="#E63946", highlight="#F7B1B6", peach="#F9C9B0", rose="#E98A7E",
                    sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CDCBC2"),
    "peacock": dict(bg="#FFF6EE", ink="#0E3438", accent="#00727A", highlight="#F4A261", peach="#F9C9B0", rose="#E98A7E",
                     sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CFCFCA"),
    "berrylime": dict(bg="#F7FCEB", ink="#3A1029", accent="#7B2D5B", highlight="#B5E655", peach="#F9C9B0", rose="#E98A7E",
                       sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#D1CDC4"),
    "caramel": dict(bg="#EEF3F6", ink="#3B2216", accent="#A0522D", highlight="#9DB4C0", peach="#F9C9B0", rose="#E98A7E",
                     sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CAC9C9"),
    "navy": dict(bg="#14213D", ink="#0B1324", fg="#F6F1E6", accent="#FCA311", highlight="#FFD27A", peach="#F6C3A8", rose="#F08FA0",
                  sage="#9FD3B4", sky="#8EC5F0", lilac="#C3B8F2", alert="#FF6B57", ok="#6CCB8E", gray="#585F70"),
    "rosewood": dict(bg="#1E3B2F", ink="#10221A", fg="#FFF1F4", accent="#E07A9A", highlight="#F6B9CB", peach="#F6C3A8", rose="#F08FA0",
                      sage="#9FD3B4", sky="#8EC5F0", lilac="#C3B8F2", alert="#FF6B57", ok="#6CCB8E", gray="#62726A"),
    "brick": dict(bg="#EEF7FC", ink="#3A1A0C", accent="#C1440E", highlight="#8ECAE6", peach="#F9C9B0", rose="#E98A7E",
                   sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CACBCC"),
    "matcha": dict(bg="#F5F7EC", ink="#2A1A33", accent="#4B2E5C", highlight="#C2D085", peach="#F9C9B0", rose="#E98A7E",
                    sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CCCBC7"),
    "milktea": dict(bg="#FBF7F2", ink="#1D2647", accent="#2D3A6B", highlight="#D6B999", peach="#F9C9B0", rose="#E98A7E",
                     sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#CFCDD0"),
    "electric": dict(bg="#F0F5FF", ink="#0F1B3D", accent="#1A73FF", highlight="#FF6B1A", peach="#F9C9B0", rose="#E98A7E",
                      sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#C3C9D8"),
    "dusty": dict(bg="#F9F1F2", ink="#2E3236", accent="#3A3F44", highlight="#D8A7B1", peach="#F9C9B0", rose="#E98A7E",
                   sage="#9CC5A1", sky="#A8D5E2", lilac="#CFC4EC", alert="#E2533B", ok="#7DB88A", gray="#D0CBCC"),
}
BRAND_DEFAULTS = {
    "name": "我的頻道",              # top tag + end card title
    "tag": None,                     # top tag text; None -> name
    "palette": "cream",              # a PALETTES key
    "colors": {},                    # per-role overrides, e.g. {"accent": "#E2587A"}
    "font": "jf-openhuninn-1.1.ttf", # installed font: family name as `fonts.py list` prints it, file name, or path
    "font_weight": 400,              # used with a family name: 400 regular, 500 medium, 700 bold ...
    "speaker_label": "主持人",       # chip on who="h" subtitles
    "end_card": {"icon": "play",     # mic | play | heart | star | logo (the channel folder's logo.png) | none
                 "logo_shape": "original",   # for icon "logo": original | circle | rounded
                 "badge": "",        # short sticker above the name, e.g. 「嗨！」 ('' = none)
                 "cta": "看完整版", "sub": "連結在個人檔案", "guest_prefix": "本集來賓"},
    "style": {},                     # layout look: {"preset": <STYLE_PRESETS key>, <STYLE_OPTIONS key>: <option>, ...}
    "layout": {"title_card": True,   # hook card in the first seconds (False: the clip opens straight on a scene)
               "end_card": True,     # brand end card (False: the clip ends after the last word)
               "top_tag": True,      # channel label at the top of every scene
               "subtitle_pos": "low", "subtitle_size": "m", "pace": "medium",
               "title_bg": "paper"},  # options: LAYOUT_OPTIONS
}
# layout rules the channel can change (the panel's 版面規則); pace is read by the editor agent, not the engine
LAYOUT_OPTIONS = {
    "subtitle_pos":  ["low", "middle"],              # centre y 1500 (under the picture) / 1180 (over the middle)
    "subtitle_size": ["s", "m", "l"],                # 70 / 82 / 96 px, max 13 / 12 / 10 chars per line
    "pace":          ["fast", "medium", "slow"],     # a new picture or beat every 2-3 / 3-4 / 4-6 s
    "title_bg":      ["paper", "photo"],             # title card over the clip's own background / a stock photo
}

# Layout looks (the panel's 版面風格). A preset fills every element; keys given next to it override that one element.
# New channels, and no brand.json at all, start as "free" (brand_template, the panel, load_brand). A brand.json
# without "style" = handmade, the original look, so channels made before free existed keep theirs. "free" = the editor designs each clip from BRAND.md's
# 自由創作方向; its element values are only the fallback the built-in title_card / end_card / subtitles use.
STYLE_OPTIONS = {
    # subtitle: white framed box / outlined text, no box / a pill per line / dark box / thin-line box / frosted card + accent bar / movie subtitle on a soft shade
    # ... / sticky: a pastel sticky note held by a strip of paper tape
    # chalk: chalk-white letters straight on the board, keywords in yellow chalk, underlined
    "subtitle":   ["box", "outline", "pill", "dark", "frame", "glass", "film", "sticky", "chalk"],
    # title: taped note card / big text, no card / thin-frame card / colour slab / text on the paper + leaf rule / glowing panel + corner brackets / letter-spaced type between thin rules
    # / pinboard: big type on the paper, punch line on a pinned butter-yellow note
    # chalk: rows written onto the board one after another, punch line in yellow chalk with a scribbled ring
    "title":      ["note", "bold", "line", "magazine", "leaf", "hud", "cinema", "pinboard", "chalk"],
    # background: hand-drawn blobs + sparkles / flat / notebook grid / soft gradient / fern sprigs / dot grid + glows + circuit trace / dark vignette + grain + letterbox bars
    # / notes: warm paper grain + pastel notes pinned in the corners
    # chalk: a green-slate chalkboard with eraser smears, chalk dust and a few chalk doodles in the margins
    "background": ["blobs", "plain", "grid", "gradient", "leaves", "tech", "film", "notes", "chalk"],
    "line":       ["bold", "thin", "soft", "chalk"],                    # illustration outlines: thick ink / thin ink / thin and faded / rough chalk white
    "motion":     ["bouncy", "snappy", "gentle"],                       # overshoot of every pop-in + transition length
    # end card layout (deep: full deep-colour page, round badge; hud: icon on a bracketed tile; credits: dark film-credits page)
    # pinned: icon on a taped sticky note, name on the paper, filled button
    "end":        ["classic", "minimal", "card", "deep", "hud", "credits", "pinned"],
}
STYLE_PRESETS = {
    "free":     {"subtitle": "pill", "title": "bold", "background": "plain", "line": "thin", "motion": "snappy", "end": "minimal"},
    "handmade": {"subtitle": "box", "title": "note", "background": "blobs", "line": "bold", "motion": "bouncy", "end": "classic"},
    "clean":    {"subtitle": "pill", "title": "line", "background": "plain", "line": "thin", "motion": "snappy", "end": "minimal"},
    "magazine": {"subtitle": "dark", "title": "magazine", "background": "gradient", "line": "thin", "motion": "gentle", "end": "card"},
    "notebook": {"subtitle": "pill", "title": "note", "background": "grid", "line": "soft", "motion": "gentle", "end": "card"},
    "street":   {"subtitle": "outline", "title": "bold", "background": "plain", "line": "bold", "motion": "bouncy", "end": "classic"},
    "botanical": {"subtitle": "frame", "title": "leaf", "background": "leaves", "line": "thin", "motion": "gentle", "end": "deep"},
    "tech":     {"subtitle": "glass", "title": "hud", "background": "tech", "line": "thin", "motion": "snappy", "end": "hud"},
    "cinema":   {"subtitle": "film", "title": "cinema", "background": "film", "line": "thin", "motion": "gentle", "end": "credits"},
    "memo":     {"subtitle": "sticky", "title": "pinboard", "background": "notes", "line": "thin", "motion": "gentle", "end": "pinned"},
    "chalk":    {"subtitle": "chalk", "title": "chalk", "background": "chalk", "line": "chalk", "motion": "snappy", "end": "minimal"},
}

def load_brand():
    b = json.loads(json.dumps(BRAND_DEFAULTS))
    p = os.path.join(BRAND_DIR, "brand.json")
    if os.path.exists(p):
        user = json.load(open(p, encoding="utf-8"))
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(b.get(k), dict): b[k].update(v)
            else: b[k] = v
    else:                                   # no channel set up yet ("預設樣子" in the panel): 自由創作, like a new channel
        b["style"] = {"preset": "free"}
    return b

BRAND = load_brand()

def _style():
    s = BRAND.get("style") or {}
    out = dict(STYLE_PRESETS.get(s.get("preset"), STYLE_PRESETS["handmade"]))
    for k, opts in STYLE_OPTIONS.items():
        if s.get(k) in opts: out[k] = s[k]
    return out

STYLE = _style()
FREE = (BRAND.get("style") or {}).get("preset") == "free"

def _layout():
    out = dict(BRAND_DEFAULTS["layout"])
    for k, v in (BRAND.get("layout") or {}).items():
        if k in LAYOUT_OPTIONS: out[k] = v if v in LAYOUT_OPTIONS[k] else out[k]
        elif k in out: out[k] = bool(v)
    return out

LAYOUT = _layout()

def _cut():
    """the 剪法 (cut_recipe.py): pace, title card and its background moved out of brand.json's layout. The folder's
    resolved cut when the panel wrote one, else the channel's 剪法, else what an older layout said"""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("reels_cut_recipe", os.path.join(HERE, "cut_recipe.py"))
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        try: raw = json.load(open(os.path.join(BRAND_DIR, "brand.json"), encoding="utf-8"))
        except Exception: raw = {}
        if PORTRAIT: return m.engine_settings(_project(), raw)
        return m.engine_settings(_project(), raw, long=True)     # 16:9: the folder's YouTube 剪法 (cut_long)
    except Exception as e:
        print(f"[reels_lib] could not read the 剪法 ({e!r}), using brand.json layout"); return None

CUT = _cut() or {}
if CUT:
    LAYOUT["pace"] = CUT["pace"]
    LAYOUT["title_card"] = CUT["card_title"] != "off"        # 剪輯師判斷 keeps the slot; the clip script may start at 0
    LAYOUT["title_bg"] = CUT["title_bg"]
if os.path.normcase(os.path.abspath(BRAND_DIR)) != os.path.normcase(os.path.join(HERE, "my-brand")):
    try: print(f"[reels_lib] channel: {BRAND['name']}  ({BRAND_DIR})")
    except UnicodeEncodeError: print(f"[reels_lib] channel: {BRAND_DIR!a}")

def _find_font(name):
    if os.path.isabs(name): return name if os.path.exists(name) else None
    for d in (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
              os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"), BRAND_DIR, HERE):
        if os.path.exists(os.path.join(d, name)): return os.path.join(d, name)
    return None

sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Chinese warnings on a cp950 console

def load_typeface(name, weight=400):
    """(typeface, label) for a font file name / path, or an installed family name (Windows lists most Chinese fonts
    by their local name, e.g. 微軟正黑體). Family names go through the system font manager, which also picks the
    right weight of variable fonts — loading those by file gives their default instance, often the thinnest."""
    path = _find_font(name)
    if path:
        tf = skia.Typeface.MakeFromFile(path)
        axes = tf.getVariationDesignParameters() if tf else []
        if any(a.tag == 0x77676874 and getattr(a, "def") < 350 for a in axes):   # 'wght' axis defaulting to Thin / Light
            print(f"[reels_lib] {os.path.basename(path)} is a variable font and loads very thin by file name; "
                  f"use its family name ({tf.getFamilyName()}) + font_weight in brand.json instead")
        return tf, path
    fm, style = skia.FontMgr.RefDefault(), skia.FontStyle(weight, 5, skia.FontStyle.kUpright_Slant)
    tf = fm.matchFamilyStyle(name, style)
    if tf is None:                           # some fonts register their name with a stray space (e.g. '小瀨字體 ')
        want = name.strip()
        for i in range(fm.countFamilies()):
            fam = fm.getFamilyName(i)
            if fam != name and fam.strip() == want:
                tf = fm.matchFamilyStyle(fam, style)
                if tf: break
    return tf, (f"{name} {weight}" if tf else None)

FONT, FONT_PATH = load_typeface(BRAND["font"], BRAND.get("font_weight", 400))
if FONT is None:
    print(f"[reels_lib] font {BRAND['font']} not found (python fonts.py list shows installed ones), using the default")
    FONT, FONT_PATH = load_typeface(BRAND_DEFAULTS["font"])
if FONT is None: sys.exit(f"Font {BRAND_DEFAULTS['font']} is not installed — run the Reels Studio installer.")

# ---------------- palette tokens (from brand.json; STYLE.md explains the roles) ----------------
_pal = dict(PALETTES.get(BRAND["palette"], PALETTES["cream"]), **BRAND.get("colors", {}))
BG = _pal["bg"]; INK = _pal["ink"]; ACC = _pal["accent"]; SUN = _pal["highlight"]; PEACH = _pal["peach"]; ROSE = _pal["rose"]
SAGE = _pal["sage"]; SKY = _pal["sky"]; LILAC = _pal["lilac"]; WHITE = "#FFFFFF"; GRAY = _pal["gray"]
RED = _pal["alert"]; GREEN = _pal["ok"]; COOL = "#E7ECEF"; MINT = "#CFE8E2"; STEEL = "#9AA9B5"

def _lum(h):
    h = h.lstrip("#"); r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
DARK = _lum(BG) < 0.45                       # dark paper (palette night / cocoa, or a dark bg override)
FG = _pal.get("fg") or ("#F5F1EA" if DARK else INK)   # text / thin marks drawn straight on the background

def mix(a, b, k):
    """hex colour k (0..1) of the way from a to b"""
    a, b = a.lstrip("#"), b.lstrip("#")
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - k) + int(b[i:i + 2], 16) * k):02X}" for i in (0, 2, 4))

DEEP = _pal.get("deep") or mix(ACC, INK, 0.45)   # end "deep" page colour (only palette leaf sets its own)

# style "line": every INK outline (props, cards, frames) is drawn through P(), so it follows the channel's look
LINE_W = {"bold": 1.0, "thin": 0.55, "soft": 0.6, "chalk": 0.75}[STYLE["line"]]
LINE_INK = mix(INK, BG, 0.42) if STYLE["line"] == "soft" else (FG if STYLE["line"] == "chalk" else INK)
CHALK_LINE = STYLE["line"] == "chalk"         # every outline drawn as a rough chalk stroke
# style "motion": eback()'s overshoot (every pop-in, including the clip script's own) and transition length
MOTION_S = {"bouncy": 1.0, "snappy": 0.35, "gentle": 0.0}[STYLE["motion"]]

if PORTRAIT:
    SAFE_TOP, SAFE_BOTTOM = 250, H - 250        # IG UI covers these; nothing important outside
    SUB_Y = {"low": 1500, "middle": 1180}[LAYOUT["subtitle_pos"]]          # subtitle box centre
    SUB_SZ, SUB_LH, SUB_MAX = {"s": (70, 94, 13), "m": (82, 108, 12), "l": (96, 124, 10)}[LAYOUT["subtitle_size"]]
    # main illustration band: above the subtitles (low), or above them with a little room below (middle: 1340-1640)
    ILLU_TOP, ILLU_BOTTOM = (380, 1300) if LAYOUT["subtitle_pos"] == "low" else (380, 1020)
else:
    # 16:9 YouTube: one lower-third subtitle line (two at most); the YouTube player covers little, so a thin margin.
    # subtitle_pos / subtitle_size from brand.json still choose the size; "middle" is ignored (a lower third only)
    SAFE_TOP, SAFE_BOTTOM = 60, H - 60
    SUB_SZ, SUB_LH, SUB_MAX = {"s": (40, 54, 26), "m": (46, 60, 24), "l": (54, 68, 20)}[LAYOUT["subtitle_size"]]
    SUB_Y = H - 96                              # centre of a one-line subtitle bar
    ILLU_TOP, ILLU_BOTTOM = 110, H - 190

# ---------------- maths / easing ----------------
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lerp(a, b, t): return a + (b - a) * t
def prog(t, t0, d): return clamp((t - t0) / d) if d > 0 else float(t >= t0)
def eo(x): return 1 - (1 - x) ** 3
def eio(x): return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eback(x, s=1.70158):
    """ease-out with overshoot s, scaled by the style's motion (gentle = no overshoot, a plain ease-out)"""
    x = clamp(x)
    if x <= 0 or x >= 1: return x            # exact endpoints (formula gives ~2e-16 at 0, so `k > 0` checks misfire)
    s *= MOTION_S
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2

# ---------------- drawing primitives ----------------
def hx(h, a=1.0):
    h = h.lstrip("#")
    return skia.Color(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(clamp(a) * 255))

# ---------------- per-clip variation (design_history.py) ----------------
# Every clip of a channel gets its own illustration look and background composition, chosen in Reel() so that it
# differs from the channel's last clips (design_history.json in the channel folder). Palette, font, subtitles,
# title and end card stay the channel's own. Before a Reel exists (panel previews) everything is the plain default.
LOOKS = ("ink", "sketch", "tinted", "fine")     # how props are outlined: as is / hand-drawn wobble / colour ink / fine pen
VARY = {"look": "ink", "layout": 0, "texture": None}   # layout 0..7: bit 1 mirror, bit 2 upside down, bit 4 other accent colours
# background textures (TEXTURES) each clip may get on top of its background, by background kind: None = as designed.
# Dark / very particular looks (tech, film, chalk) only get the composition change. "free" decides for itself.
TEXTURES = ("wash", "cutout", "halftone", "pencil")   # watercolour wash / paper cut-outs / halftone print / pencil hatching
TEXTURE_POOL = {"blobs": [None, "wash", "cutout", "pencil"], "plain": [None, "halftone", "wash"],
                "gradient": [None, "halftone", "cutout"], "grid": [None, "pencil", "wash"], "leaves": [None, "wash", "pencil"],
                "notes": [None, "pencil", "cutout"]}
PROP_DEPTH = [0]                                # > 0 while a props.py prop is drawing (props.py wraps its functions)

def _look_outline(stroke, a, p):
    look = VARY["look"]
    if look == "sketch":
        p.setPathEffect(skia.DiscretePathEffect.Make(10, max(2.0, stroke * 0.45), 7))
    elif look == "tinted":
        p.setColor(hx(ACC if CHALK_LINE else mix(ACC, INK, 0.3), a))
    elif look == "fine":
        p.setStrokeWidth(max(2.0, stroke * 0.55)); p.setColor(hx(mix(LINE_INK, BG, 0.25), a))

def P(color, a=1.0, stroke=0, blur=0, shader=None, dash=None, raw=False):
    """paint; an INK stroke is an outline and follows the style's line weight / colour (raw=True: exact as given)"""
    ink = stroke and not raw and color == INK
    if ink and (LINE_W != 1.0 or LINE_INK != INK):
        stroke, color = max(2.0, stroke * LINE_W), LINE_INK
    p = skia.Paint(AntiAlias=True, Color=hx(color, a))
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(stroke)
        p.setStrokeCap(skia.Paint.kRound_Cap); p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if shader: p.setShader(shader)
    if dash: p.setPathEffect(skia.DashPathEffect.Make(dash, 0))
    if ink and CHALK_LINE: p.setPathEffect(skia.DiscretePathEffect.Make(9, max(1.2, stroke * 0.22), 3))
    if ink and PROP_DEPTH[0] and VARY["look"] != "ink": _look_outline(stroke, a, p)
    return p

def lin(x0, y0, x1, y1, cols):
    return skia.GradientShader.MakeLinear([skia.Point(x0, y0), skia.Point(x1, y1)], [hx(c) for c in cols])

def rrect(c, x, y, w, h, r, paint): c.drawRoundRect(skia.Rect.MakeXYWH(x, y, w, h), r, r, paint)
def rect_path(x, y, w, h):
    p = skia.Path(); p.addRect(skia.Rect.MakeXYWH(x, y, w, h)); return p

class Xf:
    """with Xf(c, x, y, scale, rot_deg, alpha): draw in local coords (alpha<1 uses a layer)."""
    def __init__(s, c, x=0, y=0, sc=1.0, rot=0.0, alpha=1.0):
        s.c, s.x, s.y, s.sc, s.rot, s.a = c, x, y, sc, rot, alpha
    def __enter__(s):
        if s.a < 0.999: s.c.saveLayerAlpha(None, int(clamp(s.a) * 255))
        else: s.c.save()
        s.c.translate(s.x, s.y)
        if s.rot: s.c.rotate(s.rot)
        if s.sc != 1: s.c.scale(s.sc, s.sc)
        return s.c
    def __exit__(s, *a): s.c.restore()

_STAGE = []      # canvas matrices outside the stage(s) being drawn (screen_space() goes back to the innermost)

class stage:
    """with stage(c, cy, sc): draw a block laid out for the 1080-wide 9:16 canvas (its own x 0..1080, centred on its
    y = cy) in the middle of a 16:9 canvas, scaled by sc — how the end card looks right on a landscape screen.
    A no-op on 9:16 (the block is already on its own canvas)."""
    def __init__(s, c, cy=960, sc=1.0): s.c, s.cy, s.sc = c, cy, sc
    def __enter__(s):
        if PORTRAIT: return s.c
        s.c.save(); _STAGE.append(s.c.getTotalMatrix())
        s.c.translate(W / 2, H / 2); s.c.scale(s.sc, s.sc); s.c.translate(-540, -s.cy)
        return s.c
    def __exit__(s, *a):
        if not PORTRAIT: _STAGE.pop(); s.c.restore()

class screen_space:
    """inside a stage(): draw in real canvas pixels again (full-screen washes, letterbox bars); otherwise a no-op"""
    def __init__(s, c): s.c, s.on = c, bool(_STAGE)
    def __enter__(s):
        if s.on: s.c.save(); s.c.setMatrix(_STAGE[-1])
        return s.c
    def __exit__(s, *a):
        if s.on: s.c.restore()

def font(sz): return skia.Font(FONT, sz)

# ---------------- missing glyphs (they would render as blanks / boxes) ----------------
def missing_glyphs(s, tf=None):
    """characters of s the font cannot draw (whitespace and subtitle markup ignored)"""
    chars = sorted({ch for ch in s if not ch.isspace() and ch not in "【】|"})
    return [ch for ch, g in zip(chars, (tf or FONT).unicharsToGlyphs([ord(ch) for ch in chars])) if g == 0]

_SEEN, MISSING = set(), {}          # every drawn string is checked once; MISSING: char -> first text it was in
def _note(s):
    if s in _SEEN: return
    _SEEN.add(s)
    for ch in missing_glyphs(s): MISSING.setdefault(ch, s)

def glyph_warning(found, header):
    """found: {char: [where, ...]} -> printed warning block (nothing if empty)"""
    if not found: return
    fam = FONT.getFamilyName()
    print(f"\n⚠ {header}：字型「{fam}」沒有這些字，畫面上會變成空白或方框")
    for ch, where in found.items():
        print(f"   {ch}  (U+{ord(ch):04X})  " + "；".join(where[:3]))
    print("   處理：換成意思相同的字、拿掉 emoji，或換字型（python fonts.py check \"<字型>\" \"<文字>\" 可先測）。\n")

def fit(s, sz, maxw):
    """largest size <= sz at which s fits in maxw px (for brand names / tags of any length)"""
    w = font(sz).measureText(s)
    return sz if w <= maxw else max(24, int(sz * maxw / w))

def text(c, s, x, y, sz, color=INK, a=1.0, align="c", bold=0):
    _note(s)
    f = font(sz); w = f.measureText(s)
    xx = x - w / 2 if align == "c" else (x - w if align == "r" else x)
    if bold: c.drawString(s, xx, y, f, P(color, a, stroke=bold, raw=True))   # faux bold, not an outline
    c.drawString(s, xx, y, f, P(color, a))
    return w

def text_spaced(c, s, x, y, sz, color=INK, a=1.0, sp=0.18, bold=0, maxw=None):
    """centred text with extra letter spacing (sp x size between characters; the cinema look), shrunk to maxw"""
    _note(s)
    def width(z): return sum(font(z).measureText(ch) for ch in s) + z * sp * (len(s) - 1)
    if maxw and width(sz) > maxw: sz = max(24, int(sz * maxw / width(sz)))
    f = font(sz); xx = x - width(sz) / 2
    for ch in s:
        if bold: c.drawString(ch, xx, y, f, P(color, a, stroke=bold, raw=True))
        c.drawString(ch, xx, y, f, P(color, a)); xx += f.measureText(ch) + sz * sp
    return width(sz)

def brackets(c, x, y, w, h, ln, col, a=1.0, k=1.0, sw=6):
    """four L-shaped corner marks around the box (x, y, w, h), drawn in by k (0..1): the tech look's frame"""
    L = ln * clamp(k)
    if L < 1: return
    p = P(col, a, stroke=sw, raw=True)
    for cx, cy, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
        c.drawLine(cx, cy, cx + dx * L, cy, p); c.drawLine(cx, cy, cx, cy + dy * L, p)

def rich_line(c, s, cx, y, sz, base=INK, acc=ACC, a=1.0, hi=True, bold=2.2, outline=0, under=False):
    """「【關鍵字】」 segments get the accent colour + a mustard highlighter swipe.
    outline: width of a dark rim drawn behind the letters (outlined captions on any background).
    under: a thin accent underline under the keywords instead (botanical)."""
    _note(s)
    parts, buf, on = [], "", False
    for ch in s:
        if ch in "【】":
            if buf: parts.append((buf, on))
            buf, on = "", ch == "【"
        else: buf += ch
    if buf: parts.append((buf, on))
    f = font(sz)
    x = cx - sum(f.measureText(p) for p, _ in parts) / 2
    for p, k in parts:
        w = f.measureText(p)
        if k and hi: rrect(c, x - 6, y - sz * 0.42, w + 12, sz * 0.5, sz * 0.18, P(SUN, 0.55 * a))
        if k and under: c.drawLine(x, y + sz * 0.16, x + w, y + sz * 0.16, P(acc, a, stroke=max(2.0, sz * 0.04), raw=True))
        col = acc if k else base
        if outline: c.drawString(p, x, y, f, P(INK, a, stroke=outline, raw=True))
        c.drawString(p, x, y, f, P(col, a, stroke=bold, raw=True)); c.drawString(p, x, y, f, P(col, a))
        x += w

def path_part(c, pth, k, paint):
    """draw the first k (0..1) of a path — for line-drawing animations"""
    if k <= 0.002: return                    # a zero-length segment with round caps would draw a dot
    m = skia.PathMeasure(pth, False); dst = skia.Path()
    m.getSegment(0, m.getLength() * clamp(k), dst, True); c.drawPath(dst, paint)

def shadow(c, x, y, w, h, r, a=0.18): rrect(c, x + 6, y + 14, w, h, r, P(INK, a, blur=18))

# ---------------- shared shapes ----------------
def star4(c, x, y, r, color, a=1.0):
    p = skia.Path(); p.moveTo(x, y - r)
    for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)): p.quadTo(x, y, x + dx * r, y + dy * r)
    p.close(); c.drawPath(p, P(color, a))

def star5(c, x, y, r, color, a=1.0, rot=0):
    p = skia.Path()
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45; ang = math.radians(rot - 90 + i * 36)
        (p.moveTo if i == 0 else p.lineTo)(x + rr * math.cos(ang), y + rr * math.sin(ang))
    p.close(); c.drawPath(p, P(color, a)); c.drawPath(p, P(INK, a * 0.9, stroke=5))

def blob(c, x, y, r, color, a, t, seed=0):
    p = skia.Path(); n = 8; pts = []
    for i in range(n):
        ang = i / n * 2 * math.pi
        rr = r * (1 + 0.08 * math.sin(t * 0.8 + i * 1.7 + seed) + 0.05 * math.cos(i * 2.3 + seed))
        pts.append((x + rr * math.cos(ang), y + rr * math.sin(ang)))
    p.moveTo((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
    for i in range(n):
        a0, a1 = pts[(i + 1) % n], pts[(i + 2) % n]
        p.quadTo(a0[0], a0[1], (a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2)
    p.close(); c.drawPath(p, P(color, a))

def burst(c, r, col, n=14, rot=0):
    p = skia.Path()
    for i in range(n * 2):
        rr = r if i % 2 == 0 else r * 0.62; a = math.radians(rot + i * 180 / n)
        (p.moveTo if i == 0 else p.lineTo)(rr * math.cos(a), rr * math.sin(a))
    p.close(); c.drawPath(p, P(col)); c.drawPath(p, P(INK, stroke=8))

def heart(c, r, col, stroke=True):
    p = skia.Path(); p.moveTo(0, r * 0.9)
    p.cubicTo(-r * 1.6, -r * 0.2, -r * 0.7, -r * 1.3, 0, -r * 0.45)
    p.cubicTo(r * 0.7, -r * 1.3, r * 1.6, -r * 0.2, 0, r * 0.9); p.close()
    c.drawPath(p, P(col))
    if stroke: c.drawPath(p, P(INK, stroke=6))

def warning_sign(c, s=1.0):
    with Xf(c, 0, 0, s):
        tri = skia.Path(); tri.moveTo(0, -80); tri.lineTo(90, 70); tri.lineTo(-90, 70); tri.close()
        c.drawPath(tri, P(SUN)); c.drawPath(tri, P(INK, stroke=7)); text(c, "!", 0, 50, 100, INK, bold=3)

def stamp(c, s, col=RED, sz=96):
    w = font(sz).measureText(s) + 70
    rrect(c, -w / 2, -sz * 0.78, w, sz * 1.25, 22, P(col, stroke=10)); text(c, s, 0, sz * 0.32, sz, col, bold=2)

def xmark(c, x, y, r, k):
    p1 = skia.Path(); p1.moveTo(x - r, y - r); p1.lineTo(x + r, y + r)
    p2 = skia.Path(); p2.moveTo(x + r, y - r); p2.lineTo(x - r, y + r)
    path_part(c, p1, clamp(k * 2), P(RED, stroke=r * 0.32)); path_part(c, p2, clamp(k * 2 - 1), P(RED, stroke=r * 0.32))

def tick(c, x, y, r, k):
    c.drawCircle(x, y, r, P(GREEN)); c.drawCircle(x, y, r, P(INK, stroke=5))
    p = skia.Path(); p.moveTo(x - r * 0.45, y); p.lineTo(x - r * 0.1, y + r * 0.38); p.lineTo(x + r * 0.5, y - r * 0.35)
    path_part(c, p, k, P(WHITE, stroke=r * 0.24))

def gauge(c, r, val, label=None, shake=0.0, t=0):
    for i, col in enumerate((GREEN, SUN, RED)):
        p = skia.Path(); p.addArc(skia.Rect.MakeXYWH(-r, -r, 2 * r, 2 * r), 180 + i * 60 + 2, 56); c.drawPath(p, P(col, stroke=r * 0.22))
    p = skia.Path(); p.addArc(skia.Rect.MakeXYWH(-r * 1.14, -r * 1.14, 2.28 * r, 2.28 * r), 180, 180); c.drawPath(p, P(INK, stroke=6))
    ang = math.radians(180 + 180 * clamp(val + shake * math.sin(t * 40)))
    c.drawLine(0, 0, math.cos(ang) * r * 0.92, math.sin(ang) * r * 0.92, P(INK, stroke=12)); c.drawCircle(0, 0, r * 0.12, P(INK))
    if label: text(c, label, 0, r * 0.45, r * 0.3, INK)

def tape(c, w=260, txt=None):
    p = skia.Path(); p.moveTo(-w / 2, -38)
    for i in range(9): p.lineTo(-w / 2 + (i % 2) * 10, -38 + i * 9.5)
    p.lineTo(w / 2, 38)
    for i in range(9): p.lineTo(w / 2 - (i % 2) * 10, 38 - i * 9.5)
    p.close(); c.drawPath(p, P("#F3D9A4", 0.95)); c.drawPath(p, P(INK, 0.5, stroke=3))
    if txt: text(c, txt, 0, 14, 40, INK)

def sticky(c, s):
    shadow(c, -130, -110, 260, 220, 6, 0.2)
    rrect(c, -130, -110, 260, 220, 6, P("#FFE58A")); c.drawRect(skia.Rect.MakeXYWH(-130, -110, 260, 34), P("#F7D25F"))
    text(c, s, 0, 40, 64, INK, bold=1.5)

def washi(c, x, y, w, rot, a=1.0, h=46):
    """a strip of translucent paper tape, centred on (x, y)"""
    with Xf(c, x, y, 1, rot):
        c.drawRect(skia.Rect.MakeXYWH(-w / 2, -h / 2 + 3, w, h), P(INK, 0.06 * a, blur=4))
        c.drawRect(skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), P(WHITE, 0.72 * a))

def memo_note(c, x, y, w, h, fill, a=1.0):
    """a sticky note (top-left x, y) with a lifted shadow: the corners cast more than the middle"""
    c.drawRect(skia.Rect.MakeXYWH(x + 8, y + 14, w - 16, h - 6), P(INK, 0.13 * a, blur=18))
    c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), P(fill, a))
    c.drawRect(skia.Rect.MakeXYWH(x, y + h - 26, w, 26), P(fill, a, shader=lin(0, y + h - 26, 0, y + h, [fill, mix(fill, INK, 0.05)])))

def note_fill(col): return mix(col, WHITE, 0.45)   # the pastel paper of a sticky note in colour col

def flower(c, col, t):
    c.drawLine(0, 0, 0, 120, P("#6FA77A", stroke=8))
    for i in range(6):
        a = math.radians(i * 60 + t * 20); c.drawCircle(30 * math.cos(a), 30 * math.sin(a), 26, P(col))
    c.drawCircle(0, 0, 22, P(SUN)); c.drawCircle(0, 0, 22, P(INK, stroke=4))

def mic(c):
    c.drawLine(0, 120, 0, 210, P(INK, stroke=14)); rrect(c, -70, 205, 140, 22, 11, P(INK))
    p = skia.Path(); p.addArc(skia.Rect.MakeXYWH(-95, -20, 190, 160), 0, 180); c.drawPath(p, P(INK, stroke=12))
    rrect(c, -62, -150, 124, 250, 62, P(ACC)); rrect(c, -62, -150, 124, 250, 62, P(INK, stroke=6))
    for i in range(5): c.drawLine(-40, -110 + i * 26, 40, -110 + i * 26, P(WHITE, 0.6, stroke=6))

# ---------------- consistent background + decoration layer ----------------
def _xy(pts):
    """decoration points written for 1080x1920, moved onto the canvas (unchanged on 9:16)"""
    return [(x * KX, y * KY) for x, y in pts]

SPARKS = [(x * KX, y * KY, r, col) for x, y, r, col in
          [(80, 420, 22, SUN), (1000, 520, 18, ACC), (60, 1180, 16, ROSE), (1015, 1120, 24, SUN),
           (140, 760, 12, ACC), (950, 860, 14, SAGE), (900, 330, 12, ROSE), (190, 330, 10, SAGE)]]

def sprig(c, x, y, ang, ln, col, a=1.0, n=7, bend=0.12):
    """a hand-drawn fern sprig: curved stem from (x, y) pointing ang degrees from straight up, n pairs of outlined leaves"""
    fill, line = P(mix(col, BG, 0.72), a), P(col, a, stroke=max(2.0, ln * 0.007), raw=True)
    with Xf(c, x, y, 1, ang):
        stem = skia.Path(); stem.moveTo(0, 0); stem.quadTo(ln * bend, -ln * 0.5, 0, -ln); c.drawPath(stem, line)
        def leaf(px, py, L, rot):
            with Xf(c, px, py, 1, rot):
                p = skia.Path(); p.moveTo(0, 0); p.quadTo(L * 0.5, -L * 0.34, L, 0); p.quadTo(L * 0.5, L * 0.34, 0, 0); p.close()
                c.drawPath(p, fill); c.drawPath(p, line); c.drawLine(L * 0.08, 0, L * 0.8, 0, line)
        for i in range(n):
            s = (i + 1) / (n + 1); px = 2 * (1 - s) * s * ln * bend; L = ln * 0.2 * (1 - 0.55 * s)
            leaf(px, -ln * s, L, -48); leaf(px, -ln * s, L, 228)
        leaf(0, -ln, ln * 0.11, -90)

# (x, y, angle, length, colour key) — big ferns hug the corners, small terracotta sprigs fill the gaps
LEAVES = [(x * KX, y * KY, ang, ln * KS, col) for x, y, ang, ln, col in
          [(1080, 40, -140, 520, "sage"), (-20, 900, 40, 460, "sage"), (40, 1900, 25, 480, "sage"),
           (1090, 1450, -35, 420, "sage"), (120, 260, -150, 210, "acc"), (60, 1640, 30, 190, "acc")]]

def _blob_path(x, y, r, t, seed=0):
    """the soft wobbly blob outline blob() fills"""
    p = skia.Path(); n = 8; pts = []
    for i in range(n):
        ang = i / n * 2 * math.pi
        rr = r * (1 + 0.08 * math.sin(t * 0.8 + i * 1.7 + seed) + 0.05 * math.cos(i * 2.3 + seed))
        pts.append((x + rr * math.cos(ang), y + rr * math.sin(ang)))
    p.moveTo((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
    for i in range(n):
        a0, a1 = pts[(i + 1) % n], pts[(i + 2) % n]
        p.quadTo(a0[0], a0[1], (a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2)
    p.close(); return p

def _rough(p, seg=12, dev=2.0, seed=5):
    p.setPathEffect(skia.DiscretePathEffect.Make(seg, dev, seed)); return p

_TEX_CACHE = {}

def _tex_wash(c, x, y, r, col, a, t, seed):
    """watercolour: three thin glazes, a darker pigment rim, granulation inside"""
    for j, (dx, dy, kr, al) in enumerate(((0, 0, 1.0, 0.5), (r * 0.09, -r * 0.07, 0.8, 0.42), (-r * 0.12, r * 0.08, 0.58, 0.38))):
        pth = _blob_path(x + dx, y + dy, r * kr, t * 0.6, seed + j * 2.1)
        c.drawPath(pth, P(col, min(0.9, al * a * 1.6), blur=r * 0.04))
        c.drawPath(pth, P(mix(col, INK, 0.3), min(0.5, 0.55 * a), stroke=max(3.0, r * 0.02), blur=r * 0.012, raw=True))
    c.save(); c.clipPath(_blob_path(x, y, r, t * 0.6, seed), skia.ClipOp.kIntersect, True)
    c.drawPoints(skia.Canvas.kPoints_PointMode, PAPER_GRAIN, P(mix(col, INK, 0.35), min(0.6, 0.7 * a), stroke=3.2, raw=True))
    c.restore()

def _tex_cutout(c, x, y, r, col, a, t, seed):
    """paper cut-outs: a torn-edged sheet with a drop shadow and a smaller sheet of another colour on it"""
    al = min(1.0, 0.55 + a)
    for j, (dx, dy, kr, cc) in enumerate(((0, 0, 0.95, mix(col, BG, 0.3)), (r * 0.16, -r * 0.12, 0.52, mix(_vc(SUN) if col != _vc(SUN) else _vc(SKY), BG, 0.35)))):
        pth = _blob_path(x + dx, y + dy, r * kr, t * 0.25, seed + j * 3.3)
        with Xf(c, 9, 14): c.drawPath(pth, _rough(P(INK, 0.14 * al, blur=9), 22, r * 0.02, int(seed * 7) + j))
        c.drawPath(pth, _rough(P(cc, al), 22, r * 0.02, int(seed * 7) + j))

def _tex_halftone(c, x, y, r, col, a, t, seed):
    """halftone print: a staggered dot screen, dots shrinking towards the edge"""
    key = ("ht", round(x), round(y), round(r))
    pth = _TEX_CACHE.get(key)
    if pth is None:
        pth = skia.Path(); step = 26
        for j, yy in enumerate(range(int(y - r), int(y + r), step)):
            off = step / 2 if j % 2 else 0
            for xx in range(int(x - r - off), int(x + r), step):
                d = math.hypot(xx + off - x, yy - y) / r
                if d < 1: pth.addCircle(xx + off, yy, step * 0.5 * (1 - d) ** 0.6)
        _TEX_CACHE[key] = pth
    with Xf(c, 8 * math.sin(t * 0.4 + seed), 8 * math.cos(t * 0.35 + seed)):
        c.drawPath(pth, P(mix(col, INK, 0.12), min(1.0, 0.4 + a)))

def _tex_pencil(c, x, y, r, col, a, t, seed):
    """coloured pencil: diagonal hatching inside a sketchy outline"""
    key = ("hatch", round(x), round(y), round(r))
    hatch = _TEX_CACHE.get(key)
    if hatch is None:
        hatch = skia.Path(); R = r * 1.3
        for k in range(-int(2 * R), int(2 * R), 15):
            hatch.moveTo(x - R + k, y + R); hatch.lineTo(x + R + k, y - R)
        _TEX_CACHE[key] = hatch
    pth = _blob_path(x, y, r, t * 0.5, seed)
    c.save(); c.clipPath(pth, skia.ClipOp.kIntersect, True)
    c.drawPath(hatch, _rough(P(mix(col, INK, 0.3), min(0.85, 0.3 + a), stroke=3, raw=True), 16, 1.4, int(seed * 5)))
    c.restore()
    c.drawPath(pth, _rough(P(mix(col, INK, 0.45), 0.55, stroke=3.2, raw=True), 12, 2.0, int(seed * 5) + 1))

_TEXTURE_FN = {"wash": _tex_wash, "cutout": _tex_cutout, "halftone": _tex_halftone, "pencil": _tex_pencil}
TEX_SHAPES = [(-40, 300, 300, "peach", 0.45), (1120, 1500, 340, "highlight", 0.22), (1100, 250, 180, "sage", 0.25), (-60, 1650, 220, "rose", 0.2)]

def texture_layer(c, t, kind, full=False, a=1.0):
    """corner shapes in a texture (TEXTURES): watercolour / paper cut-outs / halftone / pencil. full: the four shapes
    of the blobs background (it replaces the blobs); else the two big ones, lighter, on top of another background.
    paper_bg() draws the clip's own texture by itself; free style may call this with any kind."""
    fn = _TEXTURE_FN.get(kind)
    if not fn: return
    for i, (x, y, r, col, al) in enumerate(TEX_SHAPES if full else TEX_SHAPES[:2]):
        fn(c, x * KX, y * KY, r * KS if not PORTRAIT else r, _vc(_pal[col]), al * a * (1 if full else 0.7), t, i + 1)
    if kind in ("wash", "pencil"):
        c.drawPoints(skia.Canvas.kPoints_PointMode, PAPER_GRAIN, P(FG, 0.04 * a, stroke=2.2, raw=True))

# ---- chalk: speckled letters, rough strokes ----
_rc = random.Random(11)
CHALK_HOLES = [skia.Point(_rc.uniform(-660, 660), _rc.uniform(-560, 560)) for _ in range(5200)]

class chalk_layer:
    """with chalk_layer(c): ...  everything drawn inside gets the dry, speckled look of chalk (centred on the origin)"""
    def __init__(s, c, k=1.0): s.c, s.k = c, k
    def __enter__(s): s.c.saveLayer(skia.Rect(-660, -560, 660, 560), None)
    def __exit__(s, *a):
        p = P("#000000", 0.6 * s.k, stroke=2.6, raw=True); p.setBlendMode(skia.BlendMode.kDstOut)
        s.c.drawPoints(skia.Canvas.kPoints_PointMode, CHALK_HOLES, p); s.c.restore()

def chalk_paint(col=None, a=1.0, w=6, seed=3):
    """a rough chalk stroke paint (col defaults to the chalk white FG)"""
    return _rough(P(col or FG, a, stroke=w, raw=True), 8, max(1.2, w * 0.25), seed)

def _vc(col):
    """a decoration colour, swapped for another pastel of the palette on layouts 4..7"""
    if not VARY["layout"] & 4: return col
    return {PEACH: SAGE, SAGE: PEACH, SUN: SKY, SKY: SUN, ROSE: LILAC, LILAC: ROSE}.get(col, col)

class _composed:
    """the clip's background composition: mirrored (layout bit 1) and / or upside down (bit 2)"""
    def __init__(s, c): s.c = c
    def __enter__(s):
        s.c.save(); L = VARY["layout"]
        if L & 1: s.c.translate(W, 0); s.c.scale(-1, 1)
        if L & 2: s.c.translate(0, H); s.c.scale(1, -1)
    def __exit__(s, *a): s.c.restore()

def deco(c, t, a=1.0):
    """the channel's decoration layer (style "background"), in this clip's composition"""
    with _composed(c): _deco(c, t, a)

def paper_bg(c, t, base=BG):
    """the channel's background (style "background"), in this clip's composition; base: the paper colour, e.g. SKY
    for a contrasting scene"""
    c.drawColor(hx(base))
    with _composed(c): _paper_bg(c, t, base)

def _deco(c, t, a=1.0):
    """the channel's decoration layer (style "background"): sparkles + rings / none / a few pencil marks / soft glints"""
    bgs = STYLE["background"]
    if bgs in ("plain", "leaves", "notes"): return    # leaves / notes: the sprigs / corner notes are part of paper_bg
    if bgs == "chalk":                       # a few chalk doodles in the margins: a star, a spiral, little crosses
        pl = chalk_paint(a=0.42 * a, w=5)
        st = skia.Path()
        for i in range(11):
            ang = -math.pi / 2 + i * math.pi / 5; rr = 30 if i % 2 == 0 else 13
            (st.moveTo if i == 0 else st.lineTo)(95 + rr * math.cos(ang), 430 * KY + rr * math.sin(ang))
        c.drawPath(st, chalk_paint(ACC, 0.5 * a, 5))
        sp = skia.Path(); cx, cy = W - 95, 820 * KY + 5 * math.sin(t * 1.2)
        for i in range(40):
            ang = i * 0.45; rr = 3 + i * 0.85
            (sp.moveTo if i == 0 else sp.lineTo)(cx + rr * math.cos(ang), cy + rr * math.sin(ang))
        c.drawPath(sp, pl)
        for i, (x, y) in enumerate(_xy([(110, 1240), (980, 1180), (930, 410)])):
            k = 12 * (0.8 + 0.2 * math.sin(t * 2 + i))
            c.drawLine(x - k, y - k, x + k, y + k, pl); c.drawLine(x - k, y + k, x + k, y - k, pl)
        return
    if bgs == "tech":                        # small crosshairs + blinking data dots in the margins
        for i, (x, y) in enumerate(_xy([(70, 470), (1010, 760), (90, 1240)])):
            r = 14; yy = y + 4 * math.sin(t * 1.3 + i); pl = P(ACC, 0.45 * a, stroke=3, raw=True)
            c.drawLine(x - r, yy, x + r, yy, pl); c.drawLine(x, yy - r, x, yy + r, pl)
        for i, x in enumerate((985, 1003, 1021)):
            c.drawRect(skia.Rect.MakeXYWH(x + W - 1080, 430 * KY, 10, 10), P(SUN if i == 1 else ACC, a * (0.25 + 0.6 * (math.sin(t * 4 + i * 1.4) > 0))))
        return
    if bgs == "film":                        # a few dust motes drifting through the light
        for i in range(7):
            x = (130 + i * 157 + t * (9 + i * 3)) % W; y = (420 + (i * 233 + 40 * math.sin(t * 0.5 + i)) % 1100) * KY
            c.drawCircle(x, y, 2.2 + (i % 3), P(FG, (0.10 + 0.08 * math.sin(t * 1.7 + i)) * a, blur=1.5))
        return
    if bgs == "blobs":
        for i, (x, y, r, col) in enumerate(SPARKS):
            star4(c, x, y + 6 * math.sin(t * 1.4 + i), r * (0.65 + 0.35 * math.sin(t * 2.6 + i * 1.3)), _vc(col), a)
        for i, (x, y) in enumerate(_xy([(110, 1010), (980, 980), (930, 420)])):
            c.drawCircle(x, y + 5 * math.sin(t * 2 + i), 9, P(FG, 0.25 * a, stroke=4))
    elif bgs == "grid":                      # doodles in the notebook margin
        for i, (x, y) in enumerate([(48, 470 * KY), (48, 1080 * KY)]):
            star4(c, x, y + 4 * math.sin(t * 1.4 + i), 15, ACC, 0.55 * a)
        c.drawCircle(W - 80, 430 * KY + 4 * math.sin(t * 2), 12, P(FG, 0.22 * a, stroke=3))
    else:                                    # gradient: a few faint glints
        for i, ((x, y), r) in enumerate(zip(_xy([(130, 460), (960, 820), (900, 1210)]), (16, 20, 12))):
            star4(c, x, y + 5 * math.sin(t * 1.4 + i), r * (0.7 + 0.3 * math.sin(t * 2.6 + i)), WHITE, 0.85 * a)

def _chalk_board(c):
    """the static part of the chalkboard: eraser smears and sweeps, chalk dust"""
    for x, y, rx, ry in ((300, 520, 430, 170), (790, 1380, 470, 190), (600, 960, 540, 130)):
        c.drawOval(skia.Rect.MakeXYWH(x * KX - rx, y * KY - ry, 2 * rx, 2 * ry), P(FG, 0.04, blur=60))
    for (x, y, r, a0, sw) in ((560, 760, 520, 200, 110), (480, 1520, 600, -25, 80)):
        arc = skia.Path(); arc.addArc(skia.Rect.MakeXYWH(x * KX - r, y * KY - r, 2 * r, 2 * r), a0, sw)
        c.drawPath(arc, P(FG, 0.035, stroke=130, blur=26, raw=True))
    c.drawPoints(skia.Canvas.kPoints_PointMode, PAPER_GRAIN, P(FG, 0.07, stroke=2.2, raw=True))

_BG_CACHE = {}

def _cached(c, key, draw):
    """draw a static background layer through a cached full-canvas image (textures and the chalkboard are costly)"""
    img = _BG_CACHE.get(key)
    if img is None:
        surf = skia.Surface(W, H)
        with surf as cc:
            cc.clear(skia.ColorTRANSPARENT); draw(cc)
        img = _BG_CACHE[key] = surf.makeImageSnapshot()
    c.drawImage(img, 0, 0)

def _paper_bg(c, t, base=BG):
    bgs = STYLE["background"]
    tex = VARY["texture"] if VARY["texture"] in TEXTURES else None
    if tex:                                   # drawn under the background's own marks (grid lines, sprigs, notes)
        full = bgs == "blobs"                 # on the blobs background the textured shapes replace the blobs
        _cached(c, ("tex", tex, full, VARY["layout"] & 4), lambda cc: texture_layer(cc, 0, tex, full=full))
        if full: return
    if bgs == "chalk":                        # slate board, eraser smears and sweeps, chalk dust
        if base != BG: c.drawColor(hx(mix(BG, base, 0.1)))     # a contrasting scene: the same board, a touch warmer / cooler
        _cached(c, ("chalk",), _chalk_board)
    elif bgs == "blobs":
        blob(c, -40, 300 * KY, 300, _vc(PEACH), 0.45, t, 1); blob(c, 1120 * KX, 1500 * KY, 340, _vc(SUN), 0.22, t, 2)
        blob(c, 1100 * KX, 250 * KY, 180, _vc(SAGE), 0.25, t, 3); blob(c, -60, 1650 * KY, 220, _vc(ROSE), 0.2, t, 4)
    elif bgs == "grid":
        line = P(FG, 0.07, stroke=2, raw=True)
        for x in range(30, W, 60): c.drawLine(x, 0, x, H, line)
        for y in range(30, H, 60): c.drawLine(0, y, W, y, line)
        c.drawLine(96, 0, 96, H, P(ROSE, 0.45, stroke=3, raw=True))           # margin line
    elif bgs == "leaves":                    # fern sprigs swaying slowly in the corners
        green = mix(SAGE, INK, 0.35)
        for i, (x, y, ang, ln, col) in enumerate(LEAVES):
            sprig(c, x, y, ang + 2.5 * math.sin(t * 0.8 + i * 1.7), ln, green if col == "sage" else mix(ACC, BG, 0.25),
                  0.9 if col == "sage" else 0.75, n=8 if ln > 300 else 5)
    elif bgs == "tech":                      # cool dot grid, two slow glows, thin circuit traces with a running light
        c.drawPaint(P(base, shader=lin(0, 0, 0, H, [mix(base, WHITE, 0.6), base])))
        for x, y, r, col, a in ((900 * KX + 40 * math.sin(t * 0.35), 420 * KY, 560, ACC, 0.13), (160 * KX, 1500 * KY + 40 * math.cos(t * 0.3), 600, _vc(SUN), 0.20)):
            c.drawCircle(x, y, r, P(col, shader=skia.GradientShader.MakeRadial(skia.Point(x, y), r, [hx(col, a), hx(col, 0)])))
        dot = P(FG, 0.10)
        for yy in range(42, H, 54):
            for xx in range(27, W, 54): c.drawCircle(xx, yy, 2.2, dot)
        trace = P(ACC, 0.22, stroke=3, raw=True)
        dx = W - 1080                        # the right-hand trace keeps its length, hugging the right edge
        for i, (x0, y0, x1, x2, yb) in enumerate(((W, 560 * KY, 930 + dx, 860 + dx, 630 * KY), (0, 1380 * KY, 140, 210, 1310 * KY))):
            c.drawLine(x0, y0, x1, y0, trace); c.drawLine(x1, y0, x2, yb, trace)
            c.drawCircle(x2, yb, 9, P(ACC, 0.30, stroke=3, raw=True))
            run = (t * 0.35 + i * 0.5) % 1
            c.drawCircle(lerp(x0, x1, run), y0, 6, P(ACC, 0.55 * math.sin(run * math.pi)))
    elif bgs == "film":                      # dark warm page, a drifting light leak, vignette, grain, letterbox bars
        if base != BG: c.drawColor(hx(mix(base, BG, 0.8)))   # a contrasting scene stays dark, just tinted
        x, y, r = 760 * KX + 120 * math.sin(t * 0.18), 520 * KY + 60 * math.cos(t * 0.23), 820
        c.drawCircle(x, y, r, P(ACC, shader=skia.GradientShader.MakeRadial(skia.Point(x, y), r, [hx(ACC, 0.16), hx(ACC, 0)])))
        c.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Shader=skia.GradientShader.MakeRadial(
            skia.Point(W / 2, H / 2), 1200 if PORTRAIT else 1150, [hx("#000000", 0), hx("#000000", 0), hx("#000000", 0.6)], [0, 0.5, 1])))
        rnd = random.Random(int(t * 24))
        c.drawPoints(skia.Canvas.kPoints_PointMode, [skia.Point(rnd.random() * W, rnd.random() * H) for _ in range(420)],
                     P(FG, 0.05, stroke=2.4, raw=True))
        letterbox(c)
    elif bgs == "notes":                     # warm paper grain, one pastel note taped in the top corner
        c.drawPoints(skia.Canvas.kPoints_PointMode, PAPER_GRAIN, P(FG, 0.045, stroke=2.2, raw=True))
        for i, (x, y, w, h, rot, col, hold) in enumerate(CORNER_NOTES):
            with Xf(c, x, y, 1, rot + 0.6 * math.sin(t * 0.5 + i * 2.1)):
                memo_note(c, -w / 2, -h / 2, w, h, note_fill(_vc(_pal[col])), 0.9)
                for j in range(3): c.drawLine(-w / 2 + 50, -h / 2 + 120 + j * 44, w / 2 - 70 - j * 40, -h / 2 + 120 + j * 44, P(FG, 0.10, stroke=5, raw=True))
                washi(c, hold * w * 0.15, -h / 2, 150, hold * 6)
    elif bgs == "gradient":
        top, bot =(mix(base, WHITE, 0.08), mix(base, ACC, 0.12)) if DARK else (mix(base, WHITE, 0.5), mix(base, PEACH, 0.4))
        c.drawPaint(P(base, shader=lin(0, 0, 0, H, [top, bot])))
        for x, y, r, col, a in ((860 * KX + 30 * math.sin(t * 0.4), 520 * KY, 520, _vc(SUN), 0.30), (180 * KX, 1450 * KY + 30 * math.cos(t * 0.35), 560, _vc(SKY), 0.26)):
            c.drawCircle(x, y, r, P(col, shader=skia.GradientShader.MakeRadial(skia.Point(x, y), r, [hx(col, a), hx(col, 0)])))

# memo background: fixed paper grain, and (centre x, y, w, h, angle, colour key, tape side -1/0/1) notes peeking in at the corners
_rg = random.Random(7)
PAPER_GRAIN = [skia.Point(_rg.random() * W, _rg.random() * H) for _ in range(700)]
CORNER_NOTES = [(1020 + W - 1080, 290 * KY, 260, 240, 6, "sage", -1)]   # just one, so the background stays quiet

LETTERBOX = 200 if PORTRAIT else 64          # bar height: IG's own buttons cover 200 px anyway; thin on 16:9

def letterbox(c):
    """the cinema look's black bars, top and bottom (inside the area IG's own buttons cover anyway)"""
    bars = P("#000000", 0.92)
    with screen_space(c):
        c.drawRect(skia.Rect.MakeXYWH(0, 0, W, LETTERBOX), bars); c.drawRect(skia.Rect.MakeXYWH(0, H - LETTERBOX, W, LETTERBOX), bars)

def cool_bg(c, t):
    """hospital / low-mood variant of paper_bg — same blobs, cooler colours"""
    c.drawPaint(P(BG, shader=lin(0, 0, 0, H, [COOL, "#F4F2EF"])))
    blob(c, -40, 320 * KY, 280, MINT, 0.6, t, 1); blob(c, 1120 * KX, 1500 * KY, 320, "#DCE3EA", 0.7, t, 2)
    deco(c, t, 0.45)

def gradient_bg(c, top, bottom):
    c.drawPaint(P(BG, shader=lin(0, 0, 0, H, [top, bottom])))

# ---------------- stock media (Pexels photos / videos) ----------------
_IMG, _VID = {}, {}

def load_image(path):
    # MakeFromEncoded does not copy the bytes; once the temp buffer is freed the photo can decode as flat grey.
    # Copy into skia.Data and decode eagerly so the image owns its pixels.
    if path not in _IMG:
        img = skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(open(path, "rb").read()))
        _IMG[path] = img.makeRasterImage() if img is not None else None
    return _IMG[path]

class VideoSource:
    """Frame-accurate reader for a stock clip or the speaker's own footage. Frames are scaled so the short side
    is ~1080 px (enough for full-bleed) to keep memory and decode time down.
    loop=True (stock B-roll): frame_at(sec) wraps past the end.  loop=False (source footage): clamps.
    rotate: None = follow the file's display matrix (phone videos shot upright are stored sideways + a rotation
    tag); 0 / 90 / -90 / 180 forces a counter-clockwise rotation when a file is tagged wrong."""
    def __init__(s, path, loop=True, rotate=None):
        s.c = av.open(path); s.st = s.c.streams.video[0]; s.st.thread_type = "AUTO"
        s.loop, s.rotate = loop, rotate
        s.dur = float(s.st.duration * s.st.time_base) if s.st.duration else s.c.duration / 1e6
        s.t_first = float(s.st.start_time * s.st.time_base) if s.st.start_time is not None else 0.0
        w, h = s.st.codec_context.width, s.st.codec_context.height
        k = min(1.0, 1080 / min(w, h)); s.tw, s.th = int(w * k) // 2 * 2, int(h * k) // 2 * 2
        s.it, s.cur_t, s.img, s.pending = None, -1e9, None, None
    def _seek(s, t):
        s.c.seek(int(max(0, t - 0.05) / s.st.time_base), stream=s.st, backward=True)
        s.it = s.c.decode(s.st); s.cur_t, s.img, s.pending = -1e9, None, None
    def _image(s, f):
        a = f.to_ndarray(format="rgba", width=s.tw, height=s.th)
        rot = s.rotate if s.rotate is not None else (getattr(f, "rotation", 0) or 0)
        q = int(round(rot / 90)) % 4                      # display matrix angle is counter-clockwise, like rot90
        if q: a = np.ascontiguousarray(np.rot90(a, q))
        return skia.Image.fromarray(a, colorType=skia.kRGBA_8888_ColorType)
    def frame_at(s, t):
        if s.loop: t = t % max(0.1, s.dur - 0.1)
        else: t = clamp(t, s.t_first, s.t_first + s.dur - 0.05)
        if s.it is None or t < s.cur_t - 1e-3 or t > s.cur_t + 1.0: s._seek(t)
        while True:
            f = s.pending or next(s.it, None); s.pending = None
            if f is None: break
            ft = float(f.pts * s.st.time_base) if f.pts is not None else s.cur_t + 1 / 30
            if ft > t + 1e-3 and s.img is not None:
                s.pending = f; break                       # keep it for the next call
            s.cur_t = ft
            s.img = s._image(f)
            if ft >= t - 1e-3: break
        return s.img

def video(path, loop=True, rotate=None):
    key = (path, loop, rotate)
    if key not in _VID: _VID[key] = VideoSource(path, loop, rotate)
    return _VID[key]

GRADES = {  # colour grade overlays (soft-light) so stock media sits closer to the palette; None = original colour
    "warm": (SUN, 0.35), "peach": (PEACH, 0.45), "cool": (SKY, 0.40), "fade": (BG, 0.35),
}

def draw_media(c, img, rect=(0, 0, W, H), radius=0, zoom=(1.0, 1.08), pan=((0, 0), (0, -40)), k=0.0,
               grade=None, alpha=1.0, card=False, focus=(0.5, 0.5)):
    """Draw a photo/video frame cover-fitted into rect with a Ken Burns move (k: 0..1 progress through the shot).
    focus: point of the image (0..1, 0..1) kept as close to the rect centre as the crop allows — e.g. where the
    speaker's face is in a landscape shot.
    card=True: white border + shadow + ink outline (polaroid look that matches the illustrations)."""
    if img is None: return
    x, y, w, h = rect
    if card:
        shadow(c, x - 18, y - 18, w + 36, h + 36, radius + 10, 0.22)
        rrect(c, x - 18, y - 18, w + 36, h + 36, radius + 10, P(WHITE)); rrect(c, x - 18, y - 18, w + 36, h + 36, radius + 10, P(INK, stroke=6))
    c.save()
    if radius: c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), radius, radius), True)
    else: c.clipRect(skia.Rect.MakeXYWH(x, y, w, h))
    sc = lerp(zoom[0], zoom[1], k); dx = lerp(pan[0][0], pan[1][0], k); dy = lerp(pan[0][1], pan[1][1], k)
    iw, ih = img.width(), img.height(); s = max(w / iw, h / ih) * sc; dw, dh = iw * s, ih * s
    x0 = clamp(x + w / 2 - focus[0] * dw, x + w - dw, x); y0 = clamp(y + h / 2 - focus[1] * dh, y + h - dh, y)
    dst = skia.Rect.MakeXYWH(x0 + dx, y0 + dy, dw, dh)
    c.drawImageRect(img, dst, skia.SamplingOptions(skia.FilterMode.kLinear), skia.Paint(Alphaf=alpha))
    if grade:
        col, amt = GRADES[grade]
        gp = P(col, amt); gp.setBlendMode(skia.BlendMode.kSoftLight); c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), gp)
    c.restore()

def photo_scene(c, path, lt, dur, grade=None, **kw):
    """full-bleed photo B-roll with Ken Burns over the scene duration"""
    draw_media(c, load_image(path), k=eio(prog(lt, 0, dur)), grade=grade, **kw)

def video_scene(c, path, lt, dur, offset=0.0, grade=None, **kw):
    """full-bleed stock video B-roll; offset = where in the stock clip to start"""
    draw_media(c, video(path).frame_at(offset + lt), k=eio(prog(lt, 0, dur)), grade=grade,
               zoom=kw.pop("zoom", (1.0, 1.04)), pan=kw.pop("pan", ((0, 0), (0, 0))), **kw)

# ---------------- edit decision list ----------------
class Timeline:
    """KEEPS = [(src_start, src_end), ...] in EPISODE seconds.  o(src) -> output second."""
    def __init__(s, keeps, seg_t0, lead=0.35, end_hold=None, end_card=None):
        """end_card / end_hold default from brand.json layout: a 3.6 s card after a 0.4 s hold, or no card and a
        0.9 s hold so the clip does not stop on the last syllable"""
        if end_card is None: end_card = 3.6 if LAYOUT["end_card"] else 0.0
        if end_hold is None: end_hold = 0.4 if end_card else 0.9
        s.KEEPS, s.SEG_T0, s.LEAD = keeps, seg_t0, lead
        # lookup tables (a long video has hundreds of KEEPS and every frame asks): output second where each range
        # starts / ends, summed in the same order as the plain loops, so the answers are bit-for-bit the same
        s._starts, s._ends, acc = [], [], lead
        for a, b in keeps:
            s._starts.append(acc); acc += b - a; s._ends.append(acc)
        s._src_ends = [b for _, b in keeps]
        s._sorted = all(keeps[i][1] <= keeps[i + 1][0] for i in range(len(keeps) - 1))
        s.SPEECH_END = s.o(keeps[-1][1])
        s.END_START = s.SPEECH_END + end_hold
        s.TOTAL = s.END_START + end_card
    def o(s, src):
        if s._sorted:                        # first range that ends at or after src
            i = bisect.bisect_left(s._src_ends, src)
            if i == len(s.KEEPS): return s._ends[-1]
            a = s.KEEPS[i][0]
            return s._starts[i] if src < a else s._starts[i] + (src - a)
        acc = s.LEAD                         # ranges out of order (a reordered edit): walk them
        for a, b in s.KEEPS:
            if src < a: return acc
            if src <= b: return acc + (src - a)
            acc += b - a
        return acc
    def src(s, out):
        """inverse of o(): source second shown at output second `out` (holds the first / last frame outside speech)"""
        i = bisect.bisect_right(s._ends, out)
        if i == len(s.KEEPS): return s.KEEPS[-1][1]
        return s.KEEPS[i][0] + max(0.0, out - s._starts[i])
    def keep_index(s, out):
        """which KEEPS range is playing at output second `out` (changes at every jump cut)"""
        return min(bisect.bisect_right(s._ends, out), len(s.KEEPS) - 1)

# ---------------- text cards (no recording) ----------------
CARD_CPS = {"fast": 6.5, "medium": 5.5, "slow": 4.5}     # Chinese characters read per second, by the 剪法 pace (LAYOUT["pace"])

def read_secs(txt, cps=None):
    """how long a subtitle card stays up so it can be read once, calmly"""
    n = len(re.sub(r"[|【】!！\s]", "", txt))
    sec = 0.7 + n / (cps or CARD_CPS.get(LAYOUT.get("pace"), 5.5))
    if txt.startswith("!"): sec += 0.5                    # punch cards get a beat to land
    return clamp(sec, 1.6, 6.0)

def text_cards(cards, start=None, gap=0.15, cps=None, **tl_kw):
    """Silent clip with no recording ("純字卡"): the subtitles are the whole message, each held long enough to
    read. cards: [text | (text, hold_sec) | (text, hold_sec, who)], hold_sec None = by length (read_secs).
    start: first card's time; default leaves the title card on its own (2.8 s) when brand.json has one.
    Returns (TL, SUBS) for Reel(...). The 'source clock' is just reading time: there is no seg.wav, and
    `python clip.py audio` / `render` write a silent soundtrack (add music in the IG / TikTok app)."""
    t = (2.8 if LAYOUT["title_card"] else 0.0) if start is None else start
    subs = []
    for card in cards:
        txt, hold, who = (card, None, "r") if isinstance(card, str) else (tuple(card) + (None, "r"))[:3]
        subs.append((txt, t, who or "r"))
        t += (hold or read_secs(txt, cps)) + gap
    tl_kw.setdefault("end_hold", 0.3 if LAYOUT["end_card"] else 0.6)
    tl = Timeline([(0.0, t)], 0.0, **tl_kw)
    tl.SILENT = True
    for txt, t0, _ in subs: print(f"card {tl.o(t0):6.2f}s  {txt}")
    print(f"total {tl.TOTAL:.1f}s")
    return tl, subs

def silent_audio(tl, out_wav, sr=48000):
    sf.write(out_wav, np.zeros((int(round(tl.TOTAL * sr)) + sr // 10, 2), np.float32), sr)
    print(f"silent audio {tl.TOTAL:.2f}s -> {out_wav}")

def build_audio(tl, seg_wav, out_wav, tail_fade=0.08, target_db=-17):
    # 16:9 long videos: float32 halves the memory of a 20-minute recording (9:16 keeps float64, as it always did)
    dt = "float64" if PORTRAIT else "float32"
    a, sr = sf.read(seg_wav, dtype=dt)
    if a.ndim == 1: a = np.stack([a, a], 1)
    rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
    loud = 0
    for s0, s1 in tl.KEEPS:
        for t in (s0, s1):
            i = int((t - tl.SEG_T0) * sr); v = rms(a[max(0, i - 480): i + 480])
            if PORTRAIT or v >= -32:         # a long video has hundreds of cuts: list only the loud ones
                print(f"cut {t:8.2f}: {v:6.1f} dB {'OK' if v < -32 else '<-- LOUD: move into a silence'}")
            loud += v >= -32
    if not PORTRAIT: print(f"{2 * len(tl.KEEPS)} cut points, {loud} loud")
    XF = int(0.012 * sr); pieces = [np.zeros((int(tl.LEAD * sr), 2), dt)]
    for s0, s1 in tl.KEEPS:
        piece = a[int((s0 - tl.SEG_T0) * sr): int((s1 - tl.SEG_T0) * sr)].copy()
        ramp = np.linspace(0, 1, XF, dtype=dt)[:, None]; piece[:XF] *= ramp; piece[-XF:] *= ramp[::-1]
        pieces.append(piece)
    out = np.concatenate(pieces)             # once at the end: joining inside the loop is slow with many cuts
    f = int(tail_fade * sr); out[-f:] *= np.linspace(1, 0, f, dtype=dt)[:, None]
    n = int(tl.TOTAL * sr); out = np.concatenate([out, np.zeros((max(0, n - len(out)) + sr // 10, 2), dt)])[:n]
    out *= 10 ** ((target_db - rms(out[out.any(axis=1)])) / 20)
    out = np.tanh(out / 0.89) * 0.89
    sf.write(out_wav, out.astype(np.float32), sr)
    print(f"audio {len(out) / sr:.2f}s peak {np.abs(out).max():.2f} -> {out_wav}")

# ---------------- subtitles / overlays ----------------
def draw_subtitle(c, t, s, t0, who="r"):
    """s: lines split by '|', keywords in 【】, leading '!' = punch card (bigger, red, tilted).
    who: 'r' main speaker (dark border) / 'h' second speaker (sage border + brand speaker_label chip, 「主持人」 by
    default) / any other string = sage border + that string as the chip, e.g. 'Amy'."""
    big = s.startswith("!"); s = s.lstrip("!")
    k = eback(prog(t, t0, 0.3 if big else 0.22), 3.0 if big else 2.2)
    lines = s.split("|")
    sz, lh = (130, 150) if big else (SUB_SZ, SUB_LH)
    f = font(sz)
    wmax = max(f.measureText(l.replace("【", "").replace("】", "")) for l in lines)
    bw, bh = wmax + 90, lh * len(lines) + 46
    chip = None if who == "r" else (BRAND["speaker_label"] if who == "h" else who)
    edge = SAGE if chip else INK
    st = STYLE["subtitle"]
    y0 = -bh / 2 + 23 + lh * 0.72
    with Xf(c, W / 2, SUB_Y, lerp(0.5 if big else 0.86, 1, k), -3 if big else 0, clamp(prog(t, t0, 0.12) * 1.2)):
        if st == "box":                      # white framed box (original)
            shadow(c, -bw / 2, -bh / 2, bw, bh, 36, 0.16)
            rrect(c, -bw / 2, -bh / 2, bw, bh, 36, P(WHITE, 0.94))
            rrect(c, -bw / 2, -bh / 2, bw, bh, 36, P(edge, 0.95, stroke=6 if chip else 5))
        elif st == "frame":                  # white box, thin ink line, small corners (botanical)
            shadow(c, -bw / 2, -bh / 2, bw, bh, 14, 0.08)
            rrect(c, -bw / 2, -bh / 2, bw, bh, 14, P(WHITE, 0.96))
            rrect(c, -bw / 2, -bh / 2, bw, bh, 14, P(edge, 0.85, stroke=4 if chip else 3, raw=True))
        elif st == "dark":                   # dark translucent box, light text; a second speaker gets a sage rim
            rrect(c, -bw / 2, -bh / 2, bw, bh, 28, P(INK, 0.86))
            if chip: rrect(c, -bw / 2, -bh / 2, bw, bh, 28, P(SAGE, stroke=5, raw=True))
        elif st == "pill":                   # one white pill per line, sticker-like
            ph = min(sz * 1.2, lh - 8)
            for i, l in enumerate(lines):
                lw = f.measureText(l.replace("【", "").replace("】", ""))
                yy = y0 + i * lh - sz * 0.86
                shadow(c, -lw / 2 - 32, yy, lw + 64, ph, ph / 2, 0.12)
                rrect(c, -lw / 2 - 32, yy, lw + 64, ph, ph / 2, P(WHITE, 0.96))
                if chip: rrect(c, -lw / 2 - 32, yy, lw + 64, ph, ph / 2, P(SAGE, stroke=5, raw=True))
        elif st == "glass":                  # frosted white card, accent bar on the left, soft blue glow
            rrect(c, -bw / 2, -bh / 2 + 10, bw, bh, 20, P(ACC, 0.16, blur=26))
            rrect(c, -bw / 2, -bh / 2, bw, bh, 20, P(WHITE, 0.93))
            rrect(c, -bw / 2, -bh / 2, bw, bh, 20, P(SAGE if chip else ACC, 0.45, stroke=4 if chip else 2.5, raw=True))
            rrect(c, -bw / 2 + 16, -bh / 2 + 22, 8, bh - 44, 4, P(ACC))
        elif st == "film":                   # no box: a soft shade behind light type, like a movie subtitle
            rrect(c, -bw / 2 + 10, -bh / 2 + 6, bw - 20, bh - 12, bh / 2, P("#000000", 0.42, blur=34))
        elif st == "chalk":                  # no box: a soft dark shade only, so the chalk reads over pictures too
            rrect(c, -bw / 2 + 10, -bh / 2 + 6, bw - 20, bh - 12, bh / 2, P("#000000", 0.28, blur=34))
        elif st == "sticky":                 # a pastel note, a little crooked (the same way for the same line), taped at the top
            c.rotate((sum(map(ord, s)) % 5 - 2) * 0.6)
            memo_note(c, -bw / 2, -bh / 2, bw, bh, note_fill(SAGE if chip else SUN))
            washi(c, 0, -bh / 2, min(200, bw * 0.4), -3 + sum(map(ord, s)) % 3 * 3, h=40)
        # outline: nothing behind the letters
        if chip:
            cw = font(32).measureText(chip) + 36
            with Xf(c, -bw / 2 + 20, -bh / 2 - 6):
                rrect(c, 0, -26, cw, 50, 25, P(SAGE)); rrect(c, 0, -26, cw, 50, 25, P(INK, 0.8, stroke=3))
                text(c, chip, cw / 2, 12, 32, INK)
        if st == "chalk":
            with chalk_layer(c, 0.8):
                for i, l in enumerate(lines):
                    rich_line(c, l, 0, y0 + i * lh, sz, base=FG, acc=ACC, hi=False, bold=1.6, under=True)
            return
        for i, l in enumerate(lines):
            if st == "dark": rich_line(c, l, 0, y0 + i * lh, sz, base=WHITE, acc=SUN, hi=False)
            elif st == "outline": rich_line(c, l, 0, y0 + i * lh, sz, base=WHITE, acc=SUN, hi=False, outline=sz * 0.13)
            elif st == "frame": rich_line(c, l, 0, y0 + i * lh, sz, acc=RED if big else ACC, hi=False, under=True)
            elif st == "film": rich_line(c, l, 0, y0 + i * lh, sz, base=FG if DARK else WHITE, acc=SUN, hi=False, bold=1.2, outline=sz * 0.05)
            elif st == "sticky": rich_line(c, l, 0, y0 + i * lh, sz, acc=RED if big else ACC, hi=False, bold=1.8)
            else: rich_line(c, l, 0, y0 + i * lh, sz, acc=RED if big else ACC)

def draw_subtitle_lower(c, t, s, t0, who="r"):
    """16:9 lower-third subtitle: one (at most two) lines on a quiet bar near the bottom, so a long video is easy on
    the eyes. Same markup as draw_subtitle: '|' line break, 【】 keywords, leading '!' = punch line (a little bigger,
    accent colour, no tilt). Light bar + ink text for the box / frame / pill / glass / sticky looks, dark bar + white
    text for dark / outline / film. who: as in draw_subtitle (a chip on the left names the second speaker)."""
    big = s.startswith("!"); s = s.lstrip("!")
    lines = s.split("|")
    sz = round(SUB_SZ * 1.2) if big else SUB_SZ; lh = round(SUB_LH * 1.2) if big else SUB_LH
    f = font(sz)
    wmax = max(f.measureText(_plain(l)) for l in lines)
    bw, bh = wmax + 64, lh * len(lines) + 22
    chip = None if who == "r" else (BRAND["speaker_label"] if who == "h" else who)
    dark = STYLE["subtitle"] in ("dark", "outline", "film", "chalk")
    k = eo(prog(t, t0, 0.18))
    cy = SUB_Y - (len(lines) - 1) * lh / 2            # grow upwards, keep the bottom edge where it is
    with Xf(c, W / 2, cy + (1 - k) * 10, 1, 0, clamp(prog(t, t0, 0.12) * 1.2)):
        rrect(c, -bw / 2, -bh / 2, bw, bh, min(22, bh / 2), P(INK if dark else WHITE, 0.72 if dark else 0.9))
        if big: rrect(c, -bw / 2, bh / 2 - 6, bw, 6, 3, P(ACC))
        if chip:
            cw = font(28).measureText(chip) + 30
            with Xf(c, -bw / 2 - cw - 12, 0):
                rrect(c, 0, -22, cw, 44, 22, P(SAGE)); text(c, chip, cw / 2, 10, 28, INK)
        y0 = -bh / 2 + 11 + lh * 0.72
        for i, l in enumerate(lines):
            if dark: rich_line(c, l, 0, y0 + i * lh, sz, base=WHITE, acc=SUN, hi=False, bold=1.2)
            else: rich_line(c, l, 0, y0 + i * lh, sz, acc=RED if big else ACC, hi=False, bold=1.4, under=True)

def top_tag(c, t, label):
    if not PORTRAIT:                         # 16:9: a small label in the top-right corner, out of the speaker's way
        sz = fit(label, 26, 420); w = font(sz).measureText(label)
        with Xf(c, W - 48 - w / 2 - 22, 58 if STYLE["background"] != "film" else LETTERBOX + 40):
            rrect(c, -w / 2 - 22, -24, w + 44, 44, 22, P(WHITE, 0.82))
            c.drawCircle(-w / 2 - 6, -2, 5, P(ACC, 0.6 + 0.4 * math.sin(t * 5)))
            text(c, label, 6, 7, sz, INK)
        return
    if STYLE["background"] == "film":        # letter-spaced label between two thin rules, no pill
        with Xf(c, W / 2, 318):
            w = text_spaced(c, label, 0, 10, fit(label, 32, 640), FG, a=0.8, sp=0.22, maxw=640)
            for d in (-1, 1): c.drawLine(d * (w / 2 + 26), 0, d * (w / 2 + 86), 0, P(SUN, 0.7, stroke=2, raw=True))
        return
    if STYLE["background"] == "chalk":       # the label chalked on the board, a rough line under it
        with Xf(c, W / 2, 318):
            sz = fit(label, 36, 820); w = font(sz).measureText(label)
            with chalk_layer(c, 0.7):
                text(c, label, 0, 8, sz, FG, a=0.85, bold=1)
                c.drawLine(-w / 2 - 10, 32, w / 2 + 10, 28, chalk_paint(ACC, 0.7, 4))
        return
    if STYLE["background"] == "notes":       # the label written on a strip of paper tape
        with Xf(c, W / 2, 318, 1, -1.5):
            sz = fit(label, 34, 820); w = font(sz).measureText(label)
            washi(c, 0, -6, w + 90, 0, h=66); text(c, label, 0, 6, sz, FG, a=0.85, bold=1)
        return
    with Xf(c, W / 2, 318):
        sz = fit(label, 36, 860); w = font(sz).measureText(label)
        rrect(c, -w / 2 - 30, -38, w + 60, 64, 32, P(WHITE, 0.88)); rrect(c, -w / 2 - 30, -38, w + 60, 64, 32, P(INK, 0.6, stroke=3))
        c.drawCircle(-w / 2 - 6, -6, 8, P(ACC, 0.6 + 0.4 * math.sin(t * 5)))
        text(c, label, 8, 6, sz, INK)

def title_card(c, t, lt, rows, punch, punch_bg=SUN, y=None, bg=None, photo=None, grade=None):
    """Hook card for 0-3 s. rows: ≤3 rich-text lines (92px); punch: big accent line (≤6 chars ideal).
    y: card centre; default 790, or 640 with middle subtitles so the first subtitle does not sit on the card.
    bg: optional fn(c) drawn instead of the paper background — e.g. lambda c: R.face(c, t) so the speaker is
    already on screen behind the card (a light wash keeps the card readable).
    photo: a stock photo or video file (pexels.py / unsplash.py get) drawn full-bleed behind the card when
    the 剪法 title background (LAYOUT["title_bg"]) is "photo" (ignored otherwise, so clip scripts can always pass it)."""
    if photo and LAYOUT["title_bg"] == "photo":
        img = video(photo).frame_at(lt) if photo.lower().endswith((".mp4", ".mov", ".webm")) else load_image(photo)
        draw_media(c, img, k=eio(prog(lt, 0, 3.5)), zoom=(1.0, 1.06), pan=((0, 0), (0, -30)), grade=grade)
        title_wash(c)
    elif bg:
        bg(c); c.drawRect(skia.Rect.MakeXYWH(0, 0, W, H), P(BG, 0.35))
    else:
        paper_bg(c, t); deco(c, t)
    if y is None: y = (790 if LAYOUT["subtitle_pos"] == "low" else 640) if PORTRAIT else H / 2 - 10
    k = eback(prog(lt, 0.0, 0.45), 1.4)
    style = STYLE["title"]
    if style != "note": return _title_styled(c, t, lt, rows, punch, punch_bg, y, k, style)
    with Xf(c, W / 2, y, lerp(0.4, 1, k), lerp(-14, -3, k) + 1.2 * math.sin(t * 2)):
        shadow(c, -420, -330, 840, 660, 40, 0.2)
        rrect(c, -420, -330, 840, 660, 40, P(WHITE)); rrect(c, -420, -330, 840, 660, 40, P(INK, stroke=6))
        for x, r in ((-260, -8), (260, 7)):
            with Xf(c, x, -330, 1, r): rrect(c, -80, -26, 160, 52, 6, P(SUN, 0.75))
        n = len(rows); y0 = -175 if n == 3 else -120
        for i, s in enumerate(rows):
            kk = eback(prog(lt, 0.12 + i * 0.16, 0.3))
            with Xf(c, 0, y0 + i * 118, lerp(0.3, 1, kk), 0, clamp(kk * 1.5)): rich_line(c, s, 0, 30, 92, bold=2.5)
        kk = eback(prog(lt, 0.7, 0.4), 2.5)
        shake = 6 * math.sin(lt * 40) * prog(lt, 1.3, 0.1) * (1 - prog(lt, 1.7, 0.2))
        f = font(130); w = f.measureText(punch)
        with Xf(c, shake, 225, lerp(0.2, 1, kk), -4, clamp(kk * 1.5)):
            rrect(c, -w / 2 - 40, -66, w + 80, 96, 30, P(punch_bg, 0.55)); text(c, punch, 0, 18, 130, ACC, bold=4)

def title_wash(c):
    """keep the title readable on a photo: text straight on the picture (leaf: dark type; bold: white type) needs
    more help than a solid card"""
    style = STYLE["title"]
    if style in ("leaf", "pinboard"):
        c.drawRect(skia.Rect.MakeWH(W, H), P(BG, 0.62))
    elif style in ("cinema", "chalk"):      # light type straight on the picture: darken it like a film still
        c.drawRect(skia.Rect.MakeWH(W, H), P("#000000", 0.5))
    else:
        a = 0.42 if style == "bold" else 0.22
        c.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Shader=skia.GradientShader.MakeLinear(
            [(0, 0), (0, H)], [hx(INK, a * 0.6), hx(INK, a), hx(INK, a * 0.6)], [0, 0.45, 1])))

def _plain(s): return s.replace("【", "").replace("】", "")

def _title_rows(c, lt, rows, y_first, step, sz, maxw, **kw):
    """the hook rows, popping in one after another, each shrunk to fit maxw"""
    for i, s in enumerate(rows):
        kk = eback(prog(lt, 0.12 + i * 0.16, 0.3))
        size = fit(_plain(s), sz, maxw)
        with Xf(c, 0, y_first + i * step, lerp(0.3, 1, kk), 0, clamp(kk * 1.5)): rich_line(c, s, 0, 30, size, **kw)

def _title_styled(c, t, lt, rows, punch, punch_bg, y, k, style):
    """title_card for the bold / line / leaf / hud / cinema / magazine looks (note is drawn inline in title_card)"""
    n = len(rows)
    kk = eback(prog(lt, 0.7, 0.4), 2.5)
    shake = 6 * math.sin(lt * 40) * prog(lt, 1.3, 0.1) * (1 - prog(lt, 1.7, 0.2))
    if style == "bold":                      # no card: big outlined words straight on the background
        with Xf(c, W / 2, y, lerp(0.6, 1, k)):
            _title_rows(c, lt, rows, -250 if n == 3 else -180, 132, 108, 960, bold=3, outline=10, base=WHITE, acc=SUN, hi=False)
            sz = fit(punch, 180, 940); w = font(sz).measureText(punch)
            with Xf(c, shake, 250, lerp(0.2, 1, kk), -5, clamp(kk * 1.5)):
                rrect(c, -w / 2 - 44, -sz * 0.72, w + 88, sz * 0.98, 24, P(ACC))
                text(c, punch, 0, sz * 0.12, sz, WHITE, bold=4)
    elif style == "line":                    # quiet card: thin frame, accent bar, underlined punch line
        with Xf(c, W / 2, y, lerp(0.92, 1, k), 0, clamp(k * 1.4)):
            shadow(c, -420, -330, 840, 660, 10, 0.08)
            rrect(c, -420, -330, 840, 660, 10, P(WHITE, 0.97)); rrect(c, -420, -330, 840, 660, 10, P(INK, 0.85, stroke=3, raw=True))
            c.drawRect(skia.Rect.MakeXYWH(-420, -330, 14, 660), P(ACC))
            label = BRAND["tag"] or BRAND["name"]
            text(c, label, -370, -262, fit(label, 34, 700), ACC, align="l")
            _title_rows(c, lt, rows, -175 if n == 3 else -120, 112, 88, 740, hi=False, bold=2)
            sz = fit(punch, 120, 720); w = font(sz).measureText(punch)
            with Xf(c, shake, 228, lerp(0.6, 1, kk), 0, clamp(kk * 1.5)):
                text(c, punch, 0, 10, sz, ACC, bold=3)
                rrect(c, -w / 2, 34, w * eo(prog(lt, 0.9, 0.35)), 12, 6, P(SUN))
    elif style == "leaf":                    # no card: dark type on the paper, a leafy rule, underlined punch line
        with Xf(c, W / 2, y, 1, 0, clamp(k * 1.4)):
            _title_rows(c, lt, rows, -230 if n == 3 else -160, 120, 100, 900, base=FG, hi=False, under=True, bold=2)
            rw = 230 * eo(prog(lt, 0.55, 0.5)); ry = 110 if n == 3 else 60
            green = mix(SAGE, INK, 0.35)
            if rw > 2:
                c.drawLine(-rw, ry, -30, ry, P(green, stroke=3, raw=True)); c.drawLine(30, ry, rw, ry, P(green, stroke=3, raw=True))
                for dx in (-rw * 0.55, rw * 0.55): c.drawCircle(dx, ry, 5, P(green))
                sprig(c, 0, ry + 12, 0, 46 * eo(prog(lt, 0.55, 0.5)), green, n=2, bend=0.05)
            sz = fit(punch, 112, 860); w = font(sz).measureText(punch)
            with Xf(c, shake, ry + 140, lerp(0.85, 1, kk), 0, clamp(kk * 1.5)):
                text(c, punch, 0, 10, sz, ACC, bold=2.5)
                uw = w * eo(prog(lt, 0.9, 0.4))
                c.drawLine(-w / 2, 36, -w / 2 + uw, 36, P(ACC, stroke=5, raw=True))
    elif style == "hud":                     # glowing panel, corner brackets drawing in, status row, blinking caret
        with Xf(c, W / 2, y, lerp(0.94, 1, k), 0, clamp(k * 1.5)):
            rrect(c, -420, -316, 840, 660, 26, P(ACC, 0.18, blur=40))
            rrect(c, -420, -330, 840, 660, 26, P(WHITE, 0.94)); rrect(c, -420, -330, 840, 660, 26, P(ACC, 0.35, stroke=2.5, raw=True))
            brackets(c, -446, -356, 892, 712, 70, ACC, k=eo(prog(lt, 0.05, 0.4)))
            c.drawCircle(-366, -268, 9, P(ACC, 0.5 + 0.5 * math.sin(lt * 6)))
            label = BRAND["tag"] or BRAND["name"]
            text(c, label, -344, -256, fit(label, 32, 520), ACC, align="l", bold=1)
            rrect(c, 230, -276, 140, 12, 6, P(GRAY, 0.6)); rrect(c, 230, -276, 140 * eo(prog(lt, 0.1, 1.2)), 12, 6, P(ACC))
            c.drawLine(-370, -222, 370, -222, P(GRAY, 0.8, stroke=2, raw=True))
            _title_rows(c, lt, rows, -150 if n == 3 else -95, 108, 88, 740, bold=2)
            sz = fit(punch, 124, 680); w = font(sz).measureText(punch)
            with Xf(c, shake, 222, lerp(0.7, 1, kk), 0, clamp(kk * 1.5)):
                text(c, punch, -14, 12, sz, ACC, bold=3)
                if kk > 0.5 and math.sin(lt * 7) > -0.2: c.drawRect(skia.Rect.MakeXYWH(w / 2 - 2, -sz * 0.62, 10, sz * 0.78), P(SUN))
                bw_ = w * eo(prog(lt, 0.9, 0.35))
                c.drawRect(skia.Rect.MakeXYWH(-w / 2 - 14, 38, bw_, 8), P(ACC, shader=lin(-w / 2, 0, w / 2, 0, [ACC, SUN])))
    elif style == "cinema":                  # no card: slow fade-ins, letter-spaced type between thin brass rules
        label = BRAND["tag"] or BRAND["name"]
        top = -270 if n == 3 else -210
        with Xf(c, W / 2, y):
            ka = eo(prog(lt, 0.0, 0.8))
            with Xf(c, 0, top, 1, 0, ka):
                w = text_spaced(c, label, 0, 10, fit(label, 30, 560), FG, a=0.75, sp=0.3, maxw=560)
                for d in (-1, 1): c.drawLine(d * (w / 2 + 28), 0, d * (w / 2 + 28 + 120 * ka), 0, P(SUN, 0.8, stroke=2, raw=True))
            for i, s in enumerate(rows):
                a = eo(prog(lt, 0.25 + i * 0.22, 0.6))
                with Xf(c, 0, top + 120 + i * 118 + (1 - a) * 18, 1, 0, a):
                    rich_line(c, s, 0, 30, fit(_plain(s), 88, 860), base=FG, acc=SUN, hi=False, bold=1.5)
            ka = eo(prog(lt, 0.8, 0.9)); py = top + 120 + n * 118 + 90
            with Xf(c, 0, py, lerp(1.08, 1, ka), 0, ka):
                sz = fit(punch, 128, 820)
                w = text_spaced(c, punch, 0, sz * 0.36, sz, SUN, sp=0.12, bold=2, maxw=860)
                rw = w * 0.5 * eo(prog(lt, 1.2, 0.8))
                c.drawLine(-rw, sz * 0.36 + 44, rw, sz * 0.36 + 44, P(SUN, 0.7, stroke=2, raw=True))
    elif style == "chalk":                   # rows chalked onto the board left to right, punch in yellow with a scribbled ring
        label = BRAND["tag"] or BRAND["name"]
        top = -300 if n == 3 else -240; step = 122
        with Xf(c, W / 2, y), chalk_layer(c, 0.85):
            text_spaced(c, label, 0, top, fit(label, 32, 640), FG, a=0.7 * eo(prog(lt, 0, 0.4)), sp=0.2, maxw=640)
            for i, s in enumerate(rows):
                kw = eio(prog(lt, 0.15 + i * 0.32, 0.42))
                if kw <= 0: continue
                ry = top + 95 + i * step
                c.save(); c.clipRect(skia.Rect.MakeXYWH(-W / 2, ry - 75, W * kw, 150))
                rich_line(c, s, 0, ry + 30, fit(_plain(s), 96, 920), base=FG, acc=ACC, hi=False, bold=1.8)
                c.restore()
            t0 = 0.15 + n * 0.32
            sz = fit(punch, 128, 800); w = font(sz).measureText(punch); py = top + 95 + n * step + 70
            ka = eo(prog(lt, t0, 0.35))
            with Xf(c, shake, py, lerp(1.1, 1, ka), -2, ka):
                text(c, punch, 0, sz * 0.36, sz, ACC, bold=2.5)
            ring = skia.Path(); ring.addOval(skia.Rect.MakeXYWH(-w / 2 - 60, py - sz * 0.55, w + 120, sz * 1.25))
            with Xf(c, shake, 0, 1, -3): path_part(c, ring, eo(prog(lt, t0 + 0.3, 0.5)) * 1.06, chalk_paint(ACC, 0.9, 6))
    elif style == "pinboard":                # small spaced label, big type on the paper, punch on a taped butter-yellow note
        label = BRAND["tag"] or BRAND["name"]
        top = -330 if n == 3 else -260
        with Xf(c, W / 2, y, 1, 0, clamp(k * 1.4)):
            text_spaced(c, label, 0, top, fit(label, 34, 700), mix(FG, BG, 0.4), sp=0.16, bold=1.5, maxw=700)
            _title_rows(c, lt, rows, top + 90, 124, 100, 920, base=FG, hi=False, bold=2.5)
            sz = fit(punch, 116, 760); w = font(sz).measureText(punch)
            nw, nh = w + 150, sz + 120; ny = top + 90 + n * 124 + 50
            drop = 1 - eo(prog(lt, 0.7, 0.45))
            with Xf(c, shake, ny + nh / 2 + 40 * drop, 1, -1.5, clamp(prog(lt, 0.7, 0.3))):
                memo_note(c, -nw / 2, -nh / 2, nw, nh, note_fill(SUN))
                text(c, punch, 0, sz * 0.36, sz, ACC, bold=3)
                kp = eo(prog(lt, 1.05, 0.3))            # the tape is pressed on once the note has landed
                if kp > 0: washi(c, -nw / 2 + 30, -nh / 2 + 10, 150 * kp, -32, h=44)
    else:                                    # magazine: a tilted colour slab sliding in, white type, punch on a label
        slide = (1 - eo(prog(lt, 0.0, 0.4))) * -W
        with Xf(c, W / 2 + slide, y, 1, -5):
            c.drawRect(skia.Rect.MakeXYWH(-W * 0.8, -330, W * 1.6, 660), P(ACC))
            c.drawRect(skia.Rect.MakeXYWH(-W * 0.8, 318, W * 1.6, 14), P(SUN))
            label = BRAND["tag"] or BRAND["name"]
            text(c, label, -440, -262, fit(label, 34, 800), WHITE, a=0.85, align="l")
            _title_rows(c, lt, rows, -165 if n == 3 else -110, 116, 96, 900, base=WHITE, acc=SUN, hi=False, bold=3)
            sz = fit(punch, 124, 820); w = font(sz).measureText(punch)
            with Xf(c, shake, 240, lerp(0.5, 1, kk), 3, clamp(kk * 1.5)):
                rrect(c, -w / 2 - 36, -sz * 0.7, w + 72, sz * 0.96, 8, P(punch_bg))
                text(c, punch, 0, sz * 0.12, sz, INK, bold=3)

def play_button(c):
    shadow(c, -170, -170, 340, 340, 170, 0.2)
    c.drawCircle(0, 0, 170, P(ACC)); c.drawCircle(0, 0, 170, P(INK, stroke=8))
    tri = skia.Path(); tri.moveTo(-50, -80); tri.lineTo(-50, 80); tri.lineTo(85, 0); tri.close()
    c.drawPath(tri, P(WHITE)); c.drawPath(tri, P(INK, stroke=6))

LOGO_PATH = os.path.join(BRAND_DIR, "logo.png")   # uploaded in the panel (結尾卡 → 圖示 → 我的 logo)

def brand_logo(c, size=360):
    """the channel's own logo, centred on the origin like the other end-card icons.
    end_card.logo_shape: circle (cropped to a circle) | rounded (rounded square) | original (as is, keeps transparency)"""
    img = load_image(LOGO_PATH) if os.path.exists(LOGO_PATH) else None
    if img is None:
        print("[reels_lib] end_card.icon is 'logo' but there is no logo.png in the channel folder; using the play icon")
        return play_button(c)
    shape = BRAND["end_card"].get("logo_shape", "original")
    w, h = img.width(), img.height()
    if shape == "original":                  # fit inside the box, keep its own outline
        k = size / max(w, h); dw, dh = w * k, h * k
        c.drawImageRect(img, skia.Rect.MakeXYWH(-dw / 2, -dh / 2, dw, dh), skia.SamplingOptions(skia.FilterMode.kLinear))
        return
    k = size / min(w, h); dw, dh = w * k, h * k  # fill the shape, crop the overflow
    clip = skia.Path()
    if shape == "circle": clip.addCircle(0, 0, size / 2)
    else: clip.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-size / 2, -size / 2, size, size), size * 0.22, size * 0.22))
    shadow(c, -size / 2, -size / 2, size, size, size / 2 if shape == "circle" else size * 0.22, 0.18)
    c.save(); c.clipPath(clip, skia.ClipOp.kIntersect, True)
    c.drawColor(hx(WHITE))
    c.drawImageRect(img, skia.Rect.MakeXYWH(-dw / 2, -dh / 2, dw, dh), skia.SamplingOptions(skia.FilterMode.kLinear))
    c.restore()
    c.drawPath(clip, P(INK, stroke=6))

END_ICONS = {"mic": mic, "play": play_button, "heart": lambda c: heart(c, 150, ACC),
             "star": lambda c: star5(c, 0, 0, 190, SUN), "logo": brand_logo, "none": None}

def end_card(c, t, lt, show=None, guest=None, cta=None, sub=None, ep=None, icon=None, badge=None):
    """Brand end card; every argument left as None comes from brand.json → end_card.
    guest + ep: ep='EP79' -> the line under the name reads 「EP79｜Amy」 instead of 「本集來賓｜Amy」."""
    e = BRAND["end_card"]
    show = show or BRAND["name"]; cta = cta or e["cta"]; sub = e["sub"] if sub is None else sub
    badge = e["badge"] if badge is None else badge; draw_icon = END_ICONS.get(icon or e["icon"], mic)
    paper_bg(c, t); deco(c, t)
    line = f"{ep}｜{guest}" if ep and guest else (ep or (f"{e['guest_prefix']}｜{guest}" if guest else None))
    # 16:9: the card is laid out for 9:16 (y 470..1640), shown scaled in the middle of the landscape screen
    with stage(c, 1050, 0.86):
        _end_card(c, t, lt, show, line, ep, cta, sub, badge, draw_icon)

def _end_card(c, t, lt, show, line, ep, cta, sub, badge, draw_icon):
    if STYLE["end"] != "classic": return _end_styled(c, t, lt, show, line, bool(ep), cta, sub, badge, draw_icon, STYLE["end"])
    k = eback(prog(lt, 0, 0.5), 1.6)
    if draw_icon:
        for i in range(3):
            ph = (lt * 0.7 + i / 3) % 1; c.drawCircle(540, 640, 120 + ph * 260, P(ACC, (1 - ph) * 0.5, stroke=8))
        with Xf(c, 540, 640, 0.95 * k, 6 * math.sin(t * 2)): draw_icon(c)
    if badge:
        bw = max(300, font(130).measureText(badge) + 40)
        with Xf(c, 540, 1060, eback(prog(lt, 0.2, 0.45), 1.8), -3):
            rrect(c, -bw / 2, -90, bw, 120, 30, P(SUN, 0.55)); text(c, badge, 0, 5, 130, ACC, bold=4)
    kt2 = eo(prog(lt, 0.35, 0.4))
    with Xf(c, 540, 1180 + (1 - kt2) * 40, 1, 0, kt2):
        text(c, show, 0, 0, fit(show, 96, 940), FG, bold=2.5)
        if line: text(c, line, 0, 80, fit(line, 48 if ep else 44, 900), FG, a=0.8 if ep else 0.7, bold=1 if ep else 0)
    with Xf(c, 540, 1440, eback(prog(lt, 0.6, 0.45), 2.2) * (1 + 0.04 * math.sin(t * 6))):
        sz = fit(cta, 76, 400); tw = font(sz).measureText(cta); bw = max(560, tw + 220)
        shadow(c, -bw / 2, -70, bw, 140, 70, 0.22)
        rrect(c, -bw / 2, -70, bw, 140, 70, P(ACC)); rrect(c, -bw / 2, -70, bw, 140, 70, P(INK, stroke=6))
        tri = skia.Path(); tri.moveTo(-bw / 2 + 90, -32); tri.lineTo(-bw / 2 + 90, 32); tri.lineTo(-bw / 2 + 145, 0); tri.close()
        c.drawPath(tri, P(WHITE))
        text(c, cta, max(-bw / 2 + 320, -bw / 2 + 160 + tw / 2), 26, sz, WHITE, bold=2.5)   # clear of the ▶
    if sub:
        with Xf(c, 540, 1590, 1, 0, eo(prog(lt, 0.9, 0.4))): text(c, sub, 0, 0, fit(sub, 44, 900), FG, a=0.75)

def _cta(c, cta, filled=True, width=560):
    """the call-to-action button: filled accent pill with a ▶, or an accent outline"""
    sz = fit(cta, 72, 400); tw = font(sz).measureText(cta); bw = max(width, tw + 220)
    if filled:
        shadow(c, -bw / 2, -66, bw, 132, 66, 0.18)
        rrect(c, -bw / 2, -66, bw, 132, 66, P(ACC)); rrect(c, -bw / 2, -66, bw, 132, 66, P(INK, stroke=6))
    else:
        rrect(c, -bw / 2, -66, bw, 132, 66, P(INK, 0.35) if DARK else P(WHITE, 0.7))   # dark page: no light pill under accent text
        rrect(c, -bw / 2, -66, bw, 132, 66, P(ACC, stroke=5, raw=True))
    col = WHITE if filled else ACC
    tri = skia.Path(); tri.moveTo(-bw / 2 + 90, -30); tri.lineTo(-bw / 2 + 90, 30); tri.lineTo(-bw / 2 + 142, 0); tri.close()
    c.drawPath(tri, P(col))
    text(c, cta, max(-bw / 2 + 320, -bw / 2 + 160 + tw / 2), 25, sz, col, bold=2.5)

def _end_styled(c, t, lt, show, line, is_ep, cta, sub, badge, draw_icon, style):
    """end_card for the minimal / deep / hud / credits / card looks (classic is drawn inline in end_card)"""
    k = eback(prog(lt, 0, 0.5), 1.6)
    kt2 = eo(prog(lt, 0.35, 0.4))
    if style == "minimal":                   # small icon, big name, a thin rule, outlined button
        if draw_icon:                        # a logo is the point of the card, a stock icon is decoration
            with Xf(c, 540, 700, (0.85 if draw_icon is brand_logo else 0.55) * k): draw_icon(c)
        if badge:
            with Xf(c, 540, 930, 1, 0, eo(prog(lt, 0.2, 0.4))): text(c, badge, 0, 0, fit(badge, 64, 700), ACC, bold=2)
        with Xf(c, 540, 1090 + (1 - kt2) * 30, 1, 0, kt2):
            text(c, show, 0, 0, fit(show, 104, 940), FG, bold=2.5)
            if line: text(c, line, 0, 76, fit(line, 44, 900), FG, a=0.75)
        rw = 300 * eo(prog(lt, 0.5, 0.4))
        c.drawLine(540 - rw, 1215, 540 + rw, 1215, P(FG, 0.35, stroke=3, raw=True))
        with Xf(c, 540, 1370, lerp(0.85, 1, eback(prog(lt, 0.6, 0.4))), 0, eo(prog(lt, 0.6, 0.3))): _cta(c, cta, filled=False)
        if sub:
            with Xf(c, 540, 1530, 1, 0, eo(prog(lt, 0.9, 0.4))): text(c, sub, 0, 0, fit(sub, 42, 900), FG, a=0.7)
    elif style == "deep":                    # full deep-colour page, faint ferns, icon in a white disc, white pill button
        c.drawColor(hx(DEEP))
        with screen_space(c):                # the ferns hug the real screen's corners
            for i, (x, y, ang, ln, _) in enumerate(LEAVES[:4]):
                sprig(c, x, y, ang + 2.5 * math.sin(t * 0.8 + i * 1.7), ln, mix(DEEP, WHITE, 0.3), 0.35, n=8)
        for i in range(2):
            ph = (lt * 0.5 + i / 2) % 1; c.drawCircle(540, 720, 215 + ph * 120, P(WHITE, (1 - ph) * 0.25, stroke=3, raw=True))
        with Xf(c, 540, 720, lerp(0.6, 1, k), 0, clamp(k * 1.5)):
            c.drawCircle(0, 0, 210, P(WHITE, 0.96))
            if draw_icon:
                with Xf(c, 0, 0, 0.95 if draw_icon is brand_logo else 0.62): draw_icon(c)
        if badge:
            with Xf(c, 540, 1000, 1, 0, eo(prog(lt, 0.2, 0.4))): text(c, badge, 0, 0, fit(badge, 60, 700), WHITE, a=0.85, bold=1.5)
        with Xf(c, 540, 1130 + (1 - kt2) * 30, 1, 0, kt2):
            text(c, show, 0, 0, fit(show, 104, 940), WHITE, bold=2.5)
            if line: text(c, line, 0, 76, fit(line, 44, 900), WHITE, a=0.75)
        with Xf(c, 540, 1340, lerp(0.85, 1, eback(prog(lt, 0.6, 0.4))), 0, eo(prog(lt, 0.6, 0.3))):
            sz = fit(cta, 68, 400); tw = font(sz).measureText(cta); bw = max(520, tw + 200)
            shadow(c, -bw / 2, -62, bw, 124, 62, 0.25)
            rrect(c, -bw / 2, -62, bw, 124, 62, P(WHITE))
            tri = skia.Path(); tri.moveTo(-bw / 2 + 80, -28); tri.lineTo(-bw / 2 + 80, 28); tri.lineTo(-bw / 2 + 128, 0); tri.close()
            c.drawPath(tri, P(DEEP))
            text(c, cta, max(-bw / 2 + 300, -bw / 2 + 150 + tw / 2), 24, sz, DEEP, bold=2.5)
        if sub:
            with Xf(c, 540, 1490, 1, 0, eo(prog(lt, 0.9, 0.4))): text(c, sub, 0, 0, fit(sub, 42, 900), WHITE, a=0.75)
    elif style == "hud":                     # icon on a bracketed, glowing tile, scan ring, filled button
        with Xf(c, 540, 700, lerp(0.8, 1, k), 0, clamp(k * 1.5)):
            ph = (lt * 0.6) % 1; c.drawCircle(0, 0, 230 + ph * 140, P(ACC, (1 - ph) * 0.35, stroke=3, raw=True))
            rrect(c, -190, -175, 380, 380, 56, P(ACC, 0.22, blur=40))
            rrect(c, -190, -190, 380, 380, 56, P(WHITE, 0.95)); rrect(c, -190, -190, 380, 380, 56, P(ACC, 0.4, stroke=3, raw=True))
            brackets(c, -222, -222, 444, 444, 60, ACC, k=eo(prog(lt, 0.1, 0.4)))
            if draw_icon:
                with Xf(c, 0, 0, 0.85 if draw_icon is brand_logo else 0.55): draw_icon(c)
        if badge:
            with Xf(c, 540, 990, eback(prog(lt, 0.2, 0.4), 1.6)):
                bw = font(48).measureText(badge) + 60
                rrect(c, -bw / 2, -44, bw, 72, 36, P(SUN, 0.85)); text(c, badge, 0, 6, fit(badge, 48, 600), INK, bold=1.5)
        with Xf(c, 540, 1135 + (1 - kt2) * 30, 1, 0, kt2):
            text(c, show, 0, 0, fit(show, 100, 940), FG, bold=2.5)
            if line: text(c, line, 0, 74, fit(line, 44, 900), FG, a=0.75)
        with Xf(c, 540, 1350, lerp(0.85, 1, eback(prog(lt, 0.6, 0.4))), 0, eo(prog(lt, 0.6, 0.3))):
            rrect(c, -300, -56, 600, 132, 66, P(ACC, 0.25, blur=30)); _cta(c, cta)
        if sub:
            with Xf(c, 540, 1505, 1, 0, eo(prog(lt, 0.9, 0.4))): text(c, sub, 0, 0, fit(sub, 42, 900), FG, a=0.7)
    elif style == "credits":                 # film credits: dark page, brass rules, letter-spaced name, outlined button
        c.drawColor(hx(DEEP))
        with screen_space(c):
            c.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Shader=skia.GradientShader.MakeRadial(
                skia.Point(W / 2, 900 if PORTRAIT else H / 2), 900, [hx(SUN, 0.10), hx(SUN, 0)])))
        light = "#F1E7D6" if _lum(DEEP) < 0.45 else INK
        letterbox(c)
        ka = eo(prog(lt, 0.0, 0.8))
        if draw_icon:
            with Xf(c, 540, 650, lerp(0.92, 1, ka), 0, ka):
                c.drawCircle(0, 0, 150, P(SUN, 0.7, stroke=2.5, raw=True))
                with Xf(c, 0, 0, 0.7 if draw_icon is brand_logo else 0.42): draw_icon(c)
        if badge:
            with Xf(c, 540, 885, 1, 0, eo(prog(lt, 0.3, 0.7))): text_spaced(c, badge, 0, 0, fit(badge, 50, 700), SUN, sp=0.25, maxw=700)
        with Xf(c, 540, 1040 + (1 - kt2) * 20, 1, 0, eo(prog(lt, 0.45, 0.8))):
            text_spaced(c, show, 0, 0, fit(show, 92, 900), light, sp=0.14, bold=1.5, maxw=900)
            if line: text_spaced(c, line, 0, 78, fit(line, 40, 860), light, a=0.7, sp=0.15, maxw=860)
        rw = 260 * eo(prog(lt, 0.8, 0.8))
        c.drawLine(540 - rw, 1175, 540 + rw, 1175, P(SUN, 0.75, stroke=2, raw=True))
        with Xf(c, 540, 1320, 1, 0, eo(prog(lt, 1.0, 0.7))):
            sz = fit(cta, 60, 420); tw = text_spaced(c, cta, 30, 21, sz, SUN, sp=0.18, maxw=420); bw = max(460, tw + 200)
            rrect(c, -bw / 2, -58, bw, 116, 58, P(SUN, 0.9, stroke=2.5, raw=True))
            x0 = 30 - tw / 2 - 58
            tri = skia.Path(); tri.moveTo(x0, -20); tri.lineTo(x0, 20); tri.lineTo(x0 + 34, 0); tri.close(); c.drawPath(tri, P(SUN))
        if sub:
            with Xf(c, 540, 1470, 1, 0, eo(prog(lt, 1.2, 0.7))): text(c, sub, 0, 0, fit(sub, 40, 900), light, a=0.6)
    elif style == "pinned":                  # icon on a taped peach note, a taped badge note, name on the paper
        with Xf(c, 540, 690 + 30 * (1 - k), 1, -3, clamp(k * 1.5)):
            memo_note(c, -210, -210, 420, 420, note_fill(PEACH))
            if draw_icon:
                with Xf(c, 0, 10, 0.9 if draw_icon is brand_logo else 0.6): draw_icon(c)
            washi(c, -130, -205, 170, -18, a=clamp(prog(lt, 0.2, 0.3) * 1.5)); washi(c, 135, -205, 170, 16, a=clamp(prog(lt, 0.3, 0.3) * 1.5))
        if badge:
            with Xf(c, 540, 1000, eback(prog(lt, 0.25, 0.4), 1.6), 2):
                sz = fit(badge, 52, 600); bw = font(sz).measureText(badge) + 110
                memo_note(c, -bw / 2, -54, bw, 100, note_fill(SAGE)); washi(c, 0, -54, 110, 4, h=34)
                text(c, badge, 0, 16, sz, INK, bold=1.5)
        with Xf(c, 540, 1160 + (1 - kt2) * 30, 1, 0, kt2):
            text(c, show, 0, 0, fit(show, 100, 940), FG, bold=2.5)
            if line: text(c, line, 0, 76, fit(line, 44, 900), FG, a=0.7)
        with Xf(c, 540, 1380, lerp(0.85, 1, eback(prog(lt, 0.6, 0.4))), 0, eo(prog(lt, 0.6, 0.3))): _cta(c, cta)
        if sub:
            with Xf(c, 540, 1535, 1, 0, eo(prog(lt, 0.9, 0.4))): text(c, sub, 0, 0, fit(sub, 42, 900), FG, a=0.7)
    else:                                    # card: everything on one profile-style card
        with Xf(c, 540, 985, lerp(0.85, 1, k), 0, clamp(k * 1.5)):
            shadow(c, -390, -470, 780, 880, 48, 0.16)
            rrect(c, -390, -470, 780, 880, 48, P(WHITE, 0.97)); rrect(c, -390, -470, 780, 880, 48, P(INK, stroke=5))
            c.drawCircle(0, -255, 165, P(SUN, 0.45))
            if draw_icon:
                with Xf(c, 0, -255, 0.6): draw_icon(c)
            if badge:
                with Xf(c, 250, -410, eback(prog(lt, 0.2, 0.45), 1.8), 8):
                    bw = font(64).measureText(badge) + 44
                    rrect(c, -bw / 2, -50, bw, 80, 40, P(ACC)); text(c, badge, 0, 12, fit(badge, 52, 240), WHITE, bold=2)
            with Xf(c, 0, 30 + (1 - kt2) * 30, 1, 0, kt2):
                text(c, show, 0, 0, fit(show, 92, 700), INK, bold=2.5)
                if line: text(c, line, 0, 72, fit(line, 44 if is_ep else 40, 700), INK, a=0.75)
            with Xf(c, 0, 262, eback(prog(lt, 0.6, 0.45), 2.0)): _cta(c, cta, width=520)
        if sub:
            with Xf(c, 540, 1475, 1, 0, eo(prog(lt, 0.9, 0.4))): text(c, sub, 0, 0, fit(sub, 42, 900), FG, a=0.75)

# ---------------- long-form pieces (YouTube 16:9; they also work on 9:16) ----------------
_PUNCT = "，。、？！；：,.?!;:…"

def auto_subs(words_json, keeps, fix=None, gap=0.35, max_chars=None, who="r"):
    """First subtitles for a long video, straight from words.py's words.json: only words inside KEEPS, a new line at
    every pause over `gap` s, at punctuation, at every cut that removed something, and before a line passes max_chars
    (default SUB_MAX). fix: {"聽錯的字": "正確的字", ...} applied to every line (Whisper's mistakes, names).
    Returns [(text, SOURCE second, who)] for Reel(...). Read the result (python clip.py subs prints it) and correct
    it like any subtitle: keywords in 【】 and punch lines ('!') are added by hand where they matter."""
    words = json.load(open(words_json, encoding="utf-8"))
    max_chars = max_chars or SUB_MAX
    def keep_of(w):
        for i, (a, b) in enumerate(keeps):
            if w["t0"] >= a - 0.05 and w["t1"] <= b + 0.05: return i
        return None
    out, cur, t0, last_end, last_k = [], "", None, None, None
    def flush():
        nonlocal cur, t0
        txt = cur.strip(_PUNCT + " ")
        for a, b in (fix or {}).items(): txt = txt.replace(a, b)
        if txt: out.append((txt, t0, who))
        cur, t0 = "", None
    for w in words:
        k = keep_of(w)
        if k is None: continue
        piece = w["w"].strip()
        if not piece: continue
        cut = last_k is not None and k != last_k and keeps[k][0] - keeps[last_k][1] > 0.5
        pause = last_end is not None and w["t0"] - last_end > gap
        if cur and (cut or pause or len(_plain(cur + piece).strip(_PUNCT)) > max_chars): flush()
        if t0 is None: t0 = round(w["t0"], 2)
        cur += piece; last_end, last_k = w["t1"], k
        if piece[-1] in _PUNCT: flush()
    flush()
    return out
def chapter_card(c, t, lt, title, num=None, bg=None, corner=False, hold=4.5):
    """A chapter opener. title: the chapter's name (≤ 16 characters reads best); num: 1, 2, 3 … shown as 「第 N 章」
    (a string is shown as it is, e.g. "Part 2"; None = no label).
    corner=False: a full card (about 2–3 s as its own scene) over the paper background, or over bg(c) — e.g.
      lambda c: R.face(c, t) — with a light wash so the speaker stays visible behind it.
    corner=True: a small label in the lower-left corner, drawn ON TOP of the scene (call it after R.face(...)),
      shown for `hold` seconds from lt = 0 — the chapter changes without stopping the talk."""
    label = (f"第 {num} 章" if isinstance(num, int) else str(num)) if num is not None else None
    if corner:
        a = clamp(prog(lt, 0, 0.35) * 1.2) * (1 - prog(lt, hold - 0.4, 0.4))
        if a <= 0: return
        s = f"{label}｜{title}" if label else title
        sz = fit(s, 34 if not PORTRAIT else 40, W * 0.5); w = font(sz).measureText(s)
        x0, y0 = (56, H - 200) if not PORTRAIT else (70, SAFE_TOP + 120)
        with Xf(c, x0 + (1 - eo(prog(lt, 0, 0.35))) * -30, y0, 1, 0, a):
            rrect(c, 0, -sz * 0.95, w + 56, sz * 1.6, 12, P(WHITE, 0.9))
            c.drawRect(skia.Rect.MakeXYWH(0, -sz * 0.95, 8, sz * 1.6), P(ACC))
            text(c, s, 32, sz * 0.12, sz, INK, align="l", bold=1)
        return
    if bg: bg(c); c.drawRect(skia.Rect.MakeXYWH(0, 0, W, H), P(BG, 0.72))
    else: paper_bg(c, t); deco(c, t)
    k = eback(prog(lt, 0.0, 0.45), 1.4); ka = clamp(prog(lt, 0, 0.3) * 1.5)
    big = 104 if not PORTRAIT else 96
    with Xf(c, W / 2, H / 2 - (0 if not PORTRAIT else 120), lerp(0.9, 1, k), 0, ka):
        if label:
            kk = eo(prog(lt, 0.0, 0.4))
            lw = text_spaced(c, label, 0, -big * 0.95, fit(label, 40, 600), ACC, sp=0.2, bold=1)
            rw = 70 * kk
            for d in (-1, 1): c.drawLine(d * (lw / 2 + 24), -big * 0.95 - 12, d * (lw / 2 + 24 + rw), -big * 0.95 - 12, P(ACC, 0.7, stroke=3, raw=True))
        sz = fit(_plain(title), big, W * 0.82)
        rich_line(c, title, 0, sz * 0.36, sz, base=FG, acc=ACC, hi=False, bold=2.5)
        uw = font(sz).measureText(_plain(title)) * eo(prog(lt, 0.35, 0.45))
        rrect(c, -uw / 2, sz * 0.36 + 34, uw, 10, 5, P(SUN))

def podcast_bg(c, t, chapter=None, R=None, name=None):
    """Base picture for an audio-only recording (podcast) on a long video: the channel's background, a round badge
    (the channel logo, or a microphone) that breathes with the voice, the current chapter title, and a row of level
    bars. R: the Reel (for R.level(t) and, when chapter is None, R.chapter_at(t)); name: line under the badge
    (default: the channel name). Put illustrations / cards on top of it as usual."""
    paper_bg(c, t); deco(c, t, 0.7)
    lv = R.level(t) if R else 0.0
    if chapter is None and R: chapter = R.chapter_at(t)
    name = name or BRAND["name"]
    cx, cy, rr = (W * 0.27, H * 0.44, 190) if not PORTRAIT else (W / 2, 720, 210)
    for i in range(2):
        ph = (t * 0.45 + i / 2) % 1
        c.drawCircle(cx, cy, rr + 20 + ph * 90 + lv * 30, P(ACC, (1 - ph) * 0.35, stroke=4, raw=True))
    with Xf(c, cx, cy, 1 + 0.035 * lv):
        shadow(c, -rr, -rr, 2 * rr, 2 * rr, rr, 0.16)
        c.drawCircle(0, 0, rr, P(WHITE)); c.drawCircle(0, 0, rr, P(INK, stroke=6))
        if os.path.exists(LOGO_PATH): brand_logo(c, rr * 1.4)
        else:
            with Xf(c, 0, -10, 0.62): mic(c)
    text(c, name, cx, cy + rr + 74, fit(name, 44, 520), FG, bold=1.5)
    tx, tw = (W * 0.52, W * 0.42) if not PORTRAIT else (W / 2, W * 0.84)
    ty = H * 0.40 if not PORTRAIT else 1120
    if chapter:
        sz = fit(_plain(chapter), 72, tw)
        if not PORTRAIT:
            text(c, "正在聊", tx, ty - sz - 30, 32, ACC, align="l", bold=1)
            rich_line(c, chapter, tx + font(sz).measureText(_plain(chapter)) / 2, ty, sz, base=FG, hi=False, bold=2)
        else:
            rich_line(c, chapter, tx, ty, sz, base=FG, hi=False, bold=2)
    n, bw_, gap = 32, 14, 10
    x0 = tx if not PORTRAIT else W / 2 - n * (bw_ + gap) / 2
    by = ty + 110
    for i in range(n):
        v = R.level(t - (n - 1 - i) * 0.05) if R else 0.0
        h = 8 + 120 * v * (0.75 + 0.25 * math.sin(i * 1.7))
        rrect(c, x0 + i * (bw_ + gap), by - h / 2, bw_, h, bw_ / 2, P(ACC if i % 3 else SUN, 0.85))

# ---------------- the reel ----------------
class Reel:
    """scenes: [(name, out_start_sec, fn(c, t, lt, dur))], first must start at 0 (the title card, or the opening
            scene when the 剪法 has no title card), last = end card (when layout.end_card is true).
    subs:   [(text, SOURCE second, who)]  — converted with timeline.o().
    trans:  {scene_name: 'circle' | 'slide' | 'zoom' | 'fade' | 'push' | 'cut' | fn}  transition INTO that scene.
            fade = cross-dissolve, push = the new scene pushes the old one up. fn(c, k, prev, cur): your own,
            k 0..1 eased, prev() / cur() draw the outgoing / incoming scene.
    subtitle: optional fn(c, t, text, t0, who) drawn instead of draw_subtitle (free style: your own subtitle look;
            keep it inside 250..1670 px and readable).
    design: one line on this clip's own design (free style: background, subtitle look, opening, transitions), kept in
            the channel's design_history.json so the next clip can do something else.
    look / layout / texture: force the illustration look (LOOKS) / background composition (0..7) / background texture
            (TEXTURES, or "none") instead of the automatic one
            (brand.json style.vary false turns the automatic variation off for a channel).
    tag=False hides the top label (as does brand.json layout.top_tag false).
    source_video: the speaker's own recording (same file words.py read, so its clock = SOURCE seconds) for R.face().
    rotate: force the source footage rotation if the file's tag is wrong (see VideoSource).
    chapters: [(title, SOURCE second), ...] for a long video: `python clip.py srt` writes their OUTPUT times to
            <out>_章節.txt (the YouTube description format), and R.chapter_at(t) / podcast_bg() show the current one."""
    TR = {"bouncy": 0.32, "snappy": 0.24, "gentle": 0.45}[STYLE["motion"]]

    def __init__(s, clipdir, out_mp4, timeline, subs, scenes, trans, tag=None, hide_tag=("title", "end"),
                 source_video=None, rotate=None, subtitle=None, chapters=None, design=None, look=None, layout=None,
                 texture="auto"):
        s.dir, s.out, s.tl, s.trans, s.hide_tag = clipdir, out_mp4, timeline, trans, hide_tag
        s.design = design
        s._history(look, layout, texture)
        s.show_tag = tag is not False and LAYOUT["top_tag"]
        s.tag = (tag if isinstance(tag, str) else None) or BRAND["tag"] or BRAND["name"]
        s.draw_sub = subtitle or (draw_subtitle if PORTRAIT else draw_subtitle_lower)
        s.src_video, s.rotate, s._cutter = source_video, rotate, None
        s.scenes = scenes
        s.start = {n: st for n, st, _ in scenes}
        s.subs = [(txt, timeline.o(src), who) for txt, src, who in subs]
        s.subs_src = list(subs)
        for txt, _, _ in subs:
            for line in txt.lstrip("!").split("|"):
                n = len(line.replace("【", "").replace("】", ""))
                assert n <= SUB_MAX, f"subtitle line over {SUB_MAX} chars ({n}): {line}"
        assert scenes[0][1] == 0.0
        # per-frame lookups by bisection when the lists are in time order (they always are in practice)
        s._scene_t = [st for _, st, _ in scenes]
        s._scene_sorted = s._scene_t == sorted(s._scene_t)
        s._sub_t = [t0 - 0.03 for _, t0, _ in s.subs]
        s._sub_sorted = s._sub_t == sorted(s._sub_t)
        s.chapters = sorted((timeline.o(src), title) for title, src in (chapters or []))
        s._level = None
        s.reported = s.check_glyphs(subs + [(title, src, "r") for title, src in (chapters or [])])

    def _history(s, look, layout, texture="auto"):
        """choose this clip's look / composition (the same one on every run of this clip folder), record it with the
        props and transitions the script uses in the channel's design_history.json, and warn about recent props"""
        try:
            import importlib.util, time
            spec = importlib.util.spec_from_file_location("reels_design_history", os.path.join(HERE, "design_history.py"))
            DH = importlib.util.module_from_spec(spec); spec.loader.exec_module(DH)
        except Exception as e:
            print(f"[reels_lib] design history unavailable ({e!r})"); return
        key = os.path.abspath(s.dir)
        clips = DH.load(BRAND_DIR); mine = DH.entry_for(clips, key) or {}; recent = DH.recent(clips, key)
        vary = (BRAND.get("style") or {}).get("vary", True) is not False
        if look not in LOOKS:
            look = mine.get("look") if mine.get("look") in LOOKS else (
                DH.pick(list(LOOKS), [e.get("look") for e in recent], key) if vary else "ink")
        if not (isinstance(layout, int) and 0 <= layout < 8):
            layout = mine.get("layout") if isinstance(mine.get("layout"), int) and 0 <= mine["layout"] < 8 else (
                DH.pick(list(range(8)), [e.get("layout") for e in recent], key) if vary else 0)
        pool = TEXTURE_POOL.get(STYLE["background"], [None]) if vary and not FREE else [None]
        if texture in TEXTURES or texture in (None, "none"):
            texture = texture if texture in TEXTURES else None
        elif "texture" in mine and (mine["texture"] in pool):
            texture = mine["texture"]
        else:
            texture = DH.pick(pool, [e.get("texture") for e in recent], key)
        VARY.update(look=look, layout=layout, texture=texture)
        used, moves = s._script_props(), s._script_props("moves")
        kinds = sorted({("自訂" if callable(k) else k) for k in s.trans.values() if k != "cut"})
        entry = dict(mine, key=key, out=os.path.basename(s.out), look=look, layout=layout, texture=texture, props=used, moves=moves, trans=kinds,
                     preset=(BRAND.get("style") or {}).get("preset") or "", date=mine.get("date") or time.strftime("%Y-%m-%d"))
        if s.design: entry["design"] = s.design
        try: DH.save_entry(BRAND_DIR, entry)
        except OSError as e: print(f"[reels_lib] could not write design_history.json ({e!r})")
        print(f"[reels_lib] 這支的變化：插圖 {DH.LOOK_NAMES.get(look, look)}｜背景構圖 {layout}"
              + (f"｜質感 {DH.TEXTURE_NAMES.get(texture, texture)}" if texture else "")
              + ("" if vary else "（風格設定 vary=false，不自動變化）"))
        again = [p for p in used if any(p in (e.get("props") or []) for e in recent)]
        if again:
            zh = DH.prop_names()
            print("⚠ 這些道具最近 5 支用過，換別的會比較不膩：" + "、".join(f"{p}（{zh[p]}）" if p in zh else p for p in again)
                  + f"\n  （python \"{os.path.join(HERE, 'design_history.py')}\" <素材資料夾> 看最近用過什麼）")
        last = recent[-1].get("moves") or [] if recent else []
        if any(m in last for m in moves):
            print("⚠ 上一支剛用過這些招式，能換就換：" + "、".join(DH.MOVE_NAMES.get(m, m) for m in moves if m in last))
        if FREE and not s.design:
            print("⚠ 自由設計：在 Reel(..., design=\"一句話說這支的設計\") 記下這支的設計，下一支才會避開")

    def _script_props(s, module="props"):
        """props.py (or moves.py) functions the clip script calls (props.<name>), in order of first use"""
        script = getattr(sys.modules.get("__main__"), "__file__", None)
        if not (script and script.endswith(".py") and os.path.exists(script)): return []
        import ast
        names = []
        try: tree = ast.parse(open(script, encoding="utf-8").read())
        except SyntaxError: return []
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == module \
                    and not node.attr.startswith("_"):
                names.append((node.lineno, node.attr))
        out = []
        for _, n in sorted(names):
            if n not in out: out.append(n)
        return out

    def chapter_label(s, c, t, hold=4.5):
        """the small corner label of the chapter that started in the last `hold` seconds (draw it last in a scene)"""
        i = bisect.bisect_right([o for o, _ in s.chapters], t + 1e-6) - 1
        if i < 0: return
        o, title = s.chapters[i]
        if t - o < hold: chapter_card(c, t, t - o, title, num=i + 1, corner=True, hold=hold)

    def chapter_at(s, t):
        """title of the chapter playing at output second t (None before the first one)"""
        i = bisect.bisect_right([o for o, _ in s.chapters], t + 1e-6)
        return s.chapters[i - 1][1] if i else None

    def level(s, t):
        """voice level 0..1 at output second t, from clip_audio.wav (made by `python clip.py audio`; 0 without it)"""
        if s._level is None:
            p = os.path.join(s.dir, "clip_audio.wav"); lv = []
            if os.path.exists(p):
                sr = sf.info(p).samplerate
                for b in sf.blocks(p, blocksize=sr // FPS, dtype="float32", always_2d=True):
                    lv.append(float(np.sqrt(np.mean(b ** 2))))
            lv = np.array(lv or [0.0], np.float32)
            ref = float(np.percentile(lv, 95)) or 1.0
            s._level = np.clip(lv / ref, 0, 1)
        i = int(t * FPS)
        return float(s._level[i]) if 0 <= i < len(s._level) else 0.0

    def check_glyphs(s, subs):
        """Warn before anything is rendered about characters the brand font lacks: in the subtitles, the brand
        texts, and every string literal of the clip script (title rows, stamps, labels ...). Returns the chars."""
        found = {}
        def add(where, txt):
            if isinstance(txt, str):
                for ch in missing_glyphs(txt.lstrip("!")): found.setdefault(ch, []).append(f"{where}「{txt[:20]}」")
        for txt, src, _ in subs: add(f"字幕 {src:.1f}s", txt)
        e = BRAND["end_card"]
        for k, v in (("頂部標籤", s.tag), ("頻道名稱", BRAND["name"]), ("結尾按鈕", e["cta"]), ("結尾小字", e["sub"]),
                     ("結尾貼紙", e["badge"]), ("講者標籤", BRAND["speaker_label"])):
            add(k, v)
        script = getattr(sys.modules.get("__main__"), "__file__", None)
        if script and script.endswith(".py") and os.path.exists(script):
            import ast
            for node in ast.walk(ast.parse(open(script, encoding="utf-8").read())):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and not node.value.isascii():
                    add(f"{os.path.basename(script)} 第 {node.lineno} 行", node.value)
        glyph_warning(found, "字型缺字")
        return set(found)

    def report_missing(s):
        """after sheet / render: characters that were actually drawn but missing (e.g. text built at runtime)"""
        glyph_warning({ch: [f"畫面文字「{txt[:20]}」"] for ch, txt in MISSING.items() if ch not in s.reported},
                      "畫面上實際出現的缺字")

    def L(s, scene, src):
        """local time inside `scene` of a SOURCE-second moment (sync animation beats to words)"""
        return s.tl.o(src) - s.start[scene]

    def face(s, c, t, rect=(0, 0, W, H), focus=(0.5, 0.4), zoom=1.0, punch=1.0, radius=0, card=False,
             grade=None, alpha=1.0):
        """Draw the speaker's own footage at output second t, frame-locked to the audio edit (every cut in
        KEEPS is a jump cut in the picture too).
        focus: where the face is in the source frame (0..1) — keeps it in view when a landscape shot is cropped
        to 9:16.  punch: zoom used on every other KEEPS range (e.g. 1.12) so jump cuts read as deliberate
        punch-ins instead of glitches; 1.0 = off.  rect / radius / card: picture-in-picture, e.g.
        R.face(c, t, rect=(140, 420, 800, 820), radius=30, card=True) beside an illustration."""
        assert s.src_video, "Reel(..., source_video=<recording>) is needed for face scenes"
        img = video(s.src_video, loop=False, rotate=s.rotate).frame_at(s.tl.src(t))
        z = zoom * (punch if s.tl.keep_index(t) % 2 else 1.0)
        draw_media(c, img, rect=rect, radius=radius, zoom=(z, z), pan=((0, 0), (0, 0)), grade=grade, alpha=alpha,
                   card=card, focus=focus)

    def cutout(s, c, t, rect=(0, 0, W, H), focus=(0.5, 0.4), zoom=1.0, punch=1.0, alpha=1.0):
        """The speaker without the background (matte.py, on this computer), placed exactly like R.face() with the same
        rect / focus / zoom / punch: draw something in between and it sits BEHIND the speaker. About 0.3-1 s per frame,
        so keep these scenes short. First use downloads a 25.9 MB model."""
        assert s.src_video, "Reel(..., source_video=<recording>) is needed for cut-outs"
        import matte
        if s._cutter is None: s._cutter = matte.Cutter()
        img = s._cutter.cut(video(s.src_video, loop=False, rotate=s.rotate).frame_at(s.tl.src(t)), s.tl.src(t))
        z = zoom * (punch if s.tl.keep_index(t) % 2 else 1.0)
        draw_media(c, img, rect=rect, zoom=(z, z), pan=((0, 0), (0, 0)), alpha=alpha, focus=focus)

    def _draw(s, c, i, t):
        n, st, fn = s.scenes[i]
        e = s.scenes[i + 1][1] if i + 1 < len(s.scenes) else s.tl.TOTAL
        fn(c, t, t - st, e - st)

    def frame(s, c, t):
        if s._scene_sorted: i = bisect.bisect_right(s._scene_t, t) - 1
        else: i = max(j for j, (_, st, _) in enumerate(s.scenes) if t >= st)
        n, st, _ = s.scenes[i]
        lt = t - st; kind = s.trans.get(n, "cut")
        if i > 0 and lt < s.TR and kind != "cut":
            k = eio(lt / s.TR)
            if callable(kind):
                kind(c, k, lambda: s._draw(c, i - 1, t), lambda: s._draw(c, i, t))
            elif kind == "fade":
                s._draw(c, i - 1, t)
                c.saveLayerAlpha(skia.Rect.MakeWH(W, H), int(255 * k)); s._draw(c, i, t); c.restore()
            elif kind == "push":   # vertical: the new scene comes up from below
                with Xf(c, 0, -H * k):
                    c.clipRect(skia.Rect.MakeXYWH(0, 0, W, H)); s._draw(c, i - 1, t)
                with Xf(c, 0, H * (1 - k)):
                    c.clipRect(skia.Rect.MakeXYWH(0, 0, W, H)); s._draw(c, i, t)
            elif kind == "slide":   # clip each half: drawColor/drawPaint backgrounds ignore translate
                with Xf(c, -W * k, 0):
                    c.clipRect(skia.Rect.MakeXYWH(0, 0, W, H)); s._draw(c, i - 1, t)
                with Xf(c, W * (1 - k), 0):
                    c.clipRect(skia.Rect.MakeXYWH(0, 0, W, H)); s._draw(c, i, t)
            elif kind == "zoom":
                s._draw(c, i - 1, t)
                with Xf(c, W / 2, H / 2, lerp(1.25, 1, k), 0, k):
                    c.translate(-W / 2, -H / 2); s._draw(c, i, t)
            else:
                s._draw(c, i - 1, t)
                cy, rmax = (900, 1300) if PORTRAIT else (H / 2, 1120)
                c.save(); pth = skia.Path(); pth.addCircle(W / 2, cy, rmax * k); c.clipPath(pth, skia.ClipOp.kIntersect, True)
                s._draw(c, i, t); c.restore()
        else:
            s._draw(c, i, t)
        if s.show_tag and n not in s.hide_tag: top_tag(c, t, s.tag)
        if t < s.tl.END_START:
            cur = None
            if s._sub_sorted:
                j = bisect.bisect_right(s._sub_t, t)
                if j: cur = s.subs[j - 1]
            else:
                for txt, t0, who in s.subs:
                    if t >= t0 - 0.03: cur = (txt, t0, who)
            if cur: s.draw_sub(c, t, cur[0], cur[1], cur[2])

    def snapshot(s, t, path):
        surf = skia.Surface(W, H)
        with surf as c:
            c.clear(hx(BG)); s.frame(c, t)
        surf.makeImageSnapshot().save(path, skia.kPNG)

    def sheet(s, at=0.7, per_row=7):
        from PIL import Image
        for f in glob.glob(os.path.join(s.dir, "sheetframe_*.png")): os.remove(f)
        paths = []
        for i, (n, st, _) in enumerate(s.scenes):
            e = s.scenes[i + 1][1] if i + 1 < len(s.scenes) else s.tl.TOTAL
            t = st + (e - st) * at; p = os.path.join(s.dir, f"sheetframe_{i:02d}_{n}.png")
            s.snapshot(t, p); paths.append(p); print(f"{n:12s} start {st:6.2f}s  dur {e - st:5.2f}s  frame@{t:.2f}")
        tw, th = (300, 533) if PORTRAIT else (480, 270)
        if not PORTRAIT: per_row = 4
        ims = [Image.open(p).resize((tw, th)) for p in paths]
        for k in range(0, len(ims), per_row):
            row = ims[k:k + per_row]; sh = Image.new("RGB", (tw * len(row), th), "white")
            for i, im in enumerate(row): sh.paste(im, (tw * i, 0))
            out = os.path.join(s.dir, f"sheet_{k // per_row}.png"); sh.save(out); print("sheet ->", out)
        s.report_missing()

    def render(s):
        if getattr(s.tl, "SILENT", False): silent_audio(s.tl, os.path.join(s.dir, "clip_audio.wav"))
        audio, sr = sf.read(os.path.join(s.dir, "clip_audio.wav"), dtype="float32")
        surf = skia.Surface(W, H)
        cont = av.open(s.out, "w")
        vs = cont.add_stream("libx264", rate=FPS); vs.width, vs.height, vs.pix_fmt = W, H, "yuv420p"
        vs.options = {"crf": "18", "preset": "medium", "profile": "high"}
        as_ = cont.add_stream("aac", rate=sr); as_.layout = "stereo"; as_.bit_rate = 192000
        n = int(round(s.tl.TOTAL * FPS))
        for fi in range(n):
            with surf as c:
                c.clear(hx(BG)); s.frame(c, fi / FPS)
            vf = av.VideoFrame.from_ndarray(surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType), format="rgba")
            for pk in vs.encode(vf): cont.mux(pk)
            if fi % 150 == 0: print(f"frame {fi}/{n}", flush=True)
        for pk in vs.encode(): cont.mux(pk)
        pcm = np.ascontiguousarray(audio.T)
        for i in range(0, pcm.shape[1], 1024):
            af = av.AudioFrame.from_ndarray(np.ascontiguousarray(pcm[:, i:i + 1024]), format="fltp", layout="stereo")
            af.sample_rate = sr; af.pts = i
            for pk in as_.encode(af): cont.mux(pk)
        for pk in as_.encode(): cont.mux(pk)
        cont.close()
        s.verify()
        s.report_missing()
        s.tidy()

    # ---- long videos: render in several processes, then join (python clip.py render --parts N) ----
    def _bounds(s, n):
        total = int(round(s.tl.TOTAL * FPS))
        return [int(round(total * k / n)) for k in range(n + 1)]

    def _render_part(s, i, n, path):
        """frames of piece i of n -> a video-only MP4. No B-frames, so the pieces join without timestamp trouble."""
        b = s._bounds(n); f0, f1 = b[i], b[i + 1]
        surf = skia.Surface(W, H)
        cont = av.open(path, "w")
        vs = cont.add_stream("libx264", rate=FPS); vs.width, vs.height, vs.pix_fmt = W, H, "yuv420p"
        vs.options = {"crf": "18", "preset": "medium", "profile": "high", "bf": "0"}
        for fi in range(f0, f1):
            with surf as c:
                c.clear(hx(BG)); s.frame(c, fi / FPS)
            vf = av.VideoFrame.from_ndarray(surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType), format="rgba")
            vf.pts = fi - f0
            for pk in vs.encode(vf): cont.mux(pk)
            if (fi - f0) % 300 == 0: print(f"[part {i + 1}/{n}] frame {fi - f0}/{f1 - f0}", flush=True)
        for pk in vs.encode(): cont.mux(pk)
        cont.close()
        s.report_missing()

    def render_parts(s, n=None):
        import subprocess, shutil, time
        n = n or max(1, (os.cpu_count() or 2) // 2)
        b = s._bounds(n)
        n = max(1, min(n, b[-1] // (FPS * 5)))          # no piece shorter than 5 s
        if n == 1: return s.render()
        b = s._bounds(n)
        if getattr(s.tl, "SILENT", False): silent_audio(s.tl, os.path.join(s.dir, "clip_audio.wav"))
        wav = os.path.join(s.dir, "clip_audio.wav")
        assert os.path.exists(wav), "run `python clip.py audio` first"
        tmp = os.path.join(s.dir, "_parts"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        script = os.path.abspath(sys.argv[0]); t_start = time.time()
        print(f"rendering {b[-1]} frames in {n} pieces at once", flush=True)
        procs = [subprocess.Popen([sys.executable, script, "render-part", str(i), str(n), os.path.join(tmp, f"part_{i:02d}.mp4")],
                                  cwd=os.getcwd()) for i in range(n)]
        codes = [p.wait() for p in procs]
        if any(codes): sys.exit(f"a piece failed (exit codes {codes}); the pieces are in {tmp}")
        print(f"pieces done in {(time.time() - t_start) / 60:.1f} min, joining", flush=True)
        audio, sr = sf.read(wav, dtype="float32")
        parts = [os.path.join(tmp, f"part_{i:02d}.mp4") for i in range(n)]
        out = av.open(s.out, "w")
        with av.open(parts[0]) as first:          # every stream has to exist before the first packet is written
            vs = out.add_stream_from_template(first.streams.video[0])
        as_ = out.add_stream("aac", rate=sr); as_.layout = "stereo"; as_.bit_rate = 192000
        for i, p in enumerate(parts):              # copy the pieces' packets, each shifted to where its frames start
            with av.open(p) as src:
                ist = src.streams.video[0]; off = int(round(b[i] / FPS / ist.time_base))
                for pk in src.demux(ist):
                    if pk.size == 0 or pk.pts is None: continue
                    pk.pts += off; pk.dts = (pk.dts if pk.dts is not None else pk.pts - off) + off
                    pk.stream = vs; out.mux(pk)
        pcm = np.ascontiguousarray(audio.T)
        for i in range(0, pcm.shape[1], 1024):
            af = av.AudioFrame.from_ndarray(np.ascontiguousarray(pcm[:, i:i + 1024]), format="fltp", layout="stereo")
            af.sample_rate = sr; af.pts = i
            for pk in as_.encode(af): out.mux(pk)
        for pk in as_.encode(): out.mux(pk)
        out.close()
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"render took {(time.time() - t_start) / 60:.1f} min")
        s.verify()
        s.tidy()

    # ---- YouTube: subtitle file + chapter list (python clip.py srt) ----
    def srt(s):
        base = os.path.splitext(s.out)[0]
        def stamp(x):
            ms = int(round(max(0.0, x) * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); sec, ms = divmod(ms, 1000)
            return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"
        subs = sorted(s.subs, key=lambda x: x[1]); rows = []
        for j, (txt, t0, who) in enumerate(subs):
            if t0 >= s.tl.END_START: continue
            body = _plain(txt.lstrip("!")).replace("|", "\n")
            nxt = subs[j + 1][1] if j + 1 < len(subs) else s.tl.END_START
            # a line stays until the next one, but not on through a long stretch with no words (cap ~ reading time + 2 s)
            end = min(nxt, s.tl.END_START, t0 + 2.0 + len(body) / 4.0)
            if end - t0 < 0.3: end = t0 + 0.3
            rows.append(f"{len(rows) + 1}\n{stamp(t0)} --> {stamp(end)}\n{body}\n")
        open(base + ".srt", "w", encoding="utf-8").write("\n".join(rows))
        print(f"{len(rows)} subtitles -> {base}.srt")
        if not s.chapters:
            print("no chapters (Reel(..., chapters=[(title, source second), ...])): no 章節.txt"); return
        def hms(x):
            x = int(x); h, r = divmod(x, 3600); m, sec = divmod(r, 60)
            return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"
        ch = [(o, t) for o, t in s.chapters if o < s.tl.END_START]
        # YouTube needs the first chapter at 0:00: a first chapter in the opening seconds moves there, else 「開場」 is added
        if ch and ch[0][0] < 15: ch[0] = (0.0, ch[0][1])
        elif ch: ch.insert(0, (0.0, "開場"))
        lines = [f"{hms(o)} {t}" for o, t in ch]
        open(base + "_章節.txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")
        print("\n".join(lines)); print(f"-> {base}_章節.txt")
        short = [t for (o, t), (o2, _) in zip(ch, ch[1:] + [(s.tl.END_START, None)]) if o2 - o < 10]
        if len(ch) < 3: print("⚠ YouTube 至少要 3 個章節才會顯示章節列")
        if short: print("⚠ YouTube 每個章節至少要 10 秒，這些太短：" + "、".join(short))

    def tidy(s):
        """after a render: drop the check images (sheet, preview, stock search previews); `sheet` / `preview` remake them.
        clip.py, the audio and the stock files the clip uses stay, so the clip can still be changed and rendered again"""
        junk = [f for pat in ("sheetframe_*.png", "sheet_*.png", "preview_*.png", os.path.join("assets", "_previews", "*"))
                for f in glob.glob(os.path.join(s.dir, pat)) if os.path.isfile(f)]
        size = sum(os.path.getsize(f) for f in junk)
        for f in junk: os.remove(f)
        if junk: print(f"tidy: removed {len(junk)} check images ({size / 1e6:.0f} MB)")

    def verify(s):
        c = av.open(s.out)
        for st in c.streams:
            print(st.type, st.codec_context.name, getattr(st.codec_context, "width", ""), getattr(st.codec_context, "height", ""),
                  round(float(st.duration * st.time_base), 2) if st.duration else None)
        print("frames", sum(1 for _ in c.decode(video=0)), "expected", int(round(s.tl.TOTAL * FPS)), "->", s.out)

    def cli(s):
        cmd = sys.argv[1] if len(sys.argv) > 1 else "sheet"
        if cmd == "audio" and getattr(s.tl, "SILENT", False): silent_audio(s.tl, os.path.join(s.dir, "clip_audio.wav"))
        elif cmd == "audio": build_audio(s.tl, os.path.join(s.dir, "seg.wav"), os.path.join(s.dir, "clip_audio.wav"))
        elif cmd == "sheet": s.sheet()
        elif cmd == "preview":
            for x in sys.argv[2:]: s.snapshot(float(x), os.path.join(s.dir, f"preview_{float(x):05.2f}.png"))
        elif cmd == "render" and "--parts" in sys.argv:
            k = sys.argv.index("--parts")
            s.render_parts(int(sys.argv[k + 1]) if len(sys.argv) > k + 1 and sys.argv[k + 1].isdigit() else None)
        elif cmd == "render": s.render()
        elif cmd == "render-part": s._render_part(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
        elif cmd == "srt": s.srt()
        elif cmd == "subs":                  # every subtitle: source second (what SUBS uses), output time, text
            for (txt, src, who), (_, t0, _) in zip(s.subs_src, s.subs): print(f"{src:9.2f}  @{t0:8.2f}  {who}  {txt}")
            print(f"{len(s.subs)} subtitles")
        elif cmd == "verify": s.verify()
        else: print(__doc__)
