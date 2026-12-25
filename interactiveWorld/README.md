# ViewForce: Interactive Physical World from One Photo

**Team 16 · CVPDL 2026 Final Project · part of *Goal Force+***

This branch of ViewForce replaces "generate a video" with "generate a world". One photo is compiled into an explicit rigid-body world: object shapes, poses, colliders, joints, mass, friction and camera. A physics engine then runs it in the browser, where the user can push objects, move the camera and reset the scene. No video model is called during interaction.

![A toy car pushed into chess pieces, in a world compiled from one photo](assets/chess_interaction.gif)

> **中文摘要**　從一張照片自動建立可以操作的 3D 物理世界：先用凍結的 SAM 3 和 Depth Anything V2 取得遮罩與深度，再用我們的規則式編譯器整理成剛體世界，最後在瀏覽器即時模擬。使用者可以推動物件、轉換視角、重設場景。下方三個場景不需要 GPU，下載後就能直接操作。

## Try it (no GPU)

```bash
cd interactiveWorld
python3 -m http.server 8000
```

| Page | World |
|---|---|
| <http://localhost:8000/viewer/> | Compiled automatically from a photo: chessboard with two cars (29 objects), two balls with dominoes (34 objects), rubber ducks on water (3 objects) |
| <http://localhost:8000/demos/pendulum/index.html?case=chain> | Pendulum, red block and 15 dominoes (hand-built showcase scene) |
| <http://localhost:8000/demos/dominoes/index.html> | Two balls and 29 dominoes (hand-annotated positions, photo textures) |

Drag an object to push it, drag the background to rotate the view, and scroll to zoom.

## Method

```
photo ─► perception (frozen) ─► world compiler (ours) ─► world.json ─► physics + any camera
         SAM 3 masks             clean evidence            shapes, poses    Cannon-es, 1/1920 s step
         Depth Anything V2       support and camera        joints, mass     Three.js rendering
                                 shapes and priors         friction         push, grab, reset
```

1. **Evidence cleaning.** Remove duplicate detections, reflections, hands and cues, and merge group masks.
2. **Support and camera.** Estimate the ground plane and camera from depth and from the visible board or table.
3. **Shapes.** Build spheres, boxes and rotationally symmetric solids from the masks. Structural priors handle chessboards, domino rows and stacks.
4. **Physics.** Assign mass, friction and restitution by class, use exact inertia for rotational solids, and separate bodies that overlap at the start.
5. **Interaction.** User actions act directly on the shared world, so every camera sees the same event.

Sections IV-B and VII-F of the [final report](https://github.com/Linda62345/CVPDL-Project/blob/ViewForce/real-scene-multi-view/report/group_16.pdf) give the full description.

## Results

**Automatic acceptance** (geometry and physics checks; [CSV](results/acceptance.csv))

| Photo set | Photos | Built | Accepted | Median silhouette IoU |
|---|:---:|:---:|:---:|:---:|
| Project photos (development) | 24 | 23 | **22** | 0.77 |
| Dev-20 (development) | 20 | 20 | **18** | 0.75 |
| Unseen photos, frozen method, run once | 13 | 12 | **6** | 0.77 |

![One gentle push on four unseen worlds, drawn back onto the photo](assets/unseen_push.jpg)

**Physics benchmarks** (run from this folder)

| Test | Conditions | Result |
|---|:---:|---|
| Sliding block against the friction formula | 24 | largest speed error 3.3 × 10⁻⁵ m/s |
| Momentum in isolated collisions | 6 | conserved, no energy gained |
| Small-angle pendulum period | 12 | largest error 0.12% |

The ablation over eight rules is in [`results/ablation.csv`](results/ablation.csv).

## Repository structure

```
interactiveWorld/
├── compiler/     perception output to rigid-body world (rule-based, no per-photo parameters)
├── scripts/      photo_to_world.py (whole pipeline) and its stages
├── viewer/       browser viewer and physics wrapper for compiled worlds
├── worlds/       three worlds compiled from photos
├── demos/        two hand-built showcase scenes from the report
├── results/      acceptance and ablation tables, benchmark outputs, screen recordings
├── tests/        38 unit tests and three physics benchmarks
└── vendor/       Three.js and Cannon-es (MIT)
```

**Included version.** The code is the team's snapshot of 17 December 2026. The acceptance and ablation tables were measured with the later version described in the report, which adds render-and-compare fitting and the automatic acceptance test. Those two parts are not in this snapshot, so the two tables are provided as data.

## Reproduce

### Tests (no GPU)

```bash
pip install numpy scipy opencv-python-headless pillow
python -m unittest discover -s tests -t .
node tests/physics/test_sliding.mjs /tmp/sliding.json
node tests/physics/test_rigid_momentum.mjs /tmp/momentum.json
node tests/physics/test_pendulum_period.mjs /tmp/pendulum.json
```

Each benchmark writes a new file and stops if that file already exists.

### Compile a new photo (GPU)

```bash
pip install -r requirements.txt
python scripts/photo_to_world.py --image photo.jpg --out out/photo \
  --sam3 /path/to/sam3 --depth /path/to/depth-anything-v2-small \
  --sam3d-repo /path/to/sam-3d-objects --sam3d-python /path/to/sam3d/env/bin/python \
  --mesh-deps /path/to/mesh-deps --physics-vendor vendor/cannon-es.mjs \
  --vlm-endpoint http://127.0.0.1:11440
```

`out/photo/result.json` gives the path of the final `world.json`. Open it with `viewer/?scene=../<path to world.json>`.

| Model | Used for |
|---|---|
| [SAM 3](https://huggingface.co/facebook/sam3) | object masks from a fixed list of concepts |
| [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf) | relative depth |
| [SAM 3D Objects](https://github.com/facebookresearch/sam-3d-objects) | meshes for cars and ducks |
| Qwen3-VL 30B, served by Ollama | chess piece types |

Model weights are not stored in this repository.

## Credits

The interactive world was designed and implemented by **吳昕醍**: world compiler, acceptance test, frozen evaluations, engine tests and browser demos.

It uses [Three.js](https://threejs.org) and [Cannon-es](https://github.com/pmndrs/cannon-es), both under the MIT License. The input photos in `worlds/` and `demos/` come from the [Goal Force project page](https://goal-force.github.io/). The unseen test photos come from Wikimedia Commons.
