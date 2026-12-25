"""V21 shared rules: render-and-compare box fit, support keeping, truncated ball circle, ablation switches."""
import os
import numpy as np, cv2
from compiler.multibody_scene import truncated_circle
from compiler import silhouette_fit as sf
from compiler import ablation


def _camera():
    # 1 m above the ground, looking down 30 degrees along +y
    a = np.radians(30); fwd = np.array([0, np.cos(a), -np.sin(a)]); right = np.array([1., 0, 0]); down = np.cross(fwd, right)
    return dict(position=[0, -1.5, 1.0], forward=fwd.tolist(), right=right.tolist(), down=down.tolist(), focal_px=600, image_size=[640, 480])


def _render(cam, p, size, yaw):
    R = sf._Raster(cam, (480, 640)); R.k = 1; R.shape = (480, 640); R.f = cam['focal_px']; R.c = np.array(cam['image_size'], float) / 2
    return R.box(np.array(p, float), size, yaw)


def test_box_fit_recovers_true_box_from_bad_start():
    cam = _camera(); true = dict(p=[.05, .2, .05], size=[.3, .12, .1], yaw=.4)
    mask = _render(cam, **true)
    o = dict(id='o', label='car', shape='box', mass=1., size=[.6, .25, .1], position=[0., .25, .05], yaw=0.)  # 2x too large, wrong yaw
    w = dict(camera=cam, objects=[o], joints=[], floor_z=0, surfaces=[])
    sf.fit_boxes(w, {'o': mask}, [])
    got = _render(cam, o['position'], o['size'], o['yaw'])
    iou = np.count_nonzero(got & mask) / np.count_nonzero(got | mask)
    # silhouette agreement improves from .37 to > .7; orientation and side lengths remain partly
    # ambiguous from one view (a box can trade yaw against its sides with a similar outline)
    assert iou > .7 and o['silhouette_fit']['score_after'] - o['silhouette_fit']['score_before'] > .3
    assert abs(o['position'][2] - o['size'][2] / 2) < 1e-9  # bottom stays on the ground


def test_fit_keeps_the_support_it_started_on():
    w = dict(floor_z=-.02, surfaces=[dict(boundary_world=[[-.2, -.2, 0], [.2, -.2, 0], [.2, .2, 0], [-.2, .2, 0]], top_z=0)])
    assert sf._keeps_support(w, [0, 0], 0., .02)
    assert not sf._keeps_support(w, [.21, 0], 0., .02)


def test_truncated_ball_circle_recovers_radius():
    m = np.zeros((100, 100), np.uint8); cv2.circle(m, (95, 60), 20, 1, -1)
    (u, v), r = truncated_circle(m.astype(bool), (0, 0), 10)
    assert abs(u - 95) < 2 and abs(v - 60) < 2 and abs(r - 20) < 2
    full = np.zeros((100, 100), np.uint8); cv2.circle(full, (50, 50), 20, 1, -1)
    assert truncated_circle(full.astype(bool), (50, 50), 20) == ((50, 50), 20)  # untouched when not truncated


def test_ablation_switches(monkeypatch):
    monkeypatch.setenv('VIEWFORCE_ABLATE', 'silhouette_fit,stacking')
    assert ablation.off('silhouette_fit') and ablation.off('stacking') and not ablation.off('footprint')
    monkeypatch.delenv('VIEWFORCE_ABLATE')
    assert not ablation.off('silhouette_fit')


def test_structured_dominoes_refuse_without_upright_tiles():
    import json, tempfile
    from pathlib import Path
    import numpy as np
    import pytest
    from compiler.structured_dominos import build_structured
    prior = json.loads((Path(__file__).resolve().parents[1] / 'configs/domino_shape_prior.json').read_text())
    rgb = np.zeros((200, 300, 3), np.uint8)
    flat = []
    for i in range(6):
        m = np.zeros((200, 300), bool); m[100:110, 20 + 40 * i:50 + 40 * i] = True
        flat.append(dict(label='domino', kind='box', role='rigid', score=.9, box=[20 + 40 * i, 100, 50 + 40 * i, 110], mask=m))
    with tempfile.TemporaryDirectory() as d, pytest.raises(ValueError):
        build_structured(rgb, flat, Path(d) / 'w', prior, None)
