"""ViewForce renderer: one photo + one push -> shared 3D table state -> physics -> any number of views.
One config for all scenes; no per-scene branching.

args: inputs output config sam vggt_repo vggt_weights lama plates [--angles=0,12,...] [--scenes scene_01,...]
Per scene folder in `inputs`: photo.png, arrow.json (origin, direction in photo pixels), pockets.json (visible pocket mouths
[[x, y], ...] in photo pixels; [] when the photo shows none, e.g. carom tables).

  physics   Every ball is a disc of radius r moving on the table plane. The boundary is the convex hull of the felt mask
            back-projected onto the plane, every edge inset by r * (1 + phys_wall_extra_inset_r). The struck ball gets the
            initial speed with which it would, unimpeded, travel phys_free_distance_r radii and stop at frame
            phys_free_stop_frame (constant rolling deceleration, same for every ball). Cushion: mirror reflection, velocity
            * phys_wall_restitution. Ball-ball: equal-mass collision along the line of centres with phys_ball_restitution.
            Pockets: a moving ball whose centre comes within pocket_capture_r * r of a pocket mouth drops in: it is no longer
            drawn and takes no further part in collisions.
            phys_photo_border 'shorten': the photo border is never a cushion; if a ball would reach it, the shot is
            shortened by factors of 0.85 until it does not.
  views     The same plane trajectories are rendered for every angle in view_angles_deg (rotation about the table normal).
            Each view has one static plate (moving balls removed from the photo by LaMa, static balls as sprites), its hole
            mask in an 832x480 (or 480x832) window, and per-frame layers: moving-ball sprites, depth-tested against the
            static scene, and the multiplicative shadow map. Frames are assembled after the plate is filled (fill.py).
  occluders mesh_cut_occluders: cue, hand, person and rack are meshed separately, so no triangle bridges an occluder and the
            felt behind it. occluder_underlay: the felt under every occluder is completed first and warped with the table.
            remove_labels: optional removal of the listed objects before anything else.
  detail    plate_reinpaint_dilate_px (erased ball areas), cloth_edge_erode_px (felt edge), shadow_zone_voronoi /
            shadow_ratio_blur_frac / shadow_feather_frac (soft moving shadows), sprite_edge_decontam_px (sprite edge colour).
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import binary_fill_holes, distance_transform_edt
import torch
from transformers import Sam3Model, Sam3Processor
import ctypes

from geometry import circle, depth_prediction, photo_sprite, segment
from scene import border_invalid, composite, lama_paste, small_components, sphere_layer


def decontaminate(tex, alpha, origin, fit, px):
    if px <= 0: return tex
    x, y, r = fit; h, w = alpha.shape
    yy, xx = np.mgrid[origin[1]:origin[1] + h, origin[0]:origin[0] + w]
    inner = np.hypot(xx - x, yy - y) <= r - px
    if inner.sum() < 5: return tex
    idx = distance_transform_edt(~inner, return_distances=False, return_indices=True)
    out = tex.copy(); band = (alpha > 0) & ~inner
    out[band] = tex[idx[0][band], idx[1][band]]
    return out


def sprite_local(tex, alpha, origin, fit, cuv, rad, zc, r3, w, h):
    x0, y0 = origin; s = rad / fit[2]
    bx0, by0 = max(int(np.floor(cuv[0] - rad - 2)), 0), max(int(np.floor(cuv[1] - rad - 2)), 0)
    bx1, by1 = min(int(np.ceil(cuv[0] + rad + 3)), w), min(int(np.ceil(cuv[1] + rad + 3)), h)
    if bx1 <= bx0 or by1 <= by0: return None
    M = np.array([[s, 0, cuv[0] - s * (fit[0] - x0) - bx0], [0, s, cuv[1] - s * (fit[1] - y0) - by0]])
    rgba = np.dstack([tex.astype(np.float32) * alpha[..., None], alpha]).astype(np.float32)
    warped = cv2.warpAffine(rgba, M, (bx1 - bx0, by1 - by0), flags=cv2.INTER_LINEAR)
    yy, xx = np.mgrid[by0:by1, bx0:bx1]
    near = zc - r3 * np.sqrt(np.maximum(0, 1 - ((xx - cuv[0]) / rad) ** 2 - ((yy - cuv[1]) / rad) ** 2))
    return (slice(by0, by1), slice(bx0, bx1)), warped, near.astype(np.float32)


def setup(folder, segmenter, processor, depth_model, decode_pose, lama, cfg, plates):
    """Table calibration, ball centres, felt plane, depth mesh and clean plate of one photo."""
    pil = Image.open(folder / 'photo.png').convert('RGB')
    rgb = np.asarray(pil).copy()
    if np.mean(rgb[-1].min(axis=1) > cfg['scanline_rgb_min']) > cfg['scanline_min_fraction']:
        pil = pil.crop((0, 0, pil.width, pil.height - 1)); rgb = np.asarray(pil).copy()
    h, w = rgb.shape[:2]
    shot = json.loads((folder / 'arrow.json').read_text())
    clicks = json.loads((folder / 'clicks.json').read_text()) if (folder / 'clicks.json').exists() else []
    pockets_px = json.loads((folder / 'pockets.json').read_text()) if (folder / 'pockets.json').exists() else []
    items = segment(pil, segmenter, processor, clicks, cfg)
    balls = []; objects = []
    for name, score, mask in items:
        if name == 'ball':
            fitted = circle(mask, cfg)
            if fitted is not None: balls.append((mask, *fitted, score))
        else: objects.append((name, mask))
    archived = plates / folder.name
    cal = json.loads((archived / 'metrics.json').read_text())
    depth, _ = depth_prediction(rgb, depth_model, cfg, decode_pose)
    h0, w0 = rgb.shape[:2]
    removed = np.zeros((h0, w0), bool)
    for label, mask in objects:
        if label in cfg.get('remove_labels', []): removed |= mask
    if removed.any():
        kd = np.ones((2 * cfg['remove_dilate_px'] + 1,) * 2, np.uint8)
        removed = (cv2.dilate(removed.astype(np.uint8), kd) > 0)
        for m_, *_ in balls: removed &= ~m_
        rgb = lama_paste(lama, rgb, removed, removed)
        objects = [(l_, m_) for l_, m_ in objects if l_ not in cfg.get('remove_labels', [])]
        keep = ~removed & np.isfinite(depth) & (depth > 0)
        idx = distance_transform_edt(~keep, return_distances=False, return_indices=True)
        depth = depth[idx[0], idx[1]]
    k = np.array(cal['K_proposed']); n = np.array(cal['plane_proposed']); d = cal['plane_offset']; r = cal['radius_proposed']
    inv = np.linalg.inv(k)
    fits = np.array([b[1] for b in balls])
    rays = np.c_[fits[:, :2], np.ones(len(fits))] @ inv.T
    centers = rays * ((d + r) / (rays @ n))[:, None]
    yy, xx = np.ogrid[:h, :w]
    erase = cv2.imread(str(archived / 'mask.png'), 0) > 0
    clear = np.asarray(Image.open(archived / ('plate.png' if cfg['plate_source'] == 'felt_regression' else 'hard_paste.png')).convert('RGB')).copy()
    if removed.any(): clear[removed] = rgb[removed]
    if cfg.get('plate_reinpaint_dilate_px', 0) > 0:
        kd = np.ones((2 * cfg['plate_reinpaint_dilate_px'] + 1,) * 2, np.uint8)
        erase = cv2.dilate(erase.astype(np.uint8), kd) > 0
        yy_, xx_ = np.ogrid[:h, :w]
        for m_, (cx_, cy_, rr_), _, _ in balls:
            erase |= np.hypot(xx_ - cx_, yy_ - cy_) < cfg['plate_reinpaint_disc_scale'] * rr_
            erase |= cv2.dilate(m_.astype(np.uint8), np.ones((2 * int(.12 * rr_) + 1,) * 2, np.uint8)) > 0
        clear = lama_paste(lama, rgb, erase, erase)
    if cfg.get('plate_chroma_ring_px', 0) > 0:
        # erased ball areas keep LaMa's lightness (shadows) but take the chroma of the felt ring around them:
        # removes the coloured ball-like smudges LaMa leaves, without flattening the contact shadow
        lab_c = cv2.cvtColor(clear, cv2.COLOR_RGB2LAB).astype(np.float32); lab_p = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
        allb = np.zeros((h, w), bool)
        for m_, *_ in balls: allb |= m_
        kr_ = np.ones((2 * cfg['plate_chroma_ring_px'] + 1,) * 2, np.uint8)
        n_e, lab_e = cv2.connectedComponents(erase.astype(np.uint8), 8)
        for c_ in range(1, n_e):
            comp = lab_e == c_
            ring = (cv2.dilate(comp.astype(np.uint8), kr_) > 0) & ~erase & ~allb
            if ring.sum() < 20: continue
            lab_c[comp, 1:] = np.median(lab_p[ring][:, 1:], 0)
        clear = cv2.cvtColor(np.uint8(np.clip(np.rint(lab_c), 0, 255)), cv2.COLOR_LAB2RGB)
    plate_switch = []
    if cfg['plate_source'] == 'auto':
        # per erased component: keep the LaMa paste unless it departs from the felt-regression patch by more than
        # plate_auto_deviation (median RGB L2) - then the LaMa result is treated as a smudge and the regression is used
        reg = np.asarray(Image.open(archived / 'plate.png').convert('RGB'))
        n_e, lab_e = cv2.connectedComponents(erase.astype(np.uint8), 8)
        for c_ in range(1, n_e):
            comp = lab_e == c_
            dev = float(np.median(np.linalg.norm(clear[comp].astype(float) - reg[comp].astype(float), axis=1)))
            if dev > cfg['plate_auto_deviation']:
                clear[comp] = reg[comp]; plate_switch.append(round(dev, 1))
    invalid = border_invalid(rgb, cfg) if cfg['border_scan_px'] > 0 else np.zeros((h, w), bool)
    occluders = np.zeros((h, w), bool); felt = np.zeros((h, w), bool); background = np.zeros((h, w), bool)
    for label, mask in objects:
        if label == 'felt': felt |= mask
        elif label in cfg['felt_wins_over_labels']: background |= mask
        else: occluders |= mask
    plate_cloth = cv2.imread(str(archived / 'cloth_mask.png'), 0) > 0 if cfg['use_plate_cloth_mask'] else np.zeros((h, w), bool)
    occluders |= background & ~(felt | plate_cloth)
    cloth = felt | erase | plate_cloth
    discs = np.zeros((h, w), bool)
    for _, (cx, cy, rr), _, _ in balls:
        cloth |= np.hypot(xx - cx - .15 * rr, yy - cy - .48 * rr) < 1.32 * rr
        discs |= np.hypot(xx - cx, yy - cy) < rr
    surface = binary_fill_holes(cloth | discs)
    cloth = binary_fill_holes(cloth) & ~occluders & ~invalid
    if cfg.get('cloth_edge_erode_px', 0) > 0:
        ke = np.ones((2 * cfg['cloth_edge_erode_px'] + 1,) * 2, np.uint8)
        cloth &= cv2.erode(binary_fill_holes(cloth).astype(np.uint8), ke, borderType=cv2.BORDER_REPLICATE) > 0
    any_ball = np.zeros((h, w), bool)
    for m_, *_ in balls: any_ball |= m_
    if cfg['plate_color_align_ring_px'] > 0:
        n_c, lab_c = cv2.connectedComponents(erase.astype(np.uint8), 8)
        ring_k = np.ones((2 * cfg['plate_color_align_ring_px'] + 1,) * 2, np.uint8)
        clear = clear.astype(np.float32)
        for c_ in range(1, n_c):
            comp = lab_c == c_
            ring = (cv2.dilate(comp.astype(np.uint8), ring_k) > 0) & ~erase & cloth & ~any_ball & ~occluders
            band = comp & ~(cv2.erode(comp.astype(np.uint8), ring_k) > 0) & ~any_ball & cloth
            if ring.sum() < 50 or band.sum() < 50: continue
            clear[comp] += np.median(rgb[ring].astype(np.float32), 0) - np.median(clear[band], 0)
        clear = np.uint8(np.clip(np.rint(clear), 0, 255))
    arrow, arrow_direction = np.array(shot['origin'], float), np.array(shot['direction'], float)
    target = int(np.argmin(np.linalg.norm(fits[:, :2] - arrow, axis=1) / fits[:, 2]))
    probe = np.linalg.solve(k, np.r_[fits[target, :2] + 4 * fits[target, 2] * arrow_direction / max(np.linalg.norm(arrow_direction), 1e-8), 1])
    probe = probe * ((d + r) / (probe @ n))
    u = probe - centers[target]; u -= (u @ n) * n; u /= np.linalg.norm(u)
    groups = np.zeros((h, w), np.int32); gi = 0; group_labels = {}
    for label, mask in objects:
        if label == 'felt' or label in cfg['felt_wins_over_labels']: continue
        gi += 1; groups[mask] = gi; group_labels[gi] = label
    # felt hull (for the underlay and the walls)
    cnt_, _ = cv2.findContours(surface.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    hull_mask = np.zeros((h, w), np.uint8)
    cv2.fillPoly(hull_mask, [cv2.convexHull(np.vstack([c_[:, 0] for c_ in cnt_]))], 1); hull_mask = hull_mask > 0
    if removed.any(): cloth |= removed & hull_mask & ~occluders & ~invalid
    under, foot = clear, np.zeros((h, w), bool)
    if cfg.get('occluder_underlay'):
        kd_ = 2 * cfg['underlay_dilate_px'] + 1; occ_all = cv2.dilate((groups > 0).astype(np.uint8), np.ones((kd_, kd_), np.uint8)) > 0
        foot = occ_all & hull_mask & ~invalid
        for m_, *_ in balls: foot &= ~m_
        if foot.any(): under = lama_paste(lama, clear, occ_all, foot)
    surface_phys = surface.copy()
    if cfg.get('phys_exclude_rail'):
        rail = np.zeros((h, w), bool)
        for label, mask in objects:
            if label == 'rail': rail |= mask
        cand = surface & ~(rail & ~discs)
        if cand.sum() >= .7 * surface.sum(): surface_phys = cand
    return dict(pockets_px=pockets_px, group_labels=group_labels, under=under, foot=foot, surface_phys=surface_phys, removed=removed, plate_switch=plate_switch, groups=groups, rgb=rgb, h=h, w=w, balls=balls, objects=objects, fits=fits, centers=centers, k=k, n=n, d=d, r=r, inv=inv,
                erase=erase, clear=clear, invalid=invalid, occluders=occluders, cloth=cloth, surface=surface, depth=depth,
                target=target, u=u, any_ball=any_ball, support=cal['plane_support'])


def simulate(S, cfg, d_scale=1.0):
    n, r, C, k, inv, d = S['n'], S['r'], S['centers'], S['k'], S['inv'], S['d']
    h, w = S['h'], S['w']
    a_ = np.array([1., 0, 0]) if abs(n[0]) < .9 else np.array([0, 1., 0])
    e1 = np.cross(n, a_); e1 /= np.linalg.norm(e1); e2 = np.cross(n, e1)
    E = np.stack([e1, e2]); o = C.mean(0)
    to2 = lambda X: (X - o) @ E.T
    # boundary: convex hull of the felt surface in the photo, back-projected to the plane
    cnt, _ = cv2.findContours(S['surface_phys'].astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    pts = np.vstack([c_[:, 0] for c_ in cnt]).astype(np.float32)
    hull = cv2.convexHull(pts)
    poly = cv2.approxPolyDP(hull, cfg['phys_hull_simplify_frac'] * cv2.arcLength(hull, True), True)[:, 0].astype(float)
    ray = np.c_[poly, np.ones(len(poly))] @ inv.T
    denom = ray @ n
    if not (d / denom > 0).all(): raise ValueError('felt hull reaches the horizon')
    X = ray * (d / denom)[:, None]
    P2 = to2(X)
    on_border = lambda q: q[0] <= 2 or q[1] <= 2 or q[0] >= w - 3 or q[1] >= h - 3
    area = 0.5 * np.sum(P2[:, 0] * np.roll(P2[:, 1], -1) - np.roll(P2[:, 0], -1) * P2[:, 1])
    walls = []
    for i in range(len(P2)):
        a, b = P2[i], P2[(i + 1) % len(P2)]
        t_ = (b - a) / np.linalg.norm(b - a)
        nk = np.array([-t_[1], t_[0]]) if area > 0 else np.array([t_[1], -t_[0]])
        img_border = bool(on_border(poly[i]) and on_border(poly[(i + 1) % len(poly)]) and
                          (abs(poly[i][0] - poly[(i + 1) % len(poly)][0]) < 3 or abs(poly[i][1] - poly[(i + 1) % len(poly)][1]) < 3))
        walls.append(dict(n=nk, c=float(nk @ a + r * (1 + cfg.get('phys_wall_extra_inset_r', 0))), photo_border=img_border, a=a.tolist(), b=b.tolist()))
    N = len(C); F = cfg['video_frames']; K = cfg['phys_substeps']
    pk2 = np.zeros((0, 2)); pk3 = np.zeros((0, 3))
    if len(S['pockets_px']):
        pr_ = np.c_[np.array(S['pockets_px'], float), np.ones(len(S['pockets_px']))] @ inv.T
        pk3 = pr_ * ((d + r) / (pr_ @ n))[:, None]; pk2 = to2(pk3)
    cap = cfg['pocket_capture_r'] * r; pocketed = {}
    p = to2(C).astype(float); v = np.zeros((N, 2))
    D = cfg['phys_free_distance_r'] * r * d_scale; T = cfg['phys_free_stop_frame']
    v0 = 2 * D / T; acc = v0 / T
    u2 = S['u'] @ E.T; u2 /= np.linalg.norm(u2)
    v[S['target']] = v0 * u2
    # a ball whose photographed position already violates a wall gets that wall relaxed to its start (logged)
    cmat = np.array([[min(wl['c'], wl['n'] @ p[i]) for wl in walls] for i in range(N)])
    relaxed = [[i + 1, j] for i in range(N) for j, wl in enumerate(walls) if cmat[i, j] < wl['c'] - 1e-9]
    nmat = np.array([wl['n'] for wl in walls])
    pos = np.zeros((F, N, 2)); vel = np.zeros((F, N, 2)); events = []
    dt = 1.0 / K
    for f in range(F):
        pos[f] = p; vel[f] = v
        if f == F - 1: break
        for s_ in range(K):
            tnow = f + s_ * dt
            sp = np.linalg.norm(v, axis=1)
            mv = sp > 0
            sp_new = np.maximum(sp - acc * dt, 0)
            v[mv] *= (sp_new[mv] / sp[mv])[:, None]
            p = p + v * dt
            for i in np.flatnonzero(np.linalg.norm(v, axis=1) > 0):
                if len(pk2) and np.linalg.norm(pk2 - p[i], axis=1).min() < cap:
                    pocketed[i] = f + 1; v[i] = 0
                    events.append(dict(type='pocket', t=tnow + dt, ball=i + 1, pocket=int(np.argmin(np.linalg.norm(pk2 - p[i], axis=1)))))
                    continue
                g = nmat @ p[i] - cmat[i]
                for j in np.flatnonzero(g < 0):
                    if nmat[j] @ v[i] >= 0: continue
                    vin = v[i].copy()
                    p[i] = p[i] - 2 * g[j] * nmat[j]
                    v[i] = cfg['phys_wall_restitution'] * (v[i] - 2 * (v[i] @ nmat[j]) * nmat[j])
                    events.append(dict(type='wall', t=tnow + dt, ball=i + 1, wall=int(j), photo_border=walls[j]['photo_border'],
                                       v_in=vin.tolist(), v_out=v[i].tolist(), normal=nmat[j].tolist()))
            for i in range(N):
                if i in pocketed: continue
                for j in range(i + 1, N):
                    if j in pocketed: continue
                    dv = p[j] - p[i]; dist = np.linalg.norm(dv)
                    if dist >= 2 * r or dist == 0: continue
                    nh = dv / dist; vn = (v[i] - v[j]) @ nh
                    if vn <= 0: continue
                    before = v[i] + v[j]
                    J = (1 + cfg['phys_ball_restitution']) / 2 * vn
                    vi_in, vj_in = v[i].copy(), v[j].copy()
                    v[i] = v[i] - J * nh; v[j] = v[j] + J * nh
                    after = v[i] + v[j]
                    events.append(dict(type='ball', t=tnow + dt, balls=[i + 1, j + 1], normal=nh.tolist(), vi_in=vi_in.tolist(),
                                       vj_in=vj_in.tolist(), vi_out=v[i].tolist(), vj_out=v[j].tolist(),
                                       momentum_rel_error=float(np.linalg.norm(after - before) / max(np.linalg.norm(before), 1e-12))))
    moving = sorted({int(i) for i in np.flatnonzero(np.linalg.norm(pos - pos[0], axis=2).max(0) > 1e-6 * r)})
    X3 = o + pos @ E  # F x N x 3 (ball-centre plane)
    slack = np.min(np.einsum('wk,fnk->fnw', nmat, pos) - cmat[None], axis=2)  # >= 0 inside
    return dict(pocketed=pocketed, pockets3=pk3, E=E, o=o, pos=pos, vel=vel, X3=X3, events=events, moving=moving, walls=walls, relaxed=relaxed, poly_img=poly.tolist(),
                v0_over_r=v0 / r, acc_over_r=acc / r, d_scale=d_scale, min_slack_over_r=float(slack.min() / r), slack=slack / r)


def physics_checks(sim, r, cfg):
    """View-independent physics acceptance from the frame-sampled trajectories."""
    pos, vel, ev = sim['pos'] / r, sim['vel'] / r, sim['events']
    F = len(pos); acc = sim['acc_over_r']
    ev_frames = {int(np.floor(e['t'] - 1e-9)) for e in ev}
    jumps = []
    for f in range(F - 1):
        if f in ev_frames: continue
        ds = np.abs(np.linalg.norm(vel[f + 1], axis=1) - np.linalg.norm(vel[f], axis=1))
        jumps.append(float(ds.max()))
    bounce_err = []
    for e in ev:
        if e['type'] != 'wall': continue
        b = e['ball'] - 1; fb = int(np.floor(e['t'] - 1e-9))
        if fb - 2 < 0 or fb + 3 >= F: continue
        din = pos[fb, b] - pos[fb - 2, b]; dout = pos[fb + 3, b] - pos[fb + 1, b]
        if np.linalg.norm(din) < 1e-6 or np.linalg.norm(dout) < 1e-6: continue
        nm = np.array(e['normal'])
        ain = np.degrees(np.arccos(np.clip(-din @ nm / np.linalg.norm(din), -1, 1)))
        aout = np.degrees(np.arccos(np.clip(dout @ nm / np.linalg.norm(dout), -1, 1)))
        bounce_err.append(dict(ball=e['ball'], frame=fb, incidence_deg=float(ain), reflection_deg=float(aout), error_deg=float(abs(ain - aout))))
    mom = [e['momentum_rel_error'] for e in ev if e['type'] == 'ball']
    reasons = []
    if sim['min_slack_over_r'] < -1e-3: reasons.append(f"ball centre outside boundary by {-sim['min_slack_over_r']:.3f}r")
    if jumps and max(jumps) > acc * 1.05 + 1e-9: reasons.append(f'speed jump {max(jumps):.4f}r/frame without an event')
    if bounce_err and max(b['error_deg'] for b in bounce_err) > cfg['phys_bounce_tol_deg']:
        reasons.append(f"bounce angle error {max(b['error_deg'] for b in bounce_err):.2f} deg")
    if mom and max(mom) > 1e-6: reasons.append(f'momentum error {max(mom):.2e}')
    end_speed = float(np.linalg.norm(vel[-1], axis=1).max())
    if end_speed > 1e-9: reasons.append(f'still moving at the last frame ({end_speed:.4f}r/frame)')
    return dict(max_speed_jump_r=max(jumps) if jumps else 0.0, friction_step_r=acc, bounces=bounce_err,
                wall_hits=sum(e['type'] == 'wall' for e in ev), photo_border_hits=sum(e['type'] == 'wall' and e['photo_border'] for e in ev),
                ball_collisions=len(mom), max_momentum_rel_error=max(mom) if mom else 0.0, min_slack_r=sim['min_slack_over_r'],
                end_speed_r=end_speed, result='pass' if not reasons else 'fail', reasons=reasons)


def plot_topdown(sim, r, path):
    pos = sim['pos'] / r
    allp = np.vstack([np.array([w_['a'] for w_ in sim['walls']]) / r, pos.reshape(-1, 2)])
    lo, hi = allp.min(0) - 2, allp.max(0) + 2
    s = 700 / max(hi - lo); size = np.ceil((hi - lo) * s).astype(int) + 1
    img = np.full((size[1], size[0], 3), 255, np.uint8)
    P = lambda q: tuple(np.rint((np.asarray(q) / r - lo) * s).astype(int)) if np.asarray(q).ndim == 1 else None
    for w_ in sim['walls']:
        cv2.line(img, P(np.array(w_['a'])), P(np.array(w_['b'])), (0, 0, 255) if w_['photo_border'] else (0, 120, 0), 2)
    for i in range(pos.shape[1]):
        col = (200, 0, 0) if i in sim['moving'] else (120, 120, 120)
        for f in range(1, len(pos)):
            cv2.line(img, tuple(np.rint((pos[f - 1, i] - lo) * s).astype(int)), tuple(np.rint((pos[f, i] - lo) * s).astype(int)), col, 1)
        cv2.circle(img, tuple(np.rint((pos[0, i] - lo) * s).astype(int)), int(s), (160, 160, 160), 1)
        cv2.circle(img, tuple(np.rint((pos[-1, i] - lo) * s).astype(int)), int(s), col, 2)
        cv2.putText(img, str(i + 1), tuple(np.rint((pos[0, i] - lo) * s).astype(int) + 4), cv2.FONT_HERSHEY_SIMPLEX, .4, (0, 0, 0), 1)
    cv2.imwrite(str(path), img)


def choose_window(holes, need_lo, need_hi, cfg):
    h, w = holes.shape
    W, H = (cfg['gf_width'], cfg['gf_height']) if w >= h else (cfg['gf_height'], cfg['gf_width'])
    aspect = W / H
    lo = np.maximum(np.floor(need_lo), 0); hi = np.minimum(np.ceil(need_hi), [w, h])
    integral = cv2.integral(holes.astype(np.uint8))
    ratio = lambda x0, y0, x1, y1: (integral[y1, x1] - integral[y0, x1] - integral[y1, x0] + integral[y0, x0]) / max((x1 - x0) * (y1 - y0), 1)
    max_cw = min(w, h * aspect); min_cw = max(hi[0] - lo[0], (hi[1] - lo[1]) * aspect)
    flags = []
    if min_cw > max_cw:
        flags.append('balls+paths do not fit one window; centred on them'); min_cw = max_cw
    best = fallback = None
    for cw in np.linspace(max_cw, min_cw, 40):
        ch = cw / aspect
        xs = np.linspace(max(0, hi[0] - cw), min(lo[0], w - cw), 25) if hi[0] - lo[0] <= cw else [np.clip((lo[0] + hi[0] - cw) / 2, 0, w - cw)]
        ys = np.linspace(max(0, hi[1] - ch), min(lo[1], h - ch), 25) if hi[1] - lo[1] <= ch else [np.clip((lo[1] + hi[1] - ch) / 2, 0, h - ch)]
        for x0 in xs:
            for y0 in ys:
                x0i, y0i = int(round(x0)), int(round(y0)); x1i, y1i = int(round(x0 + cw)), int(round(y0 + ch))
                if x1i > w or y1i > h: continue
                rr = ratio(x0i, y0i, x1i, y1i)
                if fallback is None or rr < fallback[0]: fallback = (rr, (x0i, y0i, x1i, y1i))
                if best is None and rr <= cfg['gf_max_hole_fraction']: best = (rr, (x0i, y0i, x1i, y1i))
        if best: break
    if best is None: flags.append(f"no window with holes <= {cfg['gf_max_hole_fraction']:.0%}; least-hole window used")
    return (best or fallback)[1], (W, H), flags


def render_view(S, sim, sprites, clear_v, ratios, cfg, angle, out, lama, raster, under_v=None):
    rgb, h, w, k, n, d, r, inv = S['rgb'], S['h'], S['w'], S['k'], S['n'], S['d'], S['r'], S['inv']
    C, balls, fits = S['centers'], S['balls'], S['fits']
    moving = sim['moving']; X3 = sim['X3']; F = X3.shape[0]
    yy, xx = np.ogrid[:h, :w]
    pivot = C.mean(0) - r * n
    R = cv2.Rodrigues(n * np.deg2rad(angle))[0].T
    t = pivot - R @ pivot
    def proj(X, kk):
        cam = X @ R.T + t; q = cam @ kk.T
        return q[..., :2] / q[..., 2:], cam[..., 2]
    uv, zc = proj(C, k); rp = fits[:, 2] * C[:, 2] / zc
    if moving:
        tuv, tz = proj(X3[:, moving].reshape(-1, 3), k); trad = (fits[moving, 2][None] * C[moving, 2][None] / tz.reshape(F, -1)).reshape(-1)
    else:
        tuv, trad = uv[:1], rp[:1]
    eligible = np.array([(x - q >= 0 and y - q >= 0 and x + q < w and y + q < h) for x, y, q in fits]); eligible[moving] = True
    lo = np.minimum((uv[eligible] - rp[eligible, None]).min(0), (tuv - trad[:, None]).min(0))
    hi = np.maximum((uv[eligible] + rp[eligible, None]).max(0), (tuv + trad[:, None]).max(0))
    size = np.array([w, h]); margin = cfg['frame_margin_px'] + 2
    zoom = min(1., np.min((size - 2 * margin) / np.maximum(hi - lo, 1)))
    shift = np.clip(np.zeros(2), margin - lo * zoom, size - margin - hi * zoom)
    tk = np.diag([zoom, zoom, 1.]) @ k; tk[:2, 2] += shift
    uv, zc = proj(C, tk); rp = rp * zoom
    # felt homography + depth mesh
    erase, cloth, invalid, depth = S['erase'], S['cloth'], S['invalid'], S['depth']
    H = tk @ (R + np.outer(t, n) / d) @ inv
    gy, gx = np.indices((h, w), dtype=np.float32)
    pix = np.stack((gx, gy, np.ones_like(gx)), axis=-1)
    rays_src = pix @ inv.T
    xyz = rays_src * depth[..., None]
    ray_depth = d / np.einsum('...i,i->...', rays_src, n)
    xyz[erase] = rays_src[erase] * ray_depth[erase, None]
    coords = xyz @ R.T + t
    q = coords @ tk.T
    vertices = np.ascontiguousarray(np.dstack((q[..., 0] / q[..., 2], q[..., 1] / q[..., 2], coords[..., 2])), dtype=np.float32)
    cloth_alpha = cv2.warpPerspective(cloth.astype(np.uint8) * 255, H, (w, h)).astype(np.float32) / 255
    foot = S['foot']
    warp_alpha = cv2.warpPerspective((cloth | foot).astype(np.uint8) * 255, H, (w, h)).astype(np.float32) / 255 if foot.any() else cloth_alpha
    mesh = np.zeros((h, w, 3), np.float32); mesh_depth = np.full((h, w), np.inf, np.float32); mesh_group = np.zeros((h, w), np.int32)
    use = ((~cloth) & ~invalid & np.isfinite(depth) & (depth > 0)).astype(np.uint8)
    if cfg['mesh_min_thickness_px'] > 1:
        kk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (cfg['mesh_min_thickness_px'],) * 2)
        use = cv2.morphologyEx(use, cv2.MORPH_OPEN, kk)
    use = np.ascontiguousarray(use, dtype=np.uint8)
    groups = S['groups'] if cfg['mesh_cut_occluders'] else np.zeros((h, w), np.int32)
    tex_v = np.ascontiguousarray(clear_v, dtype=np.float32)
    for g in np.unique(groups[use > 0]):
        ug = np.ascontiguousarray((use > 0) & (groups == g), dtype=np.uint8)
        m_g = np.zeros((h, w, 3), np.float32); d_g = np.full((h, w), np.inf, np.float32)
        raster(w, h, vertices.ctypes.data, tex_v.ctypes.data, ug.ctypes.data, cfg['mesh_depth_jump'], m_g.ctypes.data, d_g.ctypes.data)
        closer = d_g < mesh_depth
        mesh[closer] = m_g[closer]; mesh_depth[closer] = d_g[closer]; mesh_group[closer] = g
    target_rays = pix @ np.linalg.inv(tk).T
    sn = R @ n
    table_depth = (d + sn @ t) / np.einsum('...i,i->...', target_rays, sn)
    occ_win = (mesh_group > 0) & (mesh_depth < table_depth * (1 + cfg.get('occluder_depth_tol', 0))) if foot.any() else False
    mesh_visible = np.isfinite(mesh_depth) & ((cloth_alpha < .5) | (mesh_depth < table_depth) | occ_win)
    fabric = cv2.warpPerspective(clear_v if under_v is None else under_v, H, (w, h)).astype(np.float32) * warp_alpha[..., None]
    fabric[mesh_visible] = mesh[mesh_visible]
    base_cover = (warp_alpha > .01) | mesh_visible
    pgroups = [g for g, l_ in S['group_labels'].items() if l_ in cfg.get('person_labels', ['person', 'hand'])]
    person_px = mesh_visible & np.isin(mesh_group, pgroups) if pgroups else np.zeros((h, w), bool)
    cloth_alpha = warp_alpha
    base_depth = np.where(mesh_visible, mesh_depth, np.inf).astype(np.float32)
    layers = []
    for i in range(len(balls)):
        if i in moving: continue
        tex, alpha, origin, fit = sprites[i]
        warped, near = sphere_layer(tex, alpha, origin, fit, uv[i], rp[i], zc[i], r, w, h, xx, yy)
        layers.append((float(zc[i]), warped, near, i))
    base, cover, depth_v, owner, drawn = composite(fabric, base_cover, base_depth, layers)
    raw = np.uint8(np.clip(np.where(cover[..., None], base, 0), 0, 255))
    holes = ~cover
    small = small_components(holes, cfg['small_hole_fraction'] * h * w) if cfg['small_hole_fraction'] > 0 else np.zeros((h, w), bool)
    plate = lama_paste(lama, raw, holes, small) if small.any() else raw.copy()
    remaining = holes & ~small
    cloth_top = (cloth_alpha > .5) & ~mesh_visible & ~drawn & cover
    # per-frame moving layers on the canvas
    frames_uv = []; L = []
    for f in range(F):
        Sh = np.ones((h, w), np.float32)
        Lrgb = np.zeros((h, w, 3), np.float32); La = np.zeros((h, w), np.float32); solid = np.zeros((h, w), bool)
        dbuf = depth_v.copy(); fr = {}
        order = sorted(moving, key=lambda j: -proj(X3[f, j], tk)[1])
        for j in order:
            if j in sim['pocketed'] and f >= sim['pocketed'][j]:
                fr[j] = (proj(X3[f, j], tk)[0], fits[j, 2] * C[j, 2] / proj(X3[f, j], tk)[1] * zoom, 0); continue
            delta = X3[f, j] - C[j]
            Hs = tk @ (R @ (d * np.eye(3) + np.outer(delta, n)) + np.outer(t, n)) @ inv
            sh = cv2.warpPerspective(ratios[j], Hs, (w, h), borderValue=1.0); sh[sh > .999] = 1
            Sh *= sh
            cuv, cz = proj(X3[f, j], tk); rad = fits[j, 2] * C[j, 2] / cz * zoom
            tex, alpha, origin, fit = sprites[j]
            res = sprite_local(tex, alpha, origin, fit, cuv, rad, cz, r, w, h)
            drawn_px = 0
            if res is not None:
                sl, warped, near = res
                ok = (near > 0) & (near < dbuf[sl]) & (warped[..., 3] > .002)
                a = np.where(ok, warped[..., 3], 0)[..., None]
                Lrgb[sl] = Lrgb[sl] * (1 - a) + np.where(ok[..., None], warped[..., :3], 0)
                La[sl] = La[sl] * (1 - a[..., 0]) + a[..., 0]
                sol = ok & (warped[..., 3] > .5)
                dbuf[sl][sol] = near[sol]; solid[sl] |= sol; drawn_px = int(sol.sum())
            fr[j] = (cuv, rad, drawn_px)
        Sh = np.where(cloth_top, Sh, 1).astype(np.float32)
        frames_uv.append(fr); L.append((Sh, Lrgb, La, solid))
    # window: all eligible balls + every moving position
    allm = np.array([[*fr[j][0], fr[j][1]] for fr in frames_uv for j in moving]) if moving else np.array([[*uv[0], rp[0]]])
    pts_lo = np.vstack([uv[eligible] - rp[eligible, None], allm[:, :2] - allm[:, 2:]]).min(0) - cfg['frame_margin_px']
    pts_hi = np.vstack([uv[eligible] + rp[eligible, None], allm[:, :2] + allm[:, 2:]]).max(0) + cfg['frame_margin_px']
    (x0, y0, x1, y1), (W, Hh), flags = choose_window(remaining, pts_lo, pts_hi, cfg)
    s = W / (x1 - x0)
    rz = lambda a_, interp=cv2.INTER_AREA: cv2.resize(a_[y0:y1, x0:x1], (W, Hh), interpolation=interp)
    win_raw = rz(plate); win_hole = rz(remaining.astype(np.float32)) > 0
    win_raw[win_hole] = 0
    out.mkdir(parents=True, exist_ok=True)
    Image.fromarray(win_raw).save(out / 'raw.png'); Image.fromarray(win_hole.astype(np.uint8) * 255).save(out / 'hole.png')
    Image.fromarray(rz(cloth_top.astype(np.uint8) * 255, cv2.INTER_NEAREST)).save(out / 'cloth_top.png')
    Image.fromarray(rz(person_px.astype(np.uint8) * 255, cv2.INTER_NEAREST)).save(out / 'person.png')
    Sw = np.stack([rz(l[0]) for l in L]); Lw = np.stack([rz(l[1]) for l in L]); Aw = np.stack([rz(l[2]) for l in L])
    np.savez_compressed(out / 'layers.npz', shadow=np.uint8(np.clip(np.rint(Sw * 255), 0, 255)),
                        rgb=np.uint8(np.clip(np.rint(Lw), 0, 255)), alpha=np.uint8(np.clip(np.rint(Aw * 255), 0, 255)))
    # expected balls per frame (window coords): required when >= half its disc is drawn in front and fully inside
    plan = []
    disk_area = lambda c_, rad: max(float(np.pi * rad * rad), 1)
    for f, fr in enumerate(frames_uv):
        solid = L[f][3]; rows = []
        for i in range(len(balls)):
            if i in moving:
                cuv, rad, dp = fr[i]; front = dp / disk_area(cuv, rad)
            else:
                cuv, rad = uv[i], rp[i]
                own = owner == i + 1
                front = float((own & ~solid).sum()) / disk_area(cuv, rad)
            u_, v_, r_ = (cuv[0] - x0) * s, (cuv[1] - y0) * s, rad * s
            inside = r_ <= u_ <= W - r_ and r_ <= v_ <= Hh - r_
            partly = -r_ < u_ < W + r_ and -r_ < v_ < Hh + r_
            rows.append(dict(id=i + 1, u=float(u_), v=float(v_), radius=float(r_), moving=i in moving, front=float(min(front, 1)),
                             required=bool(inside and front >= cfg['check_min_front_fraction']),
                             optional=bool(partly and front >= cfg['check_optional_front_fraction'])))
        plan.append(rows)
    # source-view comparison at 0 deg (frame 0 = all balls at their photo positions)
    comp = None
    if abs(angle) < 1e-9:
        Sh, Lrgb, La, _ = L[0]
        f0 = plate.astype(np.float32) * Sh[..., None] * (1 - La[..., None]) + Lrgb
        A = np.array([[zoom, 0, shift[0]], [0, zoom, shift[1]]])
        photo_c = cv2.warpAffine(rgb, A, (w, h), flags=cv2.INTER_LINEAR)
        valid = np.zeros((h, w), bool); valid[y0:y1, x0:x1] = True
        valid &= cv2.warpAffine(np.ones((h, w), np.uint8), A, (w, h), flags=cv2.INTER_NEAREST) > 0
        valid &= ~remaining
        diff = np.abs(f0 - photo_c.astype(np.float32)).max(2)
        comp = dict(zoom=float(zoom), mean_abs=float(diff[valid].mean()), frac_gt8=float((diff[valid] > 8).mean()),
                    frac_gt24=float((diff[valid] > 24).mean()), compared_px=int(valid.sum()))
        Image.fromarray(rz(photo_c)).save(out / 'photo_window.png')
        Image.fromarray(rz(np.uint8((diff > 8) * 255))).save(out / 'diff_vs_photo_gt8.png')
    view = dict(angle=angle, zoom=float(zoom), window=[x0, y0, x1, y1], size=[W, Hh], scale=float(s), flags=flags,
                hole_fraction=float(win_hole.mean()), canvas_hole_fraction=float(holes.mean()), moving=[j + 1 for j in moving],
                source_comparison=comp, pocketed={str(j + 1): fr_ for j, fr_ in sim['pocketed'].items()},
                pockets_uv=[[float((q[0] - x0) * s), float((q[1] - y0) * s)] for q in (proj(sim['pockets3'], tk)[0] if len(sim['pockets3']) else [])])
    (out / 'view.json').write_text(json.dumps(view, indent=2))
    (out / 'plan.json').write_text(json.dumps(plan))
    return view


def main():
    p = argparse.ArgumentParser()
    for key in ('inputs', 'output', 'config', 'sam', 'vggt_repo', 'vggt_weights', 'lama', 'plates'):
        p.add_argument(key, type=Path)
    p.add_argument('--angles', default=None)
    p.add_argument('--scenes', default=None)
    a = p.parse_args()
    cfg = json.loads(a.config.read_text())
    angles = [float(x) for x in a.angles.split(',')] if a.angles else cfg['view_angles_deg']
    model = Sam3Model.from_pretrained(str(a.sam), dtype=torch.float32).cuda().eval()
    processor = Sam3Processor.from_pretrained(str(a.sam))
    sys.path.insert(0, str(a.vggt_repo))
    from vggt.models.vggt import VGGT
    from vggt.utils.pose_enc import pose_encoding_to_extri_intri
    vggt = VGGT(); vggt.load_state_dict(torch.load(a.vggt_weights, map_location='cpu', weights_only=True)); vggt.cuda().eval()
    lama = torch.jit.load(str(a.lama), map_location='cuda').eval()
    raster = ctypes.CDLL(str(Path(__file__).with_name('raster.so'))).mesh
    raster.argtypes = [ctypes.c_int, ctypes.c_int] + [ctypes.c_void_p] * 3 + [ctypes.c_float] + [ctypes.c_void_p] * 2
    a.output.mkdir(parents=True, exist_ok=True)
    folders = sorted(x for x in a.inputs.iterdir() if (x / 'photo.png').is_file())
    if a.scenes: folders = [f for f in folders if f.name in a.scenes.split(',')]
    for folder in folders:
        out = a.output / folder.name; out.mkdir(exist_ok=True)
        try:
            S = setup(folder, model, processor, vggt, pose_encoding_to_extri_intri, lama, cfg, a.plates)
            d_scale = 1.0; sim = simulate(S, cfg)
            while cfg.get('phys_photo_border') == 'shorten' and d_scale > .1 and \
                    any(e['type'] == 'wall' and e['photo_border'] for e in sim['events']):
                d_scale *= .85; sim = simulate(S, cfg, d_scale)
            pc = physics_checks(sim, S['r'], cfg)
            plot_topdown(sim, S['r'], out / 'physics_topdown.png')
            rgb, h, w, r, balls, fits = S['rgb'], S['h'], S['w'], S['r'], S['balls'], S['fits']
            yy, xx = np.ogrid[:h, :w]
            lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
            colors = np.array([np.median(lab[m], axis=0) for m, *_ in balls])
            visible = np.array([min(1, m.sum() / (np.pi * v[2] ** 2)) for m, v, _, _ in balls])
            sprites = []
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
                tex = decontaminate(tex, alpha, origin, v, cfg['sprite_edge_decontam_px'])
                sprites.append((tex, alpha, origin, v))
            # moving balls removed from the source plate (LaMa once, union of their zones); per-ball shadow ratio
            zones = {}; union = np.zeros((h, w), bool)
            for j in sim['moving']:
                x, y, pr = fits[j]
                z = (np.hypot(xx - x - .19 * pr, yy - y - .34 * pr) < cfg['target_shadow_extent'] * pr) | balls[j][0] | \
                    (np.hypot(xx - x, yy - y) < cfg['phys_remove_disc_scale'] * pr)
                for i, (mask, *_) in enumerate(balls):
                    if i not in sim['moving']: z &= ~mask
                z &= ~S['occluders']
                if cfg['shadow_zone_voronoi']:
                    dn = np.hypot(xx - x, yy - y) / pr
                    for i in range(len(balls)):
                        if i != j: z &= dn <= np.hypot(xx - fits[i, 0], yy - fits[i, 1]) / fits[i, 2]
                zones[j] = z; union |= z
            moving_plate = lama_paste(lama, rgb, union, union) if union.any() else rgb.copy()
            if cfg['moving_patch_align_ring_px'] > 0:
                # same boundary rule as the plate colour alignment: each removal patch is shifted by the median colour
                # step between the photo ring outside it and its own inner band (only patch pixels change)
                mp = moving_plate.astype(np.float32)
                n_c, lab_c = cv2.connectedComponents(union.astype(np.uint8), 8)
                kr = np.ones((2 * cfg['moving_patch_align_ring_px'] + 1,) * 2, np.uint8)
                for c_ in range(1, n_c):
                    comp = lab_c == c_
                    ring = (cv2.dilate(comp.astype(np.uint8), kr) > 0) & ~union & S['cloth'] & ~S['any_ball'] & ~S['occluders']
                    band = comp & ~(cv2.erode(comp.astype(np.uint8), kr) > 0) & S['cloth'] & ~S['any_ball']
                    if ring.sum() < 30 or band.sum() < 30: continue
                    mp[comp] += np.median(rgb[ring].astype(np.float32), 0) - np.median(mp[band], 0)
                moving_plate = np.uint8(np.clip(np.rint(mp), 0, 255))
            clear_v = S['clear'].copy(); clear_v[union] = moving_plate[union]
            under_v = None
            if S['foot'].any():
                under_v = clear_v.copy(); fo = S['foot'] & ~union; under_v[fo] = S['under'][fo]
                Image.fromarray(under_v).save(out / 'source_plate_underlay.png')
            lum = lambda im: im.astype(np.float32) @ np.array([.299, .587, .114], np.float32)
            ratios = {}
            for j in sim['moving']:
                x, y, pr = fits[j]; R_ = cfg['target_shadow_extent'] * pr
                zone = zones[j] & ~S['any_ball'] & S['cloth'] & ~(np.hypot(xx - x, yy - y) < pr)
                rr = np.ones((h, w), np.float32)
                rr[zone] = np.clip(lum(rgb)[zone] / np.maximum(lum(moving_plate)[zone], 1), cfg['shadow_ratio_min'], 1)
                if cfg.get('shadow_ratio_blur_frac', 0) > 0:
                    # the ball disc (no shadow observable under the ball in the photo) is filled from its surroundings,
                    # then smoothed; differences inside the dead zone are plate mismatch, not shadow
                    known = zone.astype(np.float32); sg = cfg['shadow_ratio_blur_frac'] * pr
                    num = cv2.GaussianBlur((rr - 1) * known, (0, 0), sg); den = cv2.GaussianBlur(known, (0, 0), sg)
                    disc = (zones[j] | (np.hypot(xx - x, yy - y) < pr)) & ~S['any_ball'] | (np.hypot(xx - x, yy - y) < pr)
                    sm = np.where(den > 1e-3, num / np.maximum(den, 1e-3), 0)
                    dz = cfg['shadow_ratio_deadzone']
                    dark = np.clip((-sm - dz) / (1 - dz), 0, 1 - cfg['shadow_ratio_min'])
                    rr = np.where(disc, 1 - dark, 1).astype(np.float32)
                if cfg['shadow_feather_frac'] > 0:
                    wgt = np.clip((R_ - np.hypot(xx - x - .19 * pr, yy - y - .34 * pr)) / (cfg['shadow_feather_frac'] * R_), 0, 1).astype(np.float32)
                    rr = 1 - (1 - rr) * wgt
                ratios[j] = rr
            Image.fromarray(clear_v).save(out / 'source_plate_moving_removed.png')
            Image.fromarray(union.astype(np.uint8) * 255).save(out / 'source_moving_zone.png')
            views = {}
            for ang in angles:
                vd = out / f'view_{int(round(ang)):+03d}'
                views[ang] = render_view(S, sim, sprites, clear_v, ratios, cfg, ang, vd, lama, raster, under_v)
                print(folder.name, ang, views[ang]['window'], round(100 * views[ang]['hole_fraction'], 2), views[ang]['flags'], flush=True)
            phys = dict(pocketed={str(j + 1): f_ for j, f_ in sim['pocketed'].items()}, pockets_px=S['pockets_px'], shot_scale=d_scale, removed_fraction=float(S['removed'].mean()), target=S['target'] + 1, moving=[j + 1 for j in sim['moving']], v0_over_r=sim['v0_over_r'], acc_over_r=sim['acc_over_r'],
                        walls=[{k_: (v_.tolist() if isinstance(v_, np.ndarray) else v_) for k_, v_ in w_.items()} for w_ in sim['walls']],
                        relaxed_walls=sim['relaxed'], events=sim['events'], checks=pc, felt_hull_image=sim['poly_img'],
                        positions_over_r=(sim['pos'] / r).round(5).tolist())
            (out / 'physics.json').write_text(json.dumps(phys, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
            (out / 'plate_switch.json').write_text(json.dumps(S['plate_switch']))
            print(folder.name, 'plate components switched to regression', S['plate_switch'], flush=True)
            print(folder.name, 'physics', pc['result'], pc['reasons'], 'moving', phys['moving'], 'walls', pc['wall_hits'],
                  'collisions', pc['ball_collisions'], flush=True)
        except Exception as err:
            import traceback; traceback.print_exc()
            (out / 'error.txt').write_text(repr(err))


if __name__ == '__main__':
    main()
