"""剪法 from a conversation: the same changes the panel's 「設定 → 剪法」 and the 剪片 step's 「調整」 make, for people
who never open the panel. It reuses studio_ui's own functions, so the panel reads the result exactly as if it had
written it (recipes.json, brand.json "recipe", <folder>\\_reels_studio.json "cut" / "cut_long").

  python cut_tool.py options                         what can be changed, in plain words, with the key=value to use
  python cut_tool.py show [<folder>]                 saved 剪法, each 風格's default; with a folder: what it uses now
  python cut_tool.py brief <folder>                  recompute the folder's cut, write it, print the brief lines
  python cut_tool.py folder <folder> k=v ...         change this folder only (also recipe=<name>, format=talk|anim|vlog|auto)
  python cut_tool.py long <folder> k=v ...           change this folder's YouTube long video only
  python cut_tool.py save <folder> [--to <name>]     「存進剪法」: move this folder's own changes into its 剪法 (or a new one)
  python cut_tool.py recipe <name> k=v ...           change a saved 剪法 (add --new [--from <name>] to create it first)
  python cut_tool.py rename <name> <new name>        rename a saved 剪法 (not 預設)
  python cut_tool.py delete <name>                   delete a saved 剪法 (not 預設); its users go back to their default
  python cut_tool.py use <風格資料夾> <name>          a 風格's default 剪法

k=v: pace=slow, cards=0, card_title=off, mod_sfx=on, breath=false, ...; k=reset drops a change;
rules+=metaphor:broll / rules-=story:pip add or remove a 「講到⋯⋯就用⋯⋯」 rule. Run `options` for the full list.
"""
import json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import studio_ui as UI          # noqa: E402  (prints nothing on import; makes one temp folder, removed below)
import cut_recipe as CR         # noqa: E402
shutil.rmtree(UI.TMP, ignore_errors=True)

LEVEL_KEYS = {"cards": "字卡多寡", "visual": "畫面以什麼為主", "motion": "動態強度"}
FORMAT_NAMES = {k: CR.FORMATS[k]["name"] for k in CR.FORMATS}


def fail(msg):
    print("錯誤：" + msg); sys.exit(1)


def options():
    print("片型（format=）：" + "、".join(f"{k}＝{CR.FORMATS[k]['name']}" for k in CR.SHORT_FORMATS) + "、auto＝跟著素材（控制台自己判斷）")
    print("pace 節奏：fast 快／medium 中／slow 慢")
    print("zoom_every 推近：每幾秒推近一次，0–10（0＝不推近）")
    for k, name in LEVEL_KEYS.items():
        print(f"{k} {name}：" + "／".join(f"{i} {v}" for i, v in enumerate(CR._LEVEL[k])))
    print("max_cards 一支最多幾張字卡：1–8")
    print("breath 金句後停 0.5 秒：true／false")
    print("title_bg 標題卡背景：paper 跟影片一樣的背景／photo 免費圖庫照片")
    print("下面這些都是 on 一定用／auto 剪輯師判斷／off 不用：")
    for k, name in CR.NAMES.items():
        print(f"  {k} {name}")
    print("規則 rules+=<講到>:<就用>、rules-=<講到>:<就用>")
    print("  講到：" + "、".join(f"{k} {v}" for k, v in CR.TRIGGERS.items()))
    print("  就用：" + "、".join(f"{k} {v}" for k, v in CR.ACTIONS.items()))
    print("任何一項寫 <key>=reset，就拿掉這一項的修改，回到剪法（或片型）原本的值。")


def parse_value(k, v):
    kind, opt = CR.KEYS[k]
    if kind == "int":
        try: return int(v)
        except ValueError: fail(f"{k} 要是數字（{opt[0]}–{opt[1]}）")
    if kind == "bool":
        if v.lower() in ("true", "on", "yes", "1"): return True
        if v.lower() in ("false", "off", "no", "0"): return False
        fail(f"{k} 要是 true 或 false")
    if v not in opt: fail(f"{k} 只能是 {'、'.join(opt)}")
    return v


def apply_changes(over, args, base_rules):
    """k=v / k=reset / rules+= / rules-= onto a copy of `over`; base_rules is what the rules are without `over`"""
    over, fmt = dict(over), None
    for a in args:
        if a.startswith(("rules+=", "rules-=")):
            add, pair = a[5] == "+", a[7:].split(":")
            if len(pair) != 2 or pair[0] not in CR.TRIGGERS or pair[1] not in CR.ACTIONS:
                fail(f"規則要寫成 <講到>:<就用>，例如 metaphor:broll（{a}）")
            rules = [list(r) for r in over.get("rules", base_rules)]
            if add and pair not in rules: rules.append(pair)
            if not add and pair in rules: rules.remove(pair)
            over["rules"] = rules
            continue
        if "=" not in a: fail(f"看不懂「{a}」，要寫成 key=value")
        k, v = a.split("=", 1)
        if k == "format": fmt = v; continue
        if k not in CR.KEYS or k == "aspect": fail(f"沒有「{k}」這一項，執行 options 看可以改的項目")
        if v == "reset": over.pop(k, None)
        else: over[k] = parse_value(k, v)
    return CR.clean_over(over), fmt


def folder_path(f):
    f = os.path.abspath(UI.clean_path(f))
    if not os.path.isdir(f): fail(f"找不到資料夾 {f}")
    return f


def write_project(folder, p):
    p["updated"] = UI.time.strftime("%Y-%m-%d %H:%M")
    p.setdefault("_說明", "Reels Studio 控制台寫的這個資料夾的設定；Claude 開工時會照這裡做。")
    UI.write_text(os.path.join(folder, UI.PROJECT_FILE), json.dumps(p, ensure_ascii=False, indent=2) + "\n")


def print_cut(cut, head):
    print(head)
    for line in cut["brief"]: print("  " + line)


def show(folder=None):
    recipes, usage = CR.load_recipes(), UI.recipe_usage(CR.load_recipes())
    print("存好的剪法：")
    for n, r in recipes.items():
        fmt = FORMAT_NAMES.get(r["format"], "跟著素材")
        ch = "；預設用它的風格：" + "、".join(usage.get(n) or []) if usage.get(n) else ""
        print(f"  {n}（片型：{fmt}；改過 {len(r['over'])} 項{ch}）")
    if folder:
        folder = folder_path(folder)
        p = UI.read_project(folder)
        cut = UI.folder_cut(folder, p)
        print(f"\n這個資料夾的風格：{os.path.basename(UI.project_brand_dir(p))}")
        own = (p.get("cut") or {})
        if own.get("over") or own.get("format") or own.get("recipe"):
            print("這個資料夾另外改的：" + json.dumps({k: own[k] for k in ("recipe", "format", "over") if own.get(k)}, ensure_ascii=False))
        print_cut(cut, "現在會這樣剪：")


def brief(folder):
    folder = folder_path(folder)
    cut = UI.sync_cut(folder)
    for line in cut["brief"]: print(line)


def change_folder(folder, args):
    folder = folder_path(folder)
    p = UI.read_project(folder)
    own = dict(p.get("cut") or {})
    cur = UI.folder_cut(folder, p)
    recipe = [a.split("=", 1)[1] for a in args if a.startswith("recipe=")]
    args = [a for a in args if not a.startswith("recipe=")]
    recipes = CR.load_recipes()
    if recipe:
        if recipe[0] not in recipes: fail(f"沒有叫「{recipe[0]}」的剪法，執行 show 看有哪些")
        own["recipe"] = recipe[0]
    name = own.get("recipe") if own.get("recipe") in recipes else cur["recipe_used"]
    base = CR.resolve(cur["format_used"], recipes[name]["over"])
    over, fmt = apply_changes(own.get("over") or {}, args, base["rules"])
    if fmt is not None:
        if fmt == "auto": own.pop("format", None)
        elif CR.clean_format(fmt): own["format"] = fmt
        else: fail("format 只能是 " + "、".join(CR.SHORT_FORMATS) + " 或 auto")
    own = {k: own[k] for k in ("recipe", "format") if own.get(k)}
    if over: own["over"] = over
    p["cut"] = own
    p["cut"] = UI.folder_cut(folder, p)
    write_project(folder, p)
    print_cut(p["cut"], "已改好這個資料夾的剪法（只影響這個資料夾），現在會這樣剪：")


def change_long(folder, args):
    folder = folder_path(folder)
    p = UI.read_project(folder)
    own = (p.get("cut_long") or {}).get("over") or {}
    over, fmt = apply_changes(own, args, CR.FORMATS[CR.LONG_FORMAT]["def"]["rules"])
    if fmt is not None: fail("長片的片型固定是 YouTube 長片，不能改 format")
    p["cut_long"] = {"over": over} if over else {}
    p["cut_long"] = UI.folder_cut_long(folder, p)
    p["long"] = dict(p.get("long") or {}, want=True)
    write_project(folder, p)
    print_cut(p["cut_long"], "已改好這個資料夾的長片剪法，現在會這樣剪：")


def save_to_recipe(folder, to=None):
    folder = folder_path(folder)
    p = UI.read_project(folder)
    own, cur, recipes = dict(p.get("cut") or {}), UI.folder_cut(folder, p), CR.load_recipes()
    if not own.get("over") and not own.get("format"): fail("這個資料夾沒有另外改的設定，不用存")
    src = recipes[cur["recipe_used"]]
    target = to or cur["recipe_used"]
    if to and to in recipes and to != cur["recipe_used"]: fail(f"已經有叫「{to}」的剪法了，換個名字")
    if to: target = UI.recipe_name(to)
    recipes[target] = {"format": CR.clean_format(own.get("format")) or src["format"], "over": {**src["over"], **own["over"]} if own.get("over") else dict(src["over"])}
    UI.save_recipes(recipes)
    p["cut"] = {"recipe": target} if to else {k: own[k] for k in ("recipe",) if own.get(k)}
    p["cut"] = UI.folder_cut(folder, p)
    write_project(folder, p)
    UI.refresh_cuts()
    print(f"已存進剪法「{target}」。" + ("" if to else "用這個剪法的風格和資料夾，下次剪片都會照新的設定。"))
    print_cut(p["cut"], "這個資料夾現在會這樣剪：")


def change_recipe(name, args):
    recipes = CR.load_recipes()
    if "--new" in args:
        i = args.index("--new"); args = args[:i] + args[i + 1:]
        src = None
        if "--from" in args:
            j = args.index("--from"); src = args[j + 1]; args = args[:j] + args[j + 2:]
            if src not in recipes: fail(f"沒有叫「{src}」的剪法")
        name = UI.recipe_name(name)
        if name in recipes: fail(f"已經有叫「{name}」的剪法了")
        recipes[name] = json.loads(json.dumps(recipes[src] if src else {"format": None, "over": {}}))
    elif name not in recipes: fail(f"沒有叫「{name}」的剪法；要新增請加 --new")
    r = recipes[name]
    if any(a.startswith("rules") for a in args) and not r["format"] and not any(a.startswith("format=") and a != "format=auto" for a in args):
        fail("這個剪法的片型是「跟著素材」，規則會因為口播或動畫而不同，不能在剪法裡改規則。"
             "可以先加上 format=talk（或 anim、vlog）固定片型，或只改這個資料夾：folder <資料夾> rules+=…")
    base = CR.resolve(next((a.split("=", 1)[1] for a in args if a.startswith("format=") and a != "format=auto"), None) or r["format"] or "talk")
    over, fmt = apply_changes(r["over"], args, base["rules"])
    if fmt is not None:
        if fmt == "auto": r["format"] = None
        elif CR.clean_format(fmt): r["format"] = fmt
        else: fail("format 只能是 " + "、".join(CR.SHORT_FORMATS) + " 或 auto")
    r["over"] = over
    UI.save_recipes(recipes)
    UI.refresh_cuts()
    s = CR.resolve(r["format"] or "talk", r["over"])
    print(f"已存好剪法「{name}」，片型：{FORMAT_NAMES.get(r['format'], '跟著素材')}。")
    for line in CR.brief(r["format"] or "talk", s, name, set(r["over"]))[1:-1]:
        print("  " + line.replace("（這個資料夾另外改的）", "（改過）"))


def main(a):
    if not a or a[0] in ("-h", "--help", "help"): print(__doc__); return
    cmd, rest = a[0], a[1:]
    try:
        if cmd == "options": options()
        elif cmd == "show": show(rest[0] if rest else None)
        elif cmd == "brief" and rest: brief(rest[0])
        elif cmd == "folder" and len(rest) >= 2: change_folder(rest[0], rest[1:])
        elif cmd == "long" and len(rest) >= 2: change_long(rest[0], rest[1:])
        elif cmd == "save" and rest: save_to_recipe(rest[0], rest[rest.index("--to") + 1] if "--to" in rest else None)
        elif cmd == "recipe" and rest: change_recipe(rest[0], rest[1:])
        elif cmd == "rename" and len(rest) == 2: UI.rename_recipe({"name": rest[0], "to": rest[1]}); print(f"已把剪法「{rest[0]}」改名為「{rest[1]}」")
        elif cmd == "delete" and rest: UI.delete_recipe({"name": rest[0]}); print(f"已刪除剪法「{rest[0]}」，原本用它的風格和資料夾改回各自的預設")
        elif cmd == "use" and len(rest) == 2:
            d = rest[0] if os.path.isabs(rest[0]) else os.path.join(HERE, rest[0])
            if not os.path.exists(os.path.join(d, "brand.json")): fail("這個風格還沒設定好（沒有 brand.json），先建立風格")
            UI.set_brand_recipe({"dir": d, "recipe": rest[1]})
            print(f"風格「{UI.raw_brand(d).get('name') or os.path.basename(d)}」之後預設用剪法「{rest[1]}」")
        else: print(__doc__); sys.exit(1)
    except ValueError as e:
        fail(str(e))


if __name__ == "__main__":
    main(sys.argv[1:])
