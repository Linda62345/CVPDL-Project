> Evaluation protocol (in Chinese), copied from the original development repository. Paths refer to that repository.

# V20 凍結評估協議（2026-12-23）

目的：回答「放一張沒看過的照片進去，能不能自動生成可互動、物理合理的世界」，用事先定好、事後不改的規則量測。

## 1. 順序（不可對調）

1. **凍結方法**：`python3 scripts/evaluate_frozen.py freeze --out runtime/eval_<日期>/freeze.json`。記錄所有方法程式的雜湊；之後評分時程式若有改動，評分腳本會拒絕。
2. **選照片、寫標註**：照片來源與篩選條件先寫進 `manifest.json`（第3節），標註只有人數得出的東西，在跑方法之前寫完。
3. **跑一次**：`scripts/run_photo_pipeline.py --images ... --out runtime/eval_<日期>/run`。中途不改程式、不換照片、不重跑挑好的。
4. **評分**：`evaluate_frozen.py score --freeze ... --manifest ... --run ... --out .../metrics.json`。
5. **全部報告**：所有照片的結果都報，包括失敗；失敗分類寫進迭代紀錄。之後的修正只能用在下一輪新照片。

## 2. 指標

| 指標 | 定義 | 需要的標註 |
|---|---|---|
| 建出率 | 產生 world.json 的照片比例 | 無 |
| 互動通過率 | `audit_generalization_interaction.mjs` 的 functional_pass（靜止穩定、推得動、有物體間接觸） | 無 |
| 物件數正確率／平均誤差 | 可動物件數 vs 人數的數量 | `expected_dynamic` |
| 尺寸相對誤差 | 球直徑中位數 vs 標準直徑 | `standard_diameter_m`（撞球5.72、高爾夫4.27、網球6.7 cm…） |
| 同張尺寸一致性 | 同類球在精修前直徑的變異係數（應接近0；反映相機俯角／焦距誤差） | 無 |

互動通過率只代表「物理模擬能跑且有互動」，不代表運動與真實相符。

## 3. 照片集要求

- 20–30張，方法開發期間沒用過（Goal Force 網站30個場景中，剛體類幾乎都已用於開發，不能當未見集）。
- 類別在跑之前固定，建議：撞球、高爾夫／網球等標準球、骨牌、積木、擺錘、玩具車，每類3–5張。
- 篩選條件只看照片本身（物件數2–15、主要物件完整入鏡、剛體），寫進 manifest 的 `source` 與 `selection_rule`。
- 自拍照片可另外量物件實際尺寸與間距，作為位置真值（目前腳本只用數量與尺寸）。

## 4. 與 Goal Force 比較

- Goal Force 只公開它自己網站場景的影片；這些場景都已用於開發，只能當**開發集上的對照**，要明說。
- 未見照片上要比較，需在學姊機器跑 Goal Force 模型（`reproduce/goal-force/`），同照片、同目標推動方向，人工盲評運動合理性（物體不變形、不換身分、接觸後才動）。評分表另定，未完成。

## 5. 目前結果

- 開發集試跑（8張，都看過，不算泛化）：`runtime/eval_dev_20261223/metrics_dev.json`。建出8/8、互動8/8、尺寸誤差中位數2.2%；壘球30%（該次世界早於「分不清」規則）。
- 未見集：尚未進行。
