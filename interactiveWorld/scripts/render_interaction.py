"""Draw a recorded push (scripts/interaction_frames.mjs) over the original photo.

Each body's built shape is moved by its simulated rigid motion relative to the first recorded pose,
projected with the world's camera and drawn over the dimmed photo:
  white outline = as built, orange = pushed body, blue = body that moved > 5% of its size, grey = still.
Writes <out>/<name>.gif (whole clip) and <out>/<name>_strip.jpg (t = -1, 0, 0.5, 1.5, 4 s).

    python3 scripts/render_interaction.py --run <run dir> --out <new folder> [--names a b]
"""
import argparse, json, subprocess, sys
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from acceptance_v21 import pieces, project, rot, quat  # same geometry as the V21 check

VENDOR = ROOT / 'vendor/cannon-es.mjs'
STRIP_T = [-1, 0, .5, 1.5, 4]


def world_points(o):
    R = rot(o); p = np.array(o['position'], float)
    return [P @ R.T + p for P in pieces(o)]


def hull_mask(pts_list, cam, shape):
    m = np.zeros(shape, 'uint8')
    for P in pts_list:
        uv, z = project(P, cam)
        if (z > 1e-3).all():
            cv2.fillConvexPoly(m, cv2.convexHull(np.rint(uv).astype('int32')), 1)
    return m.astype(bool)


def render(name, world_dir, rec, out):
    w = json.loads((world_dir / 'world.json').read_text()); cam = w['camera']
    img_file = next((p for p in [world_dir / 'assets/original.jpg', world_dir.parent / name / 'assets/original.jpg'] if p.exists()), None)
    if img_file is None:
        src = [p for p in (world_dir.parent.parent / 'perceived' / name / 'assets').glob('original.*')]; img_file = src[0]
    photo = np.array(Image.open(img_file).convert('RGB'))
    W, H = cam['image_size']
    if photo.shape[1] != W or photo.shape[0] != H:
        photo = cv2.resize(photo, (int(W), int(H)))
    shape = photo.shape[:2]
    objs = [(i, o) for i, o in enumerate(w['objects']) if o.get('mass', 0) > 0]
    base = {i: world_points(o) for i, o in objs}
    f0 = rec['frames'][0]['poses']
    pushed = (rec.get('action') or {}).get('index')
    size = {i: max(o['size']) for i, o in objs}
    order = lambda poses: sorted(objs, key=lambda t: -np.dot(np.array(poses[t[0]][:3]) - cam['position'], cam['forward']))

    def frame(poses, t):
        canvas = (photo * .45).astype('uint8')
        for i, o in order(poses):
            p0, q0, p1, q1 = np.array(f0[i][:3]), quat(f0[i][3:]), np.array(poses[i][:3]), quat(poses[i][3:])
            M = q1 @ q0.T
            moved = np.linalg.norm(p1 - p0) / size[i] > .05
            col = (255, 140, 0) if i == pushed else (70, 150, 255) if moved else (170, 170, 170)
            m = hull_mask([(P - p0) @ M.T + p1 for P in base[i]], cam, shape)
            canvas[m] = (canvas[m] * .35 + np.array(col) * .65).astype('uint8')
            cnt, _ = cv2.findContours(m.astype('uint8'), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(canvas, cnt, -1, col, 2)
        for i, o in objs:
            m0 = hull_mask(base[i], cam, shape)
            cnt, _ = cv2.findContours(m0.astype('uint8'), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(canvas, cnt, -1, (255, 255, 255), 1)
        im = Image.fromarray(canvas); d = ImageDraw.Draw(im)
        label = 'as built' if t <= -1 else 'settling' if t < 0 else 'push' if t == 0 else f't = {t:.1f} s'
        d.rectangle([0, 0, 260, 26], fill=(0, 0, 0)); d.text((6, 6), f'{name}  {label}', fill=(255, 255, 0))
        return im

    scale = 640 / max(shape)
    sm = lambda im: im.resize((int(im.width * scale), int(im.height * scale)))
    frames = [sm(frame(f['poses'], f['t'])) for f in rec['frames']]
    frames[0].save(out / f'{name}.gif', save_all=True, append_images=frames[1:] + [frames[-1]] * 8, duration=int(1000 / rec['fps']), loop=0)
    strip = [sm(frame(min(rec['frames'], key=lambda f: abs(f['t'] - t))['poses'], t)) for t in STRIP_T]
    S = Image.new('RGB', (sum(s.width for s in strip), strip[0].height)); x = 0
    for s in strip: S.paste(s, (x, 0)); x += s.width
    S.save(out / f'{name}_strip.jpg', quality=85)
    return S


def main():
    a = argparse.ArgumentParser(); a.add_argument('--run', type=Path, required=True); a.add_argument('--out', type=Path, required=True)
    a.add_argument('--names', nargs='*'); a.add_argument('--push_scale', default='0.4'); a = a.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    for d in sorted((a.run / 'worlds').glob('*_v19')):
        name = d.name[:-4]
        if a.names and name not in a.names: continue
        rec_file = a.out / f'{name}.json'
        subprocess.run(['node', ROOT / 'scripts/interaction_frames.mjs', d / 'world.json', VENDOR, rec_file, a.push_scale], check=True)
        render(name, d, json.loads(rec_file.read_text()), a.out); print(name, flush=True)


if __name__ == '__main__':
    main()
