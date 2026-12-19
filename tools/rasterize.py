import json, base64, math

W, H = 900, 360
LON0, LAT_TOP, CELL = -180.0, 84.0, 0.4  # lat bottom = 84 - 360*0.4 = -60

countries = json.load(open('data/countries.json', encoding='utf-8'))
N = len(countries)
grid = bytearray(W * H)  # 0 = ocean, else country index + 1

# paint largest countries first so small enclaves (Lesotho etc.) overwrite
order = sorted(range(N), key=lambda i: -countries[i]['a'])
for idx in order:
    val = idx + 1
    for ring in countries[idx]['p']:
        pts = [(ring[k], ring[k + 1]) for k in range(0, len(ring), 2)]
        if len(pts) < 3:
            continue
        lats = [p[1] for p in pts]
        r0 = max(0, int((LAT_TOP - max(lats)) / CELL))
        r1 = min(H - 1, int((LAT_TOP - min(lats)) / CELL))
        edges = [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
        for r in range(r0, r1 + 1):
            lat = LAT_TOP - (r + 0.5) * CELL
            xs = []
            for (x1, y1), (x2, y2) in edges:
                if (y1 > lat) != (y2 > lat):
                    xs.append(x1 + (lat - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            base = r * W
            for s in range(0, len(xs) - 1, 2):
                c0 = int((xs[s] - LON0) / CELL - 0.5) + 1
                c1 = int((xs[s + 1] - LON0) / CELL - 0.5)
                c0 = max(0, c0); c1 = min(W - 1, c1)
                for c in range(c0, c1 + 1):
                    grid[base + c] = val

counts = [0] * N
for v in grid:
    if v:
        counts[v - 1] += 1

# guarantee every country at least one cell (steal nearest-to-centroid cell)
missing = [i for i in range(N) if counts[i] == 0]
for i in missing:
    cx, cy = countries[i]['c']
    cc = int((cx - LON0) / CELL); rr = int((LAT_TOP - cy) / CELL)
    best, bd = None, 1e18
    for r in range(max(0, rr - 6), min(H, rr + 7)):
        for c in range(max(0, cc - 6), min(W, cc + 7)):
            d = (c - cc) ** 2 + (r - rr) ** 2
            if d < bd:
                bd, best = d, r * W + c
    old = grid[best]
    if old:
        counts[old - 1] -= 1
    grid[best] = i + 1
    counts[i] = 1
print('countries:', N, 'forced single-cell:', [countries[i]['n'] for i in missing])
land = sum(counts)
print('land cells:', land, 'of', W * H)
top = sorted(range(N), key=lambda i: -counts[i])[:8]
print('largest:', [(countries[i]['n'], counts[i]) for i in top])
small = sorted(range(N), key=lambda i: counts[i])[:8]
print('smallest:', [(countries[i]['n'], counts[i]) for i in small])

# RLE encode: (value:1B, count:2B LE) runs
rle = bytearray()
run_v, run_n = grid[0], 1
for v in grid[1:]:
    if v == run_v and run_n < 65535:
        run_n += 1
    else:
        rle += bytes([run_v, run_n & 255, run_n >> 8])
        run_v, run_n = v, 1
rle += bytes([run_v, run_n & 255, run_n >> 8])
b64 = base64.b64encode(bytes(rle)).decode()
print('rle bytes:', len(rle), 'b64 chars:', len(b64))

meta = [{'n': c['n'], 'c': c['c']} for c in countries]
open('data/grid.b64', 'w').write(b64)
open('data/meta.json', 'w', encoding='utf-8').write(
    json.dumps(meta, ensure_ascii=False, separators=(',', ':')))
print('meta bytes:', len(json.dumps(meta, ensure_ascii=False).encode()))
