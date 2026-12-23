//go:build windows

package main

import (
	_ "embed"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	webview2 "github.com/jchv/go-webview2"
)

//go:embed ui.html
var uiHTML string

const appTitle = "법령 찾기 - 법제처 MCP"

type Config struct {
	Watch   bool            `json:"watch"`   // 복사하면 자동 검색
	Topmost bool            `json:"topmost"` // 항상 위
	APIKey  string          `json:"apiKey"`  // 선택: Claude API 키
	Model   string          `json:"model"`
	AutoAI  bool            `json:"autoAI"` // 검색 후 AI 답변 자동 생성
	MCPURL  string          `json:"mcpUrl"`
	Scope   Scope           `json:"scope"`
	Limit   int             `json:"limit"`   // 핵심 조문 개수
	Grouped bool            `json:"grouped"` // 법령별로 묶어 보기
	Favs    json.RawMessage `json:"favorites,omitempty"`
}

type App struct {
	w         webview2.WebView
	hwnd      uintptr
	mcp       *MCPClient
	cfgMu     sync.Mutex
	cfg       Config
	cfgPath   string
	searchID  int64
	lastMu    sync.Mutex
	lastText  string
	lastRows  []obj
	hotkey    string
	ignoreSeq uint32
	capturing int32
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

func (a *App) loadConfig() {
	a.cfg = Config{Watch: true, Model: defaultModel, MCPURL: defaultMCPURL, Scope: Scope{Mode: "all", Sub: true}, Limit: 8, Grouped: true}
	if b, err := os.ReadFile(a.cfgPath); err == nil {
		json.Unmarshal(b, &a.cfg)
	}
	if a.cfg.Model == "claude-sonnet-5-5" {
		a.cfg.Model = defaultModel // 예전 버전의 기본값
	}
	if a.cfg.MCPURL == "" {
		a.cfg.MCPURL = defaultMCPURL
	}
}

func (a *App) saveConfig() {
	b, _ := json.MarshalIndent(a.cfg, "", "  ")
	os.WriteFile(a.cfgPath, b, 0o600)
}

func (a *App) getCfg() Config {
	a.cfgMu.Lock()
	defer a.cfgMu.Unlock()
	return a.cfg
}

// js 는 UI 스레드에서 app.<fn>(args...) 를 실행한다.
func (a *App) js(fn string, args ...interface{}) {
	parts := make([]string, len(args))
	for i, v := range args {
		b, _ := json.Marshal(v)
		parts[i] = string(b)
	}
	code := "window.app && app." + fn + "(" + strings.Join(parts, ",") + ")"
	a.w.Dispatch(func() { a.w.Eval(code) })
}

func (a *App) runSearch(text, terms string, fromCapture, wide bool) {
	q := cleanQuery(text)
	if q == "" {
		if fromCapture && strings.TrimSpace(text) != "" {
			a.js("onCaptureEmpty", "표 테두리나 기호만 선택된 것 같아요. 글자가 들어가게 다시 긁어 주세요.")
		}
		return
	}
	id := atomic.AddInt64(&a.searchID, 1)
	cfg := a.getCfg()
	a.lastMu.Lock()
	a.lastText, a.lastRows = q, nil
	a.lastMu.Unlock()
	a.js("onSearchStart", q, terms, fromCapture, cfg.Scope.Label())
	if fromCapture {
		a.w.Dispatch(func() { bringToFront(a.hwnd, cfg.Topmost) })
	}
	alive := func() bool { return atomic.LoadInt64(&a.searchID) == id }
	go func() {
		var cited, core []obj
		a.mcp.Search(Input{Raw: text, Terms: terms, Scope: cfg.Scope, Limit: cfg.Limit, Wide: wide}, func(ev string, v interface{}) {
			switch ev {
			case "cited":
				for _, x := range v.([]obj) {
					if r, ok := x["row"].(obj); ok {
						cited = append(cited, r)
					}
				}
			case "result":
				if m, ok := v.(obj); ok {
					core, _ = m["결과"].([]obj)
				}
			case "answer":
				rows := append(append([]obj{}, cited...), core...)
				a.lastMu.Lock()
				if alive() {
					a.lastRows = rows
				}
				a.lastMu.Unlock()
			}
			a.js("on_"+ev, v)
		}, alive)
		if c := a.getCfg(); alive() && c.AutoAI && c.APIKey != "" {
			a.runAI(id)
		}
	}()
}

func (a *App) prompt() string {
	a.lastMu.Lock()
	defer a.lastMu.Unlock()
	if len(a.lastRows) == 0 {
		return ""
	}
	return buildPrompt(a.lastText, a.lastRows)
}

func (a *App) runAI(id int64) {
	p := a.prompt()
	if p == "" {
		a.js("onAIError", "검색이 끝난 뒤에 눌러 주세요.")
		return
	}
	cfg := a.getCfg()
	if cfg.APIKey == "" {
		a.js("onAIError", "설정에 Claude API 키가 없습니다.")
		return
	}
	a.js("onAIStart")
	go func() {
		ans, err := askClaude(cfg.APIKey, cfg.Model, p)
		if atomic.LoadInt64(&a.searchID) != id {
			return
		}
		if err != nil {
			a.js("onAIError", err.Error())
			return
		}
		a.js("onAIResult", ans)
	}()
}

func (a *App) onHotkey() {
	atomic.StoreInt32(&a.capturing, 1)
	text, err := copySelection()
	a.ignoreSeq = clipboardSeq()
	atomic.StoreInt32(&a.capturing, 0)
	if err != nil || strings.TrimSpace(text) == "" {
		a.js("onCaptureEmpty", "먼저 찾고 싶은 글을 마우스로 긁은(선택한) 뒤 "+a.hotkey+" 를 눌러 주세요.")
		a.w.Dispatch(func() { bringToFront(a.hwnd, a.getCfg().Topmost) })
		return
	}
	a.runSearch(text, "", true, false)
}

// 클립보드 감시: 다른 프로그램에서 복사(Ctrl+C)하면 자동 검색.
func (a *App) watchClipboard() {
	last := clipboardSeq()
	for {
		time.Sleep(350 * time.Millisecond)
		seq := clipboardSeq()
		if seq == last {
			continue
		}
		last = seq
		if atomic.LoadInt32(&a.capturing) == 1 || !a.getCfg().Watch || seq == a.ignoreSeq {
			continue
		}
		if foregroundWindow() == a.hwnd {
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
		a.runSearch(text, "", true, false)
	}
}

func main() {
	if !singleInstance(appTitle) {
		return
	}
	a := &App{cfgPath: filepath.Join(appDir(), "config.json")}
	a.loadConfig()
	a.mcp = NewMCPClient(a.cfg.MCPURL)

	w := webview2.NewWithOptions(webview2.WebViewOptions{
		Debug:     false,
		AutoFocus: true,
		DataPath:  filepath.Join(appDir(), "webview"),
		WindowOptions: webview2.WindowOptions{
			Title:  appTitle,
			Width:  560,
			Height: 820,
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
	a.w = w
	a.hwnd = uintptr(w.Window())
	w.SetSize(420, 500, webview2.HintMin)

	w.Bind("goSearch", func(text, terms string, wide bool) { a.runSearch(text, terms, false, wide) })
	w.Bind("goArticle", func(key, mst, efyd, lawID, lawName string, no int, branch string) {
		go func() {
			args := map[string]interface{}{"no": no}
			if mst != "" {
				args["mst"] = mst
				if efyd != "" {
					args["ef_yd"] = efyd
				}
			} else if lawID != "" {
				args["law_id"] = lawID
			} else {
				args["law_name"] = lawName
			}
			if branch != "" && branch != "0" {
				args["branch"] = branch
			}
			res, err := a.mcp.CallTool("get_article", args)
			if err != nil {
				a.js("onArticleError", key, err.Error())
				return
			}
			a.js("onArticle", key, res)
		}()
	})
	w.Bind("goAI", func() { a.runAI(atomic.LoadInt64(&a.searchID)) })
	w.Bind("goOpen", func(u string) {
		if strings.HasPrefix(u, "https://") || strings.HasPrefix(u, "http://") {
			openURL(u)
		}
	})
	w.Bind("goGetConfig", func() map[string]interface{} {
		c := a.getCfg()
		return map[string]interface{}{
			"watch": c.Watch, "topmost": c.Topmost, "hasKey": c.APIKey != "",
			"model": c.Model, "autoAI": c.AutoAI, "hotkey": a.hotkey, "mcpUrl": c.MCPURL,
			"scope": c.Scope, "favorites": c.Favs, "limit": c.Limit, "grouped": c.Grouped,
		}
	})
	w.Bind("goSetConfig", func(patch map[string]interface{}) {
		a.cfgMu.Lock()
		if v, ok := patch["watch"].(bool); ok {
			a.cfg.Watch = v
		}
		if v, ok := patch["topmost"].(bool); ok {
			a.cfg.Topmost = v
			setTopmost(a.hwnd, v)
		}
		if v, ok := patch["limit"].(float64); ok {
			a.cfg.Limit = int(v)
		}
		if v, ok := patch["grouped"].(bool); ok {
			a.cfg.Grouped = v
		}
		if v, ok := patch["autoAI"].(bool); ok {
			a.cfg.AutoAI = v
		}
		if v, ok := patch["model"].(string); ok && strings.TrimSpace(v) != "" {
			a.cfg.Model = strings.TrimSpace(v)
		}
		if v, ok := patch["apiKey"].(string); ok {
			a.cfg.APIKey = strings.TrimSpace(v)
		}
		a.saveConfig()
		a.cfgMu.Unlock()
	})
	w.Bind("goLinked", func(key, law string, no int, branch string) {
		go func() {
			r, err := a.mcp.Linked(law, no, branch)
			if err != nil {
				a.js("onLinked", key, nil, err.Error())
				return
			}
			a.js("onLinked", key, r, "")
		}()
	})
	w.Bind("goTOC", func(law string, offset int) {
		go func() {
			r, err := a.mcp.TOC(law, offset)
			if err != nil {
				a.js("onTOC", law, offset, nil, err.Error())
				return
			}
			a.js("onTOC", law, offset, r, "")
		}()
	})
	w.Bind("goPromptCopy", func() (bool, error) {
		p := a.prompt()
		if p == "" {
			return false, nil
		}
		err := writeClipboard(p, "")
		a.ignoreSeq = clipboardSeq()
		if err == nil {
			openURL("https://claude.ai/new")
		}
		return err == nil, err
	})
	w.Bind("goSetScope", func(sc Scope) {
		a.cfgMu.Lock()
		if sc.Mode == "" {
			sc.Mode = "all"
		}
		a.cfg.Scope = sc
		a.saveConfig()
		a.cfgMu.Unlock()
	})
	w.Bind("goSaveFavs", func(f json.RawMessage) {
		a.cfgMu.Lock()
		a.cfg.Favs = f
		a.saveConfig()
		a.cfgMu.Unlock()
	})
	w.Bind("goLawSuggest", func(q string) {
		go func() {
			res, err := a.mcp.CallTool("search_law_name", map[string]interface{}{"query": q, "display": 15})
			if err != nil {
				a.js("onLawSuggest", q, "", err.Error())
				return
			}
			a.js("onLawSuggest", q, res, "")
		}()
	})
	w.Bind("goCopy", func(text, html string) error {
		err := writeClipboard(text, html)
		a.ignoreSeq = clipboardSeq()
		return err
	})
	w.Bind("goIgnoreNextCopy", func() { a.ignoreSeq = clipboardSeq() + 1 })

	reg := make(chan string, 1)
	startHotkeyLoop(a.onHotkey, reg)
	select {
	case a.hotkey = <-reg:
	case <-time.After(2 * time.Second):
	}

	w.SetHtml(uiHTML)
	if a.cfg.Topmost {
		setTopmost(a.hwnd, true)
	}
	go a.watchClipboard()

	// 실행할 때 인자로 텍스트를 주면 바로 검색 (예: 다른 프로그램에서 호출)
	if len(os.Args) > 1 {
		t := strings.Join(os.Args[1:], " ")
		go func() { time.Sleep(900 * time.Millisecond); a.runSearch(t, "", false, false) }()
	}
	w.Run()
}
