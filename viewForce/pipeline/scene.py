"""Scene helpers shared by the renderer: compositing, sphere layers, hole handling and automatic framing.
render.py imports these functions; running this file directly renders a single +12 degree view without the physics.
"""
import argparse
import csv
import ctypes
import json
import os
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_fill_holes
import torch
from transformers import Sam3Model, Sam3Processor

from geometry import circle, depth_prediction, photo_sprite, segment  # noqa: F401  (circle used by detection.py)


def border_invalid(rgb, cfg):
    h, w = rgb.shape[:2]
    bad = np.zeros((h, w), bool)
    light = rgb.min(axis=2) > cfg['scanline_rgb_min']
    n = cfg['border_scan_px']
    for k in range(n):
        if light[k].mean() > cfg['border_line_fraction']: bad[:k + 1] = True
        if light[h - 1 - k].mean() > cfg['border_line_fraction']: bad[h - 1 - k:] = True
        if light[:, k].mean() > cfg['border_line_fraction']: bad[:, :k + 1] = True
        if light[:, w - 1 - k].mean() > cfg['border_line_fraction']: bad[:, w - 1 - k:] = True
    return bad


def lama_paste(lama, image, holes, paste):
    """LaMa with every hole masked as context; only `paste` pixels are written."""
    h, w = holes.shape
    im = torch.as_tensor(np.ascontiguousarray(image), device='cuda').permute(2, 0, 1)[None].float() / 255
    hm = torch.as_tensor(holes, device='cuda')[None, None].float()
    pad = (0, (-w) % 8, 0, (-h) % 8)
    with torch.inference_mode():
        raw = lama(torch.nn.functional.pad(im, pad, mode='reflect'), torch.nn.functional.pad(hm, pad, mode='reflect'))
    pred = np.uint8(raw[0, :, :h, :w].permute(1, 2, 0).clamp(0, 1).cpu().numpy() * 255 + .5)
    result = image.copy()
    result[paste] = pred[paste]
    assert np.array_equal(result[~paste], image[~paste])
    return result


def small_components(mask, limit):
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    keep = [c for c in range(1, count) if stats[c, cv2.CC_STAT_AREA] < limit]
    return np.isin(labels, keep)


def composite(base, base_cover, depth_buffer, layers):
    frame = base.copy(); covered = base_cover.copy(); depth_buffer = depth_buffer.copy()
    owner = np.zeros(depth_buffer.shape, np.int32); drawn = np.zeros(depth_buffer.shape, bool)
    for _, rgba, z, i in sorted(layers, key=lambda x: -x[0]):
        use = (z > 0) & (z < depth_buffer) & (rgba[..., 3] > .002)
        covered |= use; drawn |= use
        frame[use] = frame[use] * (1 - rgba[..., 3][use, None]) + rgba[..., :3][use]
        solid = use & (rgba[..., 3] > .50)
        depth_buffer[solid] = z[solid]; owner[solid] = i + 1
    return frame, covered, depth_buffer, owner, drawn


def sphere_layer(tex, alpha, origin, fit, centre_uv, radius, depth_z, r3d, w, h, xx, yy):
    x0, y0 = origin
    s = radius / fit[2]
    M = np.array([[s, 0, centre_uv[0] - s * (fit[0] - x0)], [0, s, centre_uv[1] - s * (fit[1] - y0)]])
    rgba = np.dstack([tex.astype(np.float32) * alpha[..., None], alpha])
    warped = cv2.warpAffine(rgba, M, (w, h), flags=cv2.INTER_LINEAR)
    near = depth_z - r3d * np.sqrt(np.maximum(0, 1 - ((xx - centre_uv[0]) / radius) ** 2 - ((yy - centre_uv[1]) / radius) ** 2))
    return warped, near.astype(np.float32)


def encode(frames_dir, mp4, fps, ffmpeg):
    subprocess.run([ffmpeg, '-y', '-v', 'error', '-framerate', str(fps), '-i', str(frames_dir / '%03d.png'),
                    '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2', '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p',
                    '-movflags', '+faststart', str(mp4)], check=True)


def render(folder, out, segmenter, processor, depth_model, decode_pose, lama, cfg, plates, n_frames, frame_root, ffmpeg):
    pil = Image.open(folder / 'photo.png').convert('RGB')
    rgb = np.asarray(pil).copy()
    if np.mean(rgb[-1].min(axis=1) > cfg['scanline_rgb_min']) > cfg['scanline_min_fraction']:
        pil = pil.crop((0, 0, pil.width, pil.height - 1)); rgb = np.asarray(pil).copy()
    h, w = rgb.shape[:2]
    shot = json.loads((folder / 'arrow.json').read_text())
    arrow, arrow_direction = shot['origin'], np.array(shot['direction'], float)
    clicks = json.loads((folder / 'clicks.json').read_text()) if (folder / 'clicks.json').exists() else []
    out.mkdir(parents=True, exist_ok=True)
    pil.save(out / 'source.png')
    items = segment(pil, segmenter, processor, clicks, cfg)
    balls = []; objects = []
    for name, score, mask in items:
        if name == 'ball':
            fitted = circle(mask, cfg)
            if fitted is not None: balls.append((mask, *fitted, score))
        else: objects.append((name, mask))
    if not balls: raise ValueError('SAM 3 returned no usable ball masks')
    for i, (mask, *_) in enumerate(balls):
        cv2.imwrite(str(out / f'ball_{i + 1:02d}.png'), mask.astype(np.uint8) * 255)
    archived = plates / folder.name
    calibration = json.loads((archived / 'metrics.json').read_text())
    depth, _ = depth_prediction(rgb, depth_model, cfg, decode_pose)
    k = np.array(calibration['K_proposed']); n = np.array(calibration['plane_proposed']); d = calibration['plane_offset']
    inv = np.linalg.inv(k)
    fits = np.array([b[1] for b in balls])
    rays = np.c_[fits[:, :2], np.ones(len(fits))] @ inv.T
    r = calibration['radius_proposed']
    centers = rays * ((d + r) / (rays @ n))[:, None]
    support = calibration['plane_support']
    yy, xx = np.ogrid[:h, :w]
    erase = cv2.imread(str(archived / 'mask.png'), 0) > 0
    clear = np.asarray(Image.open(archived / 'hard_paste.png').convert('RGB')).copy()
    assert clear.shape[:2] == rgb.shape[:2] and np.array_equal(clear[~erase], rgb[~erase])
    invalid = border_invalid(rgb, cfg) if cfg['border_scan_px'] > 0 else np.zeros((h, w), bool)
    occluders = np.zeros((h, w), bool); felt = np.zeros((h, w), bool); background = np.zeros((h, w), bool)
    for label, mask in objects:
        if label == 'felt': felt |= mask
        elif label in cfg['felt_wins_over_labels']: background |= mask
        else: occluders |= mask
    plate_cloth = cv2.imread(str(archived / 'cloth_mask.png'), 0) > 0 if cfg['use_plate_cloth_mask'] else np.zeros((h, w), bool)
    # rail / wall masks never remove felt: at a felt-vs-rail disagreement the felt wins (cue, hand, rack still occlude)
    occluders |= background & ~(felt | plate_cloth)
    background_on_felt = int((background & (felt | plate_cloth)).sum())
    cloth = felt | erase | plate_cloth
    for _, (cx, cy, rr), _, _ in balls:
        cloth |= np.hypot(xx - cx - .15 * rr, yy - cy - .48 * rr) < 1.32 * rr
    cloth = binary_fill_holes(cloth) & ~occluders & ~invalid
    color_shift = []
    if cfg['plate_color_align_ring_px'] > 0:
        # each LaMa patch of the ball-free plate gets the mean colour of the photo felt ring around it (uniform shift, patch only)
        any_ball = np.zeros((h, w), bool)
        for m_, *_ in balls: any_ball |= m_
        n_c, lab_c = cv2.connectedComponents(erase.astype(np.uint8), 8)
        ring_k = np.ones((2 * cfg['plate_color_align_ring_px'] + 1,) * 2, np.uint8)
        clear = clear.astype(np.float32)
        for c_ in range(1, n_c):
            comp = lab_c == c_
            # compare the two sides of the patch boundary only (outer photo ring vs inner patch band), so a shadow or
            # ball kept inside the patch does not bias the shift
            ring = (cv2.dilate(comp.astype(np.uint8), ring_k) > 0) & ~erase & cloth & ~any_ball & ~occluders
            band = comp & ~(cv2.erode(comp.astype(np.uint8), ring_k) > 0) & ~any_ball & cloth
            if ring.sum() < 50 or band.sum() < 50: continue
            delta = np.median(rgb[ring].astype(np.float32), 0) - np.median(clear[band], 0)
            # only the felt part of the patch is shifted; the ball pixels are redrawn by sprites anyway
            clear[comp] += delta
            color_shift.append([round(float(v_), 2) for v_ in delta])
        clear = np.uint8(np.clip(np.rint(clear), 0, 255))

    # ---- target ball and its video path on the table plane (no collision physics) ----
    target = int(np.argmin(np.linalg.norm(fits[:, :2] - arrow, axis=1) / fits[:, 2]))
    probe = np.linalg.solve(k, np.r_[fits[target, :2] + 4 * fits[target, 2] * arrow_direction / max(np.linalg.norm(arrow_direction), 1e-8), 1])
    probe = probe * ((d + r) / (probe @ n))
    u = probe - centers[target]; u -= (u @ n) * n; u /= np.linalg.norm(u)
    S = cfg['video_travel_radii'] * r
    ss = np.linspace(0, S, cfg['path_samples'])
    path = centers[target] + ss[:, None] * u
    stop, stop_reason = S, 'planned distance'
    for j in range(len(balls)):
        if j == target: continue
        hit = np.linalg.norm(path - centers[j], axis=1) < 2 * r
        if hit.any() and ss[hit.argmax()] < stop:
            stop, stop_reason = ss[max(hit.argmax() - 1, 0)], f'contact with ball {j + 1}'
    ground = (path - r * n) @ k.T
    gp = np.rint(ground[:, :2] / ground[:, 2:]).astype(int)
    inside = (gp[:, 0] >= 0) & (gp[:, 0] < w) & (gp[:, 1] >= 0) & (gp[:, 1] < h)
    on_felt = np.zeros(len(ss), bool)
    on_felt[inside] = cloth[gp[inside, 1], gp[inside, 0]] | erase[gp[inside, 1], gp[inside, 0]]
    if (~on_felt[1:]).any():
        first = 1 + int(np.argmax(~on_felt[1:]))
        if ss[first - 1] < stop: stop, stop_reason = ss[first - 1], 'contact point leaves the felt'
    tau = np.linspace(0, 1, max(n_frames, 2))
    s_frames = np.minimum(S * (1 - (1 - tau) ** 2), stop)

    # ---- +12 deg camera and framing (Revert_Crop rule; the path is the video path) ----
    pivot = centers.mean(0) - r * n
    R = cv2.Rodrigues(n * np.deg2rad(cfg['angle_deg']))[0].T
    t = pivot - R @ pivot
    cam = centers @ R.T + t
    uv = (cam @ k.T); uv = uv[:, :2] / uv[:, 2:]
    rp = fits[:, 2] * centers[:, 2] / cam[:, 2]
    track = (centers[target] + np.linspace(0, stop, 33)[:, None] * u) @ R.T + t
    puv = track @ k.T; puv = puv[:, :2] / puv[:, 2:]
    prr = rp[target] * cam[target, 2] / track[:, 2]
    eligible = np.array([(x - q >= 0 and y - q >= 0 and x + q < w and y + q < h) for x, y, q in fits]); eligible[target] = True
    lo = np.minimum((uv[eligible] - rp[eligible, None]).min(0), (puv - prr[:, None]).min(0))
    hi = np.maximum((uv[eligible] + rp[eligible, None]).max(0), (puv + prr[:, None]).max(0))
    size = np.array([w, h]); margin = cfg['frame_margin_px'] + 2
    zoom = min(1., np.min((size - 2 * margin) / np.maximum(hi - lo, 1)))
    shift = np.clip(np.zeros(2), margin - lo * zoom, size - margin - hi * zoom)
    target_k = np.diag([zoom, zoom, 1.]) @ k; target_k[:2, 2] += shift
    uv = uv * zoom + shift; rp = rp * zoom; puv = puv * zoom + shift; prr = prr * zoom
    dir_pts = (centers[target] + np.array([[0.], [r]]) * u) @ R.T + t
    dir_pts = dir_pts @ target_k.T; dir_pts = dir_pts[:, :2] / dir_pts[:, 2:]
    shot_dir = (dir_pts[1] - dir_pts[0]) / np.linalg.norm(dir_pts[1] - dir_pts[0])

    # ---- moving-ball plate in the source view (Mesh_Final rule) ----
    x, y, pr = fits[target]
    target_mask = np.hypot(xx - x - .19 * pr, yy - y - .34 * pr) < cfg['target_shadow_extent'] * pr
    target_mask |= balls[target][0]
    for j, (mask, *_) in enumerate(balls):
        if j != target: target_mask &= ~mask
    target_mask &= ~occluders
    moving = lama_paste(lama, rgb, target_mask, target_mask)
    Image.fromarray(moving).save(out / 'moving_ball_plate.png')
    Image.fromarray(target_mask.astype(np.uint8) * 255).save(out / 'moving_ball_mask.png')

    # ---- felt homography + non-felt depth mesh ----
    H = target_k @ (R + np.outer(t, n) / d) @ inv
    gy, gx = np.indices((h, w), dtype=np.float32)
    pix = np.stack((gx, gy, np.ones_like(gx)), axis=-1)
    rays_src = pix @ inv.T
    xyz = rays_src * depth[..., None]
    ray_depth = d / np.einsum('...i,i->...', rays_src, n)
    xyz[erase] = rays_src[erase] * ray_depth[erase, None]
    coords = xyz @ R.T + t
    q = coords @ target_k.T
    vertices = np.ascontiguousarray(np.dstack((q[..., 0] / q[..., 2], q[..., 1] / q[..., 2], coords[..., 2])), dtype=np.float32)
    cloth_alpha = cv2.warpPerspective(cloth.astype(np.uint8) * 255, H, (w, h)).astype(np.float32) / 255
    mesh = np.zeros((h, w, 3), np.float32); mesh_depth = np.full((h, w), np.inf, np.float32)
    use = ((~cloth) & ~invalid & np.isfinite(depth) & (depth > 0)).astype(np.uint8)
    slivers = np.zeros((h, w), bool)
    if cfg['mesh_min_thickness_px'] > 1:
        kk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (cfg['mesh_min_thickness_px'],) * 2)
        opened = cv2.morphologyEx(use, cv2.MORPH_OPEN, kk)
        slivers = (use > 0) & (opened == 0)
        use = opened
    use = np.ascontiguousarray(use, dtype=np.uint8)
    raster = ctypes.CDLL(str(Path(__file__).with_name('raster.so'))).mesh
    raster.argtypes = [ctypes.c_int, ctypes.c_int] + [ctypes.c_void_p] * 3 + [ctypes.c_float] + [ctypes.c_void_p] * 2
    raster(w, h, vertices.ctypes.data, np.ascontiguousarray(clear, dtype=np.float32).ctypes.data, use.ctypes.data,
           cfg['mesh_depth_jump'], mesh.ctypes.data, mesh_depth.ctypes.data)
    target_rays = pix @ np.linalg.inv(target_k).T
    scaled_n = R @ n
    table_depth = (d + scaled_n @ t) / np.einsum('...i,i->...', target_rays, scaled_n)
    mesh_visible = np.isfinite(mesh_depth) & ((cloth_alpha < .5) | (mesh_depth < table_depth))
    height_over_r = np.where(np.isfinite(mesh_depth), (table_depth - mesh_depth) * np.abs(np.einsum('...i,i->...', target_rays, scaled_n)) / r, -np.inf)
    if os.environ.get('VF_DEBUG'):
        np.savez_compressed(out / 'debug_depth.npz', cloth_alpha=cloth_alpha, mesh_depth=mesh_depth, table_depth=table_depth,
                            height_over_r=height_over_r, cloth=cloth, use=use)
    speckles = np.zeros((h, w), bool)
    if cfg['mesh_speckle_fraction'] > 0:
        over_felt = mesh_visible & (cloth_alpha >= .5)
        speckles = small_components(over_felt, cfg['mesh_speckle_fraction'] * h * w)
        mesh_visible &= ~speckles
    def plate(texture):
        fabric = cv2.warpPerspective(texture, H, (w, h)).astype(np.float32)
        f = fabric * cloth_alpha[..., None]
        f[mesh_visible] = mesh[mesh_visible]
        return f
    base_cover = (cloth_alpha > .01) | mesh_visible
    base_depth = np.where(mesh_visible, mesh_depth, np.inf).astype(np.float32)

    # ---- ball sprites (Mesh_Final rule) ----
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    colors = np.array([np.median(lab[m], axis=0) for m, *_ in balls])
    visible = np.array([min(1, m.sum() / (np.pi * v[2] ** 2)) for m, v, _, _ in balls])
    sprites = []; info = []; layers = []
    for i, (m, v, qq, score) in enumerate(balls):
        cleaned = m.copy(); ys, xs = np.where(m)
        own = np.linalg.norm(lab[ys, xs].astype(float) - colors[i], axis=1)
        for j, color in enumerate(colors):
            if i == j or np.linalg.norm(color - colors[i]) < cfg['same_color_lab_distance']: continue
            near = np.linalg.norm(lab[ys, xs].astype(float) - color, axis=1)
            alien = (near < cfg['foreign_color_cutoff']) & (own - near > cfg['foreign_color_margin'])
            cleaned[ys[alien], xs[alien]] = False
        if cleaned.sum() >= .6 * m.sum(): m = cleaned
        cand = np.flatnonzero((np.linalg.norm(colors - colors[i], axis=1) < cfg['same_color_lab_distance']) &
                              (visible > visible[i] + .08) & (np.arange(len(balls)) != i))
        donor = int(cand[np.argmax(visible[cand])]) if len(cand) and visible[i] < cfg['min_sprite_coverage'] else i
        tex, alpha, origin = photo_sprite(rgb, m, v, (balls[donor][0], fits[donor]), cfg)
        sprites.append((tex, alpha, origin, v))
        warped, near = sphere_layer(tex, alpha, origin, v, uv[i], rp[i], cam[i, 2], r, w, h, xx, yy)
        layers.append((float(cam[i, 2]), warped, near, i))
        err = np.median(abs(np.linalg.norm(qq - fits[i, :2], axis=1) - r * k[0, 0] / centers[i, 2]))
        info.append(dict(id=i + 1, center=v[:2].tolist(), radius=float(v[2]), score=score, median_error_px=float(err), template_id=donor + 1))

    # ---- static frame ----
    frame, covered, _, ball_owner, _ = composite(plate(clear), base_cover, base_depth, layers)
    frame[~covered] = 0
    static_raw = np.uint8(np.clip(frame, 0, 255))
    holes = ~covered
    small = small_components(holes, cfg['small_hole_fraction'] * h * w) if cfg['small_hole_fraction'] > 0 else np.zeros((h, w), bool)
    static_full = lama_paste(lama, static_raw, holes, small) if small.any() else static_raw.copy()
    remaining = holes & ~small

    # ---- framing: largest canvas-aspect rectangle, remaining holes <= limit, containing balls + path ----
    integral = cv2.integral(remaining.astype(np.uint8))
    def ratio(x0, y0, x1, y1):
        return (integral[y1, x1] - integral[y0, x1] - integral[y1, x0] + integral[y0, x0]) / max((x1 - x0) * (y1 - y0), 1)
    need_lo = np.floor(lo * zoom + shift - cfg['frame_margin_px']).astype(int)
    need_hi = np.ceil(hi * zoom + shift + cfg['frame_margin_px']).astype(int)
    need_lo = np.maximum(need_lo, 0); need_hi = np.minimum(need_hi, [w, h])
    best = None; fallback = None
    min_scale = max((need_hi[0] - need_lo[0]) / w, (need_hi[1] - need_lo[1]) / h)
    for scale in np.linspace(1, min_scale, cfg['crop_scale_steps']):
        cw, ch = int(np.ceil(w * scale)), int(np.ceil(h * scale))
        for x0 in np.unique(np.linspace(max(0, need_hi[0] - cw), min(need_lo[0], w - cw), cfg['crop_position_steps']).round().astype(int)):
            for y0 in np.unique(np.linspace(max(0, need_hi[1] - ch), min(need_lo[1], h - ch), cfg['crop_position_steps']).round().astype(int)):
                x1, y1 = x0 + cw, y0 + ch
                if x0 < 0 or y0 < 0 or x1 > w or y1 > h: continue
                if (need_lo < [x0, y0]).any() or (need_hi > [x1, y1]).any(): continue
                rr_ = ratio(x0, y0, x1, y1)
                if fallback is None or (rr_, -cw * ch) < fallback[:2]: fallback = (rr_, -cw * ch, (x0, y0, x1, y1))
                if rr_ <= cfg['max_hole_fraction'] and best is None: best = (-cw * ch, rr_, (x0, y0, x1, y1))
                elif rr_ <= cfg['max_hole_fraction'] and best[:2] > (-cw * ch, rr_): best = (-cw * ch, rr_, (x0, y0, x1, y1))
        if best is not None: break
    flags = []
    if best is not None: crop = best[2]
    elif fallback is not None:
        crop = fallback[2]; flags.append(f'remaining holes {100 * fallback[0]:.2f}% > {100 * cfg["max_hole_fraction"]:.0f}% (kept balls and path)')
    else:
        crop = (0, 0, w, h); flags.append('no rectangle contains balls and path')
    x0, y0, x1, y1 = [int(v) for v in crop]
    region = np.s_[y0:y1, x0:x1]
    Image.fromarray(static_full[region]).save(out / 'plus12.png')
    Image.fromarray(static_raw[region]).save(out / 'plus12_before_fill.png')
    Image.fromarray(static_full).save(out / 'plus12_uncropped.png')
    for name, arr in [('hole_mask', holes[region]), ('small_hole_filled', small[region]), ('remaining_hole_mask', remaining[region]),
                      ('felt_mask', (cloth_alpha > .5)[region]), ('mesh_speckles_removed', speckles[region]),
                      ('hole_mask_uncropped', holes), ('remaining_hole_mask_uncropped', remaining), ('border_invalid_source', invalid)]:
        Image.fromarray(arr.astype(np.uint8) * 255).save(out / f'{name}.png')
    e_ = cfg['check_mask_erode_px']; expected = []
    for i, (mask_, *_) in enumerate(balls):
        core = cv2.erode(mask_.astype(np.uint8), np.ones((2 * e_ + 1,) * 2, np.uint8)) > 0
        disk = float((np.hypot(xx - uv[i, 0], yy - uv[i, 1]) < rp[i]).sum())
        front = ball_owner == i + 1
        expected.append(dict(id=i + 1, u=float(uv[i, 0] - x0), v=float(uv[i, 1] - y0), radius=float(rp[i]),
            lab=np.median(lab[core if core.sum() >= 5 else mask_].astype(float), axis=0).tolist(),
            is_target=bool(i == target), front_fraction=float(front.sum() / max(disk, 1)),
            front_fraction_in_crop=float(front[region].sum() / max(disk, 1))))
    (out / 'expected_balls.json').write_text(json.dumps(dict(crop=[x0, y0, x1, y1], balls=expected), indent=2))

    # ---- video ----
    video = dict(frames=0)
    if n_frames > 0:
        clear_v = clear.copy(); clear_v[target_mask] = moving[target_mask]
        others = [l for l in layers if l[3] != target]
        base_v, cover_v, depth_v, _, drawn_v = composite(plate(clear_v), base_cover, base_depth, others)
        raw_v = base_v.copy(); raw_v[~cover_v] = 0
        raw_v = np.uint8(np.clip(raw_v, 0, 255))
        holes_v = ~cover_v
        small_v = small_components(holes_v, cfg['small_hole_fraction'] * h * w) if cfg['small_hole_fraction'] > 0 else np.zeros((h, w), bool)
        filled_v = lama_paste(lama, raw_v, holes_v, small_v).astype(np.float32) if small_v.any() else raw_v.astype(np.float32)
        lum = lambda a: a.astype(np.float32) @ np.array([.299, .587, .114], np.float32)
        ratio_src = np.ones((h, w), np.float32)
        zone = target_mask & ~balls[target][0] & cloth
        ratio_src[zone] = np.clip(lum(rgb)[zone] / np.maximum(lum(moving)[zone], 1), cfg['shadow_ratio_min'], 1)
        cloth_top = (cloth_alpha > .5) & ~mesh_visible & ~drawn_v & cover_v
        tex, alpha, origin, fit = sprites[target]
        frames_dir = frame_root / folder.name
        frames_dir.mkdir(parents=True, exist_ok=True)
        allowed = np.zeros((h, w), bool); first = None; outside_changes = 0; plan = []
        for f_i, s in enumerate(s_frames):
            delta = s * u
            Hs = target_k @ (R @ (d * np.eye(3) + np.outer(delta, n)) + np.outer(t, n)) @ inv
            shadow = cv2.warpPerspective(ratio_src, Hs, (w, h), borderValue=1.0)
            img = filled_v.copy()
            shadow[shadow > .999] = 1.0
            img[cloth_top] *= shadow[cloth_top, None]
            c = centers[target] + delta
            cc = R @ c + t
            p = target_k @ cc; puv_s = p[:2] / p[2]
            rad = fits[target, 2] * centers[target, 2] / cc[2] * zoom
            warped, near = sphere_layer(tex, alpha, origin, fit, puv_s, rad, cc[2], r, w, h, xx, yy)
            use_t = (near > 0) & (near < depth_v) & (warped[..., 3] > .002)
            img[use_t] = img[use_t] * (1 - warped[..., 3][use_t, None]) + warped[..., :3][use_t]
            img[~(cover_v | small_v | use_t)] = 0
            img = np.uint8(np.clip(np.rint(img), 0, 255))
            changed_zone = use_t | (cloth_top & (shadow < .999))
            allowed |= changed_zone
            if first is None: first = img
            else: outside_changes += int((np.any(img != first, axis=2) & ~allowed).sum())
            Image.fromarray(img[region]).save(frames_dir / f'{f_i:03d}.png')
            plan.append(dict(frame=f_i, drawn_px=int(use_t.sum()), disk_px=int((np.hypot(xx - puv_s[0], yy - puv_s[1]) < rad).sum()), s_over_r=float(s / r), u=float(puv_s[0] - x0), v=float(puv_s[1] - y0), radius=float(rad)))
        mp4 = out / f'video_{n_frames}f.mp4'
        encode(frames_dir, mp4, cfg['video_fps'], ffmpeg)
        diff = np.abs(first[region].astype(int) - static_full[region].astype(int)).max(2)
        video = dict(frames=n_frames, fps=cfg['video_fps'], mp4=str(mp4), frames_dir=str(frames_dir), stop_reason=stop_reason,
                     stopped_early=bool(stop < S - 1e-9), travel_over_r=float(stop / r), planned_over_r=float(S / r),
                     outside_allowed_changed_pixels=outside_changes,
                     frame0_vs_static_mean_abs=float(np.abs(first[region].astype(int) - static_full[region].astype(int)).mean()),
                     frame0_vs_static_pixels_gt8=float((diff > 8).mean()), frame0_vs_static_max=int(diff.max()),
                     target_id=target + 1, plan=plan)
        (out / f'video_{n_frames}f.json').write_text(json.dumps(video, indent=2))
    median = float(np.median([b['median_error_px'] for b in info]))
    record = dict(crop=[x0, y0, x1, y1], uncropped_hole_fraction=float(holes.mean()), hole_fraction=float(holes[region].mean()),
                  small_hole_filled_fraction=float(small[region].mean()), remaining_hole_fraction=float(remaining[region].mean()),
                  framing_flags=flags, speckle_pixels_removed=int(speckles.sum()), sliver_source_pixels=int(slivers.sum()), background_mask_pixels_on_felt=background_on_felt, cloth_fraction_source=float(cloth.mean()), border_invalid_pixels=int(invalid.sum()),
                  target_id=target + 1, balls=len(info), median_error_px=median, manual_clicks=len(clicks), plane_support=support,
                  zoom=float(zoom), path_stop_reason=stop_reason, path_travel_over_r=float(stop / r), ball_details=info,
                  video={k_: v_ for k_, v_ in video.items() if k_ != 'plan'}, plate_color_shift_rgb=color_shift,
                  canvas=dict(size=[w, h], target=target, shot_direction=shot_dir.tolist(), path_uv=puv.tolist(), path_radius=prr.tolist(),
                              balls=[dict(id=i + 1, u=float(uv[i, 0]), v=float(uv[i, 1]), radius=float(rp[i]), eligible=bool(eligible[i]))
                                     for i in range(len(balls))]))
    (out / 'metrics.json').write_text(json.dumps(record, indent=2))
    return record


def main():
    p = argparse.ArgumentParser()
    for key in ('inputs', 'output', 'config', 'sam', 'vggt_repo', 'vggt_weights', 'lama', 'plates', 'frame_root', 'ffmpeg'):
        p.add_argument(key, type=Path)
    p.add_argument('--frames', default='none', choices=['none', 'preview', 'full'])
    a = p.parse_args()
    cfg = json.loads(a.config.read_text())
    n_frames = {'none': 0, 'preview': cfg['video_preview_frames'], 'full': cfg['video_frames']}[a.frames]
    model = Sam3Model.from_pretrained(str(a.sam), dtype=torch.float32).cuda().eval()
    processor = Sam3Processor.from_pretrained(str(a.sam))
    sys.path.insert(0, str(a.vggt_repo))
    from vggt.models.vggt import VGGT
    from vggt.utils.pose_enc import pose_encoding_to_extri_intri
    vggt = VGGT(); vggt.load_state_dict(torch.load(a.vggt_weights, map_location='cpu', weights_only=True)); vggt.cuda().eval()
    lama = torch.jit.load(str(a.lama), map_location='cuda').eval()
    a.output.mkdir(parents=True, exist_ok=True)
    rows = []
    for folder in sorted(x for x in a.inputs.iterdir() if (x / 'photo.png').is_file()):
        try:
            m = render(folder, a.output / folder.name, model, processor, vggt, pose_encoding_to_extri_intri, lama, cfg,
                       a.plates, n_frames, a.frame_root / f'{a.output.name}_{n_frames}f', str(a.ffmpeg))
            rows.append([folder.name, m['balls'], round(m['median_error_px'], 3), round(100 * m['uncropped_hole_fraction'], 3),
                         round(100 * m['hole_fraction'], 3), round(100 * m['small_hole_filled_fraction'], 3),
                         round(100 * m['remaining_hole_fraction'], 3), '; '.join(m['framing_flags']), m['path_stop_reason']])
        except Exception as err:
            import traceback; traceback.print_exc()
            rows.append([folder.name, '', '', '', '', '', '', f'ERROR {err}', ''])
        print(rows[-1], flush=True)
    with (a.output / 'summary.csv').open('w') as f:
        wr = csv.writer(f)
        wr.writerow(['scene', 'balls', 'median_error_px', 'uncropped_hole_percent', 'crop_hole_percent', 'lama_small_filled_percent',
                     'left_black_percent', 'framing_flag', 'path_stop'])
        wr.writerows(rows)


if __name__ == '__main__':
    main()
