"""Rough cut for a long video (YouTube 16:9): a first KEEPS list that only shortens the long pauses.

usage: python auto_keeps.py "<clip dir>" [--pause 0.6] [--leave 0.25]
reads   <clip dir>/words.json  and seg.wav, seg.json (written by words.py)
writes  <clip dir>/keeps_draft.py   KEEPS = [...] in SOURCE seconds, one range per line with what is said in it
prints  how long the video was and will be, and the ranges that may be retakes (marked ⟲)

Every pause longer than --pause seconds (a silence words.py's map also lists) is cut down to about --leave seconds;
both cut points sit inside that silence. Nothing else is removed: the editor still deletes the retakes, false starts
and side talk (whole sentences) by hand, using the ⟲ marks and the 剪輯計畫, then pastes the result into clip.py.
"""
import argparse, json, os
import numpy as np, soundfile as sf


def silence_map(wav, seg_t0, min_len=0.25, thresh=-38):
    """same silences as words.py's (10 ms hop, 20 ms window, < -38 dB, >= 0.25 s), computed in float32 with numpy so a
    20-minute recording fits in memory and takes seconds"""
    info = sf.info(wav); sr = info.samplerate; hop = int(.01 * sr)
    m = np.zeros(info.frames, np.float32); i = 0
    for b in sf.blocks(wav, blocksize=sr * 30, dtype="float32", always_2d=True):
        m[i:i + len(b)] = b.mean(1); i += len(b)
    nh = len(m) // hop
    hs = np.square(m[:nh * hop], dtype=np.float32).reshape(nh, hop).sum(1, dtype=np.float64)
    win = (hs[:-1] + hs[1:]) / (2 * hop)                  # windows m[k*hop : k*hop + 2*hop]
    q = 20 * np.log10(np.sqrt(win) + 1e-9) < thresh
    out, start = [], None
    for k, v in enumerate(q):
        if v and start is None: start = k
        if not v and start is not None:
            if (k - start) * 0.01 >= min_len: out.append((seg_t0 + start * 0.01, seg_t0 + k * 0.01))
            start = None
    return out


def head(s, n=4):
    return "".join(ch for ch in s if ch.strip() and ch not in "，。、？！,.?!")[:n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clipdir")
    ap.add_argument("--pause", type=float, default=0.6, help="pauses longer than this are shortened (s)")
    ap.add_argument("--leave", type=float, default=0.25, help="how much of a shortened pause stays (s)")
    a = ap.parse_args()
    words = json.load(open(os.path.join(a.clipdir, "words.json"), encoding="utf-8"))
    seg = json.load(open(os.path.join(a.clipdir, "seg.json"), encoding="utf-8"))
    sil = silence_map(os.path.join(a.clipdir, "seg.wav"), seg["seg_t0"])
    if not words: raise SystemExit("words.json is empty")
    t_first, t_last = words[0]["t0"], words[-1]["t1"]

    def edge_before(t):                       # a point inside the silence just before t, or a little before t
        for s, e in reversed(sil):
            if e <= t + 0.02 and e > t - 1.0: return max(s, e - 0.15)
        return max(seg["seg_t0"], t - 0.12)

    def edge_after(t):
        for s, e in sil:
            if s >= t - 0.02 and s < t + 1.0: return min(e, s + 0.2)
        return t + 0.2

    keeps, cur = [], edge_before(t_first)
    for s, e in sil:
        if e <= cur or s >= t_last: continue
        if e - s > a.pause:
            half = a.leave / 2
            keeps.append((round(cur, 2), round(s + half, 2))); cur = e - half
    keeps.append((round(cur, 2), round(edge_after(t_last), 2)))
    keeps = [(x, y) for x, y in keeps if y - x > 0.05]

    said = []
    for x, y in keeps:
        said.append("".join(w["w"] for w in words if w["t0"] >= x - 0.05 and w["t1"] <= y + 0.05).strip())
    retake = set()
    for i in range(len(keeps) - 1):           # the same opening words again within 2 ranges: probably a retake
        for j in (i + 1, i + 2):
            if j < len(keeps) and len(head(said[i])) >= 3 and head(said[i]) == head(said[j]) and keeps[j][0] - keeps[i][1] < 20:
                retake.update((i, j))

    lines = ["# auto_keeps.py: long pauses shortened; delete retakes (⟲) / false starts / side talk by hand",
             f"# source {seg['seg_t0']:.2f}s-, {len(keeps)} ranges", "KEEPS = ["]
    for i, ((x, y), s) in enumerate(zip(keeps, said)):
        mark = "⟲ " if i in retake else ""
        lines.append(f"    ({x:.2f}, {y:.2f}),   # {mark}{s[:60]}")
    lines.append("]")
    out = os.path.join(a.clipdir, "keeps_draft.py")
    open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    before = t_last - t_first; after = sum(y - x for x, y in keeps)
    print(f"{len(keeps)} ranges, {before / 60:.1f} min of talk -> {after / 60:.1f} min "
          f"({before - after:.0f} s of pauses removed) -> {out}")
    if retake:
        print(f"{len(retake)} ranges may be retakes (⟲):")
        for i in sorted(retake): print(f"  {keeps[i][0]:8.2f}-{keeps[i][1]:8.2f}  {said[i][:40]}")


if __name__ == "__main__":
    main()
