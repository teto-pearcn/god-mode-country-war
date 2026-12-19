#!/usr/bin/env python3
"""把地图数据填入模板，生成最终可玩的 game.html。

前置步骤（在仓库根目录运行）：
    python3 tools/process.py     # data/countries.geo.json -> data/countries.json
    python3 tools/rasterize.py   # data/countries.json -> data/grid.b64 + data/meta.json
    python3 tools/generate_game.py
"""
import pathlib

root = pathlib.Path(__file__).resolve().parent.parent
template = (root / 'game_template.html').read_text(encoding='utf-8')
grid = (root / 'data' / 'grid.b64').read_text(encoding='utf-8').strip()
meta = (root / 'data' / 'meta.json').read_text(encoding='utf-8').strip()

html = template.replace('__GRID__', grid).replace('__META__', meta)
assert '__GRID__' not in html and '__META__' not in html, '模板占位符未填完'
(root / 'game.html').write_text(html, encoding='utf-8')
print('game.html 已生成:', len(html.encode('utf-8')), '字节')
