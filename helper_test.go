package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"

	"lawfinder/lawidx"
)

var (
	testLib  *Library
	testOnce sync.Once
)

func testEngine(url string) *Engine {
	c := NewMCPClient(url)
	testOnce.Do(func() {
		testLib = NewLibrary(c, "")
		testLib.Load()
	})
	// 색인은 함께 쓰고 접속하는 곳만 바꾼다
	l := &Library{c: c, ready: testLib.ready, sts: testLib.sts, tried: map[string]time.Time{}}
	l.names.Store(testLib.names.Load())
	l.ix.Store(testLib.ix.Load())
	return &Engine{c: c, lib: l}
}

type event struct {
	at   time.Duration
	name string
	v    interface{}
}

type outcome struct {
	mu     sync.Mutex
	events []event
	res    Result
	first  time.Duration
	laws   []Law
	cited  []obj
	verify map[string]obj
	more   []obj
	extra  obj
	err    string
	done   bool
}

func (o *outcome) count(name string) (n int) {
	for _, e := range o.events {
		if e.name == name {
			n++
		}
	}
	return
}

func doSearch(e *Engine, in Input) *outcome {
	o := &outcome{verify: map[string]obj{}}
	begin := time.Now()
	e.Search(in, func(ev string, v interface{}) {
		o.mu.Lock()
		defer o.mu.Unlock()
		o.events = append(o.events, event{time.Since(begin), ev, v})
		switch ev {
		case "laws":
			o.laws = v.([]Law)
		case "cited":
			o.cited = v.([]obj)
		case "result":
			o.res = v.(Result)
			if o.first == 0 {
				o.first = time.Since(begin)
			}
		case "verify":
			o.verify[str(v.(obj)["key"])] = v.(obj)
		case "more":
			o.more = v.([]obj)
		case "extra":
			o.extra = v.(obj)
		case "error":
			o.err = v.(string)
		case "done":
			o.done = true
		}
	}, func() bool { return true })
	return o
}

// ───────── 흉내 법제처 ─────────

// fakeLaw 는 색인의 글로 대답하는 가짜 법제처. 시험마다 몇 조문의 대답만 바꿔 끼운다.
type fakeLaw struct {
	ix    *lawidx.Index
	mu    sync.Mutex
	swap  map[string]func([]string) []string // "법|조|의" → 대답할 글
	gone  map[string]bool                    // 없는 조문
	busy  map[string]int                     // 도구 → 몇 번이나 일시 장애로 답할지
	slow  time.Duration                      // 조문을 줄 때 뜸 들이는 시간
	stall time.Duration                      // 법령 이름·본문을 줄 때 뜸 들이는 시간
	laws  []Law                              // 색인 밖의 법령 (이름 찾기에 나온다)
	names []Law                              // 전체 법령 목록 (빈 이름으로 물었을 때)
	pages map[string]string                  // 일련번호 → 본문 화면
	sem   []obj                              // 의미검색 결과
	asked []string                           // 받은 요청
}

var (
	reMark = []*regexp.Regexp{regexp.MustCompile(`^[①-⑳]`), regexp.MustCompile(`^\d+(?:의\d+)?\.`), regexp.MustCompile(`^[가-하]\.`)}
	kinds  = []string{"항", "호", "목"}
)

// nest 는 줄로 된 조문을 get_article 의 모양(항 → 호 → 목)으로 되돌린다.
func nest(head string, ls []string) obj {
	root := obj{"본문": head}
	at := [4]obj{root}
	for _, l := range ls {
		lv := -1
		for i, re := range reMark {
			if re.MatchString(l) {
				lv = i
				break
			}
		}
		if lv < 0 {
			root["본문"] = str(root["본문"]) + " " + l
			continue
		}
		p := lv
		for p > 0 && at[p] == nil {
			p--
		}
		x := obj{"내용": l}
		xs, _ := at[p][kinds[lv]].([]obj)
		at[p][kinds[lv]] = append(xs, x)
		at[lv+1] = x
		for i := lv + 2; i < 4; i++ {
			at[i] = nil
		}
	}
	return root
}

func (f *fakeLaw) answer(name string, a obj) (interface{}, bool) {
	f.mu.Lock()
	defer f.mu.Unlock()
	j, _ := json.Marshal(a)
	f.asked = append(f.asked, name+" "+string(j))
	if f.busy[name] > 0 {
		f.busy[name]--
		return "법제처 API 오류: 응답이 비어 있습니다. 자료가 없다는 뜻이 아닙니다. 잠시 후 다시 시도하세요.", true
	}
	switch name {
	case "get_article":
		law, no, br := str(a["law_name"]), int(a["no"].(float64)), 0
		if b, ok := a["branch"]; ok {
			br, _ = strconv.Atoi(str(b))
		}
		st, i := f.ix.Statute(law)
		if st == nil {
			return obj{"결과": "없음"}, false
		}
		k := fmt.Sprintf("%s|%d|%d", st.Name, no, br)
		d := f.ix.Article(i, no, br)
		if d == nil || f.gone[k] {
			return obj{"결과": "없음"}, false
		}
		ls := d.Art.Lines
		if g := f.swap[k]; g != nil {
			ls = g(append([]string{}, ls...))
		}
		o := nest(fmt.Sprintf("%s(%s)", d.Art.Label(), d.Art.Title), ls)
		o["법령명"], o["조문"], o["제목"], o["시행일자"] = st.Name, d.Art.Label(), d.Art.Title, st.Ef
		return o, false
	case "search_law_name":
		q, out := squash(str(a["query"])), []obj{}
		ls := f.laws
		if q == "" {
			ls = f.names
		}
		for _, x := range ls {
			if strings.Contains(squash(x.Name), q) {
				out = append(out, obj{"법령명": x.Name, "약칭": x.Short, "법령구분": x.Type, "소관부처": x.Ministry, "MST": x.MST, "ef_yd": x.EfYd})
			}
		}
		return obj{"결과": out, "총건수": len(out)}, false
	case "search_situation":
		return obj{"결과": f.sem}, false
	}
	return obj{}, false
}

func (f *fakeLaw) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if strings.HasPrefix(r.URL.Path, "/LSW/lsInfoR.do") {
		f.mu.Lock()
		f.asked = append(f.asked, "본문 "+r.URL.RawQuery)
		h := f.pages[r.FormValue("lsiSeq")]
		f.mu.Unlock()
		if h == "" {
			w.WriteHeader(404)
			return
		}
		w.Write([]byte(h))
		return
	}
	var q struct {
		ID     *int64
		Method string
		Params struct {
			Name      string
			Arguments obj
		}
	}
	json.NewDecoder(r.Body).Decode(&q)
	if q.ID == nil {
		w.WriteHeader(202)
		return
	}
	var res interface{} = obj{}
	if q.Method == "tools/call" {
		if q.Params.Name == "get_article" {
			time.Sleep(f.slow)
		}
		if q.Params.Name == "search_law_name" {
			time.Sleep(f.stall)
		}
		v, bad := f.answer(q.Params.Name, q.Params.Arguments)
		s, ok := v.(string)
		if !ok {
			b, _ := json.Marshal(v)
			s = string(b)
		}
		res = obj{"content": []obj{{"type": "text", "text": s}}, "isError": bad}
	}
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(obj{"jsonrpc": "2.0", "id": *q.ID, "result": res})
}

// fakeEngine 은 가짜 법제처에 붙은 검색기.
func fakeEngine(t *testing.T) (*Engine, *fakeLaw) {
	f := &fakeLaw{swap: map[string]func([]string) []string{}, gone: map[string]bool{}, busy: map[string]int{}, pages: map[string]string{}}
	srv := httptest.NewServer(f)
	t.Cleanup(srv.Close)
	old := lawBase
	lawBase = srv.URL
	t.Cleanup(func() { lawBase = old })
	e := testEngine(srv.URL)
	f.ix = e.lib.Index()
	return e, f
}

var everywhere = Scope{Mode: "all", Sub: true}

// lawHTML 은 법령 본문 화면을 흉내 낸다. arts 는 "제6조(면허어업)\n① …\n② …".
func lawHTML(name string, arts ...string) string {
	var sb strings.Builder
	fmt.Fprintf(&sb, `<input type="hidden" id="lsNm" value="%s">`, name)
	for i, a := range arts {
		ls := strings.Split(a, "\n")
		fmt.Fprintf(&sb, `<div class="lawcon"><p class="pty1_p4"><span class="bl"><label for="Y%d">%s</label></span></p>`, i, ls[0])
		for _, l := range ls[1:] {
			fmt.Fprintf(&sb, `<p class="pty1_de2">%s</p>`, l)
		}
		sb.WriteString("</div>")
	}
	return sb.String()
}
