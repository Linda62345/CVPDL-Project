"""V21 render-and-compare fitting of box bodies to their own detection mask.

The compiler first estimates a box from depth and rules (upright width, visible bottom edge, hidden
depth prior). That estimate can be far off: a bus became a 2x too large box, a tractor box sat above
the tractor. Here each free box is adjusted so that its projected silhouette agrees with the mask.

Parameters per box: ground position (x, y), yaw, and log-scales of the three sides. The bottom stays on
its support (z of the bottom face is fixed), which removes the monocular depth/scale ambiguity: a box
moved along the viewing ray would leave the ground. Loss:

    1 - |S & M| / (|M| + |S \\ (M | O)|)  +  lam * sum(log_scale**2)

S = projected silhouette, M = the object's mask, O = pixels of other detections that are in front of the
object (their lowest pixel is lower in the image, i.e. nearer on the ground plane) or are agents (hands,
people). Supports and masks covering > 30% of the image are never occluders. Silhouette pixels hidden behind O are not counted as errors, so occluded objects are not shrunk.
A candidate that would leave the support the body started on (e.g. off the board edge) is invalid.
Optimisation: deterministic shrinking random search (piecewise-constant loss; gradient-free).

Lathes (upright rotational bodies off a board) get the same fit with separate radius and height scales.
Not fitted: spheres (their circle fit is already tight), stacked boxes and boxes that carry a stack,
pendulum bodies, compound bodies. Pieces on a calibrated board may move at most half a piece width
(they keep their square). A fit is kept only when IoU improves by >= .03.
No per-photo constants; the same settings for every world.
"""
import numpy as np, cv2

LAM = .02
SCALE_RANGE = (.35, 2.2)
MAX_SIDE = 320
SUPPORT_ROLES = {'support', 'board', 'board_top', 'board_frame', 'water', 'reflection', 'structure', 'rail'}


def _basis(cam):
    return np.array([cam['right'], cam['down'], cam['forward']], float)


def _corners(p, size, yaw):
    c, s = np.cos(yaw), np.sin(yaw)
    R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    S = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * np.asarray(size) / 2
    return S @ R.T + p


class _Raster:
    def __init__(self, cam, shape):
        H, W = shape
        self.k = MAX_SIDE / max(H, W)
        self.shape = (max(1, int(round(H * self.k))), max(1, int(round(W * self.k))))
        self.B = _basis(cam); self.eye = np.array(cam['position'], float)
        self.f = cam['focal_px'] * self.k; self.c = np.array(cam['image_size'], float) / 2 * self.k

    def small(self, m):
        return cv2.resize(m.astype('uint8'), (self.shape[1], self.shape[0]), interpolation=cv2.INTER_AREA) > 0

    def box(self, p, size, yaw):
        q = (_corners(p, size, yaw) - self.eye) @ self.B.T
        out = np.zeros(self.shape, 'uint8')
        if (q[:, 2] <= 1e-3).any():
            return out.astype(bool)
        uv = q[:, :2] / q[:, 2:] * self.f + self.c
        cv2.fillConvexPoly(out, cv2.convexHull(np.rint(uv).astype('int32')), 1)
        return out.astype(bool)

    def hulls(self, pieces):
        out = np.zeros(self.shape, 'uint8')
        for P in pieces:
            q = (P - self.eye) @ self.B.T
            if (q[:, 2] <= 1e-3).any():
                continue
            uv = q[:, :2] / q[:, 2:] * self.f + self.c
            cv2.fillConvexPoly(out, cv2.convexHull(np.rint(uv).astype('int32')), 1)
        return out.astype(bool)


def _lathe_pts(p, profile, sr, sh):
    a = np.linspace(0, 2 * np.pi, 13)
    return [np.vstack([np.stack([r * sr * np.cos(a), r * sr * np.sin(a), np.full_like(a, z * sh)], 1) for r, z in pair]) + p
            for pair in zip(profile[:-1], profile[1:])]


def _lowest_row(m):
    ys = np.nonzero(m.any(1))[0]
    return int(ys.max()) if len(ys) else -1


def _support_top(world, xy):
    """Top height of the support under a ground point: the highest surface polygon containing it, else the floor."""
    top = float(world.get('floor_z', 0))
    for srf in world.get('surfaces', []):
        poly = np.ascontiguousarray(np.asarray(srf['boundary_world'], np.float32)[:, :2])
        if cv2.pointPolygonTest(poly.reshape(-1, 1, 2), (float(xy[0]), float(xy[1])), False) >= 0:
            top = max(top, float(srf.get('top_z', 0)))
    return top


def _keeps_support(world, xy, zb, half):
    """The fitted body must stand on the same support as before (centre and the four half-span points)."""
    pts = [xy] + [np.add(xy, d) for d in ([half, 0], [-half, 0], [0, half], [0, -half])]
    return all(abs(_support_top(world, p) - zb) < 1e-3 for p in pts[:1]) and sum(abs(_support_top(world, p) - zb) < 1e-3 for p in pts[1:]) >= 3


def _occluders(M, low, small_det):
    O = np.zeros_like(M)
    for role, m, lr in small_det:
        if role in SUPPORT_ROLES or m.mean() > .3:
            continue
        if role == 'agent' or lr > low + 2:
            O |= m
    return O & ~M


def _search(loss, lo, hi, sigma, rng, starts):
    best = None; bl = np.inf; bs = 0
    for t in starts:
        l, sc = loss(t)
        if l < bl: best, bl, bs = t, l, sc
    start_score = loss(starts[0])[1]
    for _ in range(7):
        for t in np.clip(best + rng.normal(size=(48, len(best))) * sigma, lo, hi):
            l, sc = loss(t)
            if l < bl: best, bl, bs = t, l, sc
        sigma = sigma * .6
    return best, start_score, bs


def _fit_lathe(world, o, full, R, small_det, rng, log, move=1.5):
    """Upright rotational body: ground position and separate radius/height scales, bottom on support."""
    from .multibody_scene import lathe_collision
    if full is None or not full.any() or not o.get('profile'):
        return
    M = R.small(full); nM = max(int(M.sum()), 1); O = _occluders(M, _lowest_row(full), small_det)
    prof = o['profile']; p0 = np.array(o['position'], float); H0 = o['size'][2]; zb = p0[2] - H0 / 2; span = float(max(o['size']))

    def state(t):
        sr, sh = np.exp(t[2]), np.exp(t[3]); return np.array([p0[0] + t[0], p0[1] + t[1], zb + H0 * sh / 2]), sr, sh

    same = abs(_support_top(world, p0[:2]) - zb) < 1e-3

    def loss(t):
        p, sr, sh = state(t)
        if same and not _keeps_support(world, p[:2], zb, .25 * o['size'][0] * sr):
            return np.inf, 0.
        S = R.hulls(_lathe_pts(p, prof, sr, sh))
        sc = np.count_nonzero(S & M) / (nM + np.count_nonzero(S & ~M & ~O))
        return 1 - sc + LAM * float(np.sum(t[2:] ** 2)), sc

    lo = np.array([-move * span, -move * span, np.log(SCALE_RANGE[0]), np.log(SCALE_RANGE[0])]); hi = -lo; hi[2:] = np.log(SCALE_RANGE[1])
    best, start, b = _search(loss, lo, hi, np.array([.35 * span, .35 * span, .35, .35]), rng, [np.zeros(4)])
    if b - start < .03:
        o['silhouette_fit'] = dict(score_before=round(float(start), 3), kept='initial estimate (gain < .03)'); return
    p, sr, sh = state(best)
    o['profile'] = [[float(r * sr), float(z * sh)] for r, z in prof]; o['collision_parts'] = lathe_collision(o['profile'])
    o['size'] = [float(o['size'][0] * sr), float(o['size'][1] * sr), float(H0 * sh)]; o['position'] = [float(v) for v in p]
    if o.get('center_of_mass_local'): o['center_of_mass_local'] = [0, 0, float(o['center_of_mass_local'][2] * sh)]
    o['mass'] = float(max(.008, o['mass'] * sr * sr * sh))
    for k in ('inertia_diagonal', 'volume_m3', 'effective_density_kg_m3'): o.pop(k, None)
    o['silhouette_fit'] = dict(score_before=round(float(start), 3), score_after=round(float(b), 3), radius_scale=round(float(sr), 3), height_scale=round(float(sh), 3))
    log.append(dict(id=o['id'], label=o['label'], **o['silhouette_fit']))


def fit_boxes(world, masks_by_id, detections, seed=0):
    """world: compiled world dict (changed in place and returned).
    masks_by_id: {object id: full-resolution bool mask}. detections: [(role, bool mask)] of every
    automatic detection, used only to decide occluders."""
    cam = world['camera']
    any_mask = next(iter(masks_by_id.values()), None)
    if any_mask is None:
        return world
    R = _Raster(cam, any_mask.shape)
    carriers = {o.get('stacked_on') for o in world['objects'] if o.get('stacked_on')}
    hanging = {j.get('object') for j in world.get('joints', [])}
    small_det = [(role, R.small(m), _lowest_row(m)) for role, m in detections]
    rng = np.random.default_rng(seed); log = []
    for o in world['objects']:
        if o.get('shape') == 'lathe' and o.get('mass', 0) > 0 and not o.get('stacked_on') and o['id'] not in hanging:
            _fit_lathe(world, o, masks_by_id.get(o['id']), R, small_det, rng, log, move=.5 if world.get('board_fit') else 1.5)
            continue
        if o.get('shape') != 'box' or o.get('mass', 0) <= 0 or o.get('stacked_on') or o['id'] in carriers or o['id'] in hanging:
            continue
        full = masks_by_id.get(o['id'])
        if full is None or not full.any():
            continue
        M = R.small(full); low = _lowest_row(full); nM = max(int(M.sum()), 1)
        O = np.zeros_like(M)
        for role, m, lr in small_det:
            if role in SUPPORT_ROLES or m.mean() > .3:
                continue  # supports and backgrounds lie behind the object, they never hide it
            if role == 'agent' or lr > low + 2:
                O |= m
        O &= ~M
        size0 = np.array(o['size'], float); p0 = np.array(o['position'], float); yaw0 = float(o.get('yaw', 0)); zb = p0[2] - size0[2] / 2
        span = float(max(size0[:2]))

        def state(t):
            sz = size0 * np.exp(t[3:6]); p = np.array([p0[0] + t[0], p0[1] + t[1], zb + sz[2] / 2])
            return p, sz, yaw0 + t[2]

        same = abs(_support_top(world, p0[:2]) - zb) < 1e-3

        def loss(t):
            p, sz, yaw = state(t)
            if same and not _keeps_support(world, p[:2], zb, .25 * min(sz[:2])):
                return np.inf, 0.
            S = R.box(p, sz, yaw)
            score = np.count_nonzero(S & M) / (nM + np.count_nonzero(S & ~M & ~O))
            return 1 - score + LAM * float(np.sum(t[3:6] ** 2)), score

        lo = np.array([-1.5 * span, -1.5 * span, -np.pi / 2] + [np.log(SCALE_RANGE[0])] * 3)
        hi = np.array([1.5 * span, 1.5 * span, np.pi / 2] + [np.log(SCALE_RANGE[1])] * 3)
        best = np.zeros(6); bl, b0 = loss(best); start = b0
        # also try the other diagonal orientation, a common failure of the footprint estimate
        for t in (np.array([0, 0, np.pi / 2, 0, 0, 0]),):
            l, s = loss(t)
            if l < bl: best, bl, b0 = t, l, s
        sigma = np.array([.35 * span, .35 * span, .5, .35, .35, .35])
        for _ in range(7):
            cand = np.clip(best + rng.normal(size=(48, 6)) * sigma, lo, hi)
            for t in cand:
                l, s = loss(t)
                if l < bl: best, bl, b0 = t, l, s
            sigma *= .6
        if b0 - start >= .03:
            p, sz, yaw = state(best); ratio = float(np.prod(sz / size0))
            o['position'] = [float(v) for v in p]; o['size'] = [float(v) for v in sz]; o['yaw'] = float(yaw)
            o['mass'] = float(max(.01, o['mass'] * ratio))
            o.pop('quaternion', None)
            o['silhouette_fit'] = dict(score_before=round(float(start), 3), score_after=round(float(b0), 3), volume_ratio=round(ratio, 3))
            log.append(dict(id=o['id'], label=o['label'], **o['silhouette_fit']))
        else:
            o['silhouette_fit'] = dict(score_before=round(float(start), 3), kept='initial estimate (gain < .03)')
    world['silhouette_fit'] = dict(method='render-and-compare box fit, bottom on support, occluder-aware', fitted=log)
    return world
