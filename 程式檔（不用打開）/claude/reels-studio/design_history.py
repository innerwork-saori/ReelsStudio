"""設計紀錄：每支 Reels 用了哪些道具、哪種插圖畫法和背景構圖、自己的設計方案，存在風格資料夾的
design_history.json。剪輯師在寫 clip.py 前先看，避開最近用過的；reels_lib 靠它替每支挑不一樣的變化。

  python design_history.py "<素材資料夾或 clipN 資料夾>"     最近幾支的紀錄＋這次建議避開的道具

reels_lib 會在 `clip.py render` 完成時自動寫一筆（同一個 clipN 資料夾重新算圖會更新那一筆，不會多一筆）。
Pure Python (no skia): reels_lib loads it by path; it also runs on its own.
"""
import json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = "design_history.json"
KEEP = 40          # entries kept per channel
RECENT = 5         # "recent" = the last 5 other clips of the channel

# the rotation pools reels_lib chooses from (kept here so the report can name them)
LOOK_NAMES = {"ink": "墨線平塗", "sketch": "手繪抖線", "tinted": "彩色描邊", "fine": "細線輕描"}
TEXTURE_NAMES = {"wash": "水彩暈染", "cutout": "剪紙拼貼", "halftone": "網點印刷", "pencil": "鉛筆紙紋"}
MOVE_NAMES = {"slam_words": "大字逐字砸下", "stack_cards": "卡片越疊越高", "callouts": "重點詞浮標", "compare": "前後對比加漲跌標",
              "same_word": "同字異材快切", "receipt": "收據列印", "word_wall": "情緒詞整面牆", "breakout": "破框而出"}   # moves.py
LAYOUT_COUNT = 8   # background compositions per background kind (0 = the original layout)


def brand_dir_for(path):
    """the channel folder for a material folder / clipN folder: REELS_BRAND, else _reels_studio.json "brand", else my-brand"""
    env = os.environ.get("REELS_BRAND")
    if env: return env
    d = os.path.abspath(path)
    if os.path.isfile(d): d = os.path.dirname(d)
    for _ in range(4):
        p = os.path.join(d, "_reels_studio.json")
        if os.path.exists(p):
            try: b = json.load(open(p, encoding="utf-8")).get("brand")
            except Exception: b = None
            if b:
                b = b if os.path.isabs(b) else os.path.join(HERE, b)
                if os.path.isdir(b): return b
            break
        if os.path.dirname(d) == d: break
        d = os.path.dirname(d)
    return os.path.join(HERE, "my-brand")


def load(brand_dir):
    try: data = json.load(open(os.path.join(brand_dir, FILE), encoding="utf-8"))
    except Exception: return []
    return [e for e in (data.get("clips") if isinstance(data, dict) else []) or [] if isinstance(e, dict) and e.get("key")]


def save_entry(brand_dir, entry):
    """add or replace (same key = same clipN folder) one clip's record"""
    key = os.path.normcase(entry["key"])
    clips = [e for e in load(brand_dir) if os.path.normcase(e["key"]) != key] + [entry]
    os.makedirs(brand_dir, exist_ok=True)
    p = os.path.join(brand_dir, FILE)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"_說明": "Reels Studio 的設計紀錄：每支影片用過的道具和設計，讓下一支避開。可以刪掉，刪掉就重新開始記。",
                   "clips": clips[-KEEP:]}, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def recent(clips, key=None, n=RECENT):
    """the last n clips other than `key`, newest last"""
    k = os.path.normcase(key) if key else None
    return [e for e in clips if os.path.normcase(e["key"]) != k][-n:]


def entry_for(clips, key):
    k = os.path.normcase(key)
    return next((e for e in clips if os.path.normcase(e["key"]) == k), None)


def pick(pool, used_recent, key):
    """the pool item used least recently (never used first), ties broken by the clip's own path so two clips
    cut at the same time still differ"""
    last = {}
    for i, v in enumerate(used_recent): last[v] = i
    h = sum(ord(ch) for ch in os.path.normcase(key))
    return min(pool, key=lambda v: (last.get(v, -1), (pool.index(v) + h) % len(pool)))


def prop_names():
    """{function name: 中文名} from props_sheet.SAMPLES, read as text (no skia needed)"""
    try: src = open(os.path.join(HERE, "props_sheet.py"), encoding="utf-8").read()
    except OSError: return {}
    return dict(re.findall(r'"(\w+)":\s*\(\s*"([^"]+)"', src))


def label(e):
    return e.get("out") or os.path.basename(e["key"])


def report(path):
    bd = brand_dir_for(path)
    clips = load(bd)
    zh = prop_names()
    name = lambda p: f"{p}（{zh[p]}）" if p in zh else p
    print(f"風格資料夾：{bd}")
    if not clips:
        print("還沒有設計紀錄（這個風格第一支，或紀錄被刪掉了）。照平常的方式設計就好。"); return
    print(f"最近 {min(len(clips), 8)} 支（舊 → 新）：")
    for e in clips[-8:]:
        bits = [e.get("date", ""), label(e)]
        if e.get("look"): bits.append("插圖：" + LOOK_NAMES.get(e["look"], e["look"]))
        if e.get("layout") is not None: bits.append(f"背景構圖 {e['layout']}")
        if e.get("texture"): bits.append("質感：" + TEXTURE_NAMES.get(e["texture"], e["texture"]))
        if e.get("trans"): bits.append("轉場：" + "、".join(e["trans"]))
        print("  - " + "｜".join(b for b in bits if b))
        if e.get("props"): print("    道具：" + "、".join(name(p) for p in e["props"]))
        if e.get("moves"): print("    招式：" + "、".join(MOVE_NAMES.get(m, m) for m in e["moves"]))
        if e.get("design"): print("    設計：" + e["design"].replace("\n", " ")[:200])
    key = os.path.abspath(path)
    avoid = sorted({p for e in recent(clips, key) for p in e.get("props") or []})
    if avoid:
        print("\n這支請避開（最近 5 支用過的道具）：" + "、".join(name(p) for p in avoid))
    designs = [e["design"] for e in recent(clips, key) if e.get("design")]
    if designs:
        print("最近的設計方案已經用過，這支換一個不一樣的方向（背景質感、字幕樣式、開場、轉場至少換兩樣）。")


if __name__ == "__main__":
    if len(sys.argv) < 2: print(__doc__); sys.exit(1)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    report(sys.argv[1])
