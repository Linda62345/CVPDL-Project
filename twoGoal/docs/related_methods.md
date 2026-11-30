# 其他做法調查：頂會論文怎麼處理「多個條件 / 物理目標 / 規劃 + 影片生成」

日期：2026-11-30。目的：除了 B1（規劃器把兩個目標轉成一個 goal force），還有哪些做法可以讓 Goal Force 同時滿足兩個目標。

## 一、五類做法

| 類別 | 代表論文（會議） | 核心想法 | 套到我們的題目 | 符合 Goal Force 精神嗎 | 成本 |
|---|---|---|---|---|---|
| **1. 組合條件（多個條件相乘）** | Composable Diffusion（Liu et al., ECCV 2022）；Composer（ICML 2023）；Style-A-Video、MVOC（影片） | 每個條件各算一次去噪預測，再用 classifier-free guidance 加起來（等於「條件 1 **且** 條件 2」），不用訓練 | 每一步分別用「A 的目標力」和「B 的目標力」跑一次 ControlNet，把兩個預測組合起來 | ✅ 兩個都還是 goal force，模型自己規劃；每個條件都在訓練分布內，不像 4.1 把兩個光點塞進同一個通道 | 每支影片約 1.5–2 倍時間；要改 pipeline |
| **2. 分時段 / 多事件控制** | SwitchCraft（CVPR 2026）；DiTCtrl（CVPR 2025） | 不同時間段用不同的 prompt 或注意力控制，做出「先 A 事件、再 B 事件」 | 前半段：caption 寫「母球撞 A」+ A 的光點；後半段：寫「A 撞 B」+ B 的光點（就是你之前問的「先撞 A 再撞 B」） | ✅ | 要改注意力或 prompt 切換 |
| **3. 先模擬、再生成（外部規劃）** | PhysGen（ECCV 2024）；PhysCtrl（NeurIPS 2025）；PSIVG（2026/03）；PhysAgent、CausalMotion（2026） | 先用物理模擬器算出運動，再用影片模型把它「畫」出來 | 規劃器算出軌跡，再用軌跡或光流控制影片 | ✗ 模型不做規劃（和 B2 同一類，使用者決定不做） | 要另外下載軌跡控制模型 |
| **4. 推論時引導 / 搜尋** | Diffuser（ICML 2022，用目標函數的梯度引導取樣）；Frame Guidance（2025）；CachedSearch 等 test-time search（2026） | 生成時用一個可以打分數的目標（例如「B 有沒有往箭頭方向動」）來引導或挑選 | 多抽幾個 seed，用球的追蹤當驗證器挑最好的（=4.2）；或用梯度引導（14B 模型太貴） | ✅ | Best-of-N：N 倍時間 |
| **5. 影片當規劃器 + 驗證 / 反推動作** | UniPi（NeurIPS 2023）；Video Language Planning（ICLR 2024） | 影片模型先「想像」出計畫，再驗證或反推動作 | 和 4 類似：生成候選影片，再用物理模擬器檢查哪支合理 | ✅ | 同上 |

（另外還有「用雙目標資料微調」，也就是 Goal Force 原作者的做法，計劃書的 4.4，需要雲端 GPU。）

## 二、建議

依照「符合 Goal Force 精神 + 5090 做得到 + 有新意」排序：

1. **B1：規劃器把兩個目標編譯成一個 goal force**（已經在計畫中）。
2. **組合條件（類別 1）**：兩個目標各當一個條件，在取樣時用「且」組合。
   - 不用訓練；
   - 每個條件都在模型的訓練分布內；
   - 可以直接和 4.1（把光點塞進同一個通道）比較。
   - 目前沒有找到有人把 composable guidance 用在物理目標力上，可能是新的組合。
3. **分時段（類別 2）**：A 的光點和 caption 在前半段，B 的在後半段。對應使用者提出的「先撞 A 再撞 B，不是同時動」。
4. Best-of-N + 驗證器（類別 4）：等前面幾個方法有「接近成功」的結果時，再用來提高成功率。

## 三、要注意的地方
- 會議出處，目前確認過的有：
  - ECCV 2022（Composable Diffusion）、ICML 2022（Diffuser）、ICML 2023（Composer）、NeurIPS 2023（UniPi）、ICLR 2024（VLP）；
  - ECCV 2024（PhysGen）、NeurIPS 2025（PhysCtrl）；
  - CVPR 2025（DiTCtrl）、CVPR 2026（SwitchCraft、Goal Force、CoECT）。
- PSIVG、CachedSearch、Frame Guidance 目前只確認有 arXiv 版本。
- 正式寫論文前，要逐篇讀過、確認細節。

## 參考連結
- PhysGen: https://arxiv.org/abs/2409.18964
- PhysCtrl: https://proceedings.neurips.cc/paper_files/paper/2025/file/f53fd88a4340063ecd258c0ae9948b40-Paper-Conference.pdf
- PSIVG: https://arxiv.org/abs/2603.06408
- Composer: https://arxiv.org/abs/2302.09778
- Style-A-Video: https://arxiv.org/abs/2305.05464
- MVOC: https://arxiv.org/abs/2406.15829
- SwitchCraft: https://openaccess.thecvf.com/content/CVPR2026/papers/Xu_SwitchCraft_Training-Free_Multi-Event_Video_Generation_with_Attention_Controls_CVPR_2026_paper.pdf
- DiTCtrl: https://cvpr.thecvf.com/virtual/2025/poster/33755
- Frame Guidance: https://arxiv.org/abs/2506.07177
- Diffuser slides (ICML 2022): https://ICML.cc/media/icml-2022/Slides/18291.pdf
- UniPi: https://arxiv.org/abs/2302.00111
- Video Language Planning: https://arxiv.org/abs/2310.10625
