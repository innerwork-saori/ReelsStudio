"""Clip script template (YouTube long video, 16:9 1920x1080) — the whole recording, only pauses / retakes removed.
Copy to <material folder>/_reels_work/youtube/clip.py and fill in the marked blocks. Two kinds of material:
  face     the speaker filmed themselves: their footage is the picture, jump cuts follow the edit (SRC_VIDEO = SRC)
  podcast  audio only: podcast_bg() (channel background, breathing badge, chapter title, level bars) is the picture
Either way a few inserts (illustration / stock B-roll / quote card / picture-in-picture) explain the abstract parts,
following the 剪輯計畫 (<name>_YouTube_剪輯計畫.md). STYLE.md §13 has the long-video rules.

  python "<studio>\\words.py" "<recording>" 0 end "<this folder>"   -> words.json, seg.wav, seg.json (chunked when long)
  python "<studio>\\auto_keeps.py" "<this folder>"                  -> keeps_draft.py: paste into KEEPS, delete retakes
  python clip.py subs     -> read every subtitle, fix Whisper's mistakes in FIX, add 【】 / '!' where they matter
  python clip.py audio    -> lists only the LOUD cut points (move those into a silence)
  python clip.py sheet    -> READ sheet_*.png
  python clip.py render --parts 4     (always in the background; the pieces render at the same time)
  python clip.py srt      -> <name>_YouTube.srt + <name>_YouTube_章節.txt
"""
import math, os, sys, random, json
os.environ["REELS_ASPECT"] = "16:9"                      # before reels_lib is imported: 1920x1080 canvas
sys.path.insert(0, os.path.join(os.path.expanduser("~"), ".claude", "reels-studio"))
from reels_lib import *            # noqa: F401,F403
import props   # the props in this template only show HOW to write a scene: pick your own, and avoid the ones
               # `python design_history.py <material folder>` lists

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, "..", "..", "RECORDING.mp4"))    # <- the same file given to words.py
SRC_VIDEO = SRC                    # <- None for an audio-only recording (podcast mode)
OUT = os.path.join(HERE, "..", "..", "RECORDING_YouTube.mp4")
SEG_T0 = json.load(open(os.path.join(HERE, "seg.json"), encoding="utf-8"))["seg_t0"]

# ---- 1. edit: paste keeps_draft.py, then delete the retakes (⟲), false starts and side talk the 剪輯計畫 lists.
#         Whole sentences only: a cut inside a sentence is a visible jump in the picture. ----
KEEPS = [
    (2.10, 61.80),
    (62.40, 181.30),
]
TL = Timeline(KEEPS, SEG_T0, end_card=6.0 if LAYOUT["end_card"] else 0.0)   # YouTube end screens need >= 5 s
o = TL.o

# ---- 2. chapters (from the 剪輯計畫): (title, SOURCE second where it starts). The first may start at the opening. ----
CHAPTERS = [
    ("為什麼我們總在等準備好", 2.10),
    ("準備好其實是一種感覺", 62.40),
    ("今天就能做的第一步", 120.00),
]

# ---- 3. subtitles: made from words.json (only what is kept), one line each, ≤ SUB_MAX characters.
#         FIX corrects what Whisper misheard; MANUAL replaces / adds whole lines (same source second = replaces). ----
FIX = {"準被": "準備"}
MANUAL = [
    # ("!【先開始】再準備", 140.20, "r"),
]
SUBS = auto_subs(os.path.join(HERE, "words.json"), KEEPS, fix=FIX)
SUBS = sorted({round(t, 2): (txt, t, who) for txt, t, who in SUBS + MANUAL}.values(), key=lambda x: x[1])

# ---- 4. scenes ----
FOCUS = (0.5, 0.42)     # where the face sits in the source frame
PUNCH = 1.08            # every other KEEPS range a little closer, so jump cuts read as deliberate (8–20 s apart)

def base(c, t):                                            # the picture under everything: the speaker, or podcast_bg
    if SRC_VIDEO: R.face(c, t, focus=FOCUS, punch=PUNCH)
    else: podcast_bg(c, t, R=R)

def sc_title(c, t, lt, dur):                               # hook card (title from the 剪輯計畫): over the speaker, or on paper
    title_card(c, t, lt, ["你是不是也", "一直在【等準備好】？"], "別等了", bg=(lambda c: base(c, t)) if SRC_VIDEO else None)

def sc_talk(c, t, lt, dur):                                # most of the video
    base(c, t)
    R.chapter_label(c, t)                                  # 「第 N 章｜…」 for a few seconds when a chapter starts

def sc_chapter(c, t, lt, dur):                             # podcast mode: a full chapter card (2.5 s) at each chapter
    chapter_card(c, t, lt, R.chapter_at(t + 0.5), num=[x for _, x in R.chapters].index(R.chapter_at(t + 0.5)) + 1)

def sc_broll(c, t, lt, dur):                               # an abstract idea -> full-screen illustration, voice goes on
    paper_bg(c, t); deco(c, t)
    with Xf(c, W / 2, H / 2 - 40, 1.2): props.sprout(c, t, prog(lt, 0, dur * 0.8))

def sc_pip(c, t, lt, dur):                                 # illustration beside the speaker
    paper_bg(c, t, SKY); deco(c, t, 0.6)
    with Xf(c, 560, 470, 1.0, -4): props.calendar(c, t, prog(lt, 0, dur) * 3, "30")
    if SRC_VIDEO: R.face(c, t, rect=(1000, 150, 760, 700), radius=24, card=True, focus=FOCUS)

def sc_end(c, t, lt, dur):
    end_card(c, t, lt)

# inserts: (SOURCE second, seconds on screen, scene fn, transition in) — from the 剪輯計畫's 畫面 column.
# The talk scene comes back after each one. 1–2 a minute is plenty for a long video.
INSERTS = [
    (30.0, 6.0, sc_broll, "circle"),
    (150.0, 8.0, sc_pip, "slide"),
]

def build_scenes():
    title = 4.0 if LAYOUT["title_card"] else 0.0
    marks = [(0.0, "title", sc_title, "cut")] if title else []
    marks.append((title, "talk", sc_talk, "fade" if title else "cut"))
    if not SRC_VIDEO:                                      # podcast: a full chapter card when each chapter starts
        for i, (_, src) in enumerate(CHAPTERS):
            at = o(src)
            if at > title + 1:
                marks += [(at, f"chapter{i}", sc_chapter, "fade"), (at + 2.5, f"talk_ch{i}", sc_talk, "fade")]
    for i, (src, secs, fn, tr) in enumerate(INSERTS):
        at = o(src)
        marks += [(at, f"{fn.__name__[3:]}{i}", fn, tr), (at + secs, f"talk_in{i}", sc_talk, "fade")]
    marks.sort(key=lambda m: m[0])
    scenes = [(n, st, fn) for st, n, fn, _ in marks]
    trans = {n: tr for _, n, _, tr in marks}
    if LAYOUT["end_card"]: scenes.append(("end", TL.END_START, sc_end)); trans["end"] = "fade"
    return scenes, trans

SCENES, TRANS = build_scenes()
R = Reel(HERE, os.path.abspath(OUT), TL, SUBS, SCENES, TRANS, source_video=SRC_VIDEO, chapters=CHAPTERS)

if __name__ == "__main__":
    R.cli()
