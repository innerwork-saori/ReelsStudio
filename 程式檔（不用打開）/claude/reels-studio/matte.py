"""人像去背：cut the speaker out of a video frame, on this computer (no upload), for moves.word_wall / moves.breakout.

  python matte.py get                        download the model now (25.9 MB, once)
  python matte.py test <video> <sec> out.png the cut-out of one frame on a plain colour, to judge the edges first

Model: MODNet portrait matting (Ke et al., Apache-2.0), ONNX export by Xenova on Hugging Face, pinned to one revision and
checked by SHA-256. It runs on onnxruntime, which faster-whisper already installs. It finds PEOPLE: objects, pets and
things held in the hand may be cut away.
"""
import hashlib, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "models", "modnet", "model.onnx")
URL = "https://huggingface.co/Xenova/modnet/resolve/fa2fa546052fba4c08921230a26cc69a333fca12/onnx/model.onnx"
SHA256 = "07c308cf0fc7e6e8b2065a12ed7fc07e1de8febb7dc7839d7b7f15dd66584df9"
SHORT = 512                 # the size MODNet was trained at (short side); sides must be multiples of 32
_SESSION = None


def ready(): return os.path.exists(MODEL)


def get():
    """download the model once; a broken or changed file is never kept"""
    if ready(): return MODEL
    import urllib.request
    print("第一次使用人像去背：下載模型（25.9 MB，只需要一次）...", flush=True)
    os.makedirs(os.path.dirname(MODEL), exist_ok=True)
    tmp = f"{MODEL}.{os.getpid()}.part"      # own name per process: render --parts may start several at once
    try:
        with urllib.request.urlopen(URL, timeout=60) as r: data = r.read()
        if hashlib.sha256(data).hexdigest() != SHA256: raise ValueError("檔案內容跟預期的不同")
        with open(tmp, "wb") as f: f.write(data)
        os.replace(tmp, MODEL)
    except Exception as e:
        if os.path.exists(tmp): os.remove(tmp)
        if ready(): return MODEL             # another process finished first
        raise RuntimeError(f"人像去背的模型下載失敗（{e}）。請確認網路後再試，或這支先不用「情緒詞整面牆」和「破框而出」。") from e
    return MODEL


def _session():
    global _SESSION
    if _SESSION is None:
        import onnxruntime as ort
        o = ort.SessionOptions(); o.log_severity_level = 3
        o.intra_op_num_threads = max(2, (os.cpu_count() or 4) // 2)
        _SESSION = ort.InferenceSession(get(), o, providers=["CPUExecutionProvider"])
    return _SESSION


def alpha(rgb):
    """float32 h x w in 0..1 for a uint8 h x w x 3 picture (1 = person)"""
    from PIL import Image
    h, w = rgb.shape[:2]
    k = SHORT / min(h, w)
    size = tuple(max(32, round(x * k / 32) * 32) for x in (w, h))
    x = np.asarray(Image.fromarray(rgb).resize(size, Image.BILINEAR), np.float32) / 127.5 - 1
    s = _session()
    a = s.run(None, {s.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0, 0]
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w, h), Image.BICUBIC)).clip(0, 1)


class Cutter:
    """cut-outs of one video's frames; remembers the last one and steadies the edge between neighbouring frames"""
    def __init__(s): s.src, s.t, s.a, s.img, s.warned = None, None, None, None, False

    def cut(s, img, t):
        import skia
        if img is s.src: return s.img
        px = img.toarray(colorType=skia.kRGBA_8888_ColorType)
        a = alpha(np.ascontiguousarray(px[..., :3]))
        # only blend while the edge barely moves: a fast hand would leave a ghost
        if s.a is not None and s.a.shape == a.shape and s.t is not None and 0 < t - s.t < 0.1:
            still = np.clip(1 - np.abs(a - s.a) * 3, 0, 1) * 0.4
            a = a * (1 - still) + s.a * still
        if a.mean() < 0.02 and not s.warned:
            s.warned = True
            print(f"⚠ 第 {t:.1f} 秒的畫面幾乎找不到人，去背會是空的：換一段露臉的時間，或換別的招式")
        edge = np.clip((a - 0.12) / 0.80, 0, 1)      # pull the edge in a little: less of the old background around the hair
        out = np.dstack([px[..., :3], (edge * 255).astype(np.uint8)])
        s.src, s.t, s.a = img, t, a
        s.img = skia.Image.fromarray(np.ascontiguousarray(out), colorType=skia.kRGBA_8888_ColorType)
        return s.img


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1:2] == ["get"]: print("OK", get())
    elif sys.argv[1:2] == ["test"] and len(sys.argv) == 5:
        import skia
        from reels_lib import video, ACC, hx
        t = float(sys.argv[3]); img = Cutter().cut(video(sys.argv[2], loop=False).frame_at(t), t)
        sf = skia.Surface(img.width(), img.height()); c = sf.getCanvas(); c.clear(hx(ACC)); c.drawImage(img, 0, 0)
        sf.makeImageSnapshot().save(sys.argv[4]); print("OK", sys.argv[4])
    else: print(__doc__)
