"""開會用的圖（中文標籤；灰 = Goal Force 原版、綠 = 我們的做法、紅 = 試過但失敗的做法）。

  python make_meeting_figs.py      → review/meeting/*.jpg（只讀現有實驗輸出，不需 GPU）
"""
import glob
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import TOPIC, read_video  # noqa: E402
from make_simple_review import DARK, GRAY, GREEN, RED, bar, tag  # noqa: E402

E = os.path.join(TOPIC, "experiments")
B = os.path.join(E, "10_baseline")
T = os.path.join(E, "11_two_turn")
OUT = os.path.join(TOPIC, "review", "meeting")
SCENES = [("ballthendominos", "撞球＋骨牌"), ("tennis", "網球"), ("cantaloupes", "哈密瓜"), ("paw_tool1", "西洋棋")]


def one(pattern):
    hits = sorted(glob.glob(pattern))
    return hits[0] if hits else None


def frames(path):
    return [np.asarray(f) for f in read_video(path)[0]]


def cell(f, crop, size, txt):
    if crop:
        y0, y1, x0, x1 = crop
        f = f[y0:y1, x0:x1]
    return tag(cv2.resize(f, size, interpolation=cv2.INTER_AREA), txt)


def save(parts, name):
    W = max(p.shape[1] for p in parts)
    parts = [np.pad(p, ((0, 0), (0, W - p.shape[1]), (0, 0)), constant_values=255) for p in parts]
    path = os.path.join(OUT, name)
    cv2.imwrite(path, cv2.cvtColor(np.vstack(parts), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print("[meeting]", path)


def strip_rows(title, rows, ts, crop, size, name):
    """rows: (標籤, 顏色, 說明, 影片路徑)。"""
    W = size[0] * len(ts)
    parts = [bar(W, title, DARK, 60)]
    for label, color, sub, path in rows:
        if not path:
            continue
        v = frames(path)
        parts += [bar(W, label, color, sub=sub), np.hstack([cell(v[min(t, len(v) - 1)], crop, size, f"第 {t} 幀") for t in ts]),
                  np.full((8, W, 3), 255, np.uint8)]
    save(parts, name)


def fig_baseline():
    g = os.path.join(B, "gf_outputs")
    ts = [0, 4, 8, 12, 16, 20, 24, 30]
    strip_rows("原版 Goal Force：同一個輸入，只換 seed（踢足球）",
               [(f"seed {s}", GRAY, sub, one(f"{g}/*soccer_tool*seed_{s}.mp4")) for s, sub in
                [(0, "失敗：腳沒動，球自己先動"), (1, "失敗：同上"), (2, "成功：腳抬起來，球才往左滾")]],
               ts, (100, 330, 330, 832), (250, 114), "1_原版_足球_換seed.jpg")
    strip_rows("原版 Goal Force：同一個輸入，只換 seed（吊燈泡）",
               [(f"seed {s}", GRAY, sub, one(f"{g}/*bulb_tool*seed_{s}.mp4")) for s, sub in
                [(0, "失敗：手縮走，燈泡自己盪"), (1, "成功：手把燈泡推向右邊"), (2, "大致成功：手往前伸，燈泡往右")]],
               ts, (0, 480, 0, 420), (180, 206), "1_原版_燈泡_換seed.jpg")


def fig_lock():
    g, l = os.path.join(B, "gf_outputs"), os.path.join(B, "gf_outputs_lock")
    ts = [0, 6, 10, 13, 16, 20, 24, 30]
    strip_rows("試過但失敗：生成時把目標物鎖住到第 12 幀（吊燈泡）",
               [("原版", GRAY, "燈泡自己盪", one(f"{g}/*bulb_tool*seed_0.mp4")),
                ("鎖住目標物", RED, "還是自己盪，原位留下一顆不動的殘影", one(f"{l}/*bulb_tool*lock12.mp4"))],
               ts, (0, 480, 0, 420), (180, 206), "2_鎖住目標物_燈泡.jpg")
    strip_rows("試過但失敗：生成時把目標物鎖住到第 12 幀（球桿撞球，原本是對的）",
               [("原版", GRAY, "正確：球桿撞白球、白球撞黃球", one(f"{g}/*pool_tool*seed_0.mp4")),
                ("鎖住目標物", RED, "被弄壞：白球分裂成兩顆，黃球消失", one(f"{l}/*pool_tool*lock12.mp4"))],
               [0, 4, 6, 8, 10, 12, 14, 20], (150, 330, 0, 832), (300, 65), "2_鎖住目標物_撞球.jpg")


def turn_videos(n, tag_=""):
    return [one(f"{B}/gf_outputs/*__{n}__*seed_0.mp4"),
            one(f"{T}/gf_outputs/*_{n}_t2{tag_}__*seed_0.mp4"),
            one(f"{T}/gf_outputs/*_{n}_t3{tag_}__*seed_0.mp4")]


def fig_chain():
    size = (300, 173)
    W = size[0] * 4
    parts = [bar(W, "直接接續（不加記憶）：每一回合結束時的畫面", DARK, 60)]
    for n, zh in SCENES:
        vs = [frames(p) for p in turn_videos(n) if p]
        cells = [cell(vs[0][0], None, size, "原圖")] + [cell(v[-1], None, size, f"第 {i + 1} 回合結束") for i, v in enumerate(vs)]
        parts += [bar(W, zh, GRAY), np.hstack(cells), np.full((8, W, 3), 255, np.uint8)]
    save(parts, "3_直接接續_三回合.jpg")
    strip_rows("直接接續的第三回合：西洋棋（錯誤被繼承，並繼續變形）",
               [("第三回合", GRAY, "左下：第二回合黏成一團的棋子和多出來的手指都還在；被推的兵變成另一種棋子",
                 turn_videos("paw_tool1")[2])],
               [0, 6, 18, 24, 30, 44, 60, 80], None, (250, 144), "3_直接接續_西洋棋第三回合.jpg")


def fig_layer1():
    size = (300, 173)
    W = size[0] * 3
    I = os.path.join(T, "inputs", "images")
    parts = [bar(W, "第一層記憶：第二回合的起始圖怎麼來", DARK, 60)]
    for n, zh in SCENES:
        a, b = cv2.imread(f"{I}/{n}_t2.png"), cv2.imread(f"{I}/{n}_t2L1.png")
        d = cv2.imread(os.path.join(T, "mem", f"{n}_dirty1.png"))
        if a is None or b is None or d is None:
            continue
        keep = 100 - d[..., 0].mean() / 2.55
        cells = [cell(cv2.cvtColor(a, cv2.COLOR_BGR2RGB), None, size, "直接接續：上一回合最後一幀"),
                 cell(d, None, size, "程式判定「動過」的區域（白）"),
                 cell(cv2.cvtColor(b, cv2.COLOR_BGR2RGB), None, size, "第一層：沒動的地方換回原圖")]
        parts += [bar(W, zh, GREEN, sub=f"{keep:.0f}% 的畫面用原圖"), np.hstack(cells), np.full((8, W, 3), 255, np.uint8)]
    save(parts, "4_第一層記憶_起始圖.jpg")


def fig_layer1_result():
    size = (300, 173)
    W = size[0] * 3
    parts = [bar(W, "第二回合結束：直接接續 vs 第一層記憶（同指令、同 seed）", DARK, 60)]
    any_ = False
    for n, zh in SCENES:
        a, b = turn_videos(n)[1], turn_videos(n, "L1")[1]
        if not (a and b):
            continue
        any_ = True
        va, vb = frames(a), frames(b)
        cells = [cell(frames(turn_videos(n)[0])[0], None, size, "原圖"),
                 cell(va[-1], None, size, "直接接續"), cell(vb[-1], None, size, "第一層記憶")]
        parts += [bar(W, zh, GREEN), np.hstack(cells), np.full((8, W, 3), 255, np.uint8)]
    if any_:
        save(parts, "5_第二回合_直接接續_vs_第一層.jpg")


def fig_layer2():
    O = os.path.join(T, "objects")
    size = (360, 208)
    rd = lambda f: cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2RGB) if os.path.exists(f) else None
    W = size[0] * 2
    parts = [bar(W, "第二層原型：從原圖自動建立的物體清單", DARK, 60)]
    ims = [(zh, rd(f"{O}/{n}.jpg"), len(np.load(f"{O}/{n}.npz")["masks"])) for n, zh in SCENES if os.path.exists(f"{O}/{n}.npz")]
    for i in range(0, len(ims), 2):
        parts += [np.hstack([cell(im, None, size, f"{zh}：{k} 個物體") for zh, im, k in ims[i:i + 2]]), np.full((8, W, 3), 255, np.uint8)]
    save(parts, "6_第二層_物體清單.jpg")
    W = size[0] * 2
    parts = [bar(W, "第二層（追蹤版）：紅 = 多出來的東西，青框 = 追蹤到的物體", DARK, 60)]
    for n, zh in SCENES:
        R = os.path.join(T, "tracks", f"{n}_direct")
        a, b = rd(f"{R}/turn2_extras.jpg"), rd(f"{R}/turn3_extras.jpg")
        if a is None or b is None:
            continue
        parts += [bar(W, zh, GREEN), np.hstack([cell(a, None, size, "直接接續 第 2 回合結束"), cell(b, None, size, "直接接續 第 3 回合結束")]),
                  np.full((8, W, 3), 255, np.uint8)]
    save(parts, "7_第二層_找出清單外的東西.jpg")


def fig_layer2_result():
    g = lambda t: one(os.path.join(T, "gf_outputs", f"*_cantaloupes_{t}__*seed_0.mp4"))
    strip_rows("哈密瓜第 3 回合：第二層移除殘影後再生成", [
        ("直接接續", GRAY, "起始圖帶著第 2 回合的黑影；指令沒執行", g("t3")),
        ("只有第一層（舊版）", RED, "瓜有滾，但右邊多冒出一顆瓜，黑影還在", g("t3L1")),
        ("第一＋二層", GREEN, "黑影被移除（留淡淡輪廓）；瓜照指令滾過來，沒有多出東西", g("t3L12")),
    ], (0, 32, 64, 80), (0, 480, 0, 832), (300, 173), "8_第二層_哈密瓜第3回合.jpg")


def fig_new_scenes():
    """新場景（開發時沒用過）：第 2 回合結束的畫面，直接接續 vs 第一層。數字 = 背景走樣（seed 0 / seed 1）。"""
    size = (320, 185)
    W = size[0] * 3
    parts = [bar(W, "新場景（開發時沒用過、設定不改）：第 2 回合結束", DARK, 60)]
    for n, zh, sub, color in [("pendulum", "擺錘", "背景走樣 7.53→3.04（seed 1：7.51→2.90）", GREEN),
                              ("paw_tool3", "貓掌碰紅球", "背景走樣 6.97→3.82（seed 1：8.32→5.29）", GREEN),
                              ("paw_tool2", "狗掌碰藍球", "17.61→17.19：沙地紋理太細，第一層幾乎沒還原（限制）", RED)]:
        o = frames(one(f"{B}/gf_outputs/*__{n}__*seed_0.mp4"))[0]
        a = frames(one(f"{T}/gf_outputs/*_{n}_t2__*seed_0.mp4"))[-1]
        b = frames(one(f"{T}/gf_outputs/*_{n}_t2L1__*seed_0.mp4"))[-1]
        parts += [bar(W, zh, color, sub=sub),
                  np.hstack([cell(o, None, size, "原圖"), cell(a, None, size, "直接接續"), cell(b, None, size, "第一層")]),
                  np.full((8, W, 3), 255, np.uint8)]
    save(parts, "9_新場景_第2回合.jpg")


def fig_pendulum():
    g = lambda t, s: one(os.path.join(T, "gf_outputs", f"*_pendulum_{t}__*seed_{s}.mp4"))
    for s in (0, 1):
        strip_rows(f"擺錘第 3 回合（seed {s}）：擺錘壞掉不是第一層害的", [
            ("直接接續", GRAY, "第 2 回合停在別的位置，擺錘正常" + ("（方塊有被推動，但最後裂成兩塊）" if s else ""), g("t3", s)),
            ("第一層", RED, "擺錘壞掉（消失／掉下來）", g("t3L1", s)),
            ("對照：同一張圖、不做還原", GRAY, "一樣壞掉 → 原因是第 2 回合停在擺到一半的狀態", g("t3L1raw", s)),
        ], (0, 16, 48, 80), (0, 480, 0, 832), (300, 173), f"10_擺錘失敗分析_seed{s}.jpg")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fig_baseline()
    fig_lock()
    fig_chain()
    fig_layer1()
    fig_layer1_result()
    fig_layer2()
    fig_layer2_result()
    fig_new_scenes()
    fig_pendulum()
