#!/usr/bin/env python3
"""历史地图数据处理：1871 / 1914 / 1945 世界边界 -> 游戏网格。

数据源：aourednik/historical-basemaps (GitHub) 的 geojson/world_<year>.geojson。
该数据集没有 1850 / 1910 年的图，最接近的是 1871 / 1914，游戏内如实标注年份；
1945 年有原图。

用法（仓库根目录）：
    python3 tools/process_historical.py            # 下载并处理三个年份
    python3 tools/process_historical.py --local DIR # 使用本地已下载的 geojson

输出：data/grid_<year>.b64 + data/meta_<year>.json（与现代地图相同的
900x360 网格、RLE+base64 编码、meta 格式）。
"""
import json, base64, math, os, sys, urllib.request
from collections import defaultdict, deque

W, H = 900, 360
LON0, LAT_TOP, CELL = -180.0, 84.0, 0.4
YEARS = [1871, 1914, 1945]
URL = ("https://raw.githubusercontent.com/aourednik/historical-basemaps/"
       "master/geojson/world_{}.geojson")

# SUBJECTO 别名归一：殖民地并入宗主国（英属印度等大殖民地在 OVERRIDE 里单独保留）
SUBJECT_ALIAS = {
    'United Kingdom': 'United Kingdom',
    'Great Britain': 'United Kingdom',
    'United Kingdom of Great Britain and Ireland': 'United Kingdom',
    'Germany': 'German Empire',
    'German Empire': 'German Empire',
    'Italy': 'Kingdom of Italy',
    'Kingdom of Italy': 'Kingdom of Italy',
    'Russia': 'Russian Empire',
    'Russian Empire': 'Russian Empire',
    'USA': 'United States of America',
    'United States': 'United States of America',
    'United States of America': 'United States of America',
    'Brazil': 'Brazil',
    'Kingdom of Brazil': 'Brazil',
}

# 按 NAME 强制归属（优先于 SUBJECTO）：name -> canonical polity
OVERRIDE = {
    1871: {
        'British Raj': 'British Raj', 'Egypt': 'Egypt', 'Taiwan': 'Manchu Empire',
        'Bavaria': 'German Empire', 'Baden': 'German Empire',
        'Württemberg': 'German Empire', 'Grand Duchy of Hesse': 'German Empire',
        'Palatinate': 'German Empire',
        'Western Australia (UK)': 'Australia', 'Queensland (UK)': 'Australia',
        'Northern Territory (UK)': 'Australia', 'South Australia (UK)': 'Australia',
        'New South Wales (UK)': 'Australia', 'Victoria (UK)': 'Australia',
        'Cape Colony': 'United Kingdom', 'Natal': 'United Kingdom',
        'Griqualand West': 'United Kingdom', 'Basutoland': 'United Kingdom',
        'Ceylon': 'United Kingdom', 'Philippines': 'Spain',
        'Sakhalin': 'Russian Empire', 'Kuril Islands': 'Imperial Japan',
        'Mapuche': 'Mapuche', 'Dutch Guiana': 'Netherlands',
        'British Guiana': 'United Kingdom', 'French Guiana': 'France',
        'Harer (Egypt)': 'Egypt', 'Portuguese Guinea': 'Portugal',
        'Cotonou': 'France', 'Netherlands Antilles': 'Netherlands',
        'Malta': 'United Kingdom',
    },
    1914: {
        'British Raj': 'British Raj', 'Egypt': 'Egypt',
        'Manchu Empire': 'Republic of China', 'Mongolia': 'Republic of China',
        'Tibet': 'Republic of China', 'Xinjiang': 'Republic of China',
        'South Africa': 'South Africa',
        'Dominion of Newfoundland': 'Canada',
        'Azerbaijan': 'Russian Empire', 'Georgia': 'Russian Empire',
        'Armenia': 'Russian Empire', 'Philippines': 'United States of America',
        'Ceylon': 'United Kingdom', 'Uganda': 'United Kingdom',
        'Lesotho': 'United Kingdom', 'Gambia, The': 'United Kingdom',
        'Puerto Rico': 'United States of America',
        'French Guiana': 'France', 'Netherlands Antilles': 'Netherlands',
        'Malta': 'United Kingdom', 'Portuguese Guinea': 'Portugal',
    },
    1945: {
        'Germany (France)': 'Germany', 'Germany (Soviet)': 'Germany',
        'Germany (UK)': 'Germany', 'Germany (USA)': 'Germany',
        'Saar Protectorate': 'Germany', 'Japan (USA)': 'Japan',
        'Korea (USA)': 'South Korea', 'Korea (USSR)': 'North Korea',
        'Egypt': 'Egypt', 'Sudan': 'Sudan',
        'India': 'British Raj', 'Pakistan': 'British Raj',
        'Bangladesh': 'British Raj',
        'China': 'Republic of China', 'Manchuria': 'Republic of China',
        'Xinjiang': 'Republic of China', 'Tibet': 'Republic of China',
        'Taiwan': 'Republic of China',
        'Indonesia': 'Dutch East Indies', 'Malaysia': 'United Kingdom',
        'Sri Lanka': 'United Kingdom', 'Zaire': 'Belgian Congo',
        'Congo': 'France', 'Cameroon': 'France',
        'Namibia': 'South Africa', 'Israel': 'United Kingdom',
        'United Arab Emirates': 'United Kingdom', 'Trinidad': 'United Kingdom',
        'Italy': 'Italy', 'Central African Republic': 'France',
        'Burkina Faso': 'France', 'Togo': 'France', 'Djibouti': 'France',
        'Lebanon': 'France', 'Bahamas': 'United Kingdom',
        'Suriname': 'Netherlands', 'French Guiana': 'France',
        'Netherlands Antilles': 'Netherlands',
        'Puerto Rico': 'United States of America',
    },
}

ZH = {
    'Russian Empire': '俄罗斯帝国', 'USSR': '苏联', 'Canada': '加拿大',
    'Manchu Empire': '清朝', 'Republic of China': '中华民国',
    'United States of America': '美国', 'Brazil': '巴西', 'Greenland': '格陵兰',
    'British Raj': '英属印度', 'Ottoman Empire': '奥斯曼帝国', 'Turkey': '土耳其',
    'Turan': '图兰', 'Arabia': '阿拉伯半岛', 'Arabia (Nejd)': '内志',
    'Persia': '波斯', 'Iran': '伊朗', 'Mexico': '墨西哥', 'Egypt': '埃及',
    'Sweden–Norway': '瑞典-挪威联盟', 'Sweden': '瑞典', 'Norway': '挪威',
    'Argentina': '阿根廷', 'Netherlands Indies': '荷属东印度',
    'Dutch East Indies': '荷属东印度', 'Bolivia': '玻利维亚',
    'central Asian khanates': '中亚汗国', 'Colombia': '哥伦比亚',
    'Pampas cultures': '潘帕斯原住民', 'Venezuela': '委内瑞拉', 'Peru': '秘鲁',
    'Sokoto Caliphate': '索科托哈里发国', 'Austria Hungary': '奥匈帝国',
    'Austro-Hungarian Empire': '奥匈帝国', 'Rattanakosin Kingdom': '暹罗',
    'Thailand': '泰国', 'France': '法国', 'Afghanistan': '阿富汗',
    'Spain': '西班牙', 'German Empire': '德意志帝国', 'United Kingdom': '英国',
    'Morocco': '摩洛哥', 'Ecuador': '厄瓜多尔', 'Imperial Japan': '日本帝国',
    'Empire of Japan': '日本帝国', 'Japan': '日本', 'Chile': '智利',
    'Papua New Guinea': '巴布亚新几内亚', 'Kingdom of Italy': '意大利王国',
    'Italy': '意大利', 'Patagonian shellfish and marine mammal hunters': '巴塔哥尼亚原住民',
    'Tukular Caliphate': '图库洛尔帝国', 'Madagascar': '马达加斯加',
    'Transvaal': '德兰士瓦', 'Malaya': '马来亚', 'Kanem-Bornu': '加涅姆-博尔努',
    'Annam': '安南', 'Sultanate of Utetera': '乌泰泰拉苏丹国',
    'Paraguay': '巴拉圭', 'Sultinate of Zanzibar': '桑给巴尔苏丹国',
    'Korea': '朝鲜王国', 'South Korea': '南朝鲜', 'North Korea': '北朝鲜',
    'Ethiopia': '埃塞俄比亚', 'Abyssinia': '埃塞俄比亚帝国',
    'Wadai Empire': '瓦达伊帝国', 'Imerina': '伊梅里纳王国',
    'Kong Empire': '孔帝国', 'Mossi States': '莫西诸国', 'Uruguay': '乌拉圭',
    'Lozi': '洛齐', 'Yeke': '耶克', 'Mirambo Unyanyembe Ukimbu': '米兰博',
    'Nepal': '尼泊尔', 'Shona': '绍纳', 'Greece': '希腊',
    'Orange Free State': '奥兰治自由邦', 'Borgu States': '博尔古诸国',
    'Dendi Kingdom': '登迪王国', 'Nicaragua': '尼加拉瓜', 'Portugal': '葡萄牙',
    'Honduras': '洪都拉斯', 'Oman': '阿曼', 'Guatemala': '危地马拉',
    'Rabih az-Zubayr': '拉比赫', 'Asante': '阿散蒂', 'Barotse': '巴罗策',
    'Mapuche': '马普切', 'Teke': '泰凯', 'Lunda': '伦达', 'Yaka': '雅卡',
    'Mbailundu': '姆拜伦杜', 'Ndebele': '恩德贝莱', 'Denmark': '丹麦',
    'Ovimbundu': '奥文本杜', 'Kuba': '库巴王国', 'Switzerland': '瑞士',
    'Bunyoro': '布尼奥罗', 'Buganda': '布干达', 'Trucial Oman': '特鲁西尔阿曼',
    'Netherlands': '荷兰', 'Costa Rica': '哥斯达黎加', 'Belgium': '比利时',
    'Futa Toro': '富塔托罗', 'Dominican Republic': '多米尼加',
    'Wassoulou Empire': '瓦苏鲁帝国', 'Liberia': '利比里亚', 'Bhutan': '不丹',
    'Ibadan': '伊巴丹', 'Sultanate of Damagaram': '达马加拉姆苏丹国',
    'Futa Jalon': '富塔贾隆', 'Nguni': '恩古尼', 'Dahomey': '达荷美',
    'Ngwato': '恩格瓦托', 'Sierra Leone': '塞拉利昂', 'Zululand': '祖鲁兰',
    'Gabon': '加蓬', 'Haiti': '海地', 'Rwanda': '卢旺达',
    'Tuʻi Tonga Empire': '汤加帝国', 'Belize': '伯利兹', 'Oyo': '奥约',
    'El Salvador': '萨尔瓦多', 'Mayas': '玛雅人', 'Swaziland': '斯威士兰',
    'Luba': '卢巴', 'Ivory Coast': '科特迪瓦', 'Burundi': '布隆迪',
    'Kingdom of Hawaii': '夏威夷王国', 'Ato trading confederacy': '阿托联盟',
    'Calabar': '卡拉巴尔', 'Benin': '贝宁王国', 'Qatar': '卡塔尔',
    'Gambia': '冈比亚', 'Opobo': '奥波博', 'Brunei': '文莱', 'Lagos': '拉各斯',
    'Romania': '罗马尼亚', 'Luxembourg': '卢森堡', 'Serbia': '塞尔维亚',
    'Bosnia-Herzegovina': '波黑', 'Australia': '澳大利亚',
    'French West Africa': '法属西非', 'Algeria': '阿尔及利亚',
    'Anglo-Egyptian Sudan': '英埃苏丹', 'Sudan': '苏丹',
    'Belgian Congo': '比属刚果', 'Mongolia': '蒙古国', 'Libya': '利比亚',
    'South Africa': '南非', 'New Zealand': '新西兰', 'Bulgaria': '保加利亚',
    'Tunisia': '突尼斯', 'Cuba': '古巴', 'Panama': '巴拿马',
    'Albania': '阿尔巴尼亚', 'Montenegro': '黑山', 'Kuwait': '科威特',
    'Fiji': '斐济', 'Saudi Arabia': '沙特阿拉伯', 'Indonesia': '印度尼西亚',
    'Chad': '乍得', 'Mali': '马里', 'Niger': '尼日尔', 'Mauritania': '毛里塔尼亚',
    'Finland': '芬兰', 'Burma': '缅甸', 'Iraq': '伊拉克', 'Poland': '波兰',
    'Yemen': '也门', 'Yugoslavia': '南斯拉夫', 'Iceland': '冰岛',
    'Syria': '叙利亚', 'Czechoslovakia': '捷克斯洛伐克', 'Hungary': '匈牙利',
    'Austria': '奥地利', 'Ireland': '爱尔兰', 'Jordan': '约旦',
    'Germany': '德国', 'Philippines': '菲律宾',
    'M?ori': '毛利人', 'Polynesians': '波利尼西亚人', 'Guyana': '圭亚那',
    'Suriname': '苏里南', 'Samoa': '萨摩亚', 'Tonga': '汤加',
    'Guadeloupe': '瓜德罗普', 'Martinique': '马提尼克', 'Dominica': '多米尼克',
    'Saint Lucia': '圣卢西亚', 'Antigua and Barbuda': '安提瓜和巴布达',
    'Barbados': '巴巴多斯', 'Grenada': '格林纳达',
    'Saint Vincent and the Grenadines': '圣文森特和格林纳丁斯',
    'Niue': '纽埃', 'United States Virgin Islands': '美属维尔京群岛',
    'Saint Kitts and Nevis': '圣基茨和尼维斯', 'American Samoa': '美属萨摩亚',
    'Montserrat': '蒙特塞拉特', 'Anguilla': '安圭拉',
    'Wallis and Futuna Islands': '瓦利斯和富图纳', 'Andorra': '安道尔',
    'Turks and Caicos Islands': '特克斯和凯科斯群岛',
    'Uganda': '乌干达', 'Lesotho': '莱索托',
}
# 年份相关的中文名覆盖（如 1871 巴西是帝国、法国是第三共和国）
ZH_YEAR = {
    1871: {'Brazil': '巴西帝国', 'France': '法兰西第三共和国',
           'Italy': '意大利王国', 'Kingdom of Italy': '意大利王国'},
    1914: {'France': '法兰西第三共和国'},
    1945: {},
}


def thin_ring(ring, tol=0.07):
    pts = []
    for pt in ring:
        lon, lat = pt[0], pt[1]
        p = (round(lon, 2), round(lat, 2))
        if not pts:
            pts.append(p)
            continue
        dx, dy = p[0] - pts[-1][0], p[1] - pts[-1][1]
        if dx * dx + dy * dy >= tol * tol:
            pts.append(p)
    if len(pts) > 1:
        dx, dy = pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1]
        if dx * dx + dy * dy < tol * tol:
            pts.pop()
    return pts


def ring_area_centroid(pts):
    a = cx = cy = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        cr = x1 * y2 - x2 * y1
        a += cr
        cx += (x1 + x2) * cr
        cy += (y1 + y2) * cr
    a *= 0.5
    if abs(a) < 1e-9:
        return 0.0, (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n)
    return a, (cx / (6 * a), cy / (6 * a))


def canonical(year, name, subject):
    if name in OVERRIDE.get(year, {}):
        return OVERRIDE[year][name]
    if subject:
        return SUBJECT_ALIAS.get(subject, subject)
    return SUBJECT_ALIAS.get(name, name)


def load_polities(year, geojson):
    """返回 [{key, rings, area, centroid}]，按 canonical polity 合并。"""
    groups = {}
    for f in geojson['features']:
        name = f['properties'].get('NAME')
        if not name:
            continue  # 南极洲与无名小岛
        key = canonical(year, name, f['properties'].get('SUBJECTO'))
        geom = f.get('geometry')
        if not geom:
            continue
        polys = [geom['coordinates']] if geom['type'] == 'Polygon' \
            else geom['coordinates']
        g = groups.setdefault(key, {'key': key, 'rings': [], 'area': 0.0,
                                    'best': (0.0, (0.0, 0.0))})
        for poly in polys:
            pts = thin_ring(poly[0])
            if len(pts) < 3:
                continue
            a, c = ring_area_centroid(pts)
            a = abs(a)
            g['rings'].append(pts)
            g['area'] += a
            if a > g['best'][0]:
                g['best'] = (a, c)
    polities = [g for g in groups.values() if g['rings']]
    # 丢弃过小的碎片政体（面积 < 0.02 平方度且非唯一），其土地由邻国填充
    polities.sort(key=lambda g: -g['area'])
    return polities


def rasterize(polities):
    grid = bytearray(W * H)
    order = sorted(range(len(polities)), key=lambda i: -polities[i]['area'])
    for idx in order:
        val = idx + 1
        for pts in polities[idx]['rings']:
            lats = [p[1] for p in pts]
            r0 = max(0, int((LAT_TOP - max(lats)) / CELL))
            r1 = min(H - 1, int((LAT_TOP - min(lats)) / CELL))
            edges = [(pts[i], pts[(i + 1) % len(pts)])
                     for i in range(len(pts))]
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
                    c0 = max(0, c0)
                    c1 = min(W - 1, c1)
                    for c in range(c0, c1 + 1):
                        grid[base + c] = val
    return grid


def fill_unclaimed(grid, modern_land):
    """现代地图是陆地、历史图未覆盖的格子：按最近政体填充（多源 BFS）。"""
    dist = [-1] * (W * H)
    dq = deque()
    for i, v in enumerate(grid):
        if v:
            dist[i] = 0
            dq.append(i)
    filled = 0
    while dq:
        i = dq.popleft()
        x, y = i % W, i // W
        for j in (i - 1 if x > 0 else -1, i + 1 if x < W - 1 else -1,
                  i - W if y > 0 else -1, i + W if y < H - 1 else -1):
            if j >= 0 and dist[j] < 0:
                dist[j] = dist[i] + 1
                if not grid[j] and modern_land[j]:
                    grid[j] = grid[i]
                    filled += 1
                dq.append(j)
    return filled


def ensure_cells(grid, polities):
    counts = [0] * len(polities)
    for v in grid:
        if v:
            counts[v - 1] += 1
    missing = []
    for i, g in enumerate(polities):
        if counts[i] > 0:
            continue
        cx, cy = g['best'][1]
        cc = int((cx - LON0) / CELL)
        rr = int((LAT_TOP - cy) / CELL)
        best, bd = None, 1e18
        for r in range(max(0, rr - 6), min(H, rr + 7)):
            for c in range(max(0, cc - 6), min(W, cc + 7)):
                d = (c - cc) ** 2 + (r - rr) ** 2
                if d < bd:
                    bd, best = d, r * W + c
        if best is None:
            continue
        old = grid[best]
        if old:
            counts[old - 1] -= 1
        grid[best] = i + 1
        counts[i] = 1
        missing.append(g['key'])
    return counts, missing


def encode(grid):
    rle = bytearray()
    run_v, run_n = grid[0], 1
    for v in grid[1:]:
        if v == run_v and run_n < 65535:
            run_n += 1
        else:
            rle += bytes([run_v, run_n & 255, run_n >> 8])
            run_v, run_n = v, 1
    rle += bytes([run_v, run_n & 255, run_n >> 8])
    return base64.b64encode(bytes(rle)).decode()


def modern_land_mask(root):
    path = os.path.join(root, 'data', 'grid.b64')
    if not os.path.exists(path):
        return None
    bin_ = base64.b64decode(open(path).read().strip())
    mask = bytearray(W * H)
    p = 0
    for i in range(0, len(bin_) - 2, 3):
        v, n = bin_[i], bin_[i + 1] | (bin_[i + 2] << 8)
        if v:
            for j in range(p, p + n):
                mask[j] = 1
        p += n
    return mask


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    local = None
    if '--local' in sys.argv:
        local = sys.argv[sys.argv.index('--local') + 1]
    land = modern_land_mask(root)
    if land is None:
        print('警告: 无 data/grid.b64（先运行 tools/rasterize.py），'
              '未覆盖陆地将不做最近政体填充')
    for year in YEARS:
        if local:
            geo = json.load(open(os.path.join(
                local, 'world_{}.geojson'.format(year)), encoding='utf-8'))
        else:
            with urllib.request.urlopen(URL.format(year)) as resp:
                geo = json.load(resp)
        polities = load_polities(year, geo)
        assert len(polities) <= 254, (year, len(polities))
        grid = rasterize(polities)
        filled = fill_unclaimed(grid, land) if land else 0
        counts, forced = ensure_cells(grid, polities)
        # 丢弃仍无格子的政体并重映射编号
        keep = [i for i in range(len(polities)) if counts[i] > 0]
        if len(keep) < len(polities):
            remap = {old + 1: new + 1 for new, old in enumerate(keep)}
            grid = bytearray(remap.get(v, 0) for v in grid)
            polities = [polities[i] for i in keep]
            counts = [counts[i] for i in keep]
        zh_year = ZH_YEAR.get(year, {})
        meta = []
        untranslated = []
        for g in polities:
            name = zh_year.get(g['key']) or ZH.get(g['key'])
            if not name:
                name = g['key']
                untranslated.append(g['key'])
            cx, cy = g['best'][1]
            meta.append({'n': name, 'c': [round(cx, 2), round(cy, 2)]})
        b64 = encode(grid)
        open(os.path.join(root, 'data', 'grid_{}.b64'.format(year)),
             'w').write(b64)
        open(os.path.join(root, 'data', 'meta_{}.json'.format(year)),
             'w', encoding='utf-8').write(
                 json.dumps(meta, ensure_ascii=False, separators=(',', ':')))
        top = sorted(range(len(polities)), key=lambda i: -counts[i])[:8]
        print('{}: {} polities, land cells {}, filled {}, forced {} {}'.format(
            year, len(polities), sum(counts), filled, len(forced), forced))
        print('  largest:', [(meta[i]['n'], counts[i]) for i in top])
        print('  untranslated:', untranslated)
        print('  b64 chars:', len(b64))


if __name__ == '__main__':
    main()
