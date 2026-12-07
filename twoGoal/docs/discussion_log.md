# 討論紀錄

依日期記錄討論內容、決定和待辦。最新的放最上面。

---

## 2026-11-29

### 進度
- 建立 `proposal/` 資料夾，放入提案原文（`proposal.md`）。
- 環境已就緒：`goal-force/venv`（torch 2.8.0+cu128）、Wan2.2 base 權重、Goal Force checkpoint `step-3000`。
- Base model demo 在 RTX 5090 上跑通，需要 `enable_vram_management(vram_limit=16)`，50 步約 16 分鐘。
- 已讀 Goal Force 論文（`goal-force/paper/`）。

### 讀論文 / 程式碼時和提案相關的發現
- Goal Force 推論每列只能有一種力（direct 或 goal），且只有一個 target 座標，所以雙目標無法直接塞進一筆輸入。這也是提案第四節第 3 點用 caption 做「文字橋接」的原因。
- 控制訊號 channel 1 是一顆移動的高斯光點；若要實驗「兩支箭頭同時放進 channel 1」，模型訓練時沒見過這種輸入，屬於分布外，需要實測。
- 力的大小是資料集內正規化的相對值（30–400），不是物理單位；提案中的「強度區間」要對應這個尺度。
- 訓練資料的滾球場景（`balls_6k`）有 projectile / target / distractor 的座標與質量，可以拿來參考碰撞設定（提案第五節）。

### 撞球照片初步檢視（`photos/`，編號照檔名尾數 _1 ~ _8）

| # | 尺寸 | 視角 | 球 | 干擾物 | 適合第一個里程碑？ |
|---|---|---|---|---|---|
| 1 | 1477×1108 | 斜角，透視明顯 | 3 顆：白、紅、黃（開侖桌） | 遠處有人持桿 | ✅ 三球、乾淨 |
| 2 | 1300×1260 | 斜角 | 15+ 顆司諾克球（含藍球） | 球桿、手 | ⚠️ 球太多 |
| 3 | 526×350 | 斜角 | 3 顆：白、紅、黃（開侖桌） | 球桿、人 | ✅ 三球，但解析度低，放大到 832×480 會糊 |
| 4 | 1200×900 | 斜角 | 紅球堆 + 白、藍、黃、橘、黑 | 手、桿 | ❌ 紅球擠成一團，碰撞太複雜 |
| 5 | 1108×1477 直式 | 強烈透視 | 白、橘、青 3 顆，球很小 | 桿 | ⚠️ 直式要大幅裁切 |
| 6 | 1567×1044 | **接近俯視** | 白 + 6 顆散球 + 三角框 3 顆 | 一支球桿橫放 | ✅ 最接近提案的俯視設定 |
| 7 | 1567×1044 | 斜角 | 兩顆白色系 + 多顆彩球 | 手、桿 | ⚠️ 兩顆白色系球可能混淆 |
| 8 | 1044×1567 直式 | 強烈透視 | 白、紅、黃 3 顆排成一線 | 手、桿 | ⚠️ 直式要大幅裁切 |

觀察：
- 只有 #6 接近俯視；其他都是斜角拍攝。2D 模擬需要「桌面座標」，斜角照片要先用桌面四角做 homography 轉換，箭頭方向也要在桌面座標和影像座標之間換算。
- 多數照片沒有藍球（只有 #2、#4 有，#6 的藍球在三角框裡）。提案的「紅球 / 藍球」可改成「目標 A / 目標 B」，依照片實際的球指定。
- Goal Force 要 832×480（1.73:1）。#1、#4 是 4:3，#3、#6、#7 是 3:2，#2 接近正方形，#5、#8 是直式。

### Baseline 計畫
- 使用者決定 8 張照片都跑。原版 Goal Force baseline 計畫寫在 `baseline_plan.md`（草稿）：每張 3 種條件（C1 只給 A、C2 A 箭頭 + caption 提 B、C3 只給 B 箭頭 + 整條鏈 caption），先跑 seed 0。
- 沿用上次 pilot 的經驗：caption 加 `The camera is static.`、不在 caption 寫結果誇飾、力 350、質量 -1。

### 預覽圖（`baseline/previews/`）
- 用 `baseline/make_inputs.py` 產生：在原圖量球心 → 裁切成 832×480 → 在影像平面用等質量碰撞近似（A 沿接觸法線走、母球沿垂直方向偏轉）搜尋 A 的箭頭角度 → 輸出 CSV 和預覽圖。
- 力道定為 100（150 時有 3 張的光點會跑出畫面）。
- #4 程式自動比較接力和開侖，開侖比較合理（白撞藍後偏轉去撞黃，藍往右）。
- 影像平面上做不到的：#3（就算經過上方顆星仍差約 17°，黃球也很靠右邊，箭頭會出框）、#6a（預期）、#8（透視很強，紅→黃與白→紅差約 114°）。#6a、#8 保留使用者原意的方向。
- #5 可行但是非常薄的切球（切球角約 80°），棕球被撞後速度很小。

### 對照提案的檢查（11/29）
- 一致：一次推動、兩個目標；寫實影片沿用 Goal Force 單一箭頭 + caption 文字橋接（提案 §四.3）；保留做不到的案例（§五）；影片評估看接觸順序、方向、物件完整（§三）。
- 不一致 1：目前 caption 寫了「誰先撞誰、經過顆星」，以及我用幾何算出來的方向，這些屬於「規劃結果」。提案 §五的寫實實驗要比較「通用的雙球碰撞描述」和「規劃器選出的具體接觸順序與方向」，目前的 caption 比較接近後者，沒有前者，所以還不是乾淨的原版 baseline。
- 不一致 2：提案的主實驗是 2D 物件狀態模擬 + 三種規劃器比較（第一目標優先、逐步篩選、共同規劃），用「只改第二支箭頭」的配對場景；目前做的是寫實影片層，而且每張圖只有一組目標，沒有配對。
- 不一致 3：提案設定固定俯視鏡頭；照片多是斜角，角度目前在影像平面算，還沒做 homography。
- 補充：開侖（母球撞 A 後再撞 B）是提案範例外的新結構，但符合 §三「允許兩次碰撞先後發生」。

### 待討論
- 規劃器 / 訓練路線的計畫寫在 `planner_plan.md`（草稿）。建議主線：2D 模擬 + 搜尋式規劃器（不用訓練）＋把規劃出的推法當成 Goal Force 的「直接力」給白球；微調 Goal Force 本體在 5090 上不可行，先不做。
- ~~照片平面的幾何判斷對斜角照片不可靠~~（11/29 使用者決定 baseline 不做 homography 重算，箭頭方向由使用者目視確認）：：#1 在照片平面看起來做不到接力，換到桌面座標後卻可行。#2、#3、#4、#5、#7 也是斜角、看得到顆星，應該都改用 homography 重算；#8 看不到桌角，沒辦法做。#3、#8 的「做不到」可能也是透視造成的假象。
- arrowB 有 5 張（#2、#4、#6b、#7、#8）的 B 箭頭會出框：B 本身就靠近畫面邊緣（剩 54–103 px），就算力道降到最小值 30（光點移動 104 px）也還是會出框，問題在球的位置不在力道。要照跑，還是調整？
- 使用者提議：箭頭改放在 B（最終物體），A 用文字描述，比較符合 Goal Force 原本「目標放最終物體、模型自己規劃因果鏈」的用法，可能是更強的 baseline。我的建議：兩種都跑（8 → 16 支，約多 2.5 小時），因為哪個強要看場景結構，而且兩者的差異本身就是結果。
- caption 裡 B 的方向要不要用文字寫出來（例如 "moves to the left"）？我的建議是要，否則第二個目標沒有被指定。
- 斜角照片要不要做 homography 轉成桌面座標？還是第一版只用接近俯視的照片？
- 第一個里程碑的三球場景要用哪張照片？（候選：#1、#3、#6）
- 「紅 / 藍」是否改成「目標 A / B」？
- #6 使用者指定接力 白→右綠→紫，但量測後發現：(1) 桌上球桿擋在白球和右綠/紫之間；(2) 綠被撞後無法往紫的方向走（差約 121°）。要 (a) 照跑當作「做不到」的對照案例，(b) 換成可行的 白→左綠→黑，還是 (c) 兩個都跑？圖：`figs/p6_paths.jpg`
- C2/C3 的 caption 要依結構分兩種寫法（接力 vs 開侖）。

### 決定
- 11/29 goal 批次 02:27 開始生成（模型載入 24.7 分鐘）。`baseline/after_goal.sh`（nohup）會在 goal 跑完後：把權重複製到本機家目錄 `~/gf_weights/`、驗證大小後用 symlink 接回（網路磁碟原檔改名為 `*_nfs_backup`，不刪），再自動開跑 order 批次。log：`baseline/logs/after_goal.log`。
- 11/29 02:02 開跑第一批：goal caption（arrowA + arrowB，16 支，seed 0）。`bash baseline/run_baseline.sh goal`，輸出 `baseline/outputs/goal/`，log `baseline/logs/run_goal.log`。order 之後用 `bash baseline/run_baseline.sh order` 跑到 `baseline/outputs/order/`（goal 和 order 的輸出檔名會一樣，所以必須分資料夾）。
- 11/29 baseline 不做 homography / 桌面座標重算（使用者判斷意義不大）。箭頭方向以使用者目視為準，有錯就直接指出修正（例如 #1）。「做不到」的標記只當參考。
- 11/29 新增 caption 版本「只寫接觸順序」（order）：`母球推一次，先撞到 A，之後 B 被撞到`，不寫方向，也不指定 B 是被誰撞（讓模型自己決定接力或開侖）。對應提案 §五「通用的雙球碰撞描述」，也和論文範例 caption 的寫法一致。第一輪改成 2 種箭頭 × 2 種 caption × 8 場景 = 32 支，檔名 `<場景>_<arrowA|arrowB>_<goal|order>.csv`。
- 11/29 pool1 修正：使用者指出紅球應往右下（朝白球）。用桌面四邊做 homography 換到桌面座標後，黃→紅→白接力可行（切球角約 69°），紅球在畫面上約 353°。改成接力。
- 11/29 第一輪 baseline 改用「只寫目標」的 caption：只說明推母球一次、A 和 B 各自要往哪動，不寫接觸順序和打法。arrowA / arrowB 用同一句 caption，差別只在箭頭放哪顆球。原本含規劃的 caption 保留在 `scenes_summary.json` 的 `plan_caption`，留給之後「寫出規劃」的條件。
- 11/29 兩種 baseline 都跑：arrowA（箭頭在 A、B 用文字）和 arrowB（箭頭在 B、A 用文字），8 場景 × 2 = 16 支，seed 0，力道 100。檔名 `baseline/data/<場景>_arrowA.csv`、`_arrowB.csv`。
- 11/29 推論腳本改用 `reproduce/goal-force` 的修改版（VRAM_LIMIT_GB、--seeds、--output_dir、可續跑），已複製到 `goal-force/scripts/inference/inference_goal_force.py`；不設定新參數時行為和原版相同。
- 11/29 刪除 pool6a（白→右綠→紫），#6 只跑 6b。
- 11/29 baseline 只跑一種條件、seed 0：箭頭放在 A（母球後第一個會動的球），caption 用同一個模板描述整個計畫，B 的目標只用文字說明。力道降到 150（使用者擔心球被推出框外）。
- 11/29 使用者調整角色：#1 黃→紅、白（母球改黃球，因為人和桿在黃球上）；#2 白→紅、綠；#3 白→黃→紅；#4 白→藍，黃也要動；#6 白→綠→紫。#5、#7、#8 照原計畫。
- #6 caption 寫成用「另一支球桿」擊白球，桌上那支球桿保持不動。
- 因此出現兩種結構：接力（C→A→B）和開侖（C 撞 A 後再撞 B）。#1、#2、#3 判斷為開侖。
- 場景以撞球為主（白球 + 紅球 + 藍球的雙目標設定）。使用者準備了 8 張撞球照片，待放進專案。

## 2026-11-29（下午）Baseline 結果
- goal、order 兩批都跑完（32/32）。權重已經搬到 `~/gf_weights` 並用 symlink 接回；網路磁碟上的原檔保留為 `models_nfs_backup` 和 `*.nfs_backup`，**還沒刪**。
- 模型載入時間從 24.7 分鐘降到 6 分鐘。
- 結果整理在 `baseline/results/`（README.md、results.csv、sheets/）。
- 重點：
  - 雙目標 0/32；
  - 箭頭放在 B 時，有 8/16 支的母球跳過 A，直接去撞 B，caption 寫了順序也一樣；
  - 箭頭放在 A 時，A 常常被撞到，但不會把 B 撞出去；
  - 瑕疵很多：分裂、消失、黏住、憑空出現球桿。
- 待討論：NFS 備份要不要刪；下一步是否開始做路線 A 的 2D 模擬 + 規劃器。

## 2026-11-29（下午）路線 B 會不會偏離 Goal Force 的方向？
- 使用者的疑問：路線 B（規劃器 → 直接力）把「規劃」從影片模型拿走了，和 Goal Force「讓模型自己規劃因果鏈」的主張不一樣。
- 查到的 2026 相關工作都是「外部推理 → 引導影片生成」，路線 B 會跟它們擠在同一塊：
  - CoECT（CVPR 2026，arXiv 2603.09094）
  - Visual-Semantic Chain-of-Events（arXiv 2609.00656）
  - CausalMotion（arXiv 2606.14317）
  - PhysAgent（arXiv 2607.16355）
  - K2V（arXiv 2611.17324）
- 沒找到「多個 goal force／多目標」的 Goal Force 後續工作。
- 維持 Goal Force 方向的選項：
  - (a) 零樣本：在通道 1 同時放兩個目標力光點；
  - (b) 抽多個樣本，用追蹤器當驗證器挑出成功的（test-time search）；
  - (c) 用兩個目標的資料微調（路線 E）。
- 建議：先做 (a)。路線 B 改當對照組，用來回答「隱式規劃 vs 外部規劃」。待使用者決定。

## 2026-11-29（傍晚）決定先做 (a) 雙箭頭；寫計劃書 v2
- 新資料夾 `dual/`（後來移到 `proposal/dual/`）：
  - `make_dual_inputs.py`：沿用 baseline 的場景和角度。
  - `data/<scene>_dual_{goal,order}.csv`：每個場景兩列，A 一列、B 一列。
  - `previews/`：預覽圖。
- 預覽圖右半邊是用 Goal Force 自己的 `_generate_control_video` 產生、合併後的真實控制訊號；確認通道 1 有兩個光點，通道 0 是空的。
- 還沒做：推論腳本要加 `--merge_rows`，把兩列合併成一支影片。等使用者看過預覽再改。
- 計劃書 v2：`proposal/research_plan_v2.md`。主軸改成「隱式規劃能不能處理兩個目標，外部規劃能補多少」，原本的規劃器改成對照組。

## 2026-11-29（晚上）開跑雙箭頭 4.1
- 使用者提出 pool4 的 A（藍球）應該往左上，也就是白→藍→黃接力。
  - 影像平面上藍→黃的方向是 107°，切球角約 85°，很薄。
  - 照使用者的判斷新增場景 `pool4chain`（A=B=107°）；原本的開侖版 `pool4` 保留，用來和 baseline 比較。
- 使用者的疑問：「應該先撞 A 再撞 B，兩個不是同時動吧？」
  - 回覆：Goal Force 的目標光點在訓練時本來就是從第 0 幀開始動，不代表真正被撞的時間，所以同時出現符合訓練分布。
  - B 光點延後出現的版本，之後當 4.1 的變體來跑。
- goal、order 兩種 caption 都跑：9 個場景 × 2 = 18 支，預計約 6.5 小時。
- 推論腳本新增 `--merge_rows`：
  - 把同一個 CSV 的所有列合併成一個控制訊號：相加後裁到 [0,1]；
  - 第二個目標在 `-with-prompt` 影片裡用橘色箭頭畫出來；
  - 檔名加上 `__goal2_...`。
  - 改之前的版本備份在 `dual/inference_goal_force.before_merge_rows.py.bak`。
- 執行：`proposal/dual/run_dual.sh`，用 nohup 在背景跑；輸出在 `dual/outputs/{goal,order}`，log 在 `dual/logs/`。
- 順序：GPU 先跑 4.1；GPU 在跑的時候，用 CPU 寫 4.3 的 2D 模擬器和規劃器；4.2（Best-of-N）等看完 4.1 的結果再決定。

## 2026-11-30 雙箭頭 4.1 結果
- 18/18 支生成完成；每支約 21 分鐘，最後一支在 11/29 22:33 跑完。
- 結果在 `proposal/dual/results/`。
- 雙目標成功 0/18。
- 第二個目標幾乎被忽略：13/18 支在像素上比較接近 baseline arrowA。
- 最接近成功的是 pool2 goal：白→紅→走到綠旁邊，順序對，但綠球沒動。
- pool4 和 pool4chain 的 order 版本幾乎一樣，表示控制訊號的影響比 seed 和 caption 弱。
- 建議：4.2（Best-of-N）的優先度降低；改做 4.3（模擬器 + 規劃器），並用 4.3 規劃出的直接力測試影片模型能不能演出來。可以另外考慮做 seed 變異測試。待使用者決定。
- 使用者認為最成功的是 pool8 dual order。細看幀之後：
  - 白球在 t≈24 撞紅球，紅球幾乎沒動，白球反彈；
  - 白球在 t≈46 撞黃球，黃球往左下出框，B 方向對。
  - 和 baseline 比：arrowA 只撞紅球、arrowB 直接撞黃球，這支是兩者的組合，是第二個箭頭確實有作用的例子。
  - 細看的幀存在 `dual/results/pool8_order_fine_frames.jpg`。

## 2026-11-30 新 prompt（dual_new_prompt）+ 規劃器 v0
- 使用者重新理解撞球的走法後，修改 pool1–4 的設計，全部改成「母球撞 A，母球自己再去撞 B」（開侖）：
  - pool1：黃→紅，黃再→白（原本是紅球去撞白球）。
  - pool2：白→紅→綠。
  - pool3：白→黃，彈到角落附近的顆星，再→紅。
  - pool4：白→藍→黃。
- 做法：
  - 新資料夾 `proposal/dual_new_prompt/`，不改 dual/；
  - 箭頭方向用 solve(carom)；
  - caption 寫出母球的路徑；
  - 預覽圖：`previews/all_dualnew.jpg`。
  - `run_dualnew.sh` 已寫好、**還沒跑**（使用者說晚點再跑）。
- 注意 pool1：在照片平面上，黃球撞紅球後要轉超過 90° 才能去撞白球，沒有加旋轉或顆星做不到（誤差 37°）。之前用 homography 判斷的是「接力」可行，開侖沒有確認過。
- 規劃器 v0（`proposal/planner/`）：
  - 調查報告：`report.md`；
  - 2D 向量化模擬器：`billiards2d.py`，3600 個候選約 2.5 秒；
  - 三種規劃器加配對實驗：`planner.py`。
- 結果（15 組配對）：
  - 配對成功率：first 0%、seq 27%、joint 100%（100% 是建構保證）；
  - 雜訊下成功率只有 13–20%，表示雙目標非常要求精度。
- 下一步候選：
  - 真實照片的 homography 接上 v0；
  - 路線 B：直接力；
  - 把穩健性放進 joint 的評分；
  - 訓練攤銷式 MLP。
- 使用者要求 dual_new_prompt 放完整的 8 張圖；pool1 不改。
  - pool5–8 沿用原本的接力設計（母球→A，A 再→B），caption 改成同樣「寫出路徑」的寫法，箭頭和 dual/ 相同。
  - 預覽圖已更新；`run_dualnew.sh` 改成 8 支（約 3 小時），還沒跑。

## 2026-11-30 路線 B 還算不算 Goal Force？
- 使用者的疑問：「把規劃結果當成白球的直接力」還符合 Goal Force 嗎？
- 回答：
  - 直接力是 Goal Force 模型本身有訓練、官方也支援的模式，但那等於 Force Prompting 的用法，規劃不是模型自己做的，所以不符合 Goal Force「目標條件化」的精神。
- 提出折衷：B1「把兩個目標編譯成一個 goal force」。
  - 規劃器算出：要讓 B 也達成，A 應該被推往哪個精確方向、多大力，然後只給模型這一個 A 的目標力。
  - 「母球怎麼打到 A」仍然由模型自己規劃，保留 Goal Force 的用法。
  - baseline 的 arrowA 其實就是這個做法的粗略版本（照片平面上的幾何）：A 被撞到的有 10/16，但 A 帶動 B 的是 0。
  - B2（直接力）改當對照組，用來測影片模型「執行」的上限。
- 待使用者決定。
- 使用者決定：**不做 B2（直接力）**；做到 B1 為止；先查頂會論文還有哪些其他做法。
  - 這輪沒有啟動任何 GPU 工作（使用者中斷了 dual_new_prompt 的開跑）。
- 調查寫在 `proposal/related_methods.md`，分成五類：組合條件、分時段、先模擬再生成、推論時引導或搜尋、影片當規劃器。
- 建議：
  - B1 之外，加做「組合條件」：A、B 兩個目標各當一個條件，在取樣時用 CFG 組合，不用訓練；
  - 以及「分時段」：A 在前半段、B 在後半段。

## 2026-11-30 回到原提案：先模擬再生成
- 使用者表示，原本最想做的就是「先模擬再生成」，問這樣是否比較符合 world model。之前可能是改變了主意，或沒注意到這一點。
- 確認：原提案（proposal.md §一、§四）本來就是這個架構：
  - 物件狀態 world model 預測軌跡、碰撞、衝量；
  - 規劃器選出兼顧兩個目標的動作；
  - 先播放 2D 物理預覽，再用 Goal Force 生成寫實影片。
- 定位：
  - 主貢獻：顯式的 world model + 雙目標共同規劃，用配對實驗驗證。
  - Goal Force 的角色：寫實影片的「渲染器」。
  - 隱式做法（baseline、4.1、組合條件、分時段）改當比較組。
  - 和 PhysGen、PhysCtrl 的差別：它們都是單一力，我們是兩個目標加上規劃。
- 待使用者決定：B2（直接力）要不要恢復；research_plan_v2 是否改寫成 v3。
- 使用者決定：**B1、B2 都做**；計劃書改成 v3，寫在 `research_plan_v3.md`，v2 保留。
- 使用者問：B2 可以再加一個目標力嗎？
  - 查證：論文 §3 寫明訓練時每支影片「直接力或目標力只給一種，另一種歸零」；訓練腳本也是 p_mask_direct=0.5、p_mask_indirect=0.5，兩者加起來是 1，所以一定會遮掉其中一種。README 也要求推論時每列只能有一種力。
  - 所以「直接力 + 目標力」是**分布外**的輸入，技術上可以用 `--merge_rows` 做到（通道 0 放直接力、通道 1 放目標力）。
  - 建議把它當探索性的加做 **B2+**，目標力放在 B（模型演不出來的就是第二段）；純 B2 仍然是主要條件。
- 更正：使用者說的「B2 再加一個目標力」，意思**不是**「直接力 + 目標力一起輸入」。
  - 使用者的意思是：系統的輸入是目標力，world model 由目標力算出直接力，再把直接力交給 Goal Force。
  - 確認這和論文的兩種能力（Goal → Plan、Action → Outcome）一致，B2 成立。
  - B2+ 從計劃書 v3 移除。

## 2026-11-30 下午：開跑（使用者去寫作業）
- 13:2x 開跑 dual_new_prompt（8 支），PID 823893。
- B1、B2 的準備，放在 `proposal/plan_to_video/`（見 README）：
  - 直接在影像平面上規劃：大部分照片看不到完整的桌角，而且使用者之前決定不做 homography。
  - world model 改到 v1：記錄顆星次數，舊版備份在 `planner/billiards2d_v0.py`。
  - 規劃器加了三項：
    - 限制「母球第一個碰到 A」；
    - 顆星次數 0→1→2→3 逐步放寬；
    - 穩健性：取方向 ±1° 內的最小餘裕。
  - 速度範圍改成 0.15–1.2 m/s，因為畫面只有約 1 m 寬。
  - 8 個場景都找到雙目標的解；不碰邊框就有解的只有 pool4、pool7。
- 排程：
  - `run_plan.sh`：等 dual_new_prompt 跑完，再跑 B1 → B2；
  - `after_all.sh`：B2 跑完後自動做縮圖。
  - 預計 dual_new_prompt 約 16:30 跑完、B1 約 19:30、B2 約 22:30。

---
## 2026-12-01 整理成團隊 repo（CVPDL-Project）

- 使用者決定：GitHub repo 名稱 `CVPDL-Project`；其他組員之後自己新增子題資料夾；repo 根目錄放在本機 `CVPDL/project/CVPDL-Project/`（使用者同意寫入 twoGoal 以外）。
- 實驗狀態：dual_new_prompt 8/8（11/30 16:29）、B1 8/8（19:29）、B2 8/8（22:27）都跑完，縮圖已產生，待評分。
- 搬動對照（舊 → 新，同一個檔案系統，只是改名）：
  - `twoGoal/goal-force/` → `CVPDL-Project/goal-force/`（不進 git；venv 裡寫死的路徑已改，diffsynth、torch 可正常 import）
  - `twoGoal/baseline/` → `twoGoal/experiments/01_baseline/`
  - `proposal/dual/` → `experiments/02_dual/`；`proposal/dual_new_prompt/` → `experiments/03_dual_new_prompt/`
  - `proposal/planner/` → `experiments/04_planner_sim/`；`proposal/plan_to_video/` → `experiments/05_plan_to_video/`
  - `proposal/photos/` → `twoGoal/data/photos/`；其餘文件 → `twoGoal/docs/`（v2 計劃書 → `docs/archive/`）
- 程式路徑全部改成相對路徑（EXP = experiments/、REPO = CVPDL-Project/）。驗證：在暫存區重跑四個 make_*_inputs.py，產出的 data/ 和原本完全一樣。
- 本紀錄以上的舊段落保留原本的路徑寫法（歷史紀錄，不改）。
- 新增：根目錄 README（協作規則）、`.gitignore`、`setup/install.sh`、`setup/goal-force.patch`（goal-force 固定在 commit 2d0209d，只改 inference_goal_force.py 加 --merge_rows）、`common/`、`twoGoal/README.md`。
- `run_plan.sh`：改成 dual_new_prompt 的 log 不存在時不等待（別人 clone 下來沒有 logs）。

---
## 2026-12-02 權重搬到 /service/flux，改用 symbolic link

- 使用者把權重從 `~/gf_weights` 移到 `/service/flux/linda623458/gf_weights/`（models/ 118 GB、checkpoints/goal_force/step-3000.safetensors），要求善用 symbolic link。
- 改了 3 個連結（原本都指向已不存在的 ~/gf_weights）：`goal-force/models`、`goal-force/checkpoints/goal_force/step-3000.safetensors`、`goal-force/checkpoints/wan2.2_controlnet_canny_edge/models`。驗證：checkpoint 可以讀（292 keys），models/Wan-AI 可以列出。
- `setup/install.sh` 新增 `GF_WEIGHTS=<資料夾>`：同一台機器的組員用連結共用權重，不重新下載；`setup/README.md` 補說明。
- 同學提供的 dataset `twoGoal/datasets/billiards_goal_force/`（8 場景 × blured/not_blured × cue/scene caption，單一目標力、力道 350、補黑邊）已檢視，待決定：B 目標怎麼補、跑哪些版本、是否移到 common/datasets/。
- 使用者同意後刪除 baeir0 上重複的權重：goal-force/models_nfs_backup/（118 GB，和 flux 的 models/ 檔名、大小 18/18 相同）、checkpoints/goal_force/step-3000.safetensors.nfs_backup（7.5 GB，cmp 逐位元組相同）。goal-force/（不含 venv）剩 7.2 GB。

---
## 2026-12-02 評分：dual_new_prompt、B1、B2

- 雙目標成功：dual_new_prompt 0/8、**B1 1/8（pool8）**、**B2 1/8（pool7）**；之前 baseline 0/32、dual 0/18。
- B2 第一段最準（8/8 照規劃出發、7/8 撞到 A）；B1 常常不是母球去撞 A（A 自己動或別的球當母球）。
- 寫出路徑的 caption（dual_new_prompt）沒有比 dual 好。
- 規劃靠畫面邊框反彈的場景（pool1、2、3、8）不可能照演；不碰邊的 pool4、pool7 中，B2 pool7 成功。
- 限制：1 seed × 8 場景，人工評分；B1、B2 同時改了箭頭和 prompt。
- 詳細：`experiments/03_dual_new_prompt/results/README.md`、`experiments/05_plan_to_video/results/README.md`。

---
## 2026-12-02 research_plan_v4：修正力道問題（使用者：「四步都做」，睡前同意）

- 使用者同意這次 `pip install pooltool-billiards`（下次仍要先問）。裝進 goal-force 的 venv 會讓 numpy 2.5.4 降到 2.3.5，所以改裝在獨立的 `CVPDL-Project/.venv-pooltool/`（pip 快取在 `.cache/pip`），goal-force 環境沒動。
- 使用者指出：05 的 pool2 規劃讓母球往後打、撞畫面下緣反彈，根本不可能 → v2 不允許靠邊框反彈，做不到就標 infeasible。
- 使用者允許讀 CVPDL-Project 裡任何資料夾。
- 第 2 步力道校準（16 支）：**力道幾乎控制不了距離**（力道 30 和 200 母球都走約 470–510 px），影片中減速度約 50.8 px/s²。
- 第 1 步規劃器 v2（07_plan_v2）：用校準的減速度、不碰邊 → 只有 pool4、pool7 可行。
- 第 3 步 pooltool：2D 規劃 → pooltool 驗收，共同規劃 30/30 → 7/30；直接用 pooltool 規劃 26/30、配對 13/15、雜訊下 38.7%。
- 第 4 步：推論程式新增 `--delay_goal`（已更新 setup/goal-force.patch，在 main）。
- GPU：B2v2、B1v2、B1delay × pool4、pool7 × seed 0/1/2（18 支）執行中。

---
## 2026-12-02 計劃書 v5：兩個 world model，一個動作

- 使用者要求：查論文，讓研究更像 world model、不無聊、有創新 → 寫成 v5，影片跑完先做驗收迴圈。
- 文獻：沒有找到 2026 年「一個動作、多個物理目標」的影片 world model 研究；PSIVG（CVPR 2026）是模擬器在迴圈內生成；Video-T1、SketchVerify、GEOPHYS 是驗證器 + 多次取樣；Vid2Sid、PhysiCalWorld 是用影片校準模擬器。
- v5 三個貢獻：(1) 驗收迴圈 simulate→generate→verify→re-plan；(2) 讓模擬器的物理對上影片模型（系統識別）；(3) 判斷可不可行 + 提出替代目標。
- E2 驗證器（08_verify_loop/verifier.py，三顆球追蹤）在 24 支人工評分過的影片上：雙目標成功判斷 24/24 一致（2 支成功都找到、0 誤判），子項目 88–96%。

---
## 2026-12-02 晚：驗收迴圈、提早驗證的結果

- 07 的 18 支 16:36 跑完；預覽實驗 18:57 跑完（6 支、30 個預覽）。
- E1（自動判斷，待人工確認）：B2v2 pool7 3/3 成功、pool4 0/3；B1v2、B1delay 0/12（pool7 都是 A 自己動）。每組 3 個 seed 結果都一樣，best-of-3 沒有幫助。
- E1b：加預覽不改變最後影片（逐像素相同）；第 20 步預覽和最後影片 5/6 一致，第 20 步就停可以省約 37% GPU 時間。
- 待辦：人工確認 18 支（特別是 pool7 那 3 支成功，追蹤有抖動）→ `08_verify_loop/results/human_labels.csv`。

---
## 2026-12-03 凌晨：允許碰邊、每個場景都跑

- 使用者：不碰邊不一定要規定，看模型能不能自己判斷是不是牆壁；每個場景都要跑；一個 pool 一個資料夾。
- 07 規劃器改成先找不碰邊，沒有才允許碰邊 1–2 次 → pool2、3、5、6b、8 可行，pool1 仍不可行（最佳努力）。
- 補跑 54 支（6 場景 × 3 條件 × 3 seed），排在 E4 那批之後；影片放 `07_plan_v2/outputs/<場景>/<條件>/`。
- E4 的替代目標（09）仍是不碰邊的版本；碰邊之後 pool5、6b 的原始目標也變成可行，可以和替代目標比較。
- 使用者：「也跑太多隻了吧」→ 補跑改成 14 支：B2v2 × 6 個新場景 × seed 0 + B2naive（母球直接瞄準 A 的對照組）× 8 場景 × seed 0。B1 不再補跑。

---
## 2026-12-03 早上：所有實驗跑完

- 使用者：「有辦法把規劃器變成類似 ML 的規劃嗎」→ 新增 `experiments/10_learned_planner/`：
  - 神經 world model + 攤銷式規劃網路，用 CPU 訓練；
  - 前 20 個候選 + 模擬器驗證 91%，比窮舉快 14 倍。
- 微調影片模型：目前只有約 200 支生成影片，而且大多失敗，資料不夠，所以沒做。
- E4 影片：pool5 的替代目標 1/3 成功，pool6b 0/3。
- 補跑 14 支：
  - 碰邊的規劃 0/5 照演，模型不把邊框當牆壁；
  - B2naive 2/8 vs B2v2 1/8，規劃的貢獻不能主張；
  - pool2 模擬說做不到，影片卻做到。
- 修正：45° 門檻太寬；20° 時 seed 會影響結果，best-of-N 有用。
- 待辦：真人確認（清單在 `experiments/REVIEW.md` 第七節）；報告主軸改成「為什麼做不到」的分析 + 工具。

---
## 2026-12-04 下午：拉回原始目標（實驗 11）

- 使用者：「再做一些實驗看有沒有更好，要 align 最一開始的目標，不要走歪。」
- 對照 `proposal.md`，走歪的地方：配對實驗（只換 B 的箭頭）在影片上沒做過；成功定義拿掉了方向；共同規劃 vs 第一目標優先沒有正式比；實驗 10 偏向把規劃器做快。
- 使用者的決定：
  - 每個照片場景都要做；先用 world model 規劃再生成，**規劃不用 Goal Force**，要用 world model 的方法；
  - world model 用「學 Goal Force 物理」的方式（用生成影片的追蹤結果校正）；
  - 選方案 A：8 個場景都做，加上部分配對、caption 對照；這台電腦只能用到 22:00。
- 配對的第二支 B 箭頭由 world model 從做得到的範圍挑；結果同時報「順序對」和「B 方向在 45° 內」。
- 實作：`experiments/11_wm_plan/`。GF-WM 量到的三條 Goal Force 規則：母球方向很聽話但會被 A 吸過去（錯過 A 時一半會轉彎）、A 拿到的速度只有約 0.43 倍、**A 和 B 的方向主要跟著 caption 走**（45° 內 74% / 68%，物理只有 53%）。
- 因此 GF-WM 的配對規劃結果：換 B 的箭頭時推法幾乎不變（0–4°），變的是 caption。

## 2026-12-04 晚上：實驗 11 結果

- caption 對照：同一推法、caption 不寫方向 → 0/3（原本 3/3）。caption 寫方向是 B 會被撞的必要條件。
- main（GF-WM 規劃、caption 寫使用者目標方向）：1/8（pool7），比 10 差；GF-WM 對新推法預測不準。
- pair（只換 B 的箭頭 → 只改 caption）：B 跟著新方向 0/4；順序對 1/4（pool2）。
- 結論：第二支箭頭在 Goal Force 裡無法只靠 caption 換方向；全部是自動判斷，待使用者看影片確認。

## 2026-12-05 凌晨：使用者看實驗 11 的配對影片

- 使用者判 11 pair pool2（47°）、pool7（138°）成功（「這幾隻也都跑的不錯」）→ SUCCESS_VIDEOS 的 S14、S15，共 14 支成功。
- 配對的結論改成：換 B 的箭頭後順序保得住（2/4），但 B 的方向沒有跟著改（0/4）。
- 更正：11 main 和 10 的 caption 在 6/8 個場景一字不差，main 比 10 差主要是推的角度（pool8 選了另一側），不是 caption 寫法。
- 使用者要求：現在不要用 GPU。

## 2026-12-06：第五輪人工確認（07）＋規劃器白話說明

- 使用者：「`07_plan_v2/outputs/pool7/B2naive` 沒有成功」「`outputs/pool5` 沒有成功」「`outputs/pool8/B2naive` 沒有成功」，問為何 SUCCESS_VIDEOS、GUIDE 說有成功。
  - 原因：統計表把「驗證器自動判成功、使用者沒看過」的影片也算成功，只用 ★ 區分。pool8 B2naive 早已改判（S8 撤回），pool7、pool5 的 B2naive 是驗證器判成功。
  - 處理：`user_review.csv` 加 #18–20（B2naive pool7、B2naive pool5、B2v2 pool5 都是失敗），重跑 `rescore_all.py`。
    - 07 B2naive 3/8 → 1/8（只剩 pool2★）。
    - 驗證器和人工一致率 15/17 → 15/19，不一致的 4 支裡 3 支是驗證器多判成功，所以它偏樂觀。
  - 文件改成「你確認 / 自動 / 你判失敗」分開列。結論改成：07 seed 0 時規劃 2/8 vs 直接瞄準 1/8，差距小，不能下結論。
  - 待確認清單整理成 11 支（`08_verify_loop/human/README.md`）。progression 合輯已重剪，07 B2naive pool7 改成紅色失敗。
- 使用者要求把 04、07、10 的規劃器「當成小白」寫清楚 → GUIDE 新增「零之二、規劃器白話說明」。
- 使用者要求在 GUIDE 寫清楚「每個實驗吃的 input、怎麼變成目標力或直接力」→ 新增 GUIDE 0.8：CSV 欄位、一列 → 光點影片的四步（附 pool7 B2v2 的數字）、merge_rows / delay_goal、01–11 每個條件的輸入表。
  - 讀推論程式時發現：驗證模式下一列同時填直接力和目標力，兩個通道都會畫。所以「還缺的實驗」第 1 項不一定要用 merge_rows，已更新。

## 2026-12-07：第六輪人工確認＋簡報

- 使用者看完 12 支自動判成功的影片：
  - 成功的 5 支成為 S16–S20：05 B2 pool8、09 B2orig pool5 seed 1 和 2、09 B2alt pool5 seed 0、11 main pool7。
  - 失敗：02 dual_order pool5、09 B2alt pool5 seed 1、07 B2v2 pool7 seed 0 和 1。
  - 01 pool5 使用者看的是 arrowA_order（31°），判失敗；自動判成功的 arrowB_order（28.3°）還沒看。
  - 確認成功 14 → **19 支**，場景 4 → **5 個**（pool5 第一次成功，只在 09）。
  - 驗證器和人工 21/29 一致，不一致的 8 支裡 7 支是驗證器多判成功。
  - 07 B2v2 變成 2/12。seed 0 時規劃 1/8、直接瞄準 1/8，打平。
  - 剩 2 支自動判成功還沒看：01 arrowB_order pool5、10 L pool7 128°。
- 合輯重剪：progression 加了 pool5（共約 7.8 分鐘），success reel 變成 19 支（約 2.2 分鐘）。
- 期末簡報做在 claude.ai，是 Slides 類型的 artifact，以使用者的 Google Slides 初稿為基礎。
  - 補了 merge_rows 的三幀圖、01–03 的失敗原因、05 → 07 的對照表。
  - 名詞改成 forward model / planner / propose-then-verify。

### 12/07 簡報影片改成 2x2 短版
- 使用者覺得 success_progression_pool*.mp4 太長（1.2–2 分鐘）。決定：每個場景只挑 4 個關鍵設定，2x2 同時播兩次，約 15 秒（`experiments/compilation/make_grid.py` → `success_grid_<場景>.mp4`）。不把全部設定塞進同一個畫面：一個場景 12–20 支，每格會太小。
- 放進來的成功都是使用者確認過的；標籤只寫 SUCCESS / FAIL（使用者要求不標是否人工確認）。舊的長版影片保留。
- pool7 的 4 格：05 B1 失敗（母球沒動）、10 幻覺、11 capgeneric、11 pair（先換 07 B2v2 seed 0，使用者覺得看起來有點成功，改用 05 B1）。
