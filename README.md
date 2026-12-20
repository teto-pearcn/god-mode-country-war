# 上帝模式：国家战争模拟

一款纯 AI 国家战争模拟游戏，运行在真实世界地图上。你不控制任何国家，只当上帝：看着 178 个国家自己宣战、扩张、停战、灭亡，想干预时点选任意两个国家，就能让他们开战或强制停战，还能增援、降下异象。

当前版本：**2.5**

## 玩法

- **真实世界地图**：178 个国家（真实国界，全部中文国名），地图光栅化为 900×360 个小格子。
- **历史地图**：顶部可切换年代——现代 / 1871 年 / 1914 年 / 1945 年。历史边界数据来自开源项目 [aourednik/historical-basemaps](https://github.com/aourednik/historical-basemaps)，该数据集没有 1850 / 1910 年的图，最接近的是 1871 / 1914 年，故按实际年份标注；1945 年为原图。1871 年有清朝、俄罗斯帝国、奥斯曼帝国、英属印度等 132 个政体，1914 年 91 个，1945 年 103 个（苏联、中华民国、英属印度、占领区合并后的德国等）。殖民地归宗主国所有（英属印度单独成国），无主土地按最近政体填充。
- **纯 AI 模拟**：所有国家自动宣战、交战、停战、灭亡，直到统一世界。带中文事件日志（宣战/停战/登陆/灭亡/统一世界）、年份和剩余国家数。
- **逐格攻占**：战争不是整国一下变色，而是边境一格一格往对方领土蚕食；没有陆地接壤的国家会从海上登陆、沿海岸向内扩张。
- **上帝控制**：点地图选中国家，选两个国家可「让他们开战 / 强制停战」；「增援 / 降下异象」改变国力、影响蚕食速度；速度可调（暂停/1x/2x/4x），可重新开始。
- **排行榜**：按领地、金钱、存在时间三个页签排序。每个国家有国库，按领地收税、打仗花军费、灭国抢对方一半国库；灭亡国家标注存在了多少年。
- **国名标签**：大国的每一块分散领地（殖民地）都写上国名，任何缩放级别都显示；小国家的国名在全图视图下隐藏，放大地图后才出现。
- **液态玻璃 UI**：苹果 iOS 26 风格的 Liquid Glass 界面——半透明玻璃面板浮在地图上，边缘高光、背景模糊；系统自带字体。
- 地图支持双指缩放、拖动平移；完全离线，不需要联网，不需要任何权限。

直接用浏览器打开 `game.html` 也能玩（手机浏览器同样可以）。

## Windows 版下载

到本仓库的 [Releases](../../releases) 页面下载 `god-mode-country-war.exe`，双击运行即可，无需安装。Windows 版与安卓版是同一份游戏代码（液态玻璃 UI 完全一致），用系统自带的 WebView2（Chromium 内核）渲染。需要 Microsoft Edge WebView2 运行时：Windows 11 自带，大多数 Windows 10 也已预装；没有的话到微软官网下载 Evergreen 版安装。

每次推送到 `main` 分支，GitHub Actions 会自动在 Windows 上构建 EXE 并发布/更新对应版本的 Release（版本号取自根目录 `VERSION` 文件），不用手动打包。

## 目录结构

```
game.html               最终可玩的游戏（单文件，地图数据已内嵌）
game_template.html      游戏模板（__GRID__ / __META__ 为地图数据占位符）
data/countries.geo.json 世界各国边界源数据
tools/process.py        geo.json -> countries.json（中文国名、质心、邻国等）
tools/rasterize.py      countries.json -> grid.b64 + meta.json（900×360 格子地图）
tools/process_historical.py 历史边界（1871/1914/1945）-> grid_<年>.b64 + meta_<年>.json
tools/generate_game.py  把地图数据填入模板，生成 game.html
tools/make_icon.py      生成应用图标 PNG（纯标准库）
android/                Android 应用源码（AndroidManifest.xml + MainActivity.java）
build.sh                手工工具链打包 APK（不用 Gradle）
windows/                Windows 版源码（Go + WebView2，嵌入 game.html）
VERSION                 当前版本号（Release 标签与说明取自此文件）
.github/workflows/      推送到 main 时自动构建 EXE 并发布 Release
```

重新生成游戏（改了地图数据或模板后，在仓库根目录运行）：

```bash
python3 tools/process.py
python3 tools/rasterize.py
python3 tools/process_historical.py
python3 tools/generate_game.py
```

## 打包 APK

前置条件：JDK 17、Android SDK（platform android-34、build-tools 34.x）、python3。

```bash
export JAVA_HOME=/path/to/jdk17
export ANDROID_HOME=/path/to/android-sdk
./build.sh
```

脚本用 aapt2 + javac + d8 + zipalign + apksigner 手工打包，产物为 `godmode.apk`。
签名密钥库默认用 `./debug.keystore`（不存在时自动生成 Android 标准 debug 密钥），
可用环境变量 `KEYSTORE` / `KEYSTORE_PASS` 指定自己的密钥。**密钥文件切勿提交到仓库。**

应用包名 `com.tetopear.godmode`，minSdk 24（Android 7.0+），targetSdk 34。

## 版本规则

每次改版，版本号 **+0.3**；但如果加 0.3 会跳过整数（如 2.0、3.0），就先落在整数上，不跳过去，然后继续 +0.3。

例：1.2 → 1.5 → 1.8 → **2.0** → 2.3 → 2.6 → 2.9 → **3.0** → 3.3 …
（2.5 版由作者直接指定版本号，之后继续按此规则：2.5 → 2.8 → **3.0** → 3.3 …）

## 版本历史

- **2.5 debug1（仅 Windows EXE）** — 修复 EXE 里鼠标滚轮无法缩放地图的问题：游戏本体没有滚轮处理器（只有双指缩放和 +/- 按钮），EXE 宿主注入脚本补上以光标为中心的滚轮缩放（触控板捏合也可缩放，排行榜/日志面板的滚动不受影响）。安卓 APK 不受影响，未更新，仍为 2.5。
- **2.5** — 新增历史地图：顶部年代切换（现代 / 1871 年 / 1914 年 / 1945 年），切换即按该年代国界重新开局，全部玩法（上帝控制、排行榜、殖民地标签、液态玻璃 UI）在每张地图上都可用。历史边界数据来自 aourednik/historical-basemaps（无 1850/1910 图，最接近的 1871/1914 年如实标注，1945 年为原图）。安卓 APK 与 Windows EXE 同步更新到 2.5。
- **2.0** — 国名标签改版：大国的每一块分散领地（殖民地、岛屿等）都单独写上国名，任何缩放级别都不隐藏；小国家的国名在全图视图下隐藏，放大地图后才显示，全图不再挤满小字。安卓 APK 与 Windows EXE 同步更新到 2.0。
- **1.8** — 全局液态玻璃 UI（苹果 Liquid Glass 风格）+ 系统自带字体；修复国名标签漂移等一批 bug（战争前线残影、异象使国力变负、双指缩放后拖不动地图、排行榜数据不刷新等）。同版本新增 Windows EXE 版（见 Releases）。
- **1.5** — 新增排行榜（领地 / 金钱 / 存在时间）与金钱系统；所有国家名字一直显示。
- **1.2** — 逐格攻占：地图切成小格子，战争一格一格蚕食，不再整国变色（首个公开版本；更早的内部版为整国占领）。
