"""Product shot: the OLife label wrapped onto a 1 L dark-green glass bottle.

  python3 tools/build.py && python3 tools/bottle.py
writes olife-bottle.svg (self-contained) and olife-bottle.png.
Requires Node + Playwright (see render.js) and opencv-python-headless.
"""
import base64, math, os, re, subprocess, tempfile
import cv2, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
TMP = tempfile.mkdtemp()

def render(svg_path, png_path, scale, transparent=False):
    env = dict(os.environ)
    env.setdefault('NODE_PATH', subprocess.run(['npm', 'root', '-g'], capture_output=True,
                                               text=True).stdout.strip())
    args = ['node', os.path.join(HERE, 'render.js'), svg_path, png_path, str(scale)]
    subprocess.run(args + (['1'] if transparent else []), check=True, env=env)

# ---------------------------------------------------------------- 1. flat die-cut label, transparent
svg = open(os.path.join(ROOT, 'olife-label.svg')).read()
svg = re.sub(r'<rect width="\d+" height="\d+" fill="(url\(#boardGrad\)|#000)"[^>]*/>\n', '', svg)
svg = svg.replace(' filter="url(#dieShadow)"', '')
LX, LY, LW, LH = 150, 108, 796, 1128            # label bounding box (+ margin) in label units
svg = re.sub(r'viewBox="[^"]+" width="\d+" height="\d+"',
             f'viewBox="{LX} {LY} {LW} {LH}" width="{LW}" height="{LH}"', svg, count=1)
flat_svg = os.path.join(TMP, 'label-cut.svg')
open(flat_svg, 'w').write(svg)
flat_png = os.path.join(TMP, 'label-cut.png')
render(flat_svg, flat_png, 3, transparent=True)

# ---------------------------------------------------------------- 2. wrap onto the cylinder
S = 2                                             # output pixel density (scene is rendered at 2x)
CX, BODY_L, BODY_R = 700, 440, 960                # scene units
R = (BODY_R - BODY_L) / 2                         # bottle radius
ARC = 531                                          # label width along the glass
LABEL_TOP = 858
H_SCENE = ARC * LH / LW

src = cv2.imread(flat_png, cv2.IMREAD_UNCHANGED).astype(np.float32)
src = cv2.resize(src, (int(ARC * S), int(H_SCENE * S)), interpolation=cv2.INTER_AREA)
sh, sw = src.shape[:2]
Rp = R * S
half = Rp * math.sin(ARC * S / (2 * Rp))
ow = int(math.ceil(2 * half)) + 2
tilt = 0.06                                        # camera slightly above: rings bow downward
pad = int(Rp * tilt) + 4
oh = sh + pad
xs = np.arange(ow, dtype=np.float32) - ow / 2
theta = np.arcsin(np.clip(xs / Rp, -1, 1))
map_x = np.tile((theta * Rp + sw / 2).astype(np.float32), (oh, 1))
bow = (Rp * tilt * (1 - np.cos(theta))).astype(np.float32)   # sides sit higher than the front
map_y = (np.arange(oh, dtype=np.float32)[:, None] - pad + bow[None, :]).astype(np.float32)
warp = cv2.remap(src, map_x, map_y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0)

# light from the upper left: lambert falloff, a soft specular band, darker turning edges
light_dir = -0.42
lam = np.clip(np.cos(theta - light_dir), 0, 1) ** 0.9
shade = 0.70 + 0.34 * lam - 0.10 * (np.abs(theta) / theta.max()) ** 4
spec = 0.11 * np.exp(-((theta - (-0.52)) / 0.10) ** 2) + 0.04 * np.exp(-((theta - 0.78) / 0.05) ** 2)
rgb = warp[..., :3] * shade[None, :, None] + 255 * spec[None, :, None]
warp[..., :3] = np.clip(rgb, 0, 255)
warp = np.clip(warp, 0, 255).astype(np.uint8)
ok, buf = cv2.imencode('.png', warp)
label_b64 = base64.b64encode(buf.tobytes()).decode()
lx = CX - ow / (2 * S)
ly = LABEL_TOP - pad / S
lw, lh = ow / S, oh / S

# ---------------------------------------------------------------- 3. scene
W, H = 1400, 1900
BOTTLE = ('M440,1700L440,830C440,728 548,680 610,646C632,634 643,620 643,598L643,400'
          'L757,400L757,598C757,620 768,634 790,646C852,680 960,728 960,830L960,1700'
          'C960,1722 946,1737 924,1737L476,1737C454,1737 440,1722 440,1700Z')
NECK_EMPTY = 'M643,400L757,400L757,476L643,476Z'     # glass above the oil line

scene = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<title>OLife Extra Virgin Olive Oil, 1 L bottle</title>
<defs>
  <linearGradient id="wall" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#DCD2BC"/><stop offset=".72" stop-color="#CBBFA3"/>
    <stop offset=".885" stop-color="#C3B697"/><stop offset=".91" stop-color="#B7A988"/>
    <stop offset="1" stop-color="#A89A7A"/>
  </linearGradient>
  <radialGradient id="pool" cx=".42" cy=".38" r=".7">
    <stop offset="0" stop-color="#fff" stop-opacity=".28"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="vignette" cx=".5" cy=".5" r=".75">
    <stop offset=".6" stop-color="#2a2414" stop-opacity="0"/><stop offset="1" stop-color="#2a2414" stop-opacity=".28"/>
  </radialGradient>
  <linearGradient id="glass" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#070B04"/><stop offset=".07" stop-color="#16200D"/>
    <stop offset=".24" stop-color="#2E3818"/><stop offset=".42" stop-color="#2A3315"/>
    <stop offset=".72" stop-color="#1A230E"/><stop offset=".92" stop-color="#0D1408"/>
    <stop offset="1" stop-color="#050803"/>
  </linearGradient>
  <linearGradient id="oilGlow" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#6B6418" stop-opacity="0"/>
    <stop offset=".75" stop-color="#6B6418" stop-opacity=".22"/>
    <stop offset="1" stop-color="#8A7A20" stop-opacity=".32"/>
  </linearGradient>
  <linearGradient id="neckGlass" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#1A2410"/><stop offset=".3" stop-color="#53613A"/>
    <stop offset=".55" stop-color="#3E4A28"/><stop offset="1" stop-color="#111809"/>
  </linearGradient>
  <linearGradient id="cap" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#0E0F08"/><stop offset=".22" stop-color="#2D2F1D"/>
    <stop offset=".36" stop-color="#3B3D27"/><stop offset=".55" stop-color="#23251A"/>
    <stop offset="1" stop-color="#0A0B06"/>
  </linearGradient>
  <linearGradient id="capGold" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#6E5524"/><stop offset=".25" stop-color="#E3C98E"/>
    <stop offset=".45" stop-color="#C4A158"/><stop offset=".8" stop-color="#8A6C30"/>
    <stop offset="1" stop-color="#4F3D18"/>
  </linearGradient>
  <linearGradient id="hl" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".08" stop-color="#fff" stop-opacity=".5"/>
    <stop offset=".6" stop-color="#fff" stop-opacity=".32"/><stop offset="1" stop-color="#fff" stop-opacity=".05"/>
  </linearGradient>
  <filter id="blur2"><feGaussianBlur stdDeviation="2"/></filter>
  <filter id="blur5"><feGaussianBlur stdDeviation="5"/></filter>
  <filter id="blur14" x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="14"/></filter>
  <filter id="labelShadow" x="-5%" y="-5%" width="110%" height="110%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="2.2"/><feOffset dx="1" dy="2.5" result="b"/>
    <feFlood flood-color="#000" flood-opacity=".6"/><feComposite in2="b" operator="in" result="s"/>
    <feMerge><feMergeNode in="s"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <clipPath id="bottleClip"><path d="{BOTTLE}"/></clipPath>
</defs>

<!-- set -->
<rect width="{W}" height="{H}" fill="url(#wall)"/>
<rect width="{W}" height="{H}" fill="url(#pool)"/>
<ellipse cx="{CX + 30}" cy="1744" rx="330" ry="26" fill="#2b2412" opacity=".42" filter="url(#blur14)"/>
<ellipse cx="{CX}" cy="1738" rx="262" ry="7" fill="#151107" opacity=".7" filter="url(#blur5)"/>

<!-- bottle -->
<path d="{BOTTLE}" fill="url(#glass)"/>
<g clip-path="url(#bottleClip)">
  <rect x="430" y="560" width="540" height="1180" fill="url(#oilGlow)"/>
  <path d="{NECK_EMPTY}" fill="url(#neckGlass)"/>
  <ellipse cx="700" cy="476" rx="57" ry="4" fill="#B5A44E" opacity=".55"/>
  <rect x="430" y="1712" width="540" height="30" fill="#000" opacity=".35" filter="url(#blur5)"/>
  <path d="M452,1716C520,1724 880,1724 948,1716" fill="none" stroke="#C9D39A" stroke-opacity=".18" stroke-width="3" filter="url(#blur2)"/>
  <!-- reflections in the glass -->
  <path d="M461,1688L461,842C461,768 520,718 590,680" fill="none" stroke="url(#hl)" stroke-width="13" stroke-linecap="round" filter="url(#blur2)"/>
  <path d="M466,1680L466,850" stroke="#fff" stroke-opacity=".55" stroke-width="2.5" stroke-linecap="round"/>
  <path d="M520,1690L520,800" stroke="#fff" stroke-opacity=".07" stroke-width="34" filter="url(#blur5)"/>
  <path d="M943,1690L943,840C943,790 920,752 880,724" fill="none" stroke="#E9F0C8" stroke-opacity=".22" stroke-width="5" filter="url(#blur2)"/>
  <path d="M653,404L653,598C653,622 640,640 616,656" fill="none" stroke="#fff" stroke-opacity=".45" stroke-width="5" filter="url(#blur2)"/>
  <path d="M747,404L747,596" stroke="#fff" stroke-opacity=".12" stroke-width="3"/>
</g>
<path d="{BOTTLE}" fill="none" stroke="#000" stroke-opacity=".55" stroke-width="1.2"/>

<!-- label -->
<image x="{lx:.2f}" y="{ly:.2f}" width="{lw:.2f}" height="{lh:.2f}" filter="url(#labelShadow)"
       xlink:href="data:image/png;base64,{label_b64}" href="data:image/png;base64,{label_b64}"/>

<!-- closure -->
<rect x="636" y="386" width="128" height="16" rx="3" fill="url(#neckGlass)"/>
<path d="M628,376L628,214C628,204 635,197 645,197L755,197C765,197 772,204 772,214L772,376Z" fill="url(#cap)"/>
<g stroke="#000" stroke-opacity=".28" stroke-width="1.4">
  {''.join(f'<line x1="{x}" y1="212" x2="{x}" y2="354"/>' for x in range(636, 768, 7))}
</g>
<rect x="628" y="354" width="144" height="22" fill="url(#capGold)"/>
<rect x="628" y="354" width="144" height="1.4" fill="#F4E2B0" opacity=".8"/>
<rect x="628" y="375" width="144" height="3" fill="#000" opacity=".45"/>
<path d="M642,204L758,204" stroke="#fff" stroke-opacity=".16" stroke-width="3" stroke-linecap="round"/>
<path d="M657,218L657,346" stroke="#fff" stroke-opacity=".18" stroke-width="7" filter="url(#blur2)"/>

<rect width="{W}" height="{H}" fill="url(#vignette)"/>
</svg>
'''
out_svg = os.path.join(ROOT, 'olife-bottle.svg')
open(out_svg, 'w').write(scene)
render(out_svg, os.path.join(ROOT, 'olife-bottle.png'), S)
print('wrote olife-bottle.svg, olife-bottle.png')
