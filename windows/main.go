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
	"os"
	"path/filepath"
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
			Title:  "上帝模式：国家战争模拟",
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
	w.SetHtml(gameHTML)
	w.Run()
}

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
