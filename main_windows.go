//go:build windows

package main

import (
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"time"

	webview2 "github.com/jchv/go-webview2"
)

const appTitle = "법령 찾기 6"

// 예전 판의 창 제목 (v5, v4 까지). 켜져 있으면 닫고 이어서 켠다.
var oldTitles = []string{"법령 찾기 5", "법령 찾기 - 법제처 MCP"}

// window 는 WebView2 창과 윈도우 기능.
type window struct {
	w         webview2.WebView
	hwnd      uintptr
	ignoreSeq uint32 // 이 프로그램이 클립보드에 넣은 것 (다시 찾지 않는다)
	capturing int32
}

func (x *window) Eval(code string) { x.w.Dispatch(func() { x.w.Eval(code) }) }
func (x *window) Front(top bool)   { x.w.Dispatch(func() { bringToFront(x.hwnd, top) }) }
func (x *window) Topmost(on bool)  { setTopmost(x.hwnd, on) }
func (x *window) Open(u string)    { openURL(u) }
func (x *window) Copy(text, html string) error {
	err := writeClipboard(text, html)
	atomic.StoreUint32(&x.ignoreSeq, clipboardSeq())
	return err
}

func appDir() string {
	base := os.Getenv("APPDATA")
	if base == "" {
		base, _ = os.UserConfigDir()
	}
	d := filepath.Join(base, "LawFinder")
	os.MkdirAll(d, 0o755)
	return d
}

func (x *window) onHotkey(a *App) {
	atomic.StoreInt32(&x.capturing, 1)
	text, err := copySelection()
	atomic.StoreUint32(&x.ignoreSeq, clipboardSeq())
	atomic.StoreInt32(&x.capturing, 0)
	if err != nil || strings.TrimSpace(text) == "" {
		a.js("onCaptureEmpty", "먼저 찾을 글을 마우스로 긁은 뒤 "+a.hotkey+" 를 눌러 주세요.")
		x.Front(a.getCfg().Topmost)
		return
	}
	a.runSearch(Input{Raw: text}, true)
}

// 클립보드 감시: 다른 프로그램에서 복사(Ctrl+C)하면 자동 검색.
func (x *window) watchClipboard(a *App) {
	last := clipboardSeq()
	for {
		time.Sleep(350 * time.Millisecond)
		seq := clipboardSeq()
		if seq == last {
			continue
		}
		last = seq
		if atomic.LoadInt32(&x.capturing) == 1 || !a.getCfg().Watch || seq == atomic.LoadUint32(&x.ignoreSeq) {
			continue
		}
		if foregroundWindow() == x.hwnd {
			continue // 이 창 안에서 복사한 것은 무시
		}
		time.Sleep(60 * time.Millisecond)
		text, err := readClipboard()
		if err != nil {
			continue
		}
		q := cleanQuery(text)
		if len([]rune(q)) < 2 || strings.HasPrefix(q, "http") {
			continue
		}
		a.lastMu.Lock()
		same := q == a.lastText
		a.lastMu.Unlock()
		if same {
			continue
		}
		a.runSearch(Input{Raw: text}, true)
	}
}

func main() {
	if !singleInstance(appTitle, oldTitles...) {
		return
	}
	a := newApp(appDir(), "")

	w := webview2.NewWithOptions(webview2.WebViewOptions{
		Debug:     false,
		AutoFocus: true,
		DataPath:  filepath.Join(appDir(), "webview"),
		WindowOptions: webview2.WindowOptions{
			Title:  appTitle,
			Width:  600,
			Height: 860,
			IconId: 1,
			Center: true,
		},
	})
	if w == nil {
		messageBox("법령 찾기", "화면 구성 요소(Microsoft Edge WebView2 런타임)를 찾을 수 없습니다.\n\n"+
			"https://developer.microsoft.com/microsoft-edge/webview2/ 에서 'Evergreen Bootstrapper'를 설치한 뒤 다시 실행해 주세요.")
		openURL("https://developer.microsoft.com/microsoft-edge/webview2/")
		return
	}
	defer w.Destroy()
	x := &window{w: w, hwnd: uintptr(w.Window())}
	a.sh = x
	w.SetSize(420, 500, webview2.HintMin)
	for name, f := range a.bindings() {
		w.Bind(name, f)
	}

	reg := make(chan string, 1)
	startHotkeyLoop(func() { x.onHotkey(a) }, reg)
	select {
	case a.hotkey = <-reg:
	case <-time.After(2 * time.Second):
	}

	w.SetHtml(uiHTML)
	if a.getCfg().Topmost {
		setTopmost(x.hwnd, true)
	}
	go x.watchClipboard(a)
	a.started()

	// 실행할 때 인자로 글을 주면 바로 찾는다 (예: 다른 프로그램에서 호출)
	if len(os.Args) > 1 {
		t := strings.Join(os.Args[1:], " ")
		go func() { time.Sleep(900 * time.Millisecond); a.runSearch(Input{Raw: t}, false) }()
	}
	w.Run()
}
