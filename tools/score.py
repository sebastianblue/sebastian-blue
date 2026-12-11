# Score live vs local screenshot pairs; write side-by-sides for the worst ones.
import glob, os, sys
from PIL import Image, ImageChops, ImageStat
D = sys.argv[1]; out = os.path.join(D, 'pairs'); os.makedirs(out, exist_ok=True)
rows = []
for live in sorted(glob.glob(os.path.join(D, '*.live.png'))):
    loc = live.replace('.live.png', '.local.png')
    if not os.path.exists(loc): continue
    A = Image.open(live).convert('RGB'); B = Image.open(loc).convert('RGB').resize(A.size)
    small = (A.width // 8, A.height // 8)
    d = ImageStat.Stat(ImageChops.difference(A.resize(small), B.resize(small))).mean
    score = sum(d) / 3
    name = os.path.basename(live).replace('.live.png', '')
    rows.append((score, name))
    W = 720 if A.width > 800 else 300
    a = A.resize((W, int(A.height * W / A.width))); b = B.resize(a.size)
    C = Image.new('RGB', (W * 2 + 8, a.height), 'red'); C.paste(a, (0, 0)); C.paste(b, (W + 8, 0))
    C.save(os.path.join(out, name + '.png'))
for s, n in sorted(rows, reverse=True): print(f'{s:6.1f} {n}')
