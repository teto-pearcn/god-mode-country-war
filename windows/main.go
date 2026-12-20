// 上帝模式：国家战争模拟 — Windows 版
//
// 把仓库根目录的 game.html（与安卓版完全相同的游戏代码，液态玻璃 UI）
// 嵌入 EXE，用系统自带的 WebView2（Chromium 内核）渲染，效果与 APK 一致。
//
// 构建前需要把 ../game.html 复制到本目录（go:embed 不能引用父目录文件）：
//
//	Copy-Item ../game.html game.html   # PowerShell
//	cp ../game.html game.html          # bash
//
// windows/game.html 是构建时副本，已在 .gitignore 中忽略，不要提交，
// 避免与根目录 game.html 不一致。GitHub Actions 工作流会自动完成复制。
package main

import (
	_ "embed"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"unsafe"

	"github.com/jchv/go-webview2"
	"golang.org/x/sys/windows"
)

//go:embed game.html
var gameHTML string

func main() {
	// WebView2 用户数据目录放 LocalAppData，避免在 EXE 所在目录写文件
	// （放在 Program Files 等只读位置时也不会出问题）。
	dataPath := ""
	if cacheDir, err := os.UserCacheDir(); err == nil {
		dataPath = filepath.Join(cacheDir, "GodModeCountryWar", "WebView2")
	}

	w := webview2.NewWithOptions(webview2.WebViewOptions{
		Debug:    false,
		DataPath: dataPath,
		WindowOptions: webview2.WindowOptions{
			Title:  "上帝模式：国家战争模拟 3.0",
			Width:  1280,
			Height: 800,
			Center: true,
		},
	})
	if w == nil {
		// 多半是系统没有 WebView2 运行时（Windows 11 自带，
		// 大多数 Windows 10 也已预装）。无控制台窗口，用对话框提示。
		messageBox("上帝模式：国家战争模拟",
			"无法启动：系统缺少 Microsoft Edge WebView2 运行时。\n"+
				"请到微软官网下载安装 Evergreen 版 WebView2 Runtime 后再试。")
		os.Exit(1)
	}
	defer w.Destroy()

	w.SetSize(800, 500, webview2.HintMin) // 最小窗口尺寸，仍可自由缩放/最大化
	// 2.5 debug1：修复鼠标滚轮无法缩放地图。game.html 本身没有 wheel
	// 处理器（只有双指缩放和 +/- 按钮，安卓端用不上滚轮），所以在
	// EXE 宿主侧注入脚本补上，不改动与 APK 共用的 game.html。
	w.Init(wheelZoomScript)
	// 3.0 存档桥：JS 通过 window.exeSaveGet/Set/Remove（Promise）读写
	// AppData 下的存档文件，重启不丢。
	_ = w.Bind("exeSaveGet", exeSaveGet)
	_ = w.Bind("exeSaveSet", exeSaveSet)
	_ = w.Bind("exeSaveRemove", exeSaveRemove)
	w.SetHtml(gameHTML)
	w.Run()
}

// saveDir 返回存档目录：优先 %APPDATA%\GodModeCountryWar\saves，
// 其次 LocalAppData，最后 EXE 所在目录。
func saveDir() string {
	for _, base := range []func() (string, error){os.UserConfigDir, os.UserCacheDir} {
		if dir, err := base(); err == nil && dir != "" {
			return filepath.Join(dir, "GodModeCountryWar", "saves")
		}
	}
	if exe, err := os.Executable(); err == nil {
		return filepath.Join(filepath.Dir(exe), "saves")
	}
	return "saves"
}

func savePath(key string) (string, error) {
	// 只允许简单键名，防路径穿越
	if key == "" || strings.ContainsAny(key, `/\:*?"<>|.`) {
		return "", errors.New("bad save key")
	}
	return filepath.Join(saveDir(), key+".json"), nil
}

func exeSaveGet(key string) (string, error) {
	path, err := savePath(key)
	if err != nil {
		return "", err
	}
	data, err := os.ReadFile(path)
	if err != nil {
		return "", nil // 无存档返回空串，JS 侧按空槽处理
	}
	return string(data), nil
}

func exeSaveSet(key, value string) (bool, error) {
	path, err := savePath(key)
	if err != nil {
		return false, err
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return false, err
	}
	if err := os.WriteFile(path, []byte(value), 0o644); err != nil {
		return false, err
	}
	return true, nil
}

func exeSaveRemove(key string) (bool, error) {
	path, err := savePath(key)
	if err != nil {
		return false, err
	}
	_ = os.Remove(path)
	return true, nil
}

// wheelZoomScript 给地图画布加上鼠标滚轮缩放（以光标位置为中心）。
// 脚本在文档创建时注入，事件触发时游戏的全局变量 view/unproj/
// clampView/draw 已就绪。只响应画布上的滚轮，排行榜/日志等面板
// 区域的滚轮滚动不受影响；capture + preventDefault 同时挡住
// WebView2 自带的 Ctrl+滚轮页面缩放（触控板双指捏合在 Chromium
// 里也是 Ctrl+wheel 事件，正好一并支持）。
const wheelZoomScript = `
(function () {
  if (window.__wheelZoomInstalled) return;
  window.__wheelZoomInstalled = true;
  window.addEventListener("wheel", function (ev) {
    var t = ev.target;
    if (!t || t.id !== "map") return;
    if (typeof view === "undefined" || typeof unproj !== "function" ||
        typeof clampView !== "function" || typeof draw !== "function") return;
    ev.preventDefault();
    var dy = ev.deltaY;
    if (ev.deltaMode === 1) dy *= 33;        // 按行滚动的鼠标
    else if (ev.deltaMode === 2) dy *= 400;  // 按页滚动
    if (!dy) return;
    var factor = Math.exp(-dy * 0.0015);     // 上滚放大，下滚缩小
    factor = Math.max(0.5, Math.min(2, factor));
    var rect = t.getBoundingClientRect();
    var x = ev.clientX - rect.left, y = ev.clientY - rect.top;
    var before = unproj(x, y);
    view.scale *= factor;
    clampView();
    var after = unproj(x, y);
    view.cx += before[0] - after[0];
    view.cy += before[1] - after[1];
    clampView();
    draw();
  }, { passive: false, capture: true });
})();
`

// messageBox 弹出一个 Windows 原生消息框（无控制台窗口时的错误提示）。
func messageBox(title, text string) {
	user32 := windows.NewLazySystemDLL("user32.dll")
	proc := user32.NewProc("MessageBoxW")
	titlePtr, _ := windows.UTF16PtrFromString(title)
	textPtr, _ := windows.UTF16PtrFromString(text)
	const mbIconError = 0x00000010
	proc.Call(0,
		uintptr(unsafe.Pointer(textPtr)),
		uintptr(unsafe.Pointer(titlePtr)),
		uintptr(mbIconError))
}
