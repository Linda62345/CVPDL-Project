# 協作方式

## 新增子題

1. 開一個新 branch：`git checkout -b <子題>/init`
2. 建立 `<子題>/`，建議結構：
   ```
   <子題>/
   ├── README.md        子題說明、怎麼重現、結果總表
   ├── docs/            計劃書、討論紀錄
   ├── data/            輸入資料（照片等）
   └── experiments/     每個實驗一個資料夾，用編號排序：01_xxx/、02_xxx/ ...
   ```
3. 在根目錄 `README.md` 的「Methods」表格加一列，開 PR。

## 協作規則

- **branch + PR**：不要直接 push 到 main。branch 名稱用 `<子題>/<內容>`，例如 `twoGoal/planner-v1`。
- **各改各的資料夾**：只改自己的子題資料夾；改到 `setup/`、`common/` 時，要請另一位組員 review。
- **goal-force 的修改**：只加新參數、不改預設行為，修改要放進 `setup/goal-force.patch`（見 `setup/README.md`）。
- **實驗結果**：
  - 放進 git：影片、縮圖、評分表（每支影片只有幾百 KB）；
  - 不放進 git：權重、venv、logs；
  - 新實驗開新的資料夾，不要覆蓋別人或舊的 outputs。
- **路徑**：程式裡一律用相對於檔案本身的路徑（例如 `os.path.dirname(__file__)`），不要寫死 `/home/...` 這類絕對路徑。
