import json, math
from collections import defaultdict

ZH = {
"Afghanistan":"阿富汗","Albania":"阿尔巴尼亚","Algeria":"阿尔及利亚","Angola":"安哥拉",
"Argentina":"阿根廷","Armenia":"亚美尼亚","Australia":"澳大利亚","Austria":"奥地利",
"Azerbaijan":"阿塞拜疆","Bangladesh":"孟加拉国","Belarus":"白俄罗斯","Belgium":"比利时",
"Belize":"伯利兹","Benin":"贝宁","Bermuda":"百慕大","Bhutan":"不丹","Bolivia":"玻利维亚",
"Bosnia and Herzegovina":"波黑","Botswana":"博茨瓦纳","Brazil":"巴西","Brunei":"文莱",
"Bulgaria":"保加利亚","Burkina Faso":"布基纳法索","Burundi":"布隆迪","Cambodia":"柬埔寨",
"Cameroon":"喀麦隆","Canada":"加拿大","Central African Republic":"中非","Chad":"乍得",
"Chile":"智利","China":"中国","Colombia":"哥伦比亚","Costa Rica":"哥斯达黎加","Croatia":"克罗地亚",
"Cuba":"古巴","Cyprus":"塞浦路斯","Czech Republic":"捷克","Democratic Republic of the Congo":"刚果（金）",
"Denmark":"丹麦","Djibouti":"吉布提","Dominican Republic":"多米尼加","East Timor":"东帝汶",
"Ecuador":"厄瓜多尔","Egypt":"埃及","El Salvador":"萨尔瓦多","Equatorial Guinea":"赤道几内亚",
"Eritrea":"厄立特里亚","Estonia":"爱沙尼亚","Ethiopia":"埃塞俄比亚","Falkland Islands":"福克兰群岛",
"Fiji":"斐济","Finland":"芬兰","France":"法国","French Guiana":"法属圭亚那","Gabon":"加蓬",
"Gambia":"冈比亚","Georgia":"格鲁吉亚","Germany":"德国","Ghana":"加纳","Greece":"希腊",
"Greenland":"格陵兰","Guatemala":"危地马拉","Guinea":"几内亚","Guinea Bissau":"几内亚比绍",
"Guyana":"圭亚那","Haiti":"海地","Honduras":"洪都拉斯","Hungary":"匈牙利","Iceland":"冰岛",
"India":"印度","Indonesia":"印度尼西亚","Iran":"伊朗","Iraq":"伊拉克","Ireland":"爱尔兰",
"Israel":"以色列","Italy":"意大利","Ivory Coast":"科特迪瓦","Jamaica":"牙买加","Japan":"日本",
"Jordan":"约旦","Kazakhstan":"哈萨克斯坦","Kenya":"肯尼亚","Kosovo":"科索沃","Kuwait":"科威特",
"Kyrgyzstan":"吉尔吉斯斯坦","Laos":"老挝","Latvia":"拉脱维亚","Lebanon":"黎巴嫩","Lesotho":"莱索托",
"Liberia":"利比里亚","Libya":"利比亚","Lithuania":"立陶宛","Luxembourg":"卢森堡","Macedonia":"北马其顿",
"Madagascar":"马达加斯加","Malawi":"马拉维","Malaysia":"马来西亚","Mali":"马里","Malta":"马耳他",
"Mauritania":"毛里塔尼亚","Mexico":"墨西哥","Moldova":"摩尔多瓦","Mongolia":"蒙古","Montenegro":"黑山",
"Morocco":"摩洛哥","Mozambique":"莫桑比克","Myanmar":"缅甸","Namibia":"纳米比亚","Nepal":"尼泊尔",
"Netherlands":"荷兰","New Caledonia":"新喀里多尼亚","New Zealand":"新西兰","Nicaragua":"尼加拉瓜",
"Niger":"尼日尔","Nigeria":"尼日利亚","North Korea":"朝鲜","Northern Cyprus":"北塞浦路斯",
"Norway":"挪威","Oman":"阿曼","Pakistan":"巴基斯坦","Panama":"巴拿马","Papua New Guinea":"巴布亚新几内亚",
"Paraguay":"巴拉圭","Peru":"秘鲁","Philippines":"菲律宾","Poland":"波兰","Portugal":"葡萄牙",
"Puerto Rico":"波多黎各","Qatar":"卡塔尔","Republic of Serbia":"塞尔维亚","Republic of the Congo":"刚果（布）",
"Romania":"罗马尼亚","Russia":"俄罗斯","Rwanda":"卢旺达","Saudi Arabia":"沙特阿拉伯","Senegal":"塞内加尔",
"Sierra Leone":"塞拉利昂","Slovakia":"斯洛伐克","Slovenia":"斯洛文尼亚","Solomon Islands":"所罗门群岛",
"Somalia":"索马里","Somaliland":"索马里兰","South Africa":"南非","South Korea":"韩国","South Sudan":"南苏丹",
"Spain":"西班牙","Sri Lanka":"斯里兰卡","Sudan":"苏丹","Suriname":"苏里南","Swaziland":"斯威士兰",
"Sweden":"瑞典","Switzerland":"瑞士","Syria":"叙利亚","Taiwan":"台湾","Tajikistan":"塔吉克斯坦",
"Thailand":"泰国","The Bahamas":"巴哈马","Togo":"多哥","Trinidad and Tobago":"特立尼达和多巴哥",
"Tunisia":"突尼斯","Turkey":"土耳其","Turkmenistan":"土库曼斯坦","Uganda":"乌干达","Ukraine":"乌克兰",
"United Arab Emirates":"阿联酋","United Kingdom":"英国","United Republic of Tanzania":"坦桑尼亚",
"United States of America":"美国","Uruguay":"乌拉圭","Uzbekistan":"乌兹别克斯坦","Vanuatu":"瓦努阿图",
"Venezuela":"委内瑞拉","Vietnam":"越南","West Bank":"巴勒斯坦","Western Sahara":"西撒哈拉",
"Yemen":"也门","Zambia":"赞比亚","Zimbabwe":"津巴布韦",
}
EXCLUDE = {"Antarctica", "French Southern and Antarctic Lands"}

def thin_ring(ring, tol=0.07):
    # ring: list of [lon,lat]; drop near-duplicate consecutive points
    pts = []
    for lon, lat in ring:
        p = (round(lon, 2), round(lat, 2))
        if not pts:
            pts.append(p); continue
        dx, dy = p[0]-pts[-1][0], p[1]-pts[-1][1]
        if dx*dx + dy*dy >= tol*tol:
            pts.append(p)
    # ensure closure point distinct handling: keep last if far from first
    if len(pts) > 1:
        dx, dy = pts[-1][0]-pts[0][0], pts[-1][1]-pts[0][1]
        if dx*dx + dy*dy < tol*tol:
            pts.pop()
    return pts

def ring_area_centroid(pts):
    a = cx = cy = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]; x2, y2 = pts[(i+1) % n]
        cr = x1*y2 - x2*y1
        a += cr; cx += (x1+x2)*cr; cy += (y1+y2)*cr
    a *= 0.5
    if abs(a) < 1e-9:
        return 0.0, (sum(p[0] for p in pts)/n, sum(p[1] for p in pts)/n)
    return a, (cx/(6*a), cy/(6*a))

d = json.load(open('data/countries.geo.json', encoding='utf-8'))
countries = []
for f in d['features']:
    name = f['properties']['name']
    if name in EXCLUDE:
        continue
    geom = f['geometry']
    polys = [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']
    rings = []
    for poly in polys:
        outer = poly[0]  # outer ring only, ignore holes
        pts = thin_ring(outer)
        if len(pts) >= 3:
            rings.append(pts)
    if not rings:
        continue
    # drop tiny rings unless it's the only one
    infos = []
    for pts in rings:
        a, c = ring_area_centroid(pts)
        infos.append((abs(a), pts, c))
    infos.sort(key=lambda t: -t[0])
    total_area = sum(t[0] for t in infos)
    kept = [t for t in infos if t[0] >= max(0.015, total_area*0.004)] or infos[:1]
    centroid = kept[0][2]
    # rough real area weight: degree^2 scaled by cos(lat)
    area_w = total_area * max(0.25, math.cos(math.radians(centroid[1])))
    flat_rings = []
    for _, pts, _ in kept:
        flat = []
        for lon, lat in pts:
            flat.append(lon); flat.append(lat)
        flat_rings.append(flat)
    countries.append({
        'n': ZH.get(name, name), 'e': name,
        'c': [round(centroid[0], 2), round(centroid[1], 2)],
        'a': round(area_w, 2),
        'p': flat_rings,
        '_pts': [p for _, pts, _ in kept for p in pts],
    })

print('countries kept:', len(countries))
missing = [c['e'] for c in countries if c['n'] == c['e']]
print('no chinese name:', missing)
total_pts = sum(len(c['_pts']) for c in countries)
print('total points:', total_pts)

# --- neighbors via spatial hash on vertices ---
CELL = 0.5
grid = defaultdict(list)
for i, c in enumerate(countries):
    for (x, y) in c['_pts']:
        grid[(int(x//CELL), int(y//CELL))].append((i, x, y))
neighbors = [set() for _ in countries]
THRESH2 = 0.45**2
for i, c in enumerate(countries):
    for (x, y) in c['_pts']:
        gx, gy = int(x//CELL), int(y//CELL)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for (j, x2, y2) in grid.get((gx+dx, gy+dy), ()):
                    if j <= i: continue
                    ddx, ddy = x-x2, y-y2
                    if ddx*ddx + ddy*ddy <= THRESH2:
                        neighbors[i].add(j); neighbors[j].add(i)

# islands / isolated: link to nearest countries by centroid so they can interact
def cent_dist(i, j):
    a, b = countries[i]['c'], countries[j]['c']
    dx = (a[0]-b[0]) * math.cos(math.radians((a[1]+b[1])/2))
    dy = a[1]-b[1]
    return math.hypot(dx, dy)

for i in range(len(countries)):
    if len(neighbors[i]) < 2:
        order = sorted((cent_dist(i, j), j) for j in range(len(countries)) if j != i)
        for dist, j in order[:3]:
            if dist < 45:  # only reasonably near
                neighbors[i].add(j); neighbors[j].add(i)

for i, c in enumerate(countries):
    c['nb'] = sorted(neighbors[i])
    del c['_pts']

isolated = [countries[i]['n'] for i in range(len(countries)) if not neighbors[i]]
print('isolated:', isolated)
print('avg neighbors:', sum(len(n) for n in neighbors)/len(neighbors))

out = json.dumps(countries, ensure_ascii=False, separators=(',', ':'))
open('data/countries.json', 'w', encoding='utf-8').write(out)
print('countries.json bytes:', len(out.encode('utf-8')))
