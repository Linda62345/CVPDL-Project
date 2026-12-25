# Goal Force+: Multi-View, Dual-Target, and Multi-Round Extensions of Physics-Conditioned Video Generation

**Team 16 · CVPDL Final Project, Fall 2026 · National Taiwan University**

[Final report (PDF)](report/group_16.pdf) · [Demo video](https://canva.link/bfi4ohvs4pshvzs) · [Setup](#setup) · [Contributing](CONTRIBUTING.md)

[Goal Force](https://github.com/brown-palm/goal-force) (CVPR 2026) lets a user say where an object should be pushed, and a video diffusion model generates the action that causes it. The model is limited to one fixed view, one goal and one round of interaction, and it does not guarantee valid physics.

Goal Force+ removes these limits without retraining the model. It keeps the missing state outside the model: 3D geometry, physics, planning and memory.

![Overview of the four methods](assets/overview.jpg)

> **中文摘要**　Goal Force 只能處理單一視角、單一目標、單一回合，也不保證物理正確。我們不重新訓練模型，而是把它缺少的狀態放在模型外面，提出四個方法：真實場景多視角、可互動物理世界、雙目標規劃，以及多回合物體記憶。每個方法一個資料夾，各自有 README 說明做法、結果與重現方式。

## Methods

| Folder | Method | Main result | Author |
|---|---|---|---|
| [`realSceneMultiView/`](realSceneMultiView/) | **ViewForce, real-scene multi-view.** Recovers a 3D table from one photo, simulates the shot, and renders it from several viewpoints | All physics checks passed in **8/8** scenes, against 1/8 for Goal Force; **31/32** clips passed across four views | 林采穎 |
| [`interactiveWorld/`](interactiveWorld/) | **ViewForce, interactive physical world.** Compiles one photo into a rigid-body world that runs in the browser | **6/13** unseen photos accepted by the automatic test, with a frozen method run once | 吳昕醍 |
| [`twoGoal/`](twoGoal/) | **Dual-target planning.** Plans one goal force so that the cue ball hits ball A and then ball B, and learns from each generation | **4/8** scenes solved, against 0/8 without planning; 21% less generation time | 李慈琳 |
| [`dominoRepair/`](dominoRepair/) | **Multi-round object memory.** Repairs the starting frame between rounds so that errors do not accumulate | Residual after eight rounds: **8.3**, against 34.7 for naive chaining | 黃聖凱 |

The trajectories simulated by ViewForce can also drive the unmodified Goal Force model. This raises it from 1/8 to 3/8 scenes under the same checks.

## Quick look without a GPU

```bash
git clone https://github.com/Linda62345/CVPDL-Project.git
cd CVPDL-Project

# Recompute the multi-view and comparison tables of the report
python3 realSceneMultiView/verifier/summarize.py

# Open the interactive worlds at http://localhost:8000/viewer/
python3 -m http.server 8000 --directory interactiveWorld
```

## Setup

The generative experiments share one Goal Force installation, pinned to a fixed commit with our patch applied.

```bash
bash setup/install.sh        # Goal Force code, Python environment and weights (about 130 GB)
```

Our patch only adds optional arguments; without them, Goal Force behaves as released. See [`setup/README.md`](setup/README.md). Each method lists its additional models and commands in its own README.

| Method | Hardware used |
|---|---|
| Real-scene multi-view | one 24 GB GPU; about 55 s per clip |
| Interactive world | 24 GB GPU to compile a photo; any laptop browser to interact |
| twoGoal | RTX 5090 or 4090; about 21 min per video on the 5090 |
| Multi-round memory | 16 GB GPU; about 53 min per video |

## Repository structure

```
CVPDL-Project/
├── realSceneMultiView/   ViewForce: real-scene multi-view rendering, verifier, Goal Force comparison
├── interactiveWorld/     ViewForce: photo-to-world compiler, browser viewer, demos
├── twoGoal/              dual-target planning
├── dominoRepair/         multi-round object memory
├── report/               final report: PDF, LaTeX source, figures
├── demo/                 demo video
├── setup/                shared installation and the Goal Force patch
├── common/               shared tools
└── goal-force/           upstream code and weights, created by setup/install.sh (not in git)
```

## Report sections

| Method | Method section | Experiments |
|---|---|---|
| Real-scene multi-view | IV-A | VII-B to VII-E |
| Interactive physical world | IV-B | VII-F |
| twoGoal | V | VII-G |
| Multi-round object memory | VI | VII-H |

## Acknowledgements

This project builds on [Goal Force](https://github.com/brown-palm/goal-force), [Wan2.1 and Wan2.2](https://github.com/Wan-Video), [VACE](https://github.com/ali-vilab/VACE), [SAM 2](https://github.com/facebookresearch/sam2), [SAM 3](https://github.com/facebookresearch/sam3), [VGGT](https://github.com/facebookresearch/vggt), [Depth Anything V2](https://github.com/DepthAnything/Depth-Anything-V2), [Three.js](https://threejs.org) and [Cannon-es](https://github.com/pmndrs/cannon-es). Table X of the report lists which components are our own and which are reused.
