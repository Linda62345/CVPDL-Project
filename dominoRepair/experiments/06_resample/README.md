# 06 偵測到壞掉 → 換 seed 重新生成

## 為什麼
`05_fix_v2` 的修復（erase、transplant + VACE）在全畫面看還可以，但放大彎道末端還是很糟：
- 方塊在倒下過程中（t≈30–38）就開始成形，和 ID 32 的倒下黏在同一塊像素，擦不掉；
- 方塊後面那塊從來沒露出來過，像素抄不到。往下延伸補出來的是一片沒有點數、帶直條紋的白板，用 VACE-1.3B 生成又會畫出又矮又歪的骨牌。

這類「憑空長出物件」的瑕疵，不是事後修得好的。所以改成**拒絕取樣**：同樣的輸入換 seed 重新生成，挑出沒有瑕疵的一支。

## 設定
- 輸入：`inputs/domino_push.csv`。官方場景（`_ballthendominos.png`），目標力直接施加在前排第一張骨牌上（像素 (424, 365)），5°，力 350。
  原作者 gallery 的 `angle-5-domino` 沒有公開 CSV，這是依縮圖重建的，所以和 gallery 那支（seed 0）**不是完全相同的輸入**（gallery 裡紅球也有動，我們的沒有）。
- Goal Force step-3000，seed 1–4，50 steps，81 幀，沒有目標力箭頭（不需要去掉前 16 幀）。每支約 52 分鐘（`VRAM_LIMIT_GB=8`）。
- 重現：`bash dominoRepair/scripts/run_goalforce.sh dominoRepair/experiments/06_resample/gf_outputs "1 2 3 4" dominoRepair/experiments/06_resample/inputs/domino_push.csv`
  `bash dominoRepair/scripts/run_resample.sh dominoRepair/experiments/06_resample/gf_outputs dominoRepair/experiments/06_resample`

## 結果（人工逐幀檢查 + 自動偵測）

| seed | 人工檢查 | v2 偵測（`detect.py`） | 結論 |
|---|---|---|---|
| gallery seed 0 | 彎道末端長出正面朝鏡頭的大方塊 | ID 31（面積 1.7 倍） | 拒絕 |
| 1 | 鏈尾乾淨；倒下的骨牌表面是空白條紋、沒有點數；t≈27–30 有一張短暫變形 | ID 0、33（solidity） | 可用但外觀差 |
| 2 | t≥68 彎道末端憑空站起一張正面朝鏡頭的骨牌（和 gallery 同一種錯） | **沒有標記** | 拒絕 |
| **3** | **整段倒下順暢、鏈尾沒有新物件、倒下的骨牌有點數，t≥64 完全靜止** | ID 1（solidity） | **採用** |
| 4 | 沒有新物件，但倒下的骨牌黏成一片、像手風琴摺子，點數不見 | ID 0、1、5、33 | 外觀差 |

- **自動偵測在這裡不可靠**：seed 1、3、4 被標記的都是 SAM2 把好幾張互相靠著的骨牌併成一個遮罩（凸性因此變低），不是真的瑕疵；
  seed 2 真正的瑕疵是一個沒被追蹤的新物件，偵測器看不到。所以這一步實際上是靠人工挑的。
  要自動化，需要能抓「沒被任何遮罩解釋的新物件」的偵測，而且在密集倒下時不能誤報（`05_fix_v2` 試過，誤報太多）。
- 4 個 seed 裡，「長出新物件」出現 1 次（seed 2），加上 gallery 的 seed 0，大約是一半。外觀上真的好看的只有 seed 3。
- 代價：每多一個 seed 就多 52 分鐘 GPU，修復（erase）只要 CPU 5 秒。

對照：`dominoRepair/review/簡單對照_子題1_單回合修復.jpg`、`review/影片_子題1_最新修復_{放大,全畫面}.mp4`。
（gallery 那支已經去掉前 16 幀，所以 seed 3 用第 t+16 幀對齊。兩支不是同一個 seed，倒下速度本來就不同。）
