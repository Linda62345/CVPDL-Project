"""用 Goal Force 自己重畫壞掉的時空區域（masked regeneration）。

去噪的每一步，把遮罩外的 latent 換成「原影片加上同等噪聲」的版本，所以遮罩外和原影片一致，
遮罩內由 Goal Force（Wan2.2-A14B + ControlNet）依周圍的畫面重新生成。

  python regen.py mask --box x0 y0 x1 y1 --start F --out mask.npy [--video v.mp4 --ref 20]
      像素框、起始幀（81 幀影片的索引）；給 --video 就只重畫框內原影片有變化的地方；
      --also x0 y0 x1 y1 另外整塊重畫（原影片沒動、但連鎖應該繼續倒過去的地方）；
      --wave X FRAME SPEED 讓 --also 的框跟著波前逐漸打開
      --protect x0 y0 x1 y1 這個框不重畫（保護旁邊靜止的骨牌）
      --ease 0.5 0.8 起點之後的前兩格 latent 幀先沿用原影片的大致結構（噪聲降到 0.5／0.8 以下才放開）
  python regen.py mask --tracks t.npz --video v.mp4 [--offset 16 --ref 20] --out mask.npy   # 框和起始幀由偵測結果自動決定
  python regen.py composite --orig orig.mp4 --gen gen.mp4 --mask mask.npy --out out.mp4 [--retime 0.5]
      --retime：重畫開始後連鎖幾乎停住的那幾幀抽掉（只在遮罩外靜止時抽），影片會變短
      --hold -1：動作結束後把遮罩內的畫面定住（避免模型事後又去改靜止的骨牌）
  python regen.py join --a first.mp4 --a_end 40 --gen second_gen.mp4 --mask m.npy --out out.mp4   # 分兩段生成時接成一支

mask.npy 是 latent 空間的遮罩 [21, 60, 104]（時間 4 倍、空間 8 倍壓縮），1 = 重畫、0 = 鎖住、0–1 之間 = 噪聲降到這個值以下才放開。
composite 把生成結果只貼回遮罩內（邊緣羽化），遮罩外用原影片的像素。
"""
import argparse
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_tracks, read_video, write_video  # noqa: E402

TL, HL, WL = 21, 60, 104


def lat_t(f):
    """像素幀 → latent 幀（Wan VAE：第 0 幀單獨一格，之後每 4 幀一格）。"""
    return 0 if f == 0 else 1 + (f - 1) // 4


def auto_box(args):
    """從偵測結果算要重畫的框和起始幀：被標記的骨牌（和同時在倒的骨牌）從瑕疵開始前 lead 幀起掃過的範圍。"""
    from detect import detect
    masks, init = load_tracks(args.tracks)
    frames = read_video(args.video)[0][args.offset:]
    recs = detect(frames, masks, init)
    bad = [r for r in recs if r["type"]]
    assert bad, "偵測沒有標記任何骨牌"
    start = max(0, min(r["onset"] if r["onset"] >= 0 else r["fall"] for r in bad) - args.lead)
    ids = {r["id"] for r in bad} | {r["id"] for r in recs if r["fall"] >= start - 4}   # 這段時間才倒的骨牌
    ys, xs = np.nonzero(masks[start:, sorted(ids)].any((0, 1)))
    H, W = masks.shape[2:]
    box = [max(0, xs.min() - args.margin), max(0, ys.min() - args.margin), min(W, xs.max() + args.margin), min(H, ys.max() + args.margin)]
    print(f"[regen] auto: flagged {[r['id'] for r in bad]}, moving ids {sorted(ids)}, box {box}, start frame {start} (+{args.offset})")
    return [int(b) for b in box], int(start + args.offset)


def make_mask(args):
    if args.tracks:
        args.box, args.start = auto_box(args)
    x0, y0, x1, y1 = args.box
    m = np.zeros((TL, HL, WL), np.float32)
    m[lat_t(args.start):, y0 // 8:-(-y1 // 8), x0 // 8:-(-x1 // 8)] = 1
    if args.video:  # 只重畫框內「原影片裡有變化」的地方（一直靜止的骨牌、桌面鎖住，避免被模型改掉）
        v = np.asarray(read_video(args.video)[0]).astype(np.int16)
        dyn = (np.abs(v[args.start:] - v[args.ref]).max(-1) > 30).any(0).astype(np.uint8)
        dyn = cv2.dilate(cv2.morphologyEx(dyn, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)), np.ones((2 * args.grow + 1,) * 2, np.uint8))
        m *= cv2.resize(dyn, (WL, HL), interpolation=cv2.INTER_AREA)[None] > 0
    for bx0, by0, bx1, by1 in args.also or []:  # 另外整塊重畫的框（原影片裡沒動、但照物理應該要動的地方，例如連鎖應該繼續倒過去的那一排）
        for c in range(bx0 // 8, -(-bx1 // 8)):
            f = args.start
            if args.wave:  # 框跟著波前逐漸打開：x 這一欄要等波走到才能重畫，之前鎖成原影片（骨牌不能比波早倒）
                wx, wf, speed = args.wave
                f = int(round(wf + max(0.0, wx - (c * 8 + 4)) / speed))
            if f < 4 * TL - 3:
                m[lat_t(f):, by0 // 8:-(-by1 // 8), c] = 1
    for px0, py0, px1, py1 in args.protect or []:  # 框內一定鎖成原影片（旁邊不該被改的骨牌）；只會縮小遮罩
        m[:, -(-py0 // 8):py1 // 8, -(-px0 // 8):px1 // 8] = 0
    if args.ease:  # 起點的前幾格 latent 幀不從純噪聲重畫：先鎖成原影片，噪聲降到這個值以下才放開（大致結構沿用原版，避免倒到一半的骨牌被畫成站著）
        for k, val in enumerate(args.ease):
            t = lat_t(args.start) + k
            if t < TL:
                m[t] = np.minimum(m[t], val)
    np.save(args.out, m)
    print(f"[regen] mask {args.out}: latent t>={lat_t(args.start)} (pixel frame >= {max(0, 4 * lat_t(args.start) - 3)}), "
          f"box x {x0 // 8 * 8}-{-(-x1 // 8) * 8} y {y0 // 8 * 8}-{-(-y1 // 8) * 8}, {m.mean():.3f} of the video")


def pixel_alpha(m, T, H, W, erode=8, feather=8):
    """latent 遮罩 → 每幀的像素 alpha（往內縮 erode、羽化 feather，避開 latent 邊界的接縫）。"""
    out = np.zeros((T, H, W), np.float32)
    for t in range(T):
        a = cv2.resize((m[lat_t(t)] > 0).astype(np.float32), (W, H), interpolation=cv2.INTER_NEAREST)   # 部分放開（0–1 之間）的地方也是整塊貼生成結果
        if a.max() == 0:
            continue
        a = cv2.erode(a, np.ones((2 * erode + 1, 2 * erode + 1), np.uint8))
        out[t] = cv2.GaussianBlur(a, (0, 0), feather / 2)
    # 時間上不做淡入：原影片和重畫的動作不同，混在一起會變成兩個影像疊在一起的殘影；
    # 遮罩開始前一格 latent 是鎖住的，VAE 解出來的畫面本來就連續。
    return out


def blend(o, g, mask, lazy=0):
    """把生成結果 g 只貼回遮罩內。先用遮罩外（兩邊應該相同）的像素量出 g 的整體色調偏移並補回去，
    不然遮罩內會比周圍暗 1–2 個灰階（VAE 解碼 + 影片壓縮造成）。"""
    o, g = np.asarray(o, np.float32), np.asarray(g, np.float32)
    assert o.shape == g.shape, (o.shape, g.shape)
    a = pixel_alpha(mask, *o.shape[:3])[..., None]
    out_px = np.broadcast_to(a == 0, o.shape)
    shift = np.array([(o[..., c] - g[..., c])[out_px[..., c]].mean() for c in range(3)], np.float32)
    g = g + shift
    outside = np.abs(g - o)[out_px].mean()
    if lazy:  # 遮罩內「生成結果還沒開始動」的地方繼續用原本的像素：生成的畫面比原片略糊，還沒動就換過去會看到畫面突然變糊
        t0 = int(np.argmax(a.reshape(len(a), -1).max(1) > 0))
        k = np.ones((2 * lazy + 1,) * 2, np.uint8)
        opened = np.zeros(o.shape[1:3], np.uint8)
        moving = np.zeros(a.shape[:3], np.float32)
        for t in range(t0, len(g)):
            opened |= cv2.dilate((np.abs(g[t] - g[t0]).max(-1) > 30).astype(np.uint8), k)
            moving[t] = opened
        lead = 3   # 提早 3 幀換過去，動作的起頭才不會被切掉
        moving[t0:len(g) - lead] = moving[t0 + lead:]
        a = a * np.stack([cv2.GaussianBlur(m, (0, 0), 4) for m in moving])[..., None]
    # 起點漸進放開（遮罩值 < 0.9）的那幾幀，生成結果本來就該跟著原片的大致結構；原片裡還沒動的地方直接用原片的像素，
    # 擋掉這幾幀偶爾出現在靜止骨牌上的白色拖影。
    eased = [t for t in range(len(o)) if 0 < mask[lat_t(t)].max() < 0.9]
    if eased and eased[0] > 0:
        a = a.copy()
        ref = o[eased[0] - 1]
        for t in eased:
            still = cv2.erode((np.abs(o[t] - ref).max(-1) < 20).astype(np.uint8), np.ones((9, 9), np.uint8))
            a[t] *= 1 - cv2.GaussianBlur(still.astype(np.float32), (0, 0), 3)[..., None]
    return (a * g + (1 - a) * o).round().clip(0, 255).astype(np.uint8), shift, outside


def retime(frames, mask, frac=0.5, window=20, still=0.6):
    """抽掉「重畫一開始，連鎖在遮罩內幾乎停住」的那幾幀。

    只在遮罩外整個畫面靜止的時候抽（不然別處的動作會跳）。停住 = 遮罩內每幀變化量 < 重畫開始前波速的 frac 倍；
    停住的幀要累積到原本一幀的變化量才留一幀。速度只是偏慢（≥ frac 倍）的幀不動。只看重畫開始後 window 幀內。
    回傳 (保留的幀索引, 被抽掉的幀索引, 原本的波速)。frames 要和 mask 的時間對齊（81 幀）。"""
    v = np.asarray(frames, np.float32)
    a = pixel_alpha(mask, *v.shape[:3]) > 0
    t0 = int(np.argmax(a.reshape(len(a), -1).any(1)))   # 重畫的第一幀
    region = a.any(0)
    d = np.abs(v[1:] - v[:-1]).max(-1)
    din = np.array([x[region].mean() for x in d])      # din[t-1]：第 t-1 → t 幀，遮罩內的變化量
    dout = np.array([x[~region].mean() for x in d])
    ref = float(np.mean(din[max(0, t0 - 5):t0 - 1]))    # 重畫開始前 4 幀波的速度（更早的時候波還沒進到遮罩的範圍）
    keep, drop, acc = list(range(t0 + 1)), [], 0.0
    for t in range(t0 + 1, len(v)):
        stalled = t <= t0 + window and din[t - 1] < frac * ref and dout[t - 1] < still
        acc = acc + din[t - 1] if stalled else 0.0
        if stalled and acc < ref and t < len(v) - 1:
            drop.append(t)
        else:
            keep.append(t)
            acc = 0.0
    return keep, drop, ref


def hold(frames, mask, at=-1, rel=0.05):
    """動作結束後把遮罩內的畫面定住（之後都用第 at 幀的遮罩內像素）。

    重畫範圍大的時候，模型有時在動作都結束之後還去改旁邊靜止的骨牌（換牌面）；倒下的骨牌應該留在原地，所以定住是合理的。
    at < 0：自動找——遮罩內每幀變化量連續 3 幀低於最大值的 rel 倍，取中間那幀。回傳 (處理後的影片, 定住的幀)。"""
    v = np.asarray(frames, np.float32)
    a = pixel_alpha(mask, *v.shape[:3])
    if at < 0:
        region = a.max(0) > 0
        din = np.array([x[region].mean() for x in np.abs(v[1:] - v[:-1]).max(-1)])
        peak = int(np.argmax(din))
        quiet = din < rel * din[peak]
        at = next((t + 2 for t in range(peak, len(din) - 2) if quiet[t:t + 3].all()), len(v) - 1)
    w = a[at][..., None]
    v[at + 1:] = w * v[at] + (1 - w) * v[at + 1:]
    return v.round().clip(0, 255).astype(np.uint8), at


def composite(args):
    o, fps = read_video(args.orig)
    g, _ = read_video(args.gen)
    mask = np.load(args.mask)
    out, shift, outside = blend(o, g, mask, args.lazy)
    if args.hold is not None:
        out, at = hold(out, mask, args.hold)
        print(f"[regen] hold: inside the mask, frames after {at - args.trim} (after trim) reuse frame {at - args.trim}")
    if args.retime:
        keep, drop, ref = retime(out, mask, args.retime)
        out = out[keep]
        print(f"[regen] retime: dropped frames {[t - args.trim for t in drop]} (after trim; speed before the mask {ref:.1f}, "
              f"stalled = below {args.retime * ref:.1f})")
    out = out[args.trim:]
    write_video(args.out, list(out), fps, quality=9)
    print(f"[regen] {args.out}: {len(out)} frames; tone shift corrected {np.round(shift, 2).tolist()}; "
          f"gen vs orig outside mask after correction = {outside:.2f} gray levels")


def join(args):
    """分兩段生成時接成一支：a 的前 a_end 幀 + 第二段。
    給 --gen/--mask：第二段 = 生成結果只貼回遮罩內，遮罩外直接用 a 第 a_end 幀之後的像素（演完就停在最後一幀），
    全程只壓縮一次，接點在遮罩外逐像素連續。不給就直接接 --b。"""
    a, fps = read_video(args.a)
    a = list(a)
    if args.gen:
        g, _ = read_video(args.gen)
        tail = a[args.a_end:]
        o = tail + [a[-1]] * (len(g) - len(tail))
        b, shift, outside = blend(o, g, np.load(args.mask), args.lazy)
        print(f"[regen] second stage: tone shift corrected {np.round(shift, 2).tolist()}; outside mask after correction = {outside:.2f}")
        b = list(b)
    else:
        b = list(read_video(args.b)[0])
    out = a[:args.a_end] + b
    write_video(args.out, out, fps, quality=9)
    print(f"[regen] {args.out}: {args.a_end} + {len(b)} = {len(out)} frames")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("mask")
    a.add_argument("--box", type=int, nargs=4)
    a.add_argument("--start", type=int)
    a.add_argument("--tracks", default=None, help="給了就用偵測結果自動決定框和起始幀（需要 --video）")
    a.add_argument("--offset", type=int, default=0, help="tracks 的第 0 幀對應影片的第幾幀（官方影片 16）")
    a.add_argument("--lead", type=int, default=8, help="從瑕疵開始前幾幀起重畫")
    a.add_argument("--margin", type=int, default=24)
    a.add_argument("--out", required=True)
    a.add_argument("--video", default=None, help="給了就只重畫框內原影片有變化的像素")
    a.add_argument("--ref", type=int, default=0, help="靜止參考幀（官方影片前 16 幀有箭頭 → 用 16 以後）")
    a.add_argument("--grow", type=int, default=12, help="有變化的區域往外擴幾個像素")
    a.add_argument("--also", type=int, nargs=4, action="append", help="另外整塊重畫的框 x0 y0 x1 y1（可重複）")
    a.add_argument("--wave", type=float, nargs=3, metavar=("X", "FRAME", "SPEED"),
                   help="--also 的框從 x=X、第 FRAME 幀開始，以每幀 SPEED 像素往左逐漸打開（連鎖的波前）")
    a.add_argument("--protect", type=int, nargs=4, action="append", help="這個框 x0 y0 x1 y1 不重畫（可重複）：保護動作旁邊靜止、不該被改的骨牌")
    a.add_argument("--ease", type=float, nargs="+", default=None,
                   help="--box 起點之後的前幾格 latent 幀（每格 4 幀）各自的放開噪聲值，例如 0.5 0.8：值越小越貼近原影片")
    c = sub.add_parser("composite")
    c.add_argument("--orig", required=True)
    c.add_argument("--gen", required=True)
    c.add_argument("--mask", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--trim", type=int, default=0, help="去掉開頭幾幀（官方影片前 16 幀有箭頭）")
    c.add_argument("--lazy", type=int, default=0, help=">0：遮罩內生成結果還沒開始動的地方繼續用原本的像素（數值 = 往外擴幾個像素，建議 16）")
    c.add_argument("--retime", type=float, default=0, help=">0：把重畫開始後連鎖幾乎停住的幀抽掉（遮罩外靜止時才抽）；數值 = 低於原本波速的幾倍算停住，建議 0.5。影片會變短")
    c.add_argument("--hold", type=int, default=None, help="動作結束後把遮罩內定住：給幀號（--trim 之前的索引），或 -1 自動找（遮罩內靜下來的那一幀）")
    j = sub.add_parser("join")
    j.add_argument("--a", required=True)
    j.add_argument("--a_end", type=int, required=True)
    j.add_argument("--b", default=None)
    j.add_argument("--gen", default=None, help="第二段的 Goal Force 生成結果（配 --mask）")
    j.add_argument("--mask", default=None)
    j.add_argument("--lazy", type=int, default=0, help="同 composite")
    j.add_argument("--out", required=True)
    args = ap.parse_args()
    {"mask": make_mask, "composite": composite, "join": join}[args.cmd](args)


if __name__ == "__main__":
    main()
