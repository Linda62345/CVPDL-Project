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

## 2026-12-08：實驗 12 計劃（閉環規劃器）
- 使用者想做實驗 12，目標是 8 個場景都成功，**所有場景都要跑**；要求只參考頂會論文；GPU 可以用了。
- 診斷（CPU）：pool1、pool3、pool6b 從來沒成功，白球幾乎都碰到 A，但 B 從沒被撞到。A–B 距離 10–26r，成功過的場景都在 8.4r 以內。
- 第一版草稿：直接力 + B 的目標力光點（`12_closed_loop_planner/draft_dot_on_B/`）。使用者覺得會很不穩（模型沒看過兩個通道同時出現），希望做「很厲害的規劃器」→ 不採用，沒產生影片。
- 採用：閉環規劃器，把 Goal Force 本身當 world model。動作 = 角度、力道、caption 寫法、seed；每次試打只跑到第 20 步預覽，用追蹤算連續分數；surrogate + Bayesian optimization 挑下一個，最後 CEM 細調；每個場景最多 12 次。依據：NWM（CVPR 2025）、DINO-WM（ICML 2025）、Video-T1（ICCV 2025）、Ma et al.（CVPR 2025）、Snoek et al.（NeurIPS 2012）、PlaNet（ICML 2019）。
- 先做 CPU 的第 1 步（軌跡資料、驗證器校準、surrogate 離線檢查），結果給使用者看了才用 GPU。
- 這台機器是 RTX 4090，看不到原本的權重（`/service/flux`）。使用者要求大型檔案只能放在專案資料夾 → 權重下載到 `goal-force/models/`、`checkpoints/`，快取在 `goal-force/.cache/`。
- goal-force 新增 `--stop_after_preview`（只加參數，預設行為不變；patch 已更新）。
- 使用者要求規劃器做兩個版本：直接力版（12D，比較準）和目標力版（12G，比較符合 Goal Force）。同一套閉環流程、同樣試打次數；12G 規劃光點放 A 或 B、方向、力道、延後幀數。先前開環時 seq_ok 直接力約 31%、目標力約 6%（驗證器自動判斷）。
- 使用者希望 pool1、pool3 加大力道（「有些是因為力量不夠」）。06 校準顯示只有 400 那一段有作用。12D：pool3 搜 235–400（先前 235.1）、pool1 搜 400–500（超出訓練範圍，分開統計）；先做小實驗：pool1 400/450/500、pool3 235.1/320/400，各一支第 20 步預覽。
- 使用者問試打會不會很浪費時間 → 改成「邊跑邊檢查」：同一次生成在第 5、10、20 步檢查，明顯失敗就停，第 20 步判成功就直接跑完（不用重跑）。依據 Video-T1（ICCV 2025）。預估兩個版本合計從 22–28 小時降到約 12–16 小時。停止門檻先用 08、09、11 已有的預覽驗證，寧可多跑也不要誤殺成功的影片。
- 第 1 步（CPU）結果：
  - 146 支舊影片整理成資料（`12_closed_loop_planner/data/dataset.json`）。
  - 驗證器在使用者判過的 30 支上約 70–73%，換規則只是在多判 / 漏判之間取捨 → 最後要人工確認。
  - 邊跑邊檢查：第 20 步「分數 < 3.0 就停」停掉 36/41 失敗、0 誤殺；第 5、10 步預覽太糊，不能用 → 只在第 20 步停。
  - surrogate 跨場景、同場景都預測不出來（seed 雜訊比設定差別大）→ 規劃器改成每個場景內有系統地搜尋（探索 → CEM 細調 → 最好的設定換 seed），不靠舊資料的先驗。
  - 時間重估：約 24 小時（之前的 12–16 小時假設第 5、10 步能停，不成立）。
- 第七輪人工確認（4 支，都失敗）：01 arrowB_order pool5、10 L pool7 128°（母球顏色不對）、09 B2alt pool6b s0、05 B2 pool6b（A 沒有往 B 的方向跑）。→ pool6b 是 A 的方向問題，不是力道；顏色變化追蹤偵測不到。驗證器 24/34 一致；第 20 步門檻 3.0 仍 0 誤殺。自動判成功、使用者沒看過的影片已經沒有了。
- 權重從 Hugging Face 下載完成（118 GB，約 25 分鐘），在 `goal-force/models/`。
- 使用者要求規劃器要「悲觀」：只有完整影片能判成功；嚴格規則（seq_ok、撞 B 的球離 B ≤ 3.25r、分數 ≥ 4.0、沒有球自己動）；每個場景要 2 支嚴格成功才停；最後由使用者確認。
- 使用者要求**只讀寫 CVPDL-Project/**（嚴格遵守）：暫存、快取（TMPDIR、HF_HOME、XDG_CACHE_HOME 等）都指到 `goal-force/.cache/`；Hugging Face 下載腳本移到 `setup/download_weights_hf.sh`。
- 12/08 01:27 開始整晚跑：GPU 伺服器（模型只載入一次、OOM 自動調低 VRAM_LIMIT_GB）→ 力道小實驗 → 規劃器。
- 12/08 03:37 規劃器開始。4090 上：載入模型約 20 分鐘（第一次）、每步約 43 秒；第 20 步停的試打約 16 分鐘、跑完的約 38 分鐘。
- 力道小實驗：pool1 加到 450、500 沒讓白球靠近 B（都 13.7r）；pool3 力道越大白球和 A 跑越遠，但也沒有球靠近 B。
- 06:37 停止條件改嚴（悲觀）：要 2 支**不同 seed** 的嚴格成功。pool7 的 127.3° 和 129.5°（都是 seed 0）幾乎是同一支影片（平均像素差 1.54）。
- 12/08 11:30 使用者覺得結果沒有很好，要求先停。停時：12D pool7 7 支（3 支嚴格成功候選，其中 00 和 04 幾乎同一支）、12G pool7 12 支（最高分 0.49，白球大多沒動或球自己動）、12D pool8 1 支；pool8 第 2 支中斷，不算。
- 使用者問 MYRIAD（Envisioning the Future, One Step at a Time，CVPR 2026，https://compvis.github.io/myriad/）值不值得參考 → 規劃實驗 13（`experiments/13_myriad_planner/README.md`）：MYRIAD 當快速、看真實照片、輸出分布的規劃器（它的撞球規劃 78%），Goal Force 只畫挑好的推法。先做第 0 步（能不能跑）和第 1 步（MYRIAD 能不能預測舊 Goal Force 影片的結果）；第 1 步沒過就不做第 2 步。
- 使用者提議 13G：MYRIAD 規劃 A 的目標力（A 怎麼走才能撞 B、B 往目標方向），Goal Force 收目標力、自己規劃白球怎麼推（保留 Goal Force 的貢獻）。已加進 13 的 README，和 13D（MYRIAD 規劃白球的直接力）並列比較。
- 13 第 0 步（12/08）：MYRIAD 在真實照片上不會碰撞（billiard 模型亂抖、openset 模型穿過球）；畫成合成俯視圖後 billiard 模型會碰撞，但等於學出來的 2D 模擬（沒有透視、桌邊），13G 只在接力場景有意義、答案就是「A 往 B 推」（05/07 已試過，Goal Force 演不出來）。建議不做第 2 步，等使用者決定。

## 2026-12-08 晚上：電腦重開機後；實驗 14 設計
- 12/08 17:12 重開機。13 的第 0 步在 12:56 已經跑完，沒有被中斷；13 本來就不產生影片（MYRIAD 只輸出軌跡），第 2 步（Goal Force 生成）沒做。
- 使用者要的規劃器是 (b)：讓 **Goal Force 影片成功**的角度，不是真實撞球的正確角度。
- 設計實驗 14（`experiments/14_gf_response_planner/README.md`）：只變角度（相對打點偏移 k），力道、caption、seed 全部固定，同樣 2 個 seed 配對比較，量 Goal Force 的「角度 → 分數」曲線（接力的 pool5、6b、7、8，第 20 步停，約 12 小時）；再寫成跨場景的規則（leave-one-scene-out），用新 seed 和「瞄 A 中心」比。等使用者確認才用 GPU。
- 使用者：「規劃器要符合這八個場景」→ 14 改成 8 個場景全掃（接力、開侖交錯：pool7 → 4 → 8 → 2 → 5 → 1 → 6b → 3），規則 8 個場景共用（打法當輸入），leave-one-scene-out 用其他 7 個。第 1 步約 25 小時、第 3 步約 15–18 小時；跑完 4 個場景先看一次形狀。
- 使用者改變方向：「不要用 GPU 掃角度，用 CPU 就好」，用舊影片的設定和結果訓練規劃器（像 10 的 MLP）。14 改成這個（README 已改寫）。
  - 分段分析（68 支直接力影片）：母球照推的方向走（5°）；幾何上撞得到 A 就幾乎都撞到；A 的方向在「物理連心線」和「caption」一致時大多照走（34 支裡 9 支成功），不一致時幾乎都失敗（16 支裡 2 支）；接力時 A 的方向和 A→B 差 ≤ 15° 時 B 被撞 8/10。
  - MLP（10 的延伸，物理 world model 的預測當特徵 + caption + 對齊特徵，多任務，ensemble）：leave-one-scene-out 跨場景 AUC 0.26–0.29、挑第一名 2/4（隨機 1.66/4）；預測不了成功。少參數模型也一樣。原因：成功只在 5 個場景，而且同樣設定換 seed 結果就不同。
  - 規則規劃器（撞 A + 連心線對準 A→B / θA + caption 同方向）：角度和 05/07/10 用過的幾乎一樣；舊影片裡同樣推法 13/37 成功，pool1、3、4、6b 用這個角度已試 2–8 次全失敗 → 剩下 4 個場景的瓶頸不是角度。
- 使用者：「對的要繼續照這個角度，錯的話要改，規劃器算角度就好」「每個場景都要有」，同意用 GPU（使用者去運動）。決定：成功過的 pool2/5/7/8 沿用確認成功的角度；pool1/3/4/6b 改成擦過 A（|b| = 2）；caption 用 11 main、力道 400、seed 100 和 101；第 20 步 < 3.0 停。12/08 18:06 開始（`14_gf_response_planner/run_gpu.py`），16 支。
- 使用者：「成功的不是沿用，也要是計算出來的」→ 18:06 那一版（沿用 + 擦過）在模型載入時撤掉，沒有生成。改成統一的機率規劃器 `gf_planner.py`：參數從舊影片量（撞 A 機率、A 方向雜訊、開侖母球方向），P(成功) = P(撞 A) × P(第二段撞 B)，再用同場景舊結果做貝氏更新、挑悲觀分數最高的角度。算出：pool7 130.1、pool4 30.1、pool8 16.1（擦過）、pool2 44.0、pool5 110.1、pool1 227.5、pool6b 105.6（擦過）、pool3 27.5。18:17 開始 GPU，16 支（seed 100、101）。

- 12/08 21:26：使用者要求停止 14 的 GPU 實驗。已完成 6/16 支，剩 10 支留在 queue/，可以接著跑。

- 12/08：使用者要求刪掉 12–14 的實驗資料夾（已刪）。設計實驗 15（`experiments/15_physics_gf_step30/README.md`）：10 的物理規劃 + Goal Force 修正（caption 配合物理方向、切球角太大改擦過 A），檢查改在第 30 步（使用者覺得第 20 步太糊、浪費時間），分數 < 3.0 停；8 場景 × 2 seed。門檻在第 30 步要先用完整影片驗證。

- 12/08：15 第 0 步（CPU）用 146 支現有影片驗證分數程式：預覽分數和完整分數幾乎一樣（第 20 步差中位數 0.03，第 30 步 6/6 一致）；但舊門檻 3.0 在完整影片上誤殺 2/19（03 dualnew pool8、11 pair pool7）。改用「第 30 步分數 < 2.5 且 seq_ok = 0 才停」：0/19 誤殺，停掉 93/127 失敗。

- 12/08：15 規劃器（`planner.py`）算出 8 個場景的角度和 caption：pool7 128.6° 瞄準、pool4 27.1°、pool8 12.6° 擦過、pool2 48.3°（caption A 改 to the right）、pool5 116.3° 擦過（新）、pool1 227.4°、pool6b 109.8° 擦過、pool3 26.3°。成功過的場景算出的角度和舊的成功角度接近（沒有抄）。還沒用 GPU。

- 12/08：使用者：15 不要用 12–14 的任何資料（太亂），重新思考；並要求加入 Bayesian optimization / bandit（每支影片更新「角度 + caption」的成功機率，再決定下一支）。已刪掉用 14 參數的 planner.py。15 重新設計：01–11 資料表 → 3 個問題的參數 → 物理先驗 → 每場景一個 BO（每個 caption 方向詞一個 GP、Thompson sampling、最多 4 支、第 30 步「分數 < 2.5 且順序不對」才停）。第 1 步資料表完成：68 支直接推力影片（成功 15、失敗 12、沒看過 41）；physics.py 和 10 world model 的 A 方向差中位數 2.1°；母球方向誤差中位數 4.8°。

- 12/08：15 第 2 步（gf_rules.py，leave-one-scene-out）：母球照推的方向（σ 7.2°）；A 在物理和 caption 一致時跟著走 29/38，不一致時多跟 caption（10/17）；擦過 4/4 跟 caption（只有 pool1、8）；母球撞 A 後多半沿原方向（34/57）；第二段要算 A 或母球任一顆（Goal Force 常換球撞 B）：往 B → 順序對 18/27，否則 3/36。但預測成功的 AUC 只有 0.53（接近亂猜），先驗很弱，BO 主要要靠新影片。

- 12/08：15 第 3 步先驗（prior.py，leave-one-scene-out + bootstrap）：每場景最高 0.19–0.44（sd 約 0.05）；先驗主要選 caption（A 方向詞往 B），角度只要撞得到 A 差別不大；開侖場景也建議讓 A 去撞 B。對照舊影片（沒用在先驗）：pool8 先驗選瞄準中心、舊影片這樣失敗；pool4 先驗 0.44、舊影片 0/9。

- 12/08 22:40：使用者決定每場景 4 支。15 第 4 步（BO）在 GPU 開始：bo.py（GP 三層：場景 0.12、方向詞 0.06、角度 0.06；候選 = 先驗 ≥ 最高一半；Thompson sampling），第 30 步「分數 < 2.5 且順序不對」才停。32 支，預估 15–18 小時。停止：touch 15_physics_gf_step30/queue/STOP。

- 12/08：使用者確認 15 維持力道 400（和 10 一樣；06 顯示力道幾乎控制不了距離）。跑完後再考慮做力道的小實驗（例如 100 vs 400）。

- 12/08：使用者請我讀 MYRIAD（arXiv 2604.09527）、OptiWorld（2606.00499）、MagicMotion（2503.16421）。結論：MagicMotion 最有用（第一張圖 + 每個物體每幀的遮罩或框 → 影片；有 Wan2.1 1.3B 版 832×480×81 幀；4090 可跑 23 GB；程式和權重公開），可以把模擬器算好的三顆球軌跡交給它，繞過 Goal Force 演不出第二段碰撞的問題，連方向都能指定；風險：訓練資料濾掉面積 < 0.8% 的物體（我們的球 0.2–1.8%）、沒有物理（撞擊可能像被拖著走）。MYRIAD 只輸出軌跡（撞球規劃 78%，模擬環境），單獨用和我們的模擬器差不多，要搭配 MagicMotion 才有影片。OptiWorld 是「規劃路徑 → 依軌跡生成」的架構依據，但只動一個物體、沒有碰撞、程式未公開。構想實驗 16：模擬器軌跡 → MagicMotion（先 pool8、pool7 小實驗）。待使用者決定：這樣把物理交給模擬器，是否符合題目。使用者說晚點再看。

- 12/08 23:54：使用者要求 15 加「目標力加在 A 上」的規劃（A 往 B 的方向，母球用 caption 形容），和直接力輪流跑。goal_model.py：01–11 目標力在 A 的 30 支（成功 2）→ 規律和先驗；bo_goal.py：候選限 A→B ±30°，caption 一律寫接力，力道 400，每場景 4 支。兩種共 64 支，預估 30 小時以上。

- 12/09 00:10：使用者：開侖還是要寫開侖（母球撞 A 後再去撞 B），不能都寫成接力。bo_goal.py 改成：開侖場景目標力在 θA ±30°、caption 照原本開侖寫法、先驗看母球撞 A 後的路徑。開侖的目標力還沒開始跑，接力的不受影響（g1_pool5 照常）。

- 12/09 00:18：使用者更正：pool5 是開侖、pool3 是 A 撞邊反彈再撞 B。physics.py 加 KIND_OVERRIDE 和依類型寫 caption；pool3 先驗用使用者箭頭 θA + 整條路徑長的容許角度。r1_pool5（舊 caption）保留但不當觀測，g1_pool5 第 30 步強制停；補跑 r1_pool5x、g1_pool5x。

- 12/09：使用者確認場景類型：pool1、2、4、5 開侖；pool6b、7、8 接力；pool3 撞邊（A 反彈再撞 B）。

- 12/09 00:43：使用者發現目標力的 A 常在母球撞到前就自己動（量到 30 支中 12 支；延後目標力沒用）。依使用者：(3) 目標力 caption v2 加「A 等母球撞到才動」；(2) 有目標力的做法 A 提早動（>4r）第 30 步就停、完整影片判失敗（01 arrowA_order pool5 這支使用者判成功的會被判提早動，待問）；(1) 15 底下新增第三種做法：直接力（物理算推桿角）+ 目標力一起給（bo_both.py）。三種輪流，共 96 支。

- 12/09 00:46：01 arrowA_order pool5 本來就判失敗（user_review.csv 12/07），之前說它是成功是我的檢查錯誤，不用改。使用者改成每個場景 3 支（三種做法共 72 支）；三個程式重新啟動。

- 12/09 上午：使用者覺得目前雙箭頭（兩種力一起）表現最好；決定以 Goal Force 為主（不做 MagicMotion）。MYRIAD「一步一步告訴模型」的想法留到 15 之後：雙箭頭 + 時間（--delay_goal 用物理算撞到 A 的幀）、三支箭頭（加 B 的目標力，--merge_rows）。使用者：先跑完 15 再說。

- 12/10 01:20：使用者請我參考 SPIRAL（arXiv 2603.08403）設計實驗 16。設計稿 experiments/16_stagewise_gf/README.md：Goal Force 分兩段生成（母球→A、A 或母球→B），每段用追蹤驗證器檢查、失敗只重做該段、第 2 段用切出來那幀的實際位置重新規劃；不做 VLM 代理和 GRPO 訓練（GPU 不夠、撞球角度 VLM 算不準）。等 15 跑完、使用者決定再開始。

- 12/10：使用者：規劃一直是從目標（A、B 方向）出發算母球或目標力，希望 16 從表現不錯的 07／10 發想。16 設計改成 v2：07 模擬器 + 10 規劃網路規劃 → 雙箭頭分兩段生成（母球→A、A 或母球→B），第 2 段用切幀的實際位置重新規劃，每段 08 驗證器檢查、失敗只重做該段；SPIRAL 的自我進化改成用 Goal Force 影片的單次碰撞追蹤結果微調 10 的 world model（CPU）。

- 12/10：使用者決定 16 只以 07 為主（不用 10）。設計稿 v3：07 模擬器規劃 → 雙箭頭分兩段；第 2 段的推法方向 = 第 1 段量到的方向（不能換方向，否則球會無故轉彎），用量到的方向跑 07 模擬器預測撞不撞得到 B，撞不到就重做第 1 段；自我進化改成在 07 後加修正層（LOSO、只用追蹤方向）。更正：分段不會讓物理上做不到的場景（pool1）變得做得到。

- 12/10：使用者問 SPIRAL 的反思怎麼做；16 加入反思表（追蹤診斷失敗類型 → 對應修改：推的角度、目標力反向補償、延後目標力、第 2 段改推對的球、幻覺換種子），外圈換 07 下一個推法。決定：全部場景都跑、不加俯視座標。pool3 用三段（A 到桌邊、反射後再推）。

- 12/10：使用者問 NEWTON（github.com/CUTEPKQ/NEWTON）是否更適合。結論：不換；NEWTON 的生成器是外部 API（Seedance），沒有力的箭頭，和「以 Goal Force 為主」衝突；它的迴圈（模擬器工具 → 生成 → 驗證回饋 → 下一輪）和 16 的設計同一類，記在 16 的參考。

- 12/10：使用者：16 兩段都單箭頭（只有直接力，方向靠 caption）。反思表改成用推的角度補償；主要對照改成 07 B2v2（同樣是一次生成的單箭頭直接力）。設計定案。

- 12/10：使用者：「其實我更希望的是目標力」→ 16 兩段都是單箭頭目標力（第 1 段在 A、第 2 段在 B），母球和撞 B 的球都由 Goal Force 自己決定；反思表：方向偏 → 目標力反向補償，提早動 → 延後目標力（B1delay），母球沒動 → caption 強調。主要對照改成 07 B1v2 和 15 的目標力。

## 2026-12-10 實驗 16 的 prompt 沿用實驗 15
- 使用者：16 參考 15 的 prompt（使用者當時有調整），其他不參考；記得有一個會碰邊。
- 決定：caption 照 15 `physics.caption_for` 的類型寫法（接力 / 開侖「glances off」/ pool3 撞邊「bounces off the cushion」）＋ caption v2（被撞的球等撞到才動），拆成各段只寫該段的碰撞。pool3 是「不碰邊」原則的例外，撞邊拆成獨立一段。

## 2026-12-10 實驗 16：驗證器偏樂觀 → 人工確認
- 驗證器 vs 使用者：可比對 17 支中 15 支一致，錯的 3 支有 2 支偏樂觀；分段影片沒驗證過。
- 決定（使用者同意）：前幾個場景（pool7、pool4、pool6b）的第 1 段先給使用者看，一致後才自動往下；最後成功以使用者判斷為準，沒看過的只列「自動成功，待確認」。

## 2026-12-10 實驗 16 的生成次數
- 使用者問每場景最多 6 次要不要減：維持 6 次（pool3 9 次），另加「每一段最多 3 次」，用滿就停並記錄卡在哪段。
- 15 實測平均每次生成約 30 分鐘；16 最多 51 次 ≈ 25 小時，預估約 15 小時。
- 實驗 15 已於 12/10 11:54 全部跑完，等使用者看自動成功的影片。

## 2026-12-10 實驗 15 使用者判斷（第一批）
- 失敗：r1_pool5（B 沒被撞就自己跑，驗證器判成功）。
- 成功：r1_pool8、r2_pool7、r3_pool3（pool3 撞邊第一次成功）、g1_pool6b、g1_pool8、g1_pool2。
- 記在 15/results/user_labels.json（tid→0/1）和 user_labels_notes.md；其餘 14 支自動成功待看。

## 2026-12-10 實驗 16 開跑
- 使用者：1. 15 的參考都可以（問有沒有偷看 → 修正層只用其他場景、只用追蹤量到的方向，第一輪不開）；2. pool3 拆三段；3. 桌邊讓 Goal Force 自己判斷；4. B 提早動加入檢查；5. 可以開始用 GPU。
- 實作：B 提早動門檻 8r（4r 會誤殺 11 pair pool7）；量方向跳過碰撞後 5 幀；規劃的不碰邊改用幾何（07 的碰邊次數連母球碰框都算）。
- 15 的伺服器停掉（17:39），16 的伺服器和 run16.py 17:39 開始，第一支 001_pool7_s1_a1。

## 2026-12-11 01:11 實驗 16 停止（使用者）
- 使用者：「跑得更差了」→ 停。共 12 次有效生成（013_pool2_s1_a2 生成到一半中止）。
- 結果：pool7 0/3（都是 A 提早動，延後目標力無效）、pool4 0/3（方向補償過頭：−32° → +37°）、pool6b、pool8 第 1 段就做完（= 一次生成的行為）、pool5 兩段完成（待使用者確認）、pool2 跑 1 次、pool1、pool3 沒跑。
- 結論：Goal Force 的方向誤差主要是隨機的（同設定約 ±35°），依偏差反向補償只是在追雜訊；延後目標力治不了提早動（和 07 相同）。

## 2026-12-11 實驗 17 規劃（10 + 09，直接力 / 目標力兩組）
- 使用者：結合 10 和 09，一組直接力推母球、一組目標力推 A；先寫規劃給使用者看。
- 雜訊（追蹤、LOSO、不用標記）：直接力方向 σ 7°、目標力 σ 41°、撞擊後 A 偏離物理 σ 76°。
- 發現：16 的 pool8 規劃讓母球先碰框，錯；09 的 pool2「做不到」也錯（碰邊計算問題）。
- 規劃結果在 17_learned_alt_plan/results/plans17.md，等使用者看過才跑 GPU。

## 2026-12-11 實驗 17 改版 v2
- 使用者：17 有在學習嗎 → v1 沒有；要加入 15 的邊跑邊學；**17 專注在規劃目標力和 prompt**（直接力那組拿掉）。
- 設計 v2：每支決定「目標力方向 θ × prompt（P1–P4）」，GP + Thompson；方向偏差貝氏收縮；prompt 效果跨場景共用（LOSO）。等使用者確認 prompt 候選和每場景 4 支。
- README 更新：16 加上停止時的結果和結論；17 改成 v2 設計稿。

## 2026-12-11 01:45 實驗 17 開跑
- 使用者確認：只用目標力、prompt P1–P4、每個場景 4 支（32 支），同意用 GPU。
- 使用者：README 只放最終版的實驗設定（17 的 README 已改寫）。
- 第一支 g1_pool7：θ 180°、P4。進度：17_learned_alt_plan/results/summary17.md。

## 2026-12-11 11:05 實驗 17 暫停
- 使用者要讓同學先用 GPU，暫停實驗 17。已完成 19/32 支（第 3 輪做到 pool6b）；跑到一半的 g3_pool5 丟棄，之後重跑。
- 要繼續：重新啟動 gpu_server.sh 和 bo17.py，bo17 會跳過已完成的支數，從 g3_pool5 接著跑（先刪 queue/STOP）。

## 2026-12-11 實驗 17 使用者標記（前 19 支）
- 成功：g1_pool1、g2_pool2（B 被撞後有點消失，仍算成功）、g1_pool8。
- 幾乎成功：g1_pool4（最後 B 小小偷跑，可能是照片不清楚）。
- 尚未看：g2_pool8。記在 17 的 results/user_labels.json 和 README。
- 補充：g2_pool8 = 成功（使用者已看）。

## 2026-12-14 ViewForce（全視角）第 1 步：試我們的照片
- 使用者要把 twoGoal 和同學的 ViewForce（github.com/XintiWu/ViewForce，clone 到 twoGoal/twoGoalView/ViewForce）結合成「全視角」。
- 第 1 步：用 ViewForce 的 photo_to_billiards（CPU、無權重）解析 8 張原始照片 → twoGoal/twoGoalView/runs/photo_parse_v1/。
- 結果：只有 pool3 的桌面四邊形大致正確；pool2 偵測不到桌布；pool1、pool7 四邊形錯；pool4、5、6b、8 是近拍，桌子四個角不在畫面內，相機無法從桌面形狀估計。
- 12/14：ViewForce 的 `review/orbit-dual-view-eight` branch 已有我們 8 張照片的 3D 模型（scene_01–08，VGGT + 手標球心校正），但沒有原照片相機的 K、R。使用者選方法 2：用模型球心 ↔ 我們標的 C、A、B 反推相機（twoGoal/twoGoalView/runs/vf_scenes/）。8 張疊圖都對得上（C、A、B 誤差 0.2–7 px）；pool1 的黃球被 ViewForce 移動過，已依照片移回。
- 使用者確認：重播的是 twoGoal（Goal Force）影片的球路，ViewForce 只提供桌子、球的 3D 模型和相機。
- 12/14：全視角重播 v1（twoGoal/twoGoalView/runs/replay/）：實驗 17 的 5 支影片追蹤 → 原照片座標 → 3D 桌面，ViewForce 檢視器改成可選這 5 支、和原 Goal Force 影片同步播放、有「原照方位」。已知問題：球出畫面後追蹤卡住、g1_pool1 C 追蹤跳動、遠端誤差放大；伺服器沒有瀏覽器，頁面未實測。
- 12/15：使用者沒辦法開網頁（連結、本機伺服器），改成輸出 2×2 多視角 mp4（twoGoal/twoGoalView/runs/replay/multiview/）：原 Goal Force 影片、原照片相機的 3D（同裁切、可逐點對照）、俯視、側面。球出畫面後改用物理外插。只用 CPU。使用者看過追蹤檢查影片，覺得追蹤得滿好。
- 12/15：使用者要 3D 環繞影片，兩種都要（邊播邊轉、先轉再播）→ twoGoal/twoGoalView/runs/replay/orbit/，5 支 × 2 種。使用者說有些影片有瑕疵，之後再討論。
- 12/15：改用 ViewForce 的 GLB 模型重新輸出（無頭 Chromium + CPU 軟體繪圖）→ twoGoal/twoGoalView/runs/replay/glb/（5 支 × 環繞兩種 + 2×2）。
- 12/16：使用者回報 3D 重播有偷跑（A/B 在母球碰到前就動）、pool4 球掉出桌外。查證：2D 追蹤沒問題，是低角度相機下 2D 看起來碰到、3D 其實沒碰到（Goal Force 的假碰撞），加上斜角深度誤差。做兩版：忠實版（標出假碰撞的間距，報告用）、修正版（碰撞對齊、留在桌內，展示用）。5 支裡有 6 次假碰撞（g1_pool1 C→A 差 7.2 個半徑最誇張；g2_pool8 兩次都是真碰撞）。
- 12/16：twoGoalView 推上 GitHub（不含 ViewForce clone 和 .glb 模型），之後移到 twoGoal/twoGoalView/，merge 進 main。
- 12/16：使用者提出新 baseline（預定實驗 18，尚未跑，等 GPU 空出來、使用者說可以再跑）：實驗 17 的 5 支成功影片（g1_pool1、g2_pool2、g1_pool8、g2_pool8、g1_pool4），原 Goal Force、不規劃，一支 goal force 箭頭（力道 400）放在 A（角度 = 使用者 input θA）或放在 B（角度 = θB），caption 完全照抄成功影片，seed 同成功影片；5 × 2 = 10 支，約 6 小時 GPU。目的：caption 一樣好時，規劃器的角度有沒有差。

## 2026-12-17 10:19 實驗 17 繼續跑（剩 13 支，從 g3_pool5 開始）
- 目的：跑完 32 支，才能算第 30 步預覽 verifier（提早停止）到底省了多少 GPU 時間。不含新 baseline（實驗 18）。
- 開跑前 GPU 上同學的程式已自己結束，GPU 空的，只有實驗 17 在跑，計時不受干擾。
- 前 19 支的計時（bo17_trials.jsonl 的 sec）：第 30 步被停掉的 12 支平均 1383 秒（約 23 分）；跑完整支的 6 支平均 2216 秒（約 37 分）；第 1 支 3350 秒含載入模型，不算。每停掉一支約省 834 秒（約 14 分，38%）。
- g3_pool5 重新選的是 θ 154°、P4（暫停前選的是 151°、P4）：plan17 的成功機率抽樣用整個程式共用的亂數（seed 17），重新啟動後亂數狀態不同，物理成功機率差一點（0.912 → 0.932），所以角度差 3°。不影響實驗設計。

## 2026-12-17 17:44 實驗 17 跑完（32/32）
- 今天 13 支：自動成功 g3_pool8、g3_pool1、g4_pool6b（pool6b 第一次）、g4_pool8、g4_pool1；跑完但自動失敗 g3_pool5、g4_pool5、g4_pool2；第 30 步停掉 g3_pool2、g3_pool3、g4_pool7、g4_pool4、g4_pool3。都等使用者標記。
- 32 支：整支跑完 14、第 30 步停掉 18。verifier 共省 4.09 小時 GPU（沒有 verifier 要 19.74 小時，實際 15.65 小時，省 20.7%；每停一支省 13.7 分、37.6%）。細節：17_learned_alt_plan/results/timing17.md。
- 停掉的 18 支沒跑完，誤殺率未知；要知道就得挑幾支完整重跑。

## 2026-12-17 兩個網路改名：forward model / inverse model
- 使用者覺得 world model、policy network 聽起來太大。改名：神經 world model → **forward model**（推法 → 結果），規劃網路 / policy network → **inverse model**（目標 → 推法）。
- 改了 10、15、17 的 README 和說明、GUIDE、SUCCESS_VIDEOS、presentation、report 講稿。程式裡的類別和檔名（`Policy`、`WorldModel`、`ckpt/policy.pt`、`ckpt/world.pt`）不改，免得舊程式壞掉。
- 實驗 11 的 GF-WM（Goal Force 校正版 world model）和計劃書、discussion_log 裡的 world model 是別的東西或歷史紀錄，不改。

## 2026-12-20 釐清：模擬器推母球，Goal Force 只收到 A 的 goal force
- 使用者問：為什麼模擬器對母球施力，Goal Force 卻對 A 施力？查證屬實：17 的 CSV 母球力、角度、質量都是 −1；Goal Force 遇到力 = −1 會關掉直接力那層（unified_dataset.py:784），質量 −1 不畫母球位置，控制訊號只有 A 的 goal force 光點。母球先動只靠 Goal Force 的訓練（goal force = 被撞才動）和 prompt。
- 32 支中 11 支 A 先動（母球離 A 5–15 個半徑）；P2（寫「母球馬上滾」）8 支裡 4 支 A 先動。
- 更正我之前的說法：程式上可以同時給 direct force 和 goal force；但 repo 的訓練腳本遮掉兩者的機率各 0.5（總和 1），兩個力都有的訓練樣本一定會被遮掉一個，模型沒看過兩個一起給（假設權重是照這個設定訓練的）。
- 使用者決定先不做「同時給兩個力」的實驗；說明加進 report/talk_exp17_2min.md 第 4 節開頭和 Q&A。

## 2026-12-20 實驗 17 後 13 支使用者標記、成功率改以場景為主
- 標記：成功 g3_pool8、g4_pool8、g3_pool1、g4_pool1；失敗 g4_pool6b（自動判成功，誤判）、g3_pool5、g4_pool5、g4_pool2。
- 32 支結果：以場景算 3/8（pool1、pool2、pool8；pool4 幾乎）；以影片算 8/32（25%），加幾乎 9/32。pool8 4/4、pool1 3/4、pool2 1/4。verifier 判成功 10 支，誤判 1 支。
- 使用者偏好以場景算成功率。寫法：主要寫場景（註明每個場景 4 支、至少 1 支成功），同時附影片數；其他實驗表格是影片數、每個場景支數不同，不能直接比。
- g2_pool4 跑完、自動判失敗、使用者沒看，算 0。
- 補充（12/20）：使用者決定 g1_pool4 算成功（原 0.5）。最終：場景 4/8（pool1、pool2、pool4、pool8），影片 9/32（28%）；verifier 判成功 10 支，9 支成功、誤判 1 支。

## 2026-12-20 各實驗改成也以場景算
- 使用者要其他實驗也用場景算。README 總表和 report.md 第 2 節表格都加「以場景算（每個場景支數）」欄。成功只用使用者確認的：01–11 用 SUCCESS_VIDEOS.md，15 用 user_labels.json，17 用 user_labels.json。
- 順便修正 README 總表的舊數字（和 SUCCESS_VIDEOS 不一致）：02 0/18→1/18、03 0/8→1/8、05 B2 1/8→2/8、07 拆成 B2v2 2/12、B2naive 1/8、B1v2+B1delay 1/12（原本 B2v2 寫 3/6 是驗證器判的，使用者只認 pool7 seed 2）。report.md 的表格原本就和 SUCCESS_VIDEOS 一致。
- 場景成功率：01 0/8、02 1/8、03 1/8、05 2/8、07 4/8、09 1/2、10 3/8、11 2/8、15 合計 5/8（直接力 3/8、目標力 3/8、兩者 0/8）、16 未確認、17 4/8。
- 最公平的對照是 15 目標力組（每場景最多 4 支）3/8 vs 17 4/8。
- 待使用者確認：15 還有 14 支自動判成功沒看（README 原寫 13，依 user_labels_notes.md 清單是 14），其中 g2_pool1、b3_pool1 若成功，「pool1 第一次成功」要改寫。
- 補充（12/20）：使用者標記 15 的 g2_pool1、b3_pool1 失敗 → pool1 只有 17 成功過，「pool1 第一次成功」成立。16 只有 pool8 成功（011_pool8_s1_a1；16 跑了 6 個場景，pool1、pool3 沒跑）→ 16 以場景算 1/6、影片 1/12，記在 16/results/user_labels.json。17 的 g2_pool4 失敗（使用者的「g2_pool4 失敗」當成 17 的；15 也有 g2_pool4，待確認）。15 還有 12 支自動成功沒看。
- 補充（12/20）：15 使用者標記 g2_pool4 失敗、b1_pool5 失敗、b1_pool6b 成功、b2_pool7 失敗、b2_pool8 成功、b3_pool2 失敗、b3_pool4 失敗；17 的 g2_pool4 也失敗。15 三組合計 8/73 支、5/8 個場景（兩者都給 2/8）；剩 5 支自動成功沒看（都在已成功場景）。
- 使用者：SUCCESS_VIDEOS 為準。查 discussion_log，12/07 之後沒有新的 01–11 確認；15–17 的確認記在各自 user_labels.json，SUCCESS_VIDEOS 開頭加了說明。
- 使用者要把 17 寫成最好：理由是只規劃目標力（角度 + prompt、力道固定）、每場景 4 支；其他實驗靠多種力、多角度、多支數。公平對照（只給 A goal force、每場景 3 支）：17 前 3 輪 4/8 場景、7/24 支 vs 15 目標力組 3/8、3/24。只差 1 個場景，不寫「顯著」。

## 2026-12-22 期末報告（Overleaf）對照與修正
- 修改 Overleaf 匯出的 `group_16.tex` 的 twoGoal 部分（本機 `docs/overleaf/`，不進 repo）：數字照 report.md 第 3 節、forward/inverse model、加 SPIRAL（NeurIPS 2026，arXiv:2603.08403）與比較表、不寫實驗編號。
- 發現 17 的 README 和 report.md 把 pool1、pool2、pool4 寫成接力；程式（`plan17.py`）是開侖。已改正：接力 pool6b、pool7、pool8；開侖 pool1、pool2、pool4、pool5；撞邊 pool3。論文原本寫 pool1「紅球偏開撞白球」也改成黃球（母球）偏開撞白球。
- 論文 Fig 5(a) 原本畫的是規劃後的方向，改成使用者目標（221°／348°）。
- 01 baseline 自動判成功的 pool5 arrowB_order，使用者看過判失敗，baseline 維持 0/32。
- 使用者決定論文不寫「只差在規劃的 baseline 還沒跑」，改成只陳述 baseline 的力道和 caption 不同。
- 論文名稱對照表加在 twoGoal/README.md。
