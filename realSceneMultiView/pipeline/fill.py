"""Generative fill of every view's plate (Wan2.1-VACE-1.3B), one rule for all scenes and views.

For each <scene>/view_*: the holes of raw.png are generated (only inside hole.png). Seeds are tried in the fixed
order `fill_seeds`; after each, SAM 3 checks frame 0 (filled plate + frame-0 ball layers): a ball detection that
matches no expected ball and lies > 50% in the generated region, or a 'person' mask overlapping the generated region by
more than gf_person_overlap_px, rejects the seed. The first accepted seed is kept; if none is accepted, the seed with
the fewest rejections is kept and the view is marked failed. Seam: per hole component the generated pixels get the
median colour step across the boundary (outer ring - inner band), fading to 0 over fill_seam_feather_px inside the
hole (only hole pixels change). If every seed still has a person or an unmatched ball in the generated region and
fill_fallback == "lama", the hole is filled by LaMa instead (texture continuation, no new content) and checked again;
the view records fallback="lama". person_hole_policy (person.png = rendered person/hand pixels of the view):
'hide' - the person (dilated 5 px) is hidden from the generator (masked as hole in the conditioning, original
pixels restored afterwards) so the fill cannot continue it; 'black' - hole pixels within person_hole_margin_px of a
person are not generated, kept black and counted as kept_black_fraction. Writes filled.png, filled_nofeather.png, filled_mask.png, fill.json.
fill_method "lama" (ablation) fills every hole with LaMa only. args: run_dir config goal_force_dir sam [scenes]; env LAMA_PATH.
"""
import json
import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image
from scipy.optimize import linear_sum_assignment
from transformers import Sam3Model, Sam3Processor

from detection import detect, describe

root, cfg_path, gf_root, sam = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
only = sys.argv[5].split(',') if len(sys.argv) > 5 else None
cfg = json.loads(cfg_path.read_text())
sys.path.insert(0, str(gf_root))
from diffsynth.pipelines.wan_video_new import ModelConfig, WanVideoPipeline

models = gf_root / 'models/Wan-AI'
pipe = WanVideoPipeline.from_pretrained(torch_dtype=torch.bfloat16, device='cuda', model_configs=[
    ModelConfig(path=str(models / 'Wan2.1-VACE-1.3B/diffusion_pytorch_model.safetensors')),
    ModelConfig(path=str(models / 'Wan2.1-T2V-1.3B/models_t5_umt5-xxl-enc-bf16.pth')),
    ModelConfig(path=str(models / 'Wan2.1-T2V-1.3B/Wan2.1_VAE.pth'))],
    tokenizer_config=ModelConfig(path=str(models / 'Wan2.1-T2V-1.3B/google/umt5-xxl')))
pipe.enable_vram_management()
model = Sam3Model.from_pretrained(str(sam), dtype=torch.float32).cuda().eval()
processor = Sam3Processor.from_pretrained(str(sam))
lama = torch.jit.load(os.environ['LAMA_PATH'], map_location='cuda').eval() if cfg.get('fill_fallback') == 'lama' or cfg.get('fill_method') == 'lama' else None


def lama_fill(img, hole):
    h, w = hole.shape
    im = torch.as_tensor(np.ascontiguousarray(img), device='cuda').permute(2, 0, 1)[None].float() / 255
    hm = torch.as_tensor(hole, device='cuda')[None, None].float()
    pad = (0, (-w) % 8, 0, (-h) % 8)
    with torch.inference_mode():
        raw = lama(torch.nn.functional.pad(im, pad, mode='reflect'), torch.nn.functional.pad(hm, pad, mode='reflect'))
    pred = np.uint8(raw[0, :, :h, :w].permute(1, 2, 0).clamp(0, 1).cpu().numpy() * 255 + .5)
    out = img.copy(); out[hole] = pred[hole]
    return out


def seam(filled, hole, px):
    if px <= 0 or not hole.any(): return filled
    out = filled.astype(np.float32)
    n, lab = cv2.connectedComponents(hole.astype(np.uint8), 8)
    k = np.ones((5, 5), np.uint8)
    for c in range(1, n):
        comp = lab == c
        ring = (cv2.dilate(comp.astype(np.uint8), k) > 0) & ~hole
        band = comp & ~(cv2.erode(comp.astype(np.uint8), k) > 0)
        if ring.sum() < 20 or band.sum() < 20: continue
        delta = np.median(filled[ring].astype(np.float32), 0) - np.median(filled[band].astype(np.float32), 0)
        dist = cv2.distanceTransform(comp.astype(np.uint8), cv2.DIST_L2, 3)
        wgt = np.clip(1 - (dist - 1) / px, 0, 1)
        out[comp] += wgt[comp, None] * delta
    res = np.uint8(np.clip(np.rint(out), 0, 255))
    res[~hole] = filled[~hole]
    return res


def frame0(plate, layers):
    S = layers['shadow'][0].astype(np.float32) / 255; A = layers['alpha'][0].astype(np.float32) / 255
    return np.uint8(np.clip(np.rint(plate.astype(np.float32) * S[..., None] * (1 - A[..., None]) + layers['rgb'][0]), 0, 255))


def check(img, hole, plan0):
    lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB).astype(float)
    pil = Image.fromarray(img)
    dets = []
    for m, sc in detect(pil, model, processor, cfg):
        d = describe(m, lab, cfg); d['mask'] = m; dets.append(d)
    exp = [b for b in plan0 if b['required']]; opt = [b for b in plan0 if b['optional'] and not b['required']]
    E = np.array([[b['u'], b['v']] for b in exp]).reshape(-1, 2); P = np.array([[d['u'], d['v']] for d in dets]).reshape(-1, 2)
    matched = set(); reasons = []; retry = []
    if len(E) and len(P):
        cost = np.linalg.norm(E[:, None] - P[None], axis=2); i, j = linear_sum_assignment(cost)
        for a, b in zip(i, j):
            if cost[a, b] <= max(cfg['check_position_tol_min_px'], cfg['check_position_tol_radius'] * exp[a]['radius']): matched.add(b)
    if len(E) - len(matched): reasons.append(f'{len(E) - len(matched)} expected ball(s) not found')
    for k_, d in enumerate(dets):
        if k_ in matched: continue
        if any(np.hypot(d['u'] - b['u'], d['v'] - b['v']) < max(6, b['radius']) for b in opt): continue
        share = (d['mask'] & hole).sum() / max(d['mask'].sum(), 1)
        txt = f"extra ball at ({d['u']:.0f},{d['v']:.0f})" + (' in generated region' if share > .5 else '')
        reasons.append(txt)
        if share > .5: retry.append(txt)
    tok = processor(images=pil, text='person', return_tensors='pt').to(model.device)
    with torch.inference_mode(): pred = model(**tok)
    found = processor.post_process_instance_segmentation(pred, threshold=cfg['check_confidence'], mask_threshold=cfg['mask_threshold'],
                                                         target_sizes=tok.original_sizes.tolist())[0]
    for m in found['masks'].cpu().numpy().astype(bool):
        ov = int((m & hole).sum())
        if ov > cfg['gf_person_overlap_px']:
            txt = f'person/limb in generated region ({ov}px)'; reasons.append(txt); retry.append(txt)
    return reasons, retry, len(dets), len(exp)


for vd in sorted(root.glob('*_*/view_*')):
    if only and vd.parent.name not in only: continue
    if (vd / 'fill.json').exists(): continue
    t0 = time.time()
    raw = np.asarray(Image.open(vd / 'raw.png').convert('RGB')).copy()
    hole = np.asarray(Image.open(vd / 'hole.png')) > 0
    person = np.asarray(Image.open(vd / 'person.png')) > 0 if (vd / 'person.png').exists() else np.zeros_like(hole)
    pol = cfg.get('person_hole_policy', 'none'); kept_black = np.zeros_like(hole); ctx = hole
    if person.any() and pol == 'black':
        near = cv2.distanceTransform((~person).astype(np.uint8), cv2.DIST_L2, 5) <= cfg['person_hole_margin_px']
        kept_black = hole & near; hole = hole & ~kept_black; ctx = hole
    elif person.any() and pol == 'hide':
        ctx = hole | (cv2.dilate(person.astype(np.uint8), np.ones((11, 11), np.uint8)) > 0)
    layers = dict(np.load(vd / 'layers.npz'))
    plan0 = json.loads((vd / 'plan.json').read_text())[0]
    tries = []
    if not hole.any():
        reasons, retry, nd, ne = check(frame0(raw, layers), hole, plan0)
        best = dict(seed=None, filled=raw, nofeather=raw, reasons=reasons, retry=retry)
        tries.append(dict(seed=None, reasons=reasons, detected=nd, expected=ne))
    else:
        best = None
        cond = raw.copy(); cond[ctx] = 127
        H, W = hole.shape; n = cfg['vace_frames']
        if cfg.get('fill_method') == 'lama':
            nof = lama_fill(raw, ctx); nof[ctx & ~hole] = raw[ctx & ~hole]; filled = seam(nof, hole, cfg['fill_seam_feather_px'])
            reasons, retry, nd, ne = check(frame0(filled, layers), hole, plan0)
            tries.append(dict(seed='lama', reasons=reasons, retry_reasons=retry, detected=nd, expected=ne))
            best = dict(seed='lama', filled=filled, nofeather=nof, reasons=reasons, retry=retry, gen=nof, fallback='lama-only')
        for seed in ([] if cfg.get('fill_method') == 'lama' else cfg['fill_seeds']):
            out = pipe(prompt=cfg['vace_prompt'], negative_prompt=cfg['vace_negative_prompt'],
                       vace_video=[Image.fromarray(cond)] * n, vace_video_mask=[Image.fromarray(ctx.astype(np.uint8) * 255).convert('RGB')] * n,
                       vace_scale=1., num_frames=n, height=H, width=W, seed=seed, num_inference_steps=cfg['vace_steps'], tiled=True)
            gen = np.asarray(out[0].convert('RGB'))
            nof = raw.copy(); nof[hole] = gen[hole]
            filled = seam(nof, hole, cfg['fill_seam_feather_px'])
            assert np.array_equal(filled[~hole], raw[~hole])
            reasons, retry, nd, ne = check(frame0(filled, layers), hole, plan0)
            tries.append(dict(seed=seed, reasons=reasons, retry_reasons=retry, detected=nd, expected=ne))
            if best is None or len(retry) < len(best['retry']):
                best = dict(seed=seed, filled=filled, nofeather=nof, reasons=reasons, retry=retry, gen=gen)
            print(vd.parent.name, vd.name, 'seed', seed, reasons, flush=True)
            if not retry: break
        Image.fromarray(best['gen']).save(vd / 'vace_raw.png')
        best.setdefault('fallback', None)
        if best['retry'] and lama is not None and cfg.get('fill_method') != 'lama':
            nof = lama_fill(raw, ctx); nof[ctx & ~hole] = raw[ctx & ~hole]; filled = seam(nof, hole, cfg['fill_seam_feather_px'])
            reasons, retry, nd, ne = check(frame0(filled, layers), hole, plan0)
            tries.append(dict(seed='lama', reasons=reasons, retry_reasons=retry, detected=nd, expected=ne))
            print(vd.parent.name, vd.name, 'lama fallback', reasons, flush=True)
            if len(retry) <= len(best['retry']):
                best = dict(seed='lama', filled=filled, nofeather=nof, reasons=reasons, retry=retry, gen=best['gen'], fallback='lama')
    Image.fromarray(best['filled']).save(vd / 'filled.png')
    Image.fromarray(best['nofeather']).save(vd / 'filled_nofeather.png')
    Image.fromarray(hole.astype(np.uint8) * 255).save(vd / 'filled_mask.png')
    (vd / 'fill.json').write_text(json.dumps(dict(filled_fraction=float(hole.mean()), kept_black_fraction=float(kept_black.mean()), person_hole_policy=pol, seed=best['seed'], tries=tries,
                                                  result='pass' if not best['reasons'] else 'fail', reasons=best['reasons'],
                                                  generated_region_ok=not best['retry'], fallback=best.get('fallback'), seconds=time.time() - t0), indent=2))
    print(vd.parent.name, vd.name, 'kept seed', best['seed'], 'pass' if not best['reasons'] else best['reasons'], round(time.time() - t0), flush=True)
