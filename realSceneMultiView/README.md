# ViewForce: Real-Scene Multi-View Rendering from One Photo

**Team 16 · CVPDL 2026 Final Project · part of *Goal Force+***

[Report (PDF)](../report/group_16.pdf) · [Demo video (82 s)](../demo/ViewForce_demo.mp4) · [Result videos](results/videos) · [Verifier results (CSV)](results/verifier_results.csv)

ViewForce takes **one billiards photo and one push**. It recovers a 3D table state, simulates the shot, and renders the same event from several viewpoints. Every view is a projection of the same 3D ball trajectories, so the views agree by construction.

![Scene 03 rendered at -24, 0, +12 and +36 degrees](assets/multiview_scene_03.gif)

*One photo, one push, four views of the same shot. Top: −24°, 0°. Bottom: +12°, +36°.*

> **中文摘要**　ViewForce 只需要一張撞球照片和一個擊球方向，就能重建 3D 桌面、模擬物理，並從多個視角渲染同一次擊球。在同一套逐幀物理檢查下，8 個場景的 +12° 影片通過率為：Goal Force 1/8、加上我們的物理導引 3/8、ViewForce 8/8；四個視角合計通過 31/32。本資料夾包含程式、設定、輸入資料、所有評分影片與數據表；論文與 demo 影片在根目錄的 `report/` 和 `demo/`。

## Results

All methods are scored by the same per-frame verifier ([`verifier/verify.py`](verifier/verify.py)) on eight scenes.

**Physical validity** (+12° view, seed 0)

| Check | Goal Force | Goal Force + our physics | ViewForce (ours) |
|---|:---:|:---:|:---:|
| Ball count consistent | 3/8 | 5/8 | **8/8** |
| Struck ball tracked | 8/8 | 7/8 | **8/8** |
| No cushion pass-through¹ | 3/5 | 4/4 | **5/5** |
| Other balls still | 4/8 | 7/8 | **8/8** |
| No self-acceleration | 7/8 | 5/8 | **8/8** |
| **All checks passed** | **1/8** | **3/8** | **8/8** |

¹ Judged only on clips in which the struck ball reaches a cushion.

**Multi-view** (ViewForce, 8 scenes × 4 views)

| | −24° | 0° | +12° | +36° | Total |
|---|:---:|:---:|:---:|:---:|:---:|
| Clips passing all checks | 8/8 | 7/8 | 8/8 | 8/8 | **31/32** |
| Median inpainted area | 13% | 0% | 10% | 25% | |

**Cost.** About 55 s of GPU time per ViewForce clip, against about 35 min per Goal Force clip (RTX 4090, model loading excluded).

## Method

```
photo + push ─► perception ─► 3D table state ─► table physics ─► projection to any view ─► per-frame verifier
                SAM 3, VGGT    plane, focal       friction,        photo pixels; VACE only    SAM 3 + tracking
                               length, balls      cushions,        fills unseen regions
                                                  collisions,          │
                                                  pockets              └─► control map for the frozen Goal Force model
```

1. **Perception.** SAM 3 segments balls, felt, cue and people. VGGT gives depth and camera. We calibrate the table plane and focal length, then solve for each ball's 3D centre.
2. **Physics.** Balls are discs on the table plane with rolling friction, cushion rebounds, ball-to-ball collisions and pockets. Each trajectory is checked automatically.
3. **Rendering.** The shared state is projected to every view using the original photo's pixels. Wan2.1-VACE fills only the regions the photo never saw.
4. **Verification.** SAM 3 re-detects the balls in every output frame, and five physical checks accept or reject the clip.
5. **Physics-guided Goal Force.** The simulated trajectory is drawn as Gaussian blobs and replaces Goal Force's control map. Its weights are not changed.

The full description is in Sections IV-A and VII-A to VII-E of the [report](../report/group_16.pdf).

## Repository structure

```
realSceneMultiView/
├── data/
│   ├── scenes/              8 input scenes: photo.png, arrow.json (push), pockets.json (pocket positions)
│   ├── calibration/         table calibration and clean plate of each scene
│   └── goal_force_inputs/   inputs for the Goal Force comparison (original and physics-guided)
├── preprocess/      ball removal, clean table plate, table calibration
├── pipeline/        physics + projection (render.py), inpainting (fill.py), video assembly (compose.py), quality tables
├── verifier/        per-frame verifier, and the script that recomputes the report's tables
├── goal_force/      physics-guided Goal Force: control maps and inference
├── configs/         main.json (all scenes and views) and the ablation settings
├── results/         60 scored videos, verifier table, per-view quality table, ablation tables, simulated states
├── run_pipeline.sh  runs the whole pipeline
└── env.example.sh   template for model paths
```

The final report (PDF, LaTeX source and figures) is in [`report/`](../report) and the demo video is in [`demo/`](../demo), both at the repository root.

## Reproduce

### 1. Recompute the tables (no GPU, a few seconds)

```bash
cd realSceneMultiView
python verifier/summarize.py
```

This needs only the Python standard library. It prints both tables above, the best-of-three-seeds comparison and the ablation, all from the CSV files in `results/`.

### 2. Setup for a full run

A CUDA GPU with 24 GB of memory is enough for the ViewForce pipeline; we used an RTX 3090 and an RTX 4090.

```bash
bash setup/install.sh                          # from the repository root: Goal Force code, venv, weights
cd realSceneMultiView
source ../goal-force/venv/bin/activate
pip install -r requirements.txt
cp env.example.sh env.sh                       # then fill in the model paths
source env.sh
```

| Model | Used for | Source |
|---|---|---|
| SAM 3 | segmentation, verifier | [`facebook/sam3`](https://huggingface.co/facebook/sam3) (access request required) |
| VGGT-1B | depth and camera | [`facebookresearch/vggt`](https://github.com/facebookresearch/vggt) |
| LaMa | ball removal, fallback fill | [`advimman/lama`](https://github.com/advimman/lama), TorchScript export |
| Wan2.1-VACE-1.3B, Wan2.1-T2V-1.3B | filling unseen regions | [`Wan-AI`](https://huggingface.co/Wan-AI), placed in `$GOAL_FORCE_DIR/models/Wan-AI/` |
| Goal Force (Wan2.2-I2V-A14B + ControlNet) | comparison only | [`brown-palm/goal-force`](https://github.com/brown-palm/goal-force) |

Model weights are not stored in this repository.

### 3. Multi-view rendering

```bash
bash run_pipeline.sh out                                  # 8 scenes x 4 views, then the verifier
bash run_pipeline.sh out_wide configs/main.json 0,24,36   # any other set of angles
```

Videos are written to `out/run/scene_XX/view_±AA/video.mp4` and the scores to `out/run/verifier_results.csv`. The eight scenes use the table calibration stored in `data/calibration/`, which is the one behind the report's results. Set `RECALIBRATE=1` to estimate it again; small differences in the estimate can change which inpainting seed is accepted.

To use your own photo, make a folder with `photo.png`, `arrow.json` and `pockets.json`, and set `INPUTS` to its parent folder. Calibration then runs automatically.

### 4. Verifier on the provided videos

```bash
python verifier/verify.py results/cases.json scores.csv configs/main.json "$SAM3_PATH"
python verifier/summarize.py scores.csv
```

This scores all 60 clips in `results/videos/`: 28 from Goal Force (with and without our physics) and 32 from ViewForce.

### 5. Goal Force comparison

```bash
bash goal_force/run_goal_force.sh original       out_gf          # released model
bash goal_force/run_goal_force.sh physics_guided out_gf_phys 0 out   # driven by the trajectories from step 3
```

The third argument lists the seeds, for example `"0 1 2"`.

### 6. Ablations

```bash
bash run_pipeline.sh out_lama configs/ablation/lama_fill.json 12,-24
```

Each file in `configs/ablation/` changes one component relative to `full.json`.

### 7. Report

From the repository root, compile `report/group_16.tex` with XeLaTeX (for example on Overleaf). `python report/charts.py` redraws the charts.

## The rest of Goal Force+

| Part | Report sections | Code |
|---|---|---|
| ViewForce: real-scene multi-view | IV-A, VII-A to VII-E | this folder |
| ViewForce: interactive physical world | IV-B, VII-F | [`interactiveWorld/`](https://github.com/Linda62345/CVPDL-Project/tree/ViewForce/interactive-physical-world/interactiveWorld) |
| twoGoal: dual-target planning | V, VII-G | [`twoGoal/`](https://github.com/Linda62345/CVPDL-Project/tree/main/twoGoal) |
| Multi-round object memory | VI, VII-H | [`dominoRepair/`](https://github.com/Linda62345/CVPDL-Project/tree/dominoRepair/init/dominoRepair) |

## Team contributions

| Member | Contribution |
|---|---|
| 林采穎 | ViewForce real-scene multi-view rendering, physics-guided Goal Force, the per-frame physics verifier, real-scene experiments |
| 吳昕醍 | ViewForce interactive physical world: world compiler, acceptance test, frozen evaluations, engine tests, browser demos |
| 李慈琳 | twoGoal planning, online learning, verifier, 3D replay |
| 黃聖凱 | Multi-round object memory: static-region restoration, patch correction, object list, drift experiments |

## Acknowledgements

ViewForce builds on [Goal Force](https://github.com/brown-palm/goal-force), [SAM 3](https://github.com/facebookresearch/sam3), [VGGT](https://github.com/facebookresearch/vggt), [LaMa](https://github.com/advimman/lama) and [Wan2.1-VACE](https://github.com/ali-vilab/VACE). No pre-trained model was retrained. `goal_force/inference_goal_force_physctl.py` is a modified copy of the Goal Force inference script (MIT License). Table X of the report lists which components are our own and which are reused.
