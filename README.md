# CVPDL-Project

以 [Goal Force](https://github.com/brown-palm/goal-force)（CVPR 2026）為基礎的影片生成研究。每個子題一個資料夾，共用同一套環境。

## 子題

| 資料夾 | 子題 | 負責人 | 狀態 |
|---|---|---|---|
| [`twoGoal/`](twoGoal/) | 雙目標力：一次推桿同時滿足兩個目標（world model 先模擬、再用 Goal Force 生成） | （填 GitHub 帳號） | 進行中 |
| [`viewForce/`](viewForce/) | 單張撞球照片加一個推力，還原 3D 桌面並模擬物理，生成物理正確的多視角影片；含期末報告與 demo（[報告 PDF](viewForce/report/group_16.pdf)、[demo 影片](viewForce/demo/ViewForce_demo.mp4)） | 林采穎（[@tsai0120](https://github.com/tsai0120)） | 完成 |
| *（新增你的子題）* | | | |

## 資料夾結構

```
CVPDL-Project/
├── setup/        共用環境：install.sh、goal-force.patch
├── common/       多個子題共用的工具
├── goal-force/   原版程式 + venv + 權重（不進 git，用 setup/install.sh 安裝）
└── <子題>/       每個子題自己的資料夾
```

## 開始使用

```bash
git clone https://github.com/Linda62345/CVPDL-Project.git CVPDL-Project
cd CVPDL-Project
bash setup/install.sh        # 安裝 goal-force、venv、權重（權重約 130 GB）
```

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
3. 在上面的「子題」表格加一列，開 PR。

## 協作規則

- **branch + PR**：不要直接 push 到 main。branch 名稱用 `<子題>/<內容>`，例如 `twoGoal/planner-v1`。
- **各改各的資料夾**：只改自己的子題資料夾；改到 `setup/`、`common/` 時，要請另一位組員 review。
- **goal-force 的修改**：只加新參數、不改預設行為，修改要放進 `setup/goal-force.patch`（見 `setup/README.md`）。
- **實驗結果**：
  - 放進 git：影片、縮圖、評分表（每支影片只有幾百 KB）；
  - 不放進 git：權重、venv、logs；
  - 新實驗開新的資料夾，不要覆蓋別人或舊的 outputs。
- **路徑**：程式裡一律用相對於檔案本身的路徑（例如 `os.path.dirname(__file__)`），不要寫死 `/home/...` 這類絕對路徑。
