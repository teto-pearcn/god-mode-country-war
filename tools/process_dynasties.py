#!/usr/bin/env python3
"""中国朝代地图数据处理：秦/汉/唐/宋/元/明/清 七个年代的全球边界 -> 游戏网格。

数据源：Cliopatria（Seshat 全球历史数据库，CC BY 4.0）
https://github.com/Seshat-Global-History-Databank/cliopatria
每个政体按年份区间记录边界，本脚本按目标年份切片：
    秦朝 -221 / 汉朝 100 / 唐朝 700 / 宋朝 1100 / 元朝 1300 / 明朝 1600 / 清朝 1800

Cliopatria 的约定：括号名（如 "(Spanish Empire)"）是聚合政体，几何为其成员
（MemberOf 指向它）之并；RELATION 是联盟关系叠加层。本脚本丢弃 RELATION；
聚合政体若被成员基本覆盖则保留成员（更细的国界），否则保留聚合体并丢弃成员
（殖民地并入宗主国）。无主土地按最近政体填充（与历史地图同一管线）。

用法（仓库根目录）：
    python3 tools/process_dynasties.py              # 下载 Cliopatria 并处理
    python3 tools/process_dynasties.py --local PATH # 本地 cliopatria.geojson(.zip)

输出：data/grid_<era>.b64 + data/meta_<era>.json，
era ∈ qin/han/tang/song/yuan/ming/qing（900x360 网格、RLE+base64）。
"""
import json, os, sys, zipfile, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import deque
from process_historical import (thin_ring, ring_area_centroid, rasterize,
                                ensure_cells, encode, modern_land_mask, W, H)


def fill_nearest(grid, modern_land):
    """无主陆地按最近政体填充。多源 BFS 把政体编号穿过海洋一并传播，
    保证每个现代陆地格子都归最近的政体（早期年代覆盖稀疏，必须如此；
    process_historical 的 fill_unclaimed 只适合覆盖较密的近代地图）。"""
    owner_of = bytearray(W * H)
    dist = [-1] * (W * H)
    dq = deque()
    for i, v in enumerate(grid):
        if v:
            owner_of[i] = v
            dist[i] = 0
            dq.append(i)
    while dq:
        i = dq.popleft()
        x, y = i % W, i // W
        for j in (i - 1 if x > 0 else -1, i + 1 if x < W - 1 else -1,
                  i - W if y > 0 else -1, i + W if y < H - 1 else -1):
            if j >= 0 and dist[j] < 0:
                dist[j] = dist[i] + 1
                owner_of[j] = owner_of[i]
                dq.append(j)
    filled = 0
    for i in range(W * H):
        if not grid[i] and modern_land[i]:
            grid[i] = owner_of[i]
            filled += 1
    return filled

ERAS = [  # (era key, 切片年份, 中文名)
    ('qin', -221, '秦朝'), ('han', 100, '汉朝'), ('tang', 700, '唐朝'),
    ('song', 1100, '宋朝'), ('yuan', 1300, '元朝'), ('ming', 1600, '明朝'),
    ('qing', 1800, '清朝'),
]
URL = ("https://raw.githubusercontent.com/Seshat-Global-History-Databank/"
       "cliopatria/main/cliopatria.geojson.zip")

# 切片后按名字强制合并为同一政体（key 相同则并为一国）：year -> {name: key}
MERGE = {
    1600: {'Warring States Japan': 'Tokugawa Shogunate'},  # 与德川幕府同几何
    1800: {
        'Spanish Empire': 'Spanish Empire', 'Kingdom of Spain': 'Spanish Empire',
        'Portuguese Empire': 'Portuguese Empire',
        'Kingdom of Portugal': 'Portuguese Empire',
        'Portuguese Colonies': 'Portuguese Empire',
        # 英国本土与殖民地并入英国，东印度公司单独成国（与英属印度惯例一致）
        'British Colonial Empire': 'United Kingdom',
        'Kingdom of Great Britain': 'United Kingdom',
        'British Cape Colony': 'United Kingdom',
        'British Ceylon': 'United Kingdom',
        'North West Company': 'United Kingdom',
        'French Consulate': 'France', 'French India': 'France',
    },
}
# 直接丢弃的碎片
DROP = {1600: {'Songhai Empire'}, 1300: {'Viking settlements'}}

ZH = {
    # 中国及邻国
    'Qin': '秦朝', 'Qi': '齐国', 'Minyue': '闽越', 'Âu Lạc': '瓯骆',
    'Han Dynasty': '汉朝', 'Xiongnu': '匈奴', 'Southern Xiongnu': '南匈奴',
    'Xianbei': '鲜卑', 'Wusun': '乌孙', 'Yuezhi': '月氏',
    'Goguryeo': '高句丽', 'Mahan confederacy': '马韩', 'Jinhan': '辰韩',
    'Kaya confederacy': '伽倻', 'Dong-okjeo': '东沃沮', 'Dongye': '东濊',
    'Tang Dynasty': '唐朝', 'Tibetan Empire': '吐蕃', 'Türgesh': '突骑施',
    'Unified Silla': '新罗', 'Asuka Japan': '日本（飞鸟时代）',
    'Northern Song': '北宋', 'Liao Dynasty': '辽朝', 'Western Xia': '西夏',
    'Kingdom of Dali': '大理国', 'Tibetans': '吐蕃诸部',
    'Qocho Kingdom': '高昌回鹘', 'Goryeo': '高丽', 'Heian Japan': '日本（平安时代）',
    'Đại Việt': '大越', 'Yuan Dynasty': '元朝', 'Golden Horde': '金帐汗国',
    'Ilkhanate': '伊利汗国', 'Chagatai Khanate': '察合台汗国',
    'Kamakura Shogunate': '日本（镰仓幕府）', 'Tamna': '耽罗',
    'Ming Dynasty': '明朝', 'Northern Yuan': '北元（蒙古）', 'Tibet': '西藏',
    'Tümed': '土默特蒙古', 'Oirat Confederation': '瓦剌（卫拉特）',
    'Eastern Moghulistan': '东察合台汗国', 'Western Moghulistan': '叶尔羌汗国',
    'Joseon': '朝鲜王朝', 'Tokugawa Shogunate': '日本（德川幕府）',
    'Trịnh lords': '郑主（北越）', 'Nguyễn lords': '阮主（南越）',
    'Mạc Dynasty': '莫朝', 'Qing Dynasty': '清朝', 'Tây Sơn Dynasty': '西山朝',
    'Nguyễn Dynasty': '阮朝', 'Kazakh Khanate': '哈萨克汗国',
    # 中亚/西亚/欧洲大国
    'Seleucid Empire': '塞琉古帝国', 'Maurya Empire': '孔雀王朝',
    'Ptolemaic Kingdom': '托勒密王朝', 'Satavahana Dynasty': '百乘王朝',
    'Greco-Bactrian Kingdom': '希腊-巴克特里亚王国', 'Carthage': '迦太基',
    'Kingdom of Kush': '库施王国', 'Parthian Empire': '安息帝国',
    'Kingdom of Armenia': '亚美尼亚王国', 'Roman Republic': '罗马共和国',
    'Roman Empire': '罗马帝国', 'Atropatene': '阿特罗帕特尼',
    'Antigonid Macedonia': '马其顿王国', 'Kingdom of Pontus': '本都王国',
    'Greek City-States': '希腊城邦', 'Kushan Empire': '贵霜帝国',
    'Western Satraps': '西萨特拉普', 'Indo-Scythians': '印度-斯基泰人',
    'Umayyad Caliphate': '倭马亚王朝（阿拉伯帝国）', 'Byzantine Empire': '拜占庭帝国',
    'Khazaria': '可萨汗国', 'Visigothic Kingdom': '西哥特王国',
    'Kingdom of the Franks': '法兰克王国', 'Avar Khaganate': '阿瓦尔汗国',
    'Kingdom of the Lombards': '伦巴第王国', 'First Bulgarian Empire': '保加利亚第一帝国',
    'Great Seljuk Empire': '塞尔柱帝国', 'Kimek-Kipchak confederation': '基马克-钦察联盟',
    'Almoravid Dynasty': '穆拉比特王朝', 'Ghaznavid Empire': '加兹尼王朝',
    'Eastern Kara-Khanids': '东喀喇汗国', 'Holy Roman Empire': '神圣罗马帝国',
    'Holy Roman Empire Minor States': '神圣罗马帝国诸邦',
    'Fatimid Caliphate': '法蒂玛王朝', 'Khwarezmid Dynasty': '花剌子模',
    'Kievan Rus\'': '基辅罗斯', 'Kingdom of Hungary': '匈牙利王国',
    'Old Kingdom of Norway': '挪威王国', 'Kingdom of Castile': '卡斯蒂利亚王国',
    'Kingdom of Poland': '波兰王国', 'Norman England': '诺曼英格兰',
    'Kingdom of Sweden': '瑞典王国', 'Sultanate of Rum': '罗姆苏丹国',
    'Kingdom of Denmark': '丹麦王国', 'Kingdom of France': '法兰西王国',
    'Mamluk Sultanate': '马穆鲁克苏丹国', 'Mali Empire': '马里帝国',
    'Khalji Dynasty': '德里苏丹国', 'Novgorod Republic': '诺夫哥罗德共和国',
    'Marinid Sultanate': '马林王朝', 'Crown of Castile': '卡斯蒂利亚王冠领地',
    'Crown of Aragon': '阿拉贡王冠领地', 'Kingdom of England': '英格兰王国',
    'Hafsid Dynasty': '哈夫斯王朝', 'Kingdom of Portugal': '葡萄牙王国',
    'Grand Duchy of Lithuania': '立陶宛大公国', 'Kingdom of Scotland': '苏格兰王国',
    'Second Bulgarian Empire': '保加利亚第二帝国', 'Teutonic Order': '条顿骑士团',
    'Kingdom of Bohemia': '波希米亚王国', 'Empire of Kanem': '加涅姆帝国',
    'Spanish Empire': '西班牙帝国', 'Iberian Union': '葡萄牙（伊比利亚联盟）',
    'Tsardom of Russia': '沙皇俄国', 'Ottoman Empire': '奥斯曼帝国',
    'Mughal Empire': '莫卧儿帝国', 'Safavid Dynasty': '萨法维王朝（波斯）',
    'Polish-Lithuanian Commonwealth': '波兰-立陶宛联邦',
    'Denmark-Norway': '丹麦-挪威', 'Saadi Sultanate': '萨阿德王朝',
    'Habsburg Monarchy': '哈布斯堡君主国', 'Bornu Empire': '博尔努帝国',
    'Khanate of Bukhara': '布哈拉汗国', 'Khanate of Khiva': '希瓦汗国',
    'Crimean Khanate': '克里米亚汗国', 'Kingdom of Scotland ': '苏格兰王国',
    'Dutch Republic': '荷兰共和国', 'Dutch East India Company': '荷兰东印度公司',
    'Russian Empire': '俄罗斯帝国', 'Portuguese Empire': '葡萄牙帝国',
    'Qajar Dynasty': '卡扎尔王朝（波斯）', 'Durrani Empire': '杜兰尼帝国（阿富汗）',
    'United States of America': '美国', 'Maratha Empire': '马拉塔帝国',
    'British East India Company': '东印度公司', 'United Kingdom': '英国',
    'France': '法国', 'Kingdom of Prussia': '普鲁士王国',
    'Batavian Republic': '巴达维亚共和国（荷兰）', 'Dutch East Indies': '荷属东印度',
    'Emirate of Bukhara': '布哈拉酋长国', 'Khanate of Kokand': '浩罕汗国',
    'Sikh Empire': '锡克帝国', 'Greenland': '格陵兰',
    # 南亚/东南亚
    'Kalinga': '羯陵伽', 'Anurādhapura': '阿努拉德普勒（锡兰）',
    'Early Pandyas': '潘地亚', 'Early Cholas': '朱罗', 'Early Cheras': '哲罗',
    'Funan': '扶南', 'Pyu City-States': '骠国城邦', 'Chalukya Dynasty': '遮娄其王朝',
    'Srivijaya': '室利佛逝', 'Chenla': '真腊', 'Turk Shahis': '突厥沙希',
    'Maitraka Dynasty': '迈特拉卡王朝', 'Haripuñjaya': '哈里奔猜',
    'Lavo Kingdom': '罗斛', 'Karkota Dynasty': '卡尔科塔王朝',
    'Kamarupa Kingdom': '迦摩缕波', 'Late Pallava Empire': '帕拉瓦王朝',
    'Khadga Dynasty': '卡德加王朝', 'Pandya Dynasty': '潘地亚王朝',
    'Chámpa': '占婆', 'Kashmir': '克什米尔', 'Galuh Kingdom': '加鲁王国',
    'Sunda Kingdom': '巽他王国', 'Western Chalukya Empire': '西遮娄其帝国',
    'Pagan Kingdom': '蒲甘王国', 'Chola Empire': '朱罗帝国',
    'Khmer Empire': '高棉帝国', 'Sena Dynasty': '塞纳王朝',
    'Sind-Habbari Dynasty': '信德哈巴里王朝', 'Lohara Dynasty': '洛哈拉王朝',
    'Gahadavala Dynasty': '加哈达伐罗王朝', 'Paramara Dynasty': '帕拉马拉王朝',
    'Chaulukya Dynasty': '乔卢基亚王朝', 'Eastern Ganga Kingdom': '东恒伽王国',
    'Chauhan Dynasty': '乔汉王朝', 'Pala Empire': '波罗帝国',
    'Chandela Kingdom': '昌德拉王朝', 'Kingdom of Polonnaruwa': '波隆纳鲁瓦王国',
    'Kediri Kingdom': '谏义里王国', 'Kingdom of Janggala': '戎牙路王国',
    'Yadava Dynasty': '亚达瓦王朝', 'Majapahit': '满者伯夷',
    'Sukhothai Kingdom': '素可泰王国', 'Kakatiya Dynasty': '卡卡提亚王朝',
    'Shan States': '掸邦诸国', 'Pandya Empire': '潘地亚帝国',
    'Myinsaing Kingdom': '敏象王国', 'Malaya': '马来半岛诸国',
    'Hanthawaddy Kingdom': '勃固王国', 'Lan Na Kingdom': '兰纳王国',
    'Ceylon kingdoms': '锡兰诸王国', 'Hoysala Kingdom': '曷萨拉王国',
    'Ayutthaya Kingdom': '阿瑜陀耶王国（暹罗）', 'Toungoo Dynasty': '东吁王朝',
    'Lan Xang': '澜沧王国', 'Cambodia': '柬埔寨', 'Bijapur Sultanate': '比贾布尔苏丹国',
    'Sultanate of Johor': '柔佛苏丹国', 'Gorkha Kingdom': '廓尔喀王国',
    'Sultanate of Brunei': '文莱苏丹国', 'Golconda Sultanate': '戈尔康达苏丹国',
    'Sultanate of Banten': '万丹苏丹国', 'Kingdom of Mrauk U': '妙乌王国',
    'Sultanate of Aceh': '亚齐苏丹国', 'Ahmadnagar Sultanate': '艾哈迈德纳加尔苏丹国',
    'Portuguese Ceylon': '葡属锡兰', 'Lan Na': '兰纳',
    'Nayaks of Madurai': '马杜赖纳亚克', 'Mataram Sultanate': '马打兰苏丹国',
    'Sultanate of Perak': '霹雳苏丹国', 'Kingdom of Mysore': '迈索尔王国',
    'Konbaung Dynasty': '贡榜王朝（缅甸）', 'Rattanakosin Kingdom': '暹罗（拉达那哥欣）',
    'Kingdom of Nepal': '尼泊尔王国', 'Kingdom of Bhutan': '不丹王国',
    'Kingdom of Vientiane': '万象王国', 'Kingdom of Luang Phrabang': '琅勃拉邦王国',
    'Kingdom of Champasak': '占巴塞王国', 'Carnatic Sultanate': '卡纳蒂克苏丹国',
    'Nawab of Awadh': '阿瓦德纳瓦布', 'Sultanate of Kedah': '吉打苏丹国',
    'Kingdom of Hawai\'i': '夏威夷王国',
    # 非洲/美洲/其他
    'Mayan City-States': '玛雅城邦', 'Zapotec Civilization': '萨波特克文明',
    'Teotihuacan': '特奥蒂瓦坎', 'Kingdom of Axum': '阿克苏姆王国',
    'Himyarite Kingdom': '希木叶尔王国', 'Hadhramaut': '哈德拉毛',
    'Sabaeans': '示巴人', 'Minaeans': '米奈人', 'Qataban': '盖特班',
    'Makuria': '马库里亚', 'Alodia': '阿洛迪亚', 'Ghana Empire': '加纳帝国',
    'Takrur': '塔克鲁尔', 'Zagwe Dynasty': '扎格维王朝',
    'Later Mayan City-States': '玛雅城邦（后古典期）', 'Toltec': '托尔特克',
    'Chimor': '奇穆', 'Chimu Empire': '奇穆帝国', 'Cuzco': '库斯科（印加）',
    'Ethiopian Empire': '埃塞俄比亚帝国', 'Funj Sultanate': '丰吉苏丹国',
    'Kingdom of Kongo': '刚果王国', 'Haudenosaunee': '易洛魁联盟',
    'Itza Mayans': '伊察玛雅人', 'Emirate of Diriyah': '迪里耶酋长国',
    'Ashanti Empire': '阿散蒂帝国', 'Sultanate of Darfur': '达尔富尔苏丹国',
    'Wadai Empire': '瓦达伊帝国', 'Kingdom of Lunda': '伦达王国',
    'Oyo Empire': '奥约帝国', 'Merina Kingdom': '伊梅里纳王国（马达加斯加）',
    'Bamana Empire': '巴马纳帝国', 'Sharifian Empire': '摩洛哥（阿拉维王朝）',
    'Regency of Algiers': '阿尔及尔摄政领', 'Beylik of Tunis': '突尼斯贝伊领',
    # 欧洲中小政体
    'Kingdom of Cappadocia': '卡帕多细亚王国', 'Galatia': '加拉太',
    'Kingdom of Pergamon': '帕加马王国', 'Kingdom of Bithynia': '比提尼亚王国',
    'Cimmerian Bosporus': '博斯普鲁斯王国', 'Paphlagonia': '帕夫拉戈尼亚',
    'Kingdom of Sophene': '索芬尼王国', 'Achaean League': '亚该亚同盟',
    'Aetolian League': '埃托利亚同盟', 'Nabataeans': '纳巴泰人',
    'Kingdom of Osroene': '奥斯若恩王国', 'Caucasian Albania': '高加索阿尔巴尼亚',
    'Caucasian Iberia': '高加索伊比利亚', 'Goths': '哥特人',
    'Lazica': '拉齐卡', 'Yenisei Kyrgyz': '黠戛斯（叶尼塞吉尔吉斯）',
    'Scandinavian minor kingdoms': '斯堪的纳维亚诸小国', 'Aquitaine': '阿基坦',
    'Bavarians': '巴伐利亚人', 'Dabuyid Dynasty': '达布伊王朝',
    'Kingdom of Alamannia': '阿勒曼尼王国', 'Carantania': '卡兰塔尼亚',
    'Kingdom of Mercia': '麦西亚王国', 'Kingdom of Northumbria': '诺森布里亚王国',
    'Volga Bulgaria': '伏尔加保加利亚', 'Duchy of Thuringia': '图林根公国',
    'Principality of Iberia': '伊比利亚公国', 'Kingdom of Wessex': '威塞克斯王国',
    'Breton Kingdoms': '布列塔尼诸王国', 'Kingdom of Lazica': '拉齐卡王国',
    'Kingdom of East Anglia': '东盎格利亚王国', 'Cyprus Condominium': '塞浦路斯共管领',
    'Principality of Volhynia': '沃伦公国', 'Principality of Chernigov': '切尔尼戈夫公国',
    'Principality of Rostov-Suzdal': '罗斯托夫-苏兹达尔公国',
    'Principality of Kiev': '基辅公国', 'Principality of Polotsky': '波洛茨克公国',
    'Principality of Smolensk': '斯摩棱斯克公国', 'Principality of Pereyaslavl': '佩列亚斯拉夫公国',
    'Principality of Ryazan': '梁赞公国', 'Icelandic Commonwealth': '冰岛共和国',
    'Norman Italy': '诺曼意大利', 'Danishmendids': '达尼什曼德王朝',
    'Kingdom of Georgia': '格鲁吉亚王国', 'Kingdom of Alba': '阿尔巴王国（苏格兰）',
    'Duchy of Aquitaine': '阿基坦公国', 'County of Toulouse': '图卢兹伯国',
    'Duchy of Brittany': '布列塔尼公国', 'County of Champagne': '香槟伯国',
    'Kingdom of Aragon': '阿拉贡王国', 'Armenian Kingdom of Cilicia': '奇里乞亚亚美尼亚王国',
    'Grand Principality of Serbia': '塞尔维亚大公国', 'County of Flanders': '佛兰德伯国',
    'County of Edessa': '埃德萨伯国', 'Papal States': '教皇国',
    'Kingdom of Jerusalem': '耶路撒冷王国', 'Republic of Pisa': '比萨共和国',
    'Republic of Venice': '威尼斯共和国', 'Republic of Genoa': '热那亚共和国',
    'Principality of Antioch': '安条克公国', 'County of Barcelona': '巴塞罗那伯国',
    'Norse Greenland': '诺斯格陵兰', 'Rasulid Dynasty': '拉苏里王朝',
    'Principality of Vladimir-Suzdal': '弗拉基米尔-苏兹达尔公国',
    'Kingdom of Galicia-Volhynia': '加利西亚-沃伦王国',
    'Zayyanid Dynasty': '扎扬王朝', 'Ifat Sultanate': '伊法特苏丹国',
    'Principality of Minsk': '明斯克公国', 'Nabhani Dynasty': '纳布哈尼王朝',
    'Kingdom of Serbia': '塞尔维亚王国', 'Usfurids': '乌斯富里王朝',
    'Kingdom of Naples': '那不勒斯王国', 'House of Habsburg': '哈布斯堡家族领地',
    'Duchies of Poland': '波兰诸公国', 'Duchy of Bavaria': '巴伐利亚公国',
    'Emirate of Granada': '格拉纳达酋长国', 'Kingdom of Syrmia': '叙尔米亚王国',
    'Pskov Republic': '普斯科夫共和国', 'Despotate of Epirus': '伊庇鲁斯专制国',
    'Banate of Bosnia': '波斯尼亚总督区', 'Empire of Trebizond': '特拉比松帝国',
    'Kingdom of Cyprus': '塞浦路斯王国', 'Grand Principality of Moscow': '莫斯科大公国',
    'Republic of Florence': '佛罗伦萨共和国', 'Swiss Confederation': '瑞士邦联',
    'Kingdom of Majorca': '马略卡王国', 'Principality of Moldavia': '摩尔达维亚公国',
    'Principality of Wallachia': '瓦拉几亚公国', 'Kingdom of England ': '英格兰王国',
    'Kingdom of Sardinia': '撒丁王国', 'Helvetic Republic': '海尔维第共和国',
    'Electorate of Saxony': '萨克森选侯国', 'Electorate of Hanover': '汉诺威选侯国',
    'Electorate of Brandenburg': '勃兰登堡选侯国', 'Duchy of Prussia': '普鲁士公国',
    'House of Savoy': '萨伏伊家族领地', 'Grand Duchy of Tuscany': '托斯卡纳大公国',
    'Duchy of Lorraine': '洛林公国', 'Republic of Ragusa': '拉古萨共和国',
    'Jesuit Reducciones': '耶稣会传教区', 'Don Cossacks': '顿河哥萨克',
    'Nogai Horde': '诺盖汗国', 'Sultanate of Sulu': '苏禄苏丹国',
    'Sultanate of Maguindanao': '马京达瑙苏丹国',
    'Sultanate of Palembang': '巨港苏丹国', 'Sultanate of Banten ': '万丹苏丹国',
    'Sultanate of Banjar': '班贾尔苏丹国', 'Sultanate of Cirebon': '井里汶苏丹国',
    'Blambangan Kingdom': '布兰邦岸王国', 'Patani Kingdom': '北大年王国',
    'Balinese Kingdom': '巴厘王国', 'Kathmandu': '加德满都',
    'Principality of Andorra': '安道尔', 'Kingdom of Kartli-Kakheti': '卡特利-卡赫季王国',
    'Kingdom of Imereti': '伊梅列季王国', 'Emirate of Kuwait': '科威特酋长国',
    'Saint-Domingue': '圣多明各（海地）', 'French Louisiana': '法属路易斯安那',
    'Qasimids': '卡西米王朝（也门）', 'Najahid Dynasty': '纳贾希王朝',
    'Uyunid Emirate': '乌尤尼德酋长国', 'Hammadid Dynasty': '哈马德王朝',
    'Zirid Dynasty': '齐里王朝', 'Almoravid Dynasty ': '穆拉比特王朝',
    'Kingdom of Gordyene': '戈尔迪尼王国', 'Kingdom of Adiabene': '阿迪亚贝尼王国',
    'Dál Riata': '达尔里阿达', 'Kingdom of Dumnonia': '杜姆诺尼亚王国',
    'Magna Frisia': '大弗里斯兰', 'Brythons': '布立吞人',
    'Strathclyde': '斯特拉斯克莱德', 'Kingdom of Gwynedd': '格温内斯王国',
    'Kingdom of Powys': '波伊斯王国', 'Classic Veracruz Culture': '韦拉克鲁斯文化',
    'Kingdom of Brycheiniog': '布里切尼奥格王国', 'Kingdom of Morgannwg': '摩根努格王国',
    'Kingdom of Gwent': '格温特王国',
    'Puebloans - Chaco Regional System': '普韦布洛人（查科）',
    'Puebloans - Aztec Regional System': '普韦布洛人',
    'Northern Fujiwara': '奥州藤原氏', 'Jaemtland': '耶姆特兰',
    'Taifa of Zaragoza': '萨拉戈萨泰法', 'Taifa of Albarracín': '阿尔瓦拉辛泰法',
    'Taifa of Dénia': '德尼亚泰法', 'Taifa of Tortosa': '托尔托萨泰法',
    'Taifa of Alpuente': '阿尔普恩特泰法', 'Kingdom of the Isles': '群岛王国',
    'Kingdom of Duklja': '杜克利亚王国', 'Ziyadid Dynasty': '齐亚德王朝',
    'Zurayid Dynasty': '祖赖德王朝', 'Early Balinese Kingdoms': '巴厘诸王国',
    'Viking settlements': '维京人定居点',
    'Margraviate of Brandenburg': '勃兰登堡藩侯国', 'Principality of Pinsk': '平斯克公国',
    'Duchy of Masovia': '马佐夫舍公国', 'Principality of Turov': '图罗夫公国',
    'House of Ascania': '阿斯卡尼亚家族领地', 'Duchy of Greater Poland': '大波兰公国',
    'Duchy of Sandomierz': '桑多梅日公国', 'Duchy of Silesia': '西里西亚公国',
    'County of Anjou': '安茹伯国', 'Capetian House of Anjou': '安茹的卡佩家族领地',
    'Kingdom of Arles': '阿尔勒王国', 'County of Auvergne': '奥弗涅伯国',
    'House of Wittelsbach': '维特尔斯巴赫家族领地', 'County of Savoy': '萨伏伊伯国',
    'County of Brabant': '布拉班特公国', 'County of Nevers': '讷韦尔伯国',
    'Thessaly': '色萨利', 'Principality of Achaea': '亚该亚公国',
    'County of Touraine': '图赖讷伯国', 'County of Holland': '荷兰伯国',
    'Dauphiné': '多菲内', 'Principality of Tver': '特维尔公国',
    'Patriarchate of Aquileia': '阿奎莱亚宗主教区', 'County of Foix': '富瓦伯国',
    'County of Artois': '阿图瓦伯国', 'County of Périgord': '佩里戈尔伯国',
    'Duchy of Athens': '雅典公国', 'Nizhny Novgorod': '下诺夫哥罗德公国',
    'County of Armagnac': '阿马尼亚克伯国', 'Samudera Pasai Sultanate': '须文达那苏丹国',
    'House of Luxembourg': '卢森堡家族领地', 'Kampili Kingdom': '坎皮利王国',
    'Phayao Kingdom': '帕尧王国', 'County of Blôis': '布卢瓦伯国',
    'Texcoco': '特斯科科', 'Shunten Dynasty': '舜天王朝（琉球）',
    'Namayan': '纳马扬', 'Bidar Sultanate': '比达尔苏丹国',
    'Electorate of Trier': '特里尔选侯国', 'Nayaks of Thanjavur': '坦贾武尔纳亚克',
    'Comtat Venaissin': '弗奈森伯国', 'Sultanate of Gowa': '戈瓦苏丹国',
    'Sultanate of Bone': '博尼苏丹国', 'Sultanate of Oman': '阿曼苏丹国',
    'Karamanli Dynasty': '卡拉曼利王朝', 'Nakhon Chiang Mai': '清迈',
    'Sultanate of Jambi': '占碑苏丹国', "Kingdom of Hawaï'i": '夏威夷王国',
    'Sultanate of Terengganu': '登嘉楼苏丹国', 'Principality of Abkhazia': '阿布哈兹公国',
    'Sultanate of Sukadana': '苏卡达纳苏丹国', 'Sultanate of Selangor': '雪兰莪苏丹国',
    'Cispadane Republic': '奇斯帕达纳共和国', 'Dutch Gold Coast': '荷属黄金海岸',
    'Kelantan': '吉兰丹', 'Sultanate of Bima': '比马苏丹国',
    'Sikh Confederacy': '锡克联盟', 'Principality of Mingrelia': '明格列里亚公国',
    'Sultanate of Kutai Kartanegara': '库台苏丹国', 'Sultanate of Sambas': '三发苏丹国',
    'Negeri Sembilan': '森美兰', 'Principality of Guria': '古里亚公国',
    'Pontianak Kadriyah Sultanate': '坤甸苏丹国', 'Sultan of Yogyakarta': '日惹苏丹国',
    'Septinsular Republic': '七岛共和国', 'Surakarta Sunanate': '梭罗苏南国',
    'Principality of Svaneti': '斯瓦涅季公国', 'Sultanate of Mempawah': '孟帕瓦苏丹国',
}


def load_features(path):
    """逐行读取 Cliopatria geojson（每条 feature 一行），避免整文件载入。"""
    if path.endswith('.zip'):
        zf = zipfile.ZipFile(path)
        name = [n for n in zf.namelist() if n.endswith('.geojson')][0]
        fh = zf.open(name)
        lines = (l.decode('utf-8') for l in fh)
    else:
        lines = open(path, encoding='utf-8')
    feats = []
    for line in lines:
        line = line.strip()
        if not line.startswith('{ "type": "Feature"'):
            continue
        if line.endswith(','):
            line = line[:-1]
        feats.append(json.loads(line))
    return feats


def slice_year(feats, year):
    """切出某年份的政体，处理聚合/成员关系，返回 [{key, rings, area, best}]。"""
    cand = []
    for f in feats:
        p = f['properties']
        if p.get('Type') != 'POLITY':
            continue
        if not (p['FromYear'] <= year <= p['ToYear']):
            continue
        if p.get('Area', 0) < 1000:
            continue
        if p['Name'] in DROP.get(year, ()):
            continue
        cand.append(f)
    # 成员关系：MemberOf 可为 "A;B" 多个
    members_of = {}
    for f in cand:
        mo = f['properties'].get('MemberOf') or ''
        for parent in [s.strip() for s in mo.split(';') if s.strip()]:
            members_of.setdefault(parent, []).append(f)
    drop = set()
    for f in cand:
        name = f['properties']['Name']
        kids = members_of.get(name, [])
        if not kids:
            continue
        kid_area = sum(k['properties']['Area'] for k in kids)
        if kid_area >= 0.92 * f['properties']['Area']:
            drop.add(id(f))            # 成员基本覆盖聚合体：保留成员
        else:
            for k in kids:
                drop.add(id(k))        # 否则保留聚合体（殖民地并入宗主国）
    groups = {}
    merge = MERGE.get(year, {})
    for f in cand:
        if id(f) in drop:
            continue
        name = f['properties']['Name'].strip('()')
        key = merge.get(name, merge.get(f['properties']['Name'], name))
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
    polities.sort(key=lambda g: -g['area'])
    return polities


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if '--local' in sys.argv:
        path = sys.argv[sys.argv.index('--local') + 1]
    else:
        path = os.path.join(root, 'data', 'cliopatria.geojson.zip')
        if not os.path.exists(path):
            print('下载 Cliopatria 数据集（约 47MB）…')
            urllib.request.urlretrieve(URL, path)
    feats = load_features(path)
    print('features:', len(feats))
    land = modern_land_mask(root)
    if land is None:
        print('警告: 无 data/grid.b64（先运行 tools/rasterize.py），'
              '未覆盖陆地将不做最近政体填充')
    modern_land = sum(land) if land else 0
    for era, year, zh in ERAS:
        polities = slice_year(feats, year)
        assert len(polities) <= 254, (era, len(polities))
        grid = rasterize(polities)
        covered = sum(1 for i, v in enumerate(grid) if v and land and land[i])
        filled = fill_nearest(grid, land) if land else 0
        counts, forced = ensure_cells(grid, polities)
        keep = [i for i in range(len(polities)) if counts[i] > 0]
        if len(keep) < len(polities):
            remap = {old + 1: new + 1 for new, old in enumerate(keep)}
            grid = bytearray(remap.get(v, 0) for v in grid)
            polities = [polities[i] for i in keep]
            counts = [counts[i] for i in keep]
        meta, untranslated = [], []
        for g in polities:
            name = ZH.get(g['key'])
            if not name:
                name = g['key']
                untranslated.append(g['key'])
            cx, cy = g['best'][1]
            meta.append({'n': name, 'c': [round(cx, 2), round(cy, 2)]})
        b64 = encode(grid)
        open(os.path.join(root, 'data', 'grid_{}.b64'.format(era)), 'w').write(b64)
        open(os.path.join(root, 'data', 'meta_{}.json'.format(era)),
             'w', encoding='utf-8').write(
                 json.dumps(meta, ensure_ascii=False, separators=(',', ':')))
        top = sorted(range(len(polities)), key=lambda i: -counts[i])[:6]
        cov = covered / modern_land * 100 if modern_land else 0
        print('{} {}年: {} 政体, 陆地格 {}, 原始覆盖 {:.1f}%, 填充 {}, 强制1格 {}'.format(
            zh, year, len(polities), sum(counts), cov, filled, len(forced)))
        print('  最大:', [(meta[i]['n'], counts[i]) for i in top])
        print('  未译名:', untranslated)
        print('  b64 chars:', len(b64))


if __name__ == '__main__':
    main()
