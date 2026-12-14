"""Product shot: the OLife label applied to the client's own 1 L square (Marasca) bottle.

  python3 tools/build.py && python3 tools/bottle.py [label.svg] [out.png]
writes olife-bottle.png from reference/bottle-marasca-1l.png. Pass a colourway SVG
(e.g. colorways/sage-mist.svg) and an output path to put another colourway on the bottle.

Every bottle mockup uses this photo of the real bottle: square antique-green glass
with a gold aluminium cap. Requires Node + Playwright (see render.js) and opencv-python-headless.
"""
import os, re, subprocess, sys, tempfile
import cv2, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
PHOTO = os.path.join(ROOT, 'reference', 'bottle-marasca-1l.png')
TMP = tempfile.mkdtemp()
UP = 2                                            # output is the photo at 2x

def render(svg_path, png_path, scale, transparent=False):
    env = dict(os.environ)
    env.setdefault('NODE_PATH', subprocess.run(['npm', 'root', '-g'], capture_output=True,
                                               text=True).stdout.strip())
    args = ['node', os.path.join(HERE, 'render.js'), svg_path, png_path, str(scale)]
    subprocess.run(args + (['1'] if transparent else []), check=True, env=env)

# ---------------------------------------------------------------- 1. flat die-cut label, transparent
LABEL_SVG = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'olife-label.svg')
OUT_PNG = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'olife-bottle.png')
svg = open(LABEL_SVG).read()
svg = re.sub(r'<rect width="\d+" height="\d+" fill="(url\(#boardGrad\)|#000)"[^>]*/>\n', '', svg)
svg = svg.replace(' filter="url(#dieShadow)"', '')
LX, LY, LW, LH = 150, 108, 796, 1128            # label bounding box (+ margin) in label units
svg = re.sub(r'viewBox="[^"]+" width="\d+" height="\d+"',
             f'viewBox="{LX} {LY} {LW} {LH}" width="{LW}" height="{LH}"', svg, count=1)
flat_svg = os.path.join(TMP, 'label-cut.svg')
open(flat_svg, 'w').write(svg)
flat_png = os.path.join(TMP, 'label-cut.png')
render(flat_svg, flat_png, 2, transparent=True)
label = cv2.imread(flat_png, cv2.IMREAD_UNCHANGED).astype(np.float32)   # BGRA

# ---------------------------------------------------------------- 2. clean the photo (remove price sticker)
photo = cv2.imread(PHOTO)
hsv = cv2.cvtColor(photo, cv2.COLOR_BGR2HSV)
sticker = ((hsv[..., 0] > 40) & (hsv[..., 0] < 85) & (hsv[..., 1] > 120) & (hsv[..., 2] > 120)).astype(np.uint8)
sticker[:, :430] = 0; sticker[:, 720:] = 0; sticker[:800] = 0; sticker[1000:] = 0
x, y, w, h = cv2.boundingRect(sticker)
pad = 20
x0, y0, x1, y1 = x - pad, y - pad, x + w + pad, y + h + pad
# patch with the glass directly below (same column, same lighting), feathered in
src = photo[y1 + 4:y1 + 4 + (y1 - y0), x0:x1].astype(np.float32)
feather = np.ones((y1 - y0, x1 - x0), np.float32)
feather = cv2.copyMakeBorder(feather[7:-7, 7:-7], 7, 7, 7, 7, cv2.BORDER_CONSTANT, value=0)
feather = cv2.GaussianBlur(feather, (0, 0), 3)[..., None]
region = photo[y0:y1, x0:x1].astype(np.float32)
photo[y0:y1, x0:x1] = (src * feather + region * (1 - feather)).astype(np.uint8)

# ---------------------------------------------------------------- 3. where the front face is
# bottle silhouette edges, measured on the photo: (y, left x, right x)
EDGES = np.array([(700, 405, 732), (1450, 455, 768)], float)
def bottle_at(yy):
    t = (yy - EDGES[0, 0]) / (EDGES[1, 0] - EDGES[0, 0])
    l = EDGES[0, 1] + t * (EDGES[1, 1] - EDGES[0, 1])
    r = EDGES[0, 2] + t * (EDGES[1, 2] - EDGES[0, 2])
    return (l + r) / 2, r - l
axis = np.array([EDGES[1, 1] + EDGES[1, 2] - EDGES[0, 1] - EDGES[0, 2], 2 * (EDGES[1, 0] - EDGES[0, 0])])
axis /= np.linalg.norm(axis)                      # bottle leans ~3°
perp = np.array([axis[1], -axis[0]])

TOP_Y = 790                                        # top of the label on the photo
FILL = 0.86                                        # label width / visible bottle width
cx_t, bw_t = bottle_at(TOP_Y)
w_top = FILL * bw_t
height = w_top * LH / LW
ct = np.array([cx_t, TOP_Y])
cb = ct + axis * height
cx_b, bw_b = bottle_at(cb[1])
w_bot = w_top * bw_b / bw_t                        # slightly narrower lower down: camera looks down
quad = np.float32([ct - perp * w_top / 2, ct + perp * w_top / 2,
                   cb + perp * w_bot / 2, cb - perp * w_bot / 2]) * UP
lh_, lw_ = label.shape[:2]
M = cv2.getPerspectiveTransform(np.float32([[0, 0], [lw_, 0], [lw_, lh_], [0, lh_]]), quad)

# ---------------------------------------------------------------- 4. composite at 2x
base = cv2.resize(photo, None, fx=UP, fy=UP, interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
H, W = base.shape[:2]
warp = cv2.warpPerspective(label, M, (W, H), flags=cv2.INTER_AREA, borderValue=(0, 0, 0, 0))
alpha = warp[..., 3:4] / 255.0
rgb = warp[..., :3]

# match the room: warm tungsten spots from above, matte paper, turning edges a touch darker
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
rel = np.stack([xx - ct[0] * UP, yy - ct[1] * UP], -1)
u = (rel @ perp.astype(np.float32)) / (w_top * UP / 2)     # -1..1 across the face
v = (rel @ axis.astype(np.float32)) / (height * UP)        # 0..1 down the label
light = 0.93 - 0.11 * np.clip(v, 0, 1) - 0.22 * np.clip(np.abs(u) - 0.55, 0, 1) ** 1.5
light += 0.05 * np.exp(-((u + 0.62) / 0.18) ** 2)  # soft spill from the bright left-hand edge
tint = np.array([0.88, 0.94, 0.99], np.float32)    # BGR: warm the paper slightly to the room's light
rgb = rgb * tint * light[..., None]
rgb = cv2.GaussianBlur(rgb, (0, 0), 0.7)           # photo softness
rng = np.random.default_rng(7)
rgb += rng.normal(0, 2.6, rgb.shape).astype(np.float32)

# a hairline of shadow where the paper's edge sits on the glass
edge = cv2.GaussianBlur(alpha[..., 0], (0, 0), 1.6)
shadow = np.clip(edge - alpha[..., 0], 0, 1)[..., None]
out = base * (1 - 0.45 * shadow)
out = out * (1 - alpha) + rgb * alpha
cv2.imwrite(OUT_PNG, np.clip(out, 0, 255).astype(np.uint8))
print('wrote', os.path.relpath(OUT_PNG, ROOT), W, 'x', H)
