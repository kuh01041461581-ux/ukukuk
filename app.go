package main

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"runtime/debug"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

//go:embed ui.html
var uiHTML string

// 창과 화면을 뺀 프로그램의 본체. 창(윈도우의 WebView2)은 shell 뒤에 있어서, 시험할 때는 다른 것으로 바꿔 끼운다.

type shell interface {
	Eval(code string)             // 화면에서 자바스크립트를 실행
	Front(topmost bool)           // 창을 앞으로
	Topmost(on bool)              // 항상 위
	Open(url string)              // 기본 브라우저로 열기
	Copy(text, html string) error // 클립보드에 넣기 (다시 찾지 않게 표시까지)
}

type Config struct {
	Watch   bool            `json:"watch"`   // 복사하면 자동 검색
	Topmost bool            `json:"topmost"` // 항상 위
	APIKey  string          `json:"apiKey"`  // 선택: Claude API 키
	Model   string          `json:"model"`
	AutoAI  bool            `json:"autoAI"` // 검색 후 AI 답변 자동 생성
	MCPURL  string          `json:"mcpUrl"`
	Scope   Scope           `json:"scope"`
	Region  string          `json:"region"` // 조례를 함께 찾을 지자체
	Favs    json.RawMessage `json:"favorites,omitempty"`
}

type App struct {
	sh         shell
	dir        string
	mcp        *MCPClient
	lib        *Library
	eng        *Engine
	cfgMu      sync.Mutex
	cfg        Config
	searchID   int64
	lastMu     sync.Mutex
	lastText   string
	lastRows   []ArtView
	lastChecks []CheckView
	hotkey     string
}

// newApp: mcpURL 이 비어 있으면 설정에 적힌 주소(보통은 법제처)를 쓴다.
func newApp(dir, mcpURL string) *App {
	debug.SetGCPercent(50) // 늘 켜 두는 프로그램이라 메모리를 덜 쓰는 쪽으로
	os.MkdirAll(dir, 0o755)
	a := &App{dir: dir}
	a.loadConfig()
	if mcpURL == "" {
		mcpURL = a.cfg.MCPURL
	}
	a.mcp = NewMCPClient(mcpURL)
	a.lib = NewLibrary(a.mcp, filepath.Join(dir, "laws"))
	a.eng = &Engine{c: a.mcp, lib: a.lib}
	go a.lib.Load()       // 색인 풀기 (1~2초)
	go a.mcp.ensureInit() // 법제처에 미리 접속해 둔다
	return a
}

// started 는 창이 준비된 뒤에 부른다. 법령 자료가 다 풀리면 화면에 알리고, 자료를 새로 맞추는 일을 시작한다.
func (a *App) started() {
	go func() {
		defer a.guard()
		a.lib.Index()
		a.js("onLibrary", obj{"busy": false, "ready": true})
		a.keepFresh()
	}()
}

// keepFresh 는 켜 둔 동안 일주일에 한 번 담아 둔 법령을 새로 맞춘다.
func (a *App) keepFresh() {
	for wait := 40 * time.Second; ; wait = 6 * time.Hour {
		time.Sleep(wait)
		if a.lib.Stale(time.Now()) {
			a.refresh(false)
		}
	}
}

func (a *App) refresh(asked bool) {
	a.js("onLibrary", obj{"busy": true, "asked": asked})
	n, err := a.lib.Refresh(func(done, total int) {
		if done%5 == 0 || done == total {
			a.js("onLibrary", obj{"busy": true, "asked": asked, "done": done, "total": total})
		}
	})
	o := obj{"busy": false, "asked": asked, "changed": n}
	if err != nil {
		o["error"] = err.Error()
	}
	a.js("onLibrary", o)
}

func (a *App) cfgPath() string { return filepath.Join(a.dir, "config.json") }

func (a *App) loadConfig() {
	a.cfg = Config{Watch: true, Model: defaultModel, MCPURL: defaultMCPURL, Scope: Scope{Mode: "all", Sub: true}}
	if b, err := os.ReadFile(a.cfgPath()); err == nil {
		json.Unmarshal(b, &a.cfg)
	}
	if a.cfg.Model == "claude-sonnet-5-5" || a.cfg.Model == "" {
		a.cfg.Model = defaultModel // 예전 버전의 기본값
	}
	if a.cfg.MCPURL == "" {
		a.cfg.MCPURL = defaultMCPURL
	}
}

// saveConfig 는 쓰다가 꺼져도 설정이 깨지지 않게 새 파일을 만든 뒤 바꿔 끼운다. cfgMu 를 쥐고 부른다.
func (a *App) saveConfig() {
	b, _ := json.MarshalIndent(a.cfg, "", "  ")
	t := a.cfgPath() + ".tmp"
	if os.WriteFile(t, b, 0o600) == nil {
		os.Rename(t, a.cfgPath())
	}
}

func (a *App) getCfg() Config {
	a.cfgMu.Lock()
	defer a.cfgMu.Unlock()
	return a.cfg
}

// js 는 화면에서 app.<fn>(args...) 를 실행한다.
func (a *App) js(fn string, args ...interface{}) {
	parts := make([]string, len(args))
	for i, v := range args {
		b, err := json.Marshal(v)
		if err != nil {
			b = []byte("null")
		}
		parts[i] = string(b)
	}
	a.sh.Eval("window.app && app." + fn + "(" + strings.Join(parts, ",") + ")")
}

func (a *App) runSearch(in Input, fromCapture bool) {
	q := cleanQuery(in.Raw)
	if q == "" {
		if fromCapture && strings.TrimSpace(in.Raw) != "" {
			a.js("onCaptureEmpty", "표 테두리나 기호만 선택된 것 같아요. 글자가 들어가게 다시 긁어 주세요.")
		}
		return
	}
	id := atomic.AddInt64(&a.searchID, 1)
	cfg := a.getCfg()
	in.Scope, in.Region = cfg.Scope, cfg.Region
	in.Favs = favLaws(cfg.Favs)
	a.lastMu.Lock()
	a.lastText, a.lastRows, a.lastChecks = q, nil, nil
	a.lastMu.Unlock()
	a.js("onSearchStart", id, obj{"q": q, "terms": in.Terms, "drop": in.Drop, "wide": in.Wide, "capture": fromCapture, "scope": cfg.Scope.Label(), "ready": a.lib.Ready()})
	if fromCapture {
		a.sh.Front(cfg.Topmost)
	}
	alive := func() bool { return atomic.LoadInt64(&a.searchID) == id }
	go func() {
		defer a.guard()
		var cited []ArtView
		var mu sync.Mutex
		a.eng.Search(in, func(ev string, v interface{}) {
			if !alive() {
				return
			}
			switch ev {
			case "cited":
				mu.Lock()
				cited = nil
				for _, x := range v.([]obj) {
					if r, ok := x["view"].(ArtView); ok {
						cited = append(cited, r)
					}
				}
				mu.Unlock()
			case "result":
				mu.Lock()
				rows := append(append([]ArtView{}, cited...), v.(Result).rows...)
				mu.Unlock()
				a.lastMu.Lock()
				a.lastRows, a.lastChecks = rows, v.(Result).Checks
				a.lastMu.Unlock()
			case "verify": // 개정된 글로 바뀌었으면 AI 에게도 새 글을 준다
				if o := v.(obj); o["lines"] != nil {
					a.lastMu.Lock()
					for i := range a.lastRows {
						if a.lastRows[i].Key == o["key"] {
							a.lastRows[i].Lines, _ = o["lines"].([]string)
							a.lastRows[i].Ef = str(o["ef"])
						}
					}
					a.lastMu.Unlock()
				}
			}
			a.js("on_"+ev, id, v)
		}, alive)
		if c := a.getCfg(); alive() && c.AutoAI && c.APIKey != "" {
			a.runAI(id)
		}
	}()
}

func favLaws(raw json.RawMessage) []string {
	var f struct {
		Laws []string `json:"laws"`
	}
	json.Unmarshal(raw, &f)
	return f.Laws
}

// guard: 뜻밖의 오류가 나도 창이 닫히지 않게 하고 화면에 알린다.
func (a *App) guard() {
	if r := recover(); r != nil {
		os.WriteFile(filepath.Join(a.dir, "error.log"), []byte(fmt.Sprintf("%s\n%v\n%s", time.Now().Format(time.RFC3339), r, debug.Stack())), 0o600)
		a.js("on_error", atomic.LoadInt64(&a.searchID), "찾다가 문제가 생겼어요. 글을 조금 줄여 다시 찾아 주세요.")
	}
}

func (a *App) prompt() string {
	a.lastMu.Lock()
	defer a.lastMu.Unlock()
	if len(a.lastRows) == 0 {
		return ""
	}
	return buildPrompt(a.lastText, a.lastChecks, a.lastRows)
}

func (a *App) runAI(id int64) {
	p := a.prompt()
	if p == "" {
		a.js("onAIError", "찾기가 끝난 뒤에 눌러 주세요.")
		return
	}
	cfg := a.getCfg()
	if cfg.APIKey == "" {
		a.js("onAIError", "설정에 Claude API 키가 없어요.")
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

// bindings 는 화면의 자바스크립트가 부르는 함수들.
func (a *App) bindings() map[string]interface{} {
	return map[string]interface{}{
		"goSearch": func(text, terms string, drop []string, wide bool) {
			a.runSearch(Input{Raw: text, Terms: terms, Drop: drop, Wide: wide}, false)
		},
		// 카드 안에서 조문·별표를 펼칠 때
		"goDoc": func(key string) {
			go func() {
				defer a.guard()
				a.eng.Doc(key, func(ev string, v interface{}) { a.js("on_"+ev, 0, v) })
			}()
		},
		"goTOC": func(law string) {
			go func() {
				defer a.guard()
				r, err := a.eng.TOC(law)
				if err != nil {
					a.js("onTOC", law, nil, err.Error())
					return
				}
				a.js("onTOC", law, r, "")
			}()
		},
		"goRefresh":    func() { go func() { defer a.guard(); a.refresh(true) }() },
		"goLawSuggest": func(q string) { go func() { a.js("onLawSuggest", q, a.eng.Suggest(q)) }() },
		"goAI":         func() { a.runAI(atomic.LoadInt64(&a.searchID)) },
		"goOpen": func(u string) {
			if strings.HasPrefix(u, "https://") || strings.HasPrefix(u, "http://") {
				a.sh.Open(u)
			}
		},
		"goCopy": func(text, html string) error { return a.sh.Copy(text, html) },
		"goPromptCopy": func() (bool, error) {
			p := a.prompt()
			if p == "" {
				return false, nil
			}
			if err := a.sh.Copy(p, ""); err != nil {
				return false, err
			}
			a.sh.Open("https://claude.ai/new")
			return true, nil
		},
		"goGetConfig": func() map[string]interface{} {
			c := a.getCfg()
			n := 0
			if a.lib.Ready() {
				n = len(a.lib.Index().Stats)
			}
			return map[string]interface{}{
				"watch": c.Watch, "topmost": c.Topmost, "hasKey": c.APIKey != "",
				"model": c.Model, "autoAI": c.AutoAI, "hotkey": a.hotkey, "region": c.Region,
				"scope": c.Scope, "favorites": c.Favs, "asof": a.lib.Asof(), "laws": n,
			}
		},
		"goSetConfig": func(patch map[string]interface{}) {
			a.cfgMu.Lock()
			defer a.cfgMu.Unlock()
			if v, ok := patch["watch"].(bool); ok {
				a.cfg.Watch = v
			}
			if v, ok := patch["topmost"].(bool); ok {
				a.cfg.Topmost = v
				a.sh.Topmost(v)
			}
			if v, ok := patch["region"].(string); ok {
				a.cfg.Region = truncate(strings.TrimSpace(v), 20)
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
		},
		"goSetScope": func(sc Scope) {
			a.cfgMu.Lock()
			defer a.cfgMu.Unlock()
			if sc.Mode == "" {
				sc.Mode = "all"
			}
			a.cfg.Scope = sc
			a.saveConfig()
		},
		"goSaveFavs": func(f json.RawMessage) {
			a.cfgMu.Lock()
			defer a.cfgMu.Unlock()
			a.cfg.Favs = f
			a.saveConfig()
		},
	}
}
