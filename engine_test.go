package main

import (
	"encoding/json"
	"fmt"
	"os"
	"reflect"
	"regexp"
	"strings"
	"testing"
	"time"

	"lawfinder/lawidx"
)

const (
	heritageLaw = "문화유산의 보존 및 활용에 관한 법률"
	permitKey   = heritageLaw + "|35|0" // 현상변경 등 허가사항
)

func firstHub(o *outcome) string {
	if len(o.res.Groups) == 0 {
		return ""
	}
	return o.res.Groups[0].Hub.Key
}

func briefOf(o *outcome, label string) (BriefRow, bool) {
	for _, b := range o.res.Brief {
		if b.Label == label {
			return b, true
		}
	}
	return BriefRow{}, false
}

// keyFor 는 "문화유산법 시행령 21의2", "공무원 여비 규정 별표2" 를 조문 key 로 바꾼다.
func keyFor(ix *lawidx.Index, s string) string {
	s = strings.TrimSpace(s)
	i := strings.LastIndex(s, " ")
	if i < 0 {
		return s
	}
	st, _ := ix.Statute(s[:i])
	if st == nil {
		return s
	}
	if n, ok := strings.CutPrefix(s[i+1:], "별표"); ok {
		return st.Name + "|별표|" + n
	}
	no, br, ok := strings.Cut(s[i+1:], "의")
	if !ok {
		br = "0"
	}
	return st.Name + "|" + no + "|" + br
}

// 낱말 하나로 넓게 찾지 않고, 무엇을 묻는지 알아듣고 그 조문을 먼저 보이는지
func TestUnderstandsTopic(t *testing.T) {
	e, f := fakeEngine(t)
	b, err := os.ReadFile("testdata/questions.tsv")
	if err != nil {
		t.Fatal(err)
	}
	n, hit := 0, 0
	for _, l := range strings.Split(strings.TrimSpace(string(b)), "\n") {
		q, want, ok := strings.Cut(l, "\t")
		if !ok || strings.HasPrefix(l, "#") {
			continue
		}
		n++
		o := doSearch(e, Input{Raw: strings.ReplaceAll(q, "\\n", "\n"), Scope: everywhere})
		// 화면 맨 앞에 보이는 조문: 글에 적힌 조문, 첫 묶음의 조문과 바로 펴지는 하위 조문
		var top []string
		for _, c := range o.cited {
			top = append(top, str(c["key"]))
		}
		if len(top) == 0 && len(o.res.Groups) > 0 {
			g := o.res.Groups[0]
			top = append(top, g.Hub.Key)
			if len(g.Kids) > 0 && g.Open > 0 {
				top = append(top, g.Kids[0].Key)
			}
		}
		found := false
		for _, w := range strings.Split(want, ";") {
			found = found || contains(top, keyFor(f.ix, w))
		}
		if found {
			hit++
		} else {
			t.Logf("%s → %v (바른 답 %s)", q, top, want)
		}
	}
	t.Logf("첫 결과가 맞은 질문 %d/%d", hit, n)
	if n < 30 || hit*100 < n*93 {
		t.Errorf("첫 결과가 맞은 질문이 적다: %d/%d", hit, n)
	}
}

// 한글 문서의 표를 긁었을 때: 테두리는 버리고 글만 찾는다
func TestTableCharacters(t *testing.T) {
	e, f := fakeEngine(t)
	raw := "┌────────┬────────┐\n│ 국가유산 │ 현상변경 │\n├────────┼────────┤\n│ 허가 신청 │ ○ │\n└────────┴────────┘"
	o := doSearch(e, Input{Raw: raw, Scope: everywhere})
	if firstHub(o) != permitKey {
		t.Errorf("첫 결과 %s", firstHub(o))
	}
	for _, a := range f.asked {
		if strings.ContainsAny(a, "┌│┘└┐─├┼") {
			t.Errorf("표 문자가 밖으로 나갔다: %s", a)
		}
	}
	if o := doSearch(e, Input{Raw: "┌──┐\n│  │\n└──┘", Scope: everywhere}); o.err == "" {
		t.Error("테두리만 있는 글에는 안내가 나와야 한다")
	}
}

// 글에 조문이 적혀 있으면 그 조문을 먼저 펴고, 벌칙은 적힌 항에 맞춘다
func TestCitedArticle(t *testing.T) {
	e, _ := fakeEngine(t)
	o := doSearch(e, Input{Raw: "문화유산법 제35조제1항을 위반하여 허가 없이 공사를 한 경우", Scope: everywhere})
	if len(o.cited) != 1 || str(o.cited[0]["key"]) != permitKey {
		t.Fatalf("글에 적힌 조문 %v", o.cited)
	}
	b, ok := briefOf(o, "어기면")
	if !ok || !strings.Contains(b.Text, "5년 이하의 징역") || !strings.HasPrefix(b.Key, heritageLaw+"|99|") {
		t.Errorf("벌칙 요점 %+v", b)
	}
	for _, g := range o.res.Groups {
		if g.Hub.Key == permitKey {
			t.Error("글에 적힌 조문이 결과에 또 나왔다")
		}
	}
}

func TestOnlyLawName(t *testing.T) {
	e, _ := fakeEngine(t)
	o := doSearch(e, Input{Raw: "「문화유산의 보존 및 활용에 관한 법률」", Scope: everywhere})
	if o.res.TOC != heritageLaw || len(o.laws) != 1 || !o.done {
		t.Errorf("법령 이름만 적으면 목차를 연다: %+v", o.res)
	}
}

// 보여주는 조문을 법제처의 지금 글과 맞춰 본 결과
func TestLiveCheck(t *testing.T) {
	q := Input{Raw: "국가유산 현상변경 허가", Scope: everywhere}
	for _, c := range []struct {
		name, state string
		lines       bool
		swap        func([]string) []string
	}{
		{"같은 글", "ok", false, func(l []string) []string { return l }},
		{"가운뎃점 모양만 다른 글", "ok", false, func(l []string) []string {
			for i := range l {
				l[i] = strings.ReplaceAll(l[i], "ㆍ", "·")
			}
			return l
		}},
		{"띄어쓰기와 따옴표만 다른 글", "ok", false, func(l []string) []string {
			for i := range l {
				l[i] = strings.NewReplacer(" ", "", "“", "\"", "”", "\"").Replace(l[i])
			}
			return l
		}},
		{"조문 안의 표가 더 든 글", "ok", true, func(l []string) []string {
			l[2] += "\n┌───┬───┐\n│구분│기간│\n│허가│30일│\n└───┴───┘"
			return l
		}},
		{"개정된 글", "changed", true, func(l []string) []string {
			l[0] = "① 국가지정문화유산에 대하여 다음 각 호의 어느 하나에 해당하는 행위를 하려는 자는 미리 국가유산청장에게 신고하고 그 결과를 통보받아야 한다."
			return l
		}},
	} {
		e, f := fakeEngine(t)
		f.swap[permitKey] = c.swap
		o := doSearch(e, q)
		v := o.verify[permitKey]
		if v == nil || v["state"] != c.state || (v["lines"] != nil) != c.lines {
			t.Errorf("%s → %v (바른 답 %s)", c.name, v["state"], c.state)
		}
	}
	e, f := fakeEngine(t)
	f.gone[permitKey] = true
	if o := doSearch(e, q); o.verify[permitKey]["state"] != "gone" {
		t.Errorf("없어진 조문 → %v", o.verify[permitKey])
	}
	e, f = fakeEngine(t)
	f.busy["get_article"] = 1
	if o := doSearch(e, q); o.verify[permitKey]["state"] != "ok" {
		t.Errorf("일시 장애는 다시 물어야 한다: %v", o.verify[permitKey])
	}
}

// 답이 늦으면 기다리지 않고 알리고, 뒤늦게 온 답으로 고친다
func TestSlowServer(t *testing.T) {
	old := patience
	patience = 100 * time.Millisecond
	defer func() { patience = old }()
	e, f := fakeEngine(t)
	f.slow = 600 * time.Millisecond
	o := doSearch(e, Input{Raw: "국가유산 현상변경 허가", Scope: everywhere})
	states := func() (l []string) {
		o.mu.Lock()
		defer o.mu.Unlock()
		for _, x := range o.events {
			if v, ok := x.v.(obj); ok && x.name == "verify" && v["key"] == permitKey {
				l = append(l, str(v["state"]))
			}
		}
		return
	}
	for i := 0; i < 50 && len(states()) < 2; i++ {
		time.Sleep(100 * time.Millisecond)
	}
	if got := strings.Join(states(), " → "); got != "offline → ok" {
		t.Errorf("확인 상태 %q (바른 답 offline → ok)", got)
	}
}

// 시ㆍ도지정문화유산은 국가지정 조문을 준용한다: 준용 조문은 그 항을 보인다
func TestBorrowedRule(t *testing.T) {
	e, _ := fakeEngine(t)
	o := doSearch(e, Input{Raw: "도지정문화유산 현상변경", Scope: everywhere})
	if b, ok := briefOf(o, "준용"); !ok || !strings.Contains(b.Text, "제35조") {
		t.Errorf("준용 요점 %+v", b)
	}
	for _, g := range o.res.Groups {
		if g.Hub.Key == heritageLaw+"|74|0" {
			if len(g.Hub.Show) == 0 || !strings.HasPrefix(g.Hub.Lines[g.Hub.Show[0]], "②") {
				t.Errorf("보이는 항 %v", g.Hub.Show)
			}
			return
		}
	}
	t.Error("준용 조문이 없다")
}

// 법제처에 닿지 않아도 담아 둔 글로 바로 답한다
func TestOffline(t *testing.T) {
	e := testEngine("http://127.0.0.1:1/lawmcp")
	o := doSearch(e, Input{Raw: "국가유산 현상변경 허가", Scope: everywhere})
	if firstHub(o) != permitKey || !o.done {
		t.Fatalf("첫 결과 %s 끝 %v", firstHub(o), o.done)
	}
	if o.first > 3*time.Second {
		t.Errorf("첫 결과가 늦다: %v", o.first)
	}
	if end := o.events[len(o.events)-1].at; end > 12*time.Second {
		t.Errorf("연결되지 않는다는 말이 늦다: %v", end)
	}
	if v := o.verify[permitKey]; v == nil || v["state"] != "offline" {
		t.Errorf("확인하지 못했다고 알려야 한다: %v", v)
	}
}

// 프로그램에 없는 법령의 이야기면 법제처에서 받아 함께 찾는다
func TestFetchesMissingLaw(t *testing.T) {
	e, f := fakeEngine(t)
	const law = "내수면어업법"
	if _, i := f.ix.Statute(law); i >= 0 {
		t.Skip("색인에 있는 법령")
	}
	f.laws = []Law{{Name: law, Type: "법률", Ministry: "해양수산부", MST: "777", EfYd: "20260101"}}
	f.pages["777"] = lawHTML(law,
		"제1조(목적)\n이 법은 내수면어업에 관한 기본적인 사항을 정하여 내수면을 종합적으로 이용ㆍ관리하고 수산자원을 보호ㆍ육성하는 것을 목적으로 한다.",
		"제6조(면허어업)\n① 내수면에서 다음 각 호의 어느 하나에 해당하는 어업을 하려는 자는 특별자치시장ㆍ특별자치도지사ㆍ시장ㆍ군수ㆍ구청장의 면허를 받아야 한다.\n1. 양식어업\n2. 정치망어업",
		"제9조(허가어업)\n① 내수면에서 다음 각 호의 어느 하나에 해당하는 어업을 하려는 자는 특별자치시장ㆍ특별자치도지사ㆍ시장ㆍ군수ㆍ구청장의 허가를 받아야 한다.\n1. 자망어업\n2. 종묘채포어업",
		"제25조(벌칙)\n① 다음 각 호의 어느 하나에 해당하는 자는 2년 이하의 징역 또는 2천만원 이하의 벌금에 처한다.\n1. 제6조 또는 제9조를 위반하여 면허 또는 허가를 받지 아니하고 어업을 한 자")
	o := doSearch(e, Input{Raw: "내수면 어업 허가", Scope: everywhere})
	if firstHub(o) != law+"|9|0" {
		t.Errorf("첫 결과 %s, 알림 %q", firstHub(o), o.res.Notice)
	}
	for _, a := range f.asked {
		if strings.HasPrefix(a, "본문") && !strings.Contains(a, "ancYnChk=0") {
			t.Errorf("아직 시행 전인 글이 섞이는 주소: %s", a)
		}
	}
}

// 글에 적힌 낯선 이름을 알아보느라 첫 결과가 늦어지면 안 된다
func TestFirstResultDoesNotWait(t *testing.T) {
	e, f := fakeEngine(t)
	f.stall = 4 * time.Second
	for _, q := range []string{
		"신청인은 사적 「익산 미륵사지」 역사문화환경 보존지역에 단독주택을 신축하고자 하며, 신청 높이는 6.8m로 허용기준 범위 안에 해당하는지 검토하여 주시기 바랍니다.",
		"「세상에없는 제도의 운영에 관한 규정」에 따라 국가지정문화유산 현상변경 허가를 신청하오니 허가 가능 여부를 검토하여 주시기 바랍니다. 허가 신청서는 붙임과 같습니다.",
		"내수면어업법에 따른 면허와 별도로, 국가지정문화유산 보호구역 안에서 하는 공사에 대한 현상변경 허가 신청서를 붙임과 같이 제출하오니 검토하여 주시기 바랍니다.",
	} {
		o := doSearch(e, Input{Raw: q, Scope: everywhere})
		if o.first == 0 || o.first > 3*time.Second || len(o.res.Groups) == 0 {
			t.Errorf("첫 결과 %v, 묶음 %d: %s", o.first, len(o.res.Groups), truncate(q, 30))
		}
	}
}

func TestScope(t *testing.T) {
	e, _ := fakeEngine(t)
	in := Input{Raw: "공무원 여비 숙박비 상한", Scope: Scope{Mode: "law", Law: heritageLaw, Sub: true}}
	o := doSearch(e, in)
	for _, g := range o.res.Groups {
		if baseLaw(g.Hub.Law) != heritageLaw {
			t.Errorf("범위 밖의 조문 %s", g.Hub.Key)
		}
	}
	if o.res.Beyond == nil || !strings.HasPrefix(o.res.Beyond.Law, "공무원 여비 규정") {
		t.Errorf("범위 밖에 더 가까운 조문이 있다고 알려야 한다: %+v", o.res.Beyond)
	}
	in.Raw = "현상변경 허가"
	if o = doSearch(e, in); o.res.Beyond != nil || firstHub(o) != permitKey {
		t.Errorf("범위 안에 답이 있다: %s %+v", firstHub(o), o.res.Beyond)
	}
	// 글에 법령 이름이 있으면 그 법령으로 좁히고, '전체에서 찾기'를 고르면 넓힌다
	o = doSearch(e, Input{Raw: "건축법 현상변경", Scope: everywhere})
	if !o.res.Narrowed || o.res.Beyond == nil {
		t.Errorf("좁힘 %v 밖 %+v", o.res.Narrowed, o.res.Beyond)
	}
	o = doSearch(e, Input{Raw: "건축법 현상변경", Scope: everywhere, Wide: true})
	if o.res.Narrowed || firstHub(o) != permitKey {
		t.Errorf("넓힘 %v 첫 결과 %s", o.res.Narrowed, firstHub(o))
	}
}

// 법률이 답이 아닌 이야기는 그렇다고 알리고, 요점을 지어내지 않는다
func TestNotes(t *testing.T) {
	e, _ := fakeEngine(t)
	o := doSearch(e, Input{Raw: "향토문화유산 주변 현상변경 허가", Scope: everywhere})
	if !strings.Contains(o.res.Notice, "조례") || len(o.res.Brief) > 0 {
		t.Errorf("향토유산: 알림 %q 요점 %d", o.res.Notice, len(o.res.Brief))
	}
	o = doSearch(e, Input{Raw: "관외출장 숙박비 한도", Scope: everywhere})
	if !strings.Contains(o.res.Notice, "여비 조례") || len(o.res.Brief) == 0 {
		t.Errorf("여비: 알림 %q 요점 %d", o.res.Notice, len(o.res.Brief))
	}
	o = doSearch(e, Input{Raw: "쀍뷁 영업 신고", Scope: everywhere})
	if len(o.res.Lost) != 1 || !strings.Contains(o.res.Notice, "‘쀍뷁’은") || len(o.res.Brief) > 0 {
		t.Errorf("없는 말: %v 알림 %q 요점 %d", o.res.Lost, o.res.Notice, len(o.res.Brief))
	}
}

// 두 제도가 얽힌 질문은 어느 한쪽만 늘어놓지 않는다
func TestMixedTopics(t *testing.T) {
	e, _ := fakeEngine(t)
	for _, c := range []struct{ q, a, b string }{
		{"유물산포지 내 건축허가 협의", "건축법", "매장유산 보호 및 조사에 관한 법률"},
		{"농지에 가설건축물 신고", "건축법", "농지법"},
	} {
		o := doSearch(e, Input{Raw: c.q, Scope: everywhere})
		var got []string
		for i, g := range o.res.Groups {
			if i < 3 {
				got = append(got, baseLaw(g.Hub.Law))
			}
		}
		if !contains(got, c.a) || !contains(got, c.b) {
			t.Errorf("%s → %v", c.q, got)
		}
	}
}

// 창(go-webview2)이 받아 주는 모양의 함수인지
func TestBindings(t *testing.T) {
	a := &App{}
	fail := reflect.TypeOf((*error)(nil)).Elem()
	for n, f := range a.bindings() {
		x := reflect.TypeOf(f)
		if x.Kind() != reflect.Func || x.NumOut() > 2 || x.NumOut() == 2 && !x.Out(1).Implements(fail) {
			t.Errorf("%s: %v", n, x)
		}
		if !strings.Contains(uiHTML, n+"(") {
			t.Errorf("%s 은(는) 화면에서 쓰지 않는다", n)
		}
	}
	for _, m := range regexp.MustCompile(`\b(go[A-Z][A-Za-z]*)\(`).FindAllStringSubmatch(uiHTML, -1) {
		if a.bindings()[m[1]] == nil {
			t.Errorf("화면이 부르는 %s 이(가) 없다", m[1])
		}
	}
}

func TestJosa(t *testing.T) {
	for w, want := range map[string]string{"문화유산": "은", "건축허가": "는", "ESC": "은"} {
		if got := josa(w, "은", "는"); got != want {
			t.Errorf("%s%s", w, got)
		}
	}
}

func TestDropAndAddWords(t *testing.T) {
	e, _ := fakeEngine(t)
	o := doSearch(e, Input{Raw: "국가유산 현상변경 허가 처리기간", Drop: []string{"국가유산"}, Terms: "수의계약", Scope: everywhere})
	if contains(o.res.Terms, "국가유산") || !contains(o.res.Terms, "수의계약") {
		t.Errorf("이해한 말 %v", o.res.Terms)
	}
}

// 별표·조문을 펼칠 때
func TestDoc(t *testing.T) {
	e, _ := fakeEngine(t)
	var got obj
	e.Doc(permitKey, func(ev string, v interface{}) {
		if ev == "doc" {
			got = v.(obj)
		}
	})
	v, ok := got["view"].(ArtView)
	if !ok || len(v.Lines) < 5 || v.Title != "허가사항" {
		b, _ := json.Marshal(got)
		t.Fatalf("%s", truncate(string(b), 300))
	}
	got = nil
	e.Doc(heritageLaw+"|999|0", func(ev string, v interface{}) {
		if ev == "doc" {
			got = v.(obj)
		}
	})
	if got == nil || str(got["error"]) == "" {
		t.Errorf("없는 조문이면 까닭을 알려야 한다: %v", got)
	}
}

// 담아 둔 법령을 새로 맞추기: 시행일이 바뀐 법령만 받고, 없어진 법령은 뺀다
func TestRefresh(t *testing.T) {
	e, f := fakeEngine(t)
	const law, gone = "공연법", "공연법 시행규칙"
	for i := range f.ix.Stats {
		s := &f.ix.Stats[i]
		x := Law{Name: s.Name, Short: s.Short, Type: s.Type, Ministry: s.Ministry, MST: s.MST, EfYd: s.Ef}
		if s.Name == gone {
			continue
		}
		if s.Name == law {
			x.EfYd, x.MST = "20270101", "888"
		}
		f.names = append(f.names, x)
	}
	f.pages["888"] = lawHTML(law, "제1조(목적)\n이 법은 새로 바뀐 공연 제도를 정함을 목적으로 한다.")
	dir := t.TempDir()
	l := NewLibrary(e.c, dir)
	l.ready, l.sts = e.lib.ready, append([]lawidx.Statute{}, e.lib.sts...)
	l.names.Store(e.lib.Names())
	l.ix.Store(f.ix)
	none := func(int, int) {}
	if _, err := l.Refresh(none); err == nil {
		t.Fatal("목록이 온전하지 않으면 손대지 않아야 한다")
	}
	if s, _ := l.Index().Statute(gone); s == nil {
		t.Fatal("온전하지 않은 목록으로 법령을 지웠다")
	}
	for i := 0; len(f.names) < 3200; i++ {
		f.names = append(f.names, Law{Name: fmt.Sprintf("다른 법령 %d", i), Type: "법률", MST: "1", EfYd: "20200101"})
	}
	const born = "국가유산기본법 시행규칙" // 새로 생긴 하위 법령
	if s, _ := f.ix.Statute(born); s != nil {
		t.Fatal("시험에 쓸 이름이 이미 있다")
	}
	f.names = append(f.names, Law{Name: born, Type: "문화체육관광부령", MST: "889", EfYd: "20270201"}, Law{Name: "달탐사 관광 진흥법", Type: "법률", MST: "2", EfYd: "20270101"})
	f.pages["889"] = lawHTML(born, "제1조(목적)\n이 규칙은 「국가유산기본법」에서 위임된 사항을 정함을 목적으로 한다.")
	e.c.cache = map[string]cached{}
	n, err := l.Refresh(none)
	if err != nil || n != 2 {
		t.Fatalf("받은 법령 %d %v", n, err)
	}
	if s, _ := l.Index().Statute(born); s == nil || s.Base != "국가유산기본법" {
		t.Error("새로 생긴 하위 법령을 받지 않았다")
	}
	if g := l.Names().Outside(l.Index(), "달탐사 관광 등록"); !contains(g, "달탐사 관광 진흥법") {
		t.Errorf("새로 생긴 법률의 이름을 모른다: %v", g)
	}
	if s, _ := l.Index().Statute(law); s == nil || s.Ef != "20270101" || len(s.Arts) != 1 {
		t.Errorf("새 글로 바뀌지 않았다")
	}
	if s, _ := l.Index().Statute(gone); s != nil {
		t.Error("없어진 법령이 남아 있다")
	}
	// 다시 켰을 때
	if s := l.saved(); len(s) != 2 {
		t.Errorf("저장한 법령 %d", len(s))
	}
	if g := l.readState().Gone; len(g) != 1 || g[0] != gone {
		t.Errorf("없어진 법령 기록 %v", g)
	}
}
