package main

import (
	"encoding/json"
	"fmt"
	"math"
	"regexp"
	"strings"
	"sync"
	"time"

	"lawfinder/lawidx"
)

type obj = map[string]interface{}

// ───────── 범위 ─────────

type Scope struct {
	Mode string   `json:"mode"` // all | fav | law
	Law  string   `json:"law"`
	Laws []string `json:"laws"`
	Sub  bool     `json:"sub"`
}

func (s Scope) targets() []string {
	switch s.Mode {
	case "law":
		if t := strings.TrimSpace(s.Law); t != "" {
			return []string{t}
		}
	case "fav":
		return s.Laws
	}
	return nil
}

func (s Scope) Label() string {
	switch s.Mode {
	case "law":
		return "「" + s.Law + "」"
	case "fav":
		return fmt.Sprintf("즐겨찾기 법령 %d개", len(s.Laws))
	}
	return "전체 법령"
}

// ───────── 검색 ─────────

type Input struct {
	Raw    string
	Terms  string   // 사용자가 덧붙인 말
	Drop   []string // 빼고 찾을 말
	Scope  Scope
	Wide   bool     // 글에 적힌 법령으로 좁히지 않고 전체에서 찾기
	Region string   // 조례를 찾을 지자체
	Favs   []string // 즐겨찾기 법령: 비슷하면 앞세운다
}

type Engine struct {
	c   *MCPClient
	lib *Library
}

// Result 는 화면에 한 번에 보내는 검색 결과.
type Result struct {
	Stage    string      `json:"stage"` // 색인 | 끝
	Scope    string      `json:"scope"`
	Narrowed bool        `json:"narrowed"`
	Terms    []string    `json:"terms"`   // 이해한 말
	Intents  []string    `json:"intents"` // 묻는 것
	Marks    []string    `json:"marks"`   // 강조할 말
	Groups   []GroupView `json:"groups"`
	Checks   []CheckView `json:"checks"` // 구역과 시설마다 검토할 조문
	Brief    []BriefRow  `json:"brief"`
	Lost     []string    `json:"lost"` // 법령에 나오지 않는 말
	Notice   string      `json:"notice"`
	TOC      string      `json:"toc"` // 목차를 열 법령
	Weak     bool        `json:"weak"`
	Beyond   *ArtView    `json:"beyond"` // 고른 범위 밖에 있는 훨씬 더 가까운 조문
	Asof     string      `json:"asof"`
	rows     []ArtView   // AI·검토표에 쓸 조문
	hits     []*lawidx.Hit
	top      float64 // 첫 묶음의 점수
}

var reSubNo = regexp.MustCompile(`제\s*\d+\s*(?:항|호|목|장|절)`)

func (e *Engine) options(ix *lawidx.Index, targets, favs []string, sub bool) (lawidx.Options, []string) {
	o := lawidx.Options{MaxGroup: 12, Prefer: ix.FamsOf(favs)}
	if len(targets) == 0 {
		return o, nil
	}
	in, miss := ix.Scope(targets, sub)
	o.Stats = in
	return o, miss
}

// Search 는 단계별로 결과를 내보낸다. emit(이벤트, 값). alive 가 false 면 멈춘다.
//
//	laws → cited → result(색인: 바로) → verify(법제처 현행 확인) → more(색인 밖 보완) → extra(고시·해석례·조례) → done
func (e *Engine) Search(in Input, emit func(string, interface{}), alive func() bool) {
	text := fixArticleNo(normalizeText(in.Raw))
	oneline := truncate(strings.Join(strings.Fields(text), " "), 3000)
	if oneline == "" {
		emit("error", "검색할 글자가 없습니다. 표 테두리나 기호만 선택된 것 같아요.")
		return
	}
	ix := e.lib.Index()

	// 1) 글에 적힌 법령: 색인에서 바로, 없으면 법제처 법령명 목록에서
	laws := localLaws(ix, oneline)
	var far []string // 글에 이름이 나오지만 색인에는 없는 법령
	for _, x := range e.lib.Names().In(oneline) {
		l := e.lib.Names().List[x.Stat]
		if _, i := ix.Statute(l.Name); i < 0 && !overlaps(laws, x) {
			laws = append(laws, resolved{Law{Name: l.Name, Short: l.Short, Type: l.Type, Ministry: l.Ministry}, oneline[x.From:x.To], x.To})
			far = append(far, l.Name)
		}
	}
	if ms := e.unknownLaws(ix, oneline, laws); len(ms) > 0 {
		for _, r := range e.askNames(ms) {
			laws = append(laws, r)
			if _, i := ix.Statute(r.Law.Name); i < 0 {
				far = append(far, r.Law.Name)
			}
		}
	}
	if !alive() {
		return
	}
	home := ""
	if in.Scope.Mode == "law" {
		home = in.Scope.Law
	}
	cites := detectCitations(oneline, laws, home)

	// 2) 범위
	targets, sub, label := in.Scope.targets(), in.Scope.Sub, in.Scope.Label()
	rest := stripLaws(text, laws)
	short := contentLen(ix, rest) <= 45
	narrowed := false
	if len(targets) == 0 && len(laws) > 0 && !in.Wide && short {
		for _, l := range laws {
			targets = append(targets, l.Law.Name)
		}
		targets, sub, narrowed = uniq(targets), true, true
		label = "「" + strings.Join(targets, "」·「") + "」"
	}
	opt, miss := e.options(ix, targets, in.Favs, sub)
	if len(miss) > 0 {
		// 고른 법령이 색인에 없으면 그 자리에서 받아 온다.
		emit("status", fmt.Sprintf("「%s」 조문을 법제처에서 받는 중…", strings.Join(miss, "」·「")))
		var errs []string
		for _, m := range miss[:min(len(miss), 4)] {
			if _, err := e.lib.Fetch(m); err != nil {
				errs = append(errs, m)
			}
		}
		if !alive() {
			return
		}
		ix = e.lib.Index()
		opt, miss = e.options(ix, targets, in.Favs, sub)
		if len(opt.Stats) == 0 {
			emit("error", fmt.Sprintf("「%s」 조문을 받지 못했어요. 법령 이름을 확인하거나 범위를 '전체 법령'으로 바꿔 보세요.", strings.Join(errs, "」·「")))
			return
		}
	}

	// 3) 질문 이해와 색인 검색 (0.1초 안팎)
	q := ix.Analyze(rest, in.Drop...)
	for _, t := range strings.FieldsFunc(in.Terms, func(r rune) bool { return r == ',' || r == ' ' || r == '/' }) {
		ix.Add(&q, t)
	}
	if !in.Wide {
		for _, l := range laws {
			if _, i := ix.Statute(l.Law.Name); i >= 0 {
				ix.Mention(&q, i)
			}
		}
	}
	emit("laws", e.lawCards(ix, laws, oneline, len(cites) == 0))
	var cited []obj
	if len(cites) > 0 {
		cited = e.citeViews(ix, &q, cites)
		emit("cited", cited)
	}
	base := Result{Stage: "색인", Scope: label, Narrowed: narrowed, Terms: q.Names(), Intents: q.Intent.Names(), Marks: q.Words(), Asof: e.lib.Asof(), Groups: []GroupView{}, Checks: []CheckView{}, Brief: []BriefRow{}}
	if len(q.Terms) == 0 && len(q.Lost) == 0 {
		// 법령명이나 조문번호만 적은 경우
		base.Stage = "끝"
		if len(laws) > 0 && len(cites) == 0 {
			base.TOC = laws[0].Law.Name
		} else if len(cites) == 0 {
			base.Notice = "무엇을 찾을지 알아보지 못했어요. 조금 더 길게 적어 주세요."
		}
		emit("result", base)
		e.checkCites(cited, emit, alive)
		emit("done", nil)
		return
	}
	ctx := citedGroups(ix, &q, cites)
	res := e.look(ix, &q, opt, base, ctx)
	weak := !q.Lead && (res.Weak && len(ctx) == 0 || !narrowed && len(q.Terms) <= 2 && lostTopic(q.Lost))
	res.Weak = weak
	if len(targets) > 0 && len(ctx) == 0 {
		res.Beyond = e.beyond(ix, &q, in.Favs, opt.Stats, res.top)
	}
	if len(res.Groups) > 0 || !weak || len(targets) > 0 { // 범위 안에 없으면 없다고 알린다. 전체에서 찾을 때는 아래에서 더 알아본 뒤에
		emit("result", res)
	}
	if !alive() {
		return
	}

	// 4) 나머지는 한꺼번에: 현행 확인, 색인 밖 보완, 함께 볼 자료
	var wg sync.WaitGroup
	run := func(f func()) { wg.Add(1); go func() { defer wg.Done(); f() }() }
	qx := q // supplement 가 q 를 바꾸므로 따로 둔다
	run(func() { e.checkCites(cited, emit, alive) })
	run(func() { e.verify(res.hits, emit, alive) })
	if len(targets) == 0 {
		run(func() { e.supplement(ix, &q, oneline, far, in.Favs, base, res, weak, emit, alive) })
	}
	run(func() { e.extras(ix, &qx, text, res, in.Region, emit, alive) })
	wg.Wait()
	if alive() {
		emit("done", nil)
	}
}

// look 은 색인에서 찾아 화면용으로 바꾼다.
// ctx 는 글에 적힌 조문들. 그 조문은 따로 보여주므로 결과에서는 빼고, 벌칙과 요점은 그 조문을 기준으로 뽑는다.
func (e *Engine) look(ix *lawidx.Index, q *lawidx.Query, opt lawidx.Options, base Result, ctx []*lawidx.Group) Result {
	base.Lost = []string{}
	if q.Short {
		for _, l := range q.Lost {
			if !rePlace.MatchString(l) {
				base.Lost = append(base.Lost, l)
			}
		}
	}
	gs := ix.Search(q, opt)
	if len(ctx) > 0 {
		gs = besideCited(ix, q, gs, ctx)
	} else {
		focus(ix, q, gs)
	}
	r := base
	r.Groups, r.rows, r.hits = groupViews(ix, q, gs)
	if len(ctx) == 0 {
		r.Checks = checkViews(ix, q, opt.Stats)
		var rows []ArtView
		for _, c := range r.Checks {
			rows = append(rows, c.View)
		}
		r.rows = append(rows, r.rows...)
	}
	if len(ctx) > 0 {
		r.Brief = briefCited(ix, q, ctx, gs)
	} else {
		r.Brief = brief(ix, q, gs)
	}
	if len(gs) == 0 && len(ctx) > 0 {
		return r
	}
	if len(gs) == 0 {
		r.Weak = true
		r.Notice = "이 범위에서 맞는 조문을 찾지 못했어요. 범위를 넓히거나 핵심 낱말만 넣어 보세요."
		return r
	}
	top := gs[0].Hub.Cover
	for _, k := range gs[0].Kids {
		top = math.Max(top, k.Cover)
	}
	r.Weak = !q.Lead && (top < 0.5 || gs[0].Score < 0.45)
	r.top = gs[0].Score
	if !q.Lead && len(ctx) == 0 && q.Missing(rePlace.MatchString) >= 0.4 {
		// 핵심 낱말을 빼고 찾은 결과다. 답처럼 보이지 않게 요점은 뽑지 않는다.
		r.Weak, r.Brief = true, []BriefRow{}
		r.Notice = fmt.Sprintf("‘%s’%s 법령에 나오지 않는 말이라 나머지 낱말로 찾았어요. 법령에서 쓰는 말로 바꾸거나 낱말을 더해 보세요.", strings.Join(r.Lost, "’, ‘"), josa(r.Lost[len(r.Lost)-1], "은", "는"))
	}
	if len(q.Notes) > 0 {
		r.Notice = strings.TrimSpace(strings.Join(q.Notes, " ") + " " + r.Notice)
	}
	if q.Hush {
		r.Brief = []BriefRow{}
	}
	return r
}

// beyond 는 고른 범위 밖에 훨씬 더 가까운 조문이 있는지 본다. 범위를 좁혀 둔 것을 잊고 찾을 때 알려 주려는 것이다.
func (e *Engine) beyond(ix *lawidx.Index, q *lawidx.Query, favs []string, in map[int]bool, top float64) *ArtView {
	opt, _ := e.options(ix, nil, favs, true)
	opt.MaxGroup = 3
	gs := ix.Search(q, opt)
	if len(gs) == 0 || in[gs[0].Hub.Doc.Stat] || gs[0].Score < 0.45 || gs[0].Score < 1.5*top {
		return nil
	}
	v := nameView(ix, gs[0].Hub.Doc)
	return &v
}

var rePlace = regexp.MustCompile(`^[가-힣]{1,6}(?:리|동|면|읍|시|군|구|로|길|마을|산|천|사지|사)$`)

// lostTopic: 색인에 없는 말 가운데 땅 이름이 아닌 것이 있는지. 있으면 색인 밖 법령의 이야기일 수 있다.
func lostTopic(lost []string) bool {
	for _, l := range lost {
		if !rePlace.MatchString(l) {
			return true
		}
	}
	return false
}

// verify 는 앞에 보이는 조문을 법제처의 현행 조문과 맞춰 본다.
func (e *Engine) verify(hits []*lawidx.Hit, emit func(string, interface{}), alive func() bool) {
	ix := e.lib.Index()
	var wg sync.WaitGroup
	seen := map[string]bool{}
	for _, h := range hits {
		d := h.Doc
		if d.Art == nil || d.ID < 0 || len(seen) >= 8 {
			continue
		}
		st := ix.StatOf(d)
		key := artKey(st.Name, d)
		if seen[key] {
			continue
		}
		seen[key] = true
		wg.Add(1)
		go func() {
			defer wg.Done()
			if alive() {
				e.verifyOne(key, st, d.Art, emit, alive)
			}
		}()
	}
	wg.Wait()
}

// patience 는 현행 확인을 기다리는 시간. 넘기면 확인하지 못했다고 알리고, 늦게라도 답이 오면 고쳐 알린다.
var patience = 12 * time.Second

func (e *Engine) verifyOne(key string, st *lawidx.Statute, a *lawidx.Article, emit func(string, interface{}), alive func() bool) {
	br := ""
	if a.Br > 0 {
		br = fmt.Sprint(a.Br)
	}
	type answer struct {
		v   liveArt
		err error
	}
	c := make(chan answer, 1)
	go func() {
		v, err := e.lib.Check(st.Name, a.No, br, a.Lines)
		c <- answer{v, err}
	}()
	tell := func(r answer) {
		if !alive() {
			return
		}
		v := r.v
		switch {
		case r.err == errNoArticle:
			emit("verify", obj{"key": key, "state": "gone", "msg": r.err.Error()})
		case r.err != nil:
			emit("verify", obj{"key": key, "state": "offline"})
		case v.Fuller:
			emit("verify", obj{"key": key, "state": "ok", "ef": v.Ef, "lines": v.Lines})
		case v.Changed:
			emit("verify", obj{"key": key, "state": "changed", "ef": v.Ef, "lines": v.Lines, "title": v.Title})
			go e.lib.Renew(st.Name)
		default:
			emit("verify", obj{"key": key, "state": "ok", "ef": v.Ef})
			if v.Ef > st.Ef {
				go e.lib.Renew(st.Name) // 다른 조문은 바뀌었을 수 있다
			}
		}
	}
	select {
	case r := <-c:
		tell(r)
	case <-time.After(patience):
		if alive() {
			emit("verify", obj{"key": key, "state": "offline"})
		}
		go func() {
			if r := <-c; r.err == nil || r.err == errNoArticle {
				tell(r)
			}
		}()
	}
}

// ───────── 색인 밖 보완 ─────────

type semRow struct {
	Law, Art, Title, Text, MST, Ef string
}

func (e *Engine) semantic(query, terms string) ([]semRow, error) {
	args := obj{"query": truncate(query, 600)}
	if terms != "" {
		args["terms"] = terms
	}
	raw, err := e.c.CallTool("search_situation", args)
	if err != nil {
		return nil, err
	}
	var d struct {
		R []obj `json:"결과"`
	}
	if err := json.Unmarshal([]byte(raw), &d); err != nil {
		return nil, err
	}
	var out []semRow
	for _, r := range d.R {
		t, _ := cleanLawText(str(r["발췌"]))
		out = append(out, semRow{str(r["법령명"]), str(r["조문"]), str(r["조문제목"]), t, str(r["mst"]), str(r["ef_yd"])})
	}
	return out, nil
}

// supplement 는 색인에 없는 법령을 살핀다. 글에 이름이 나온 법령(far)이 색인에 없거나, 질문의 주제와 이름이 맞는 법령이 따로 있거나
// 색인만으로 뚜렷하지 않으면, 그 법령을 받아 다시 찾는다.
func (e *Engine) supplement(ix *lawidx.Index, q *lawidx.Query, oneline string, far, favs []string, base, cur Result, weak bool, emit func(string, interface{}), alive func() bool) {
	tried := map[string]bool{}
	// 받은 법령이 앞자리에 오를 때만 결과를 바꾼다.
	redo := func(add []string) bool {
		var want []string
		for _, a := range add {
			if !tried[a] {
				tried[a] = true
				want = append(want, a)
			}
		}
		if len(want) == 0 {
			return false
		}
		emit("status", fmt.Sprintf("「%s」 조문을 받아 함께 찾는 중…", strings.Join(want, "」·「")))
		var got []string
		var wg sync.WaitGroup
		var mu sync.Mutex
		for _, n := range want {
			wg.Add(1)
			go func() {
				defer wg.Done()
				if a, _ := e.lib.Fetch(n); len(a) > 0 {
					mu.Lock()
					got = append(got, n)
					mu.Unlock()
				}
			}()
		}
		wg.Wait()
		if !alive() || len(got) == 0 {
			return false
		}
		ix = e.lib.Index()
		q2 := ix.Analyze(q.Text)
		opt, _ := e.options(ix, nil, favs, true)
		b := base
		b.Terms, b.Intents, b.Marks = q2.Names(), q2.Intent.Names(), q2.Words()
		r := e.look(ix, &q2, opt, b, nil)
		var up []string
		for i, g := range r.Groups {
			for _, n := range got {
				if i < 3 && baseLaw(g.Hub.Law) == n && !contains(up, n) {
					up = append(up, n)
				}
			}
		}
		if len(up) == 0 {
			return false
		}
		r.Notice = fmt.Sprintf("프로그램에 없던 「%s」%s 법제처에서 받아 함께 찾았어요.", strings.Join(up, "」·「"), josa(up[len(up)-1], "을", "를"))
		cur, weak = r, r.Weak
		*q = q2
		emit("result", r)
		e.verify(r.hits, emit, alive)
		return true
	}
	if len(far) > 0 {
		redo(far[:min(len(far), 2)])
	}
	if (q.Short && !q.Lead || weak) && alive() {
		redo(e.lib.Names().Outside(ix, q.Text))
	}
	if !weak || !alive() {
		return
	}
	rows, err := e.semantic(oneline, strings.Join(q.Legal(), " "))
	if !alive() {
		return
	}
	if err != nil {
		if len(cur.Groups) == 0 {
			cur.Notice = "프로그램 안의 법령에서는 찾지 못했고, 법제처 검색도 응답하지 않아요. 잠시 뒤 다시 찾아 주세요."
			emit("result", cur)
		}
		return
	}
	redo(e.pickLaws(ix, q, rows))
	if !alive() {
		return
	}
	// 그래도 뚜렷하지 않으면 의미검색에서 질문의 말이 뚜렷한 조문을 참고로 붙인다.
	shown := map[string]bool{}
	for _, h := range cur.hits {
		shown[normLaw(ix.StatOf(h.Doc).Name)+h.Doc.Label()] = true
	}
	more := []obj{}
	for i, r := range rows {
		if len(more) >= 5 || shown[normLaw(r.Law)+squash(r.Art)] || subPart(r.Law) != "" {
			continue
		}
		// 아무것도 못 찾았을 때는 문턱을 낮춰 앞쪽 몇 개라도 보여준다.
		if c := q.CoverOf(ix, r.Title, r.Text); c < 0.6 && !(len(cur.Groups) == 0 && i < 5) {
			continue
		}
		no, br := parseArticleNo(r.Art)
		more = append(more, obj{"law": r.Law, "short": shortName(ix, r.Law), "art": artLabel(no, br), "title": r.Title, "no": no, "br": br, "key": fmt.Sprintf("%s|%d|%s", r.Law, no, zero(br)),
			"text": truncate(strings.TrimSpace(reHeadArt.ReplaceAllString(r.Text, "")), 160)})
	}
	if len(cur.Groups) == 0 {
		if len(more) > 0 {
			cur.Notice = "딱 맞는 조문은 없어서, 법제처 검색에서 비슷한 조문을 가져왔어요. 관련이 없을 수 있으니 확인해 주세요."
		}
		emit("result", cur)
	}
	if len(more) > 0 && alive() {
		emit("more", more)
	}
}

func contains(l []string, x string) bool {
	for _, y := range l {
		if x == y {
			return true
		}
	}
	return false
}

// pickLaws: 의미검색 결과에서 색인에 없는 법령 가운데 질문과 어울리는 것 (많아야 둘)
func (e *Engine) pickLaws(ix *lawidx.Index, q *lawidx.Query, rows []semRow) []string {
	type c struct {
		name string
		s    float64
	}
	var cs []c
	for i, r := range rows {
		b := baseLaw(r.Law)
		if _, k := ix.Statute(b); k >= 0 || strings.HasSuffix(b, "규칙") || strings.HasSuffix(b, "규정") {
			continue
		}
		s := q.CoverOf(ix, r.Title+" "+r.Law, r.Text)
		for _, l := range q.Lost {
			if strings.Contains(squash(r.Law+r.Title), l) {
				s += 1
			} else if strings.Contains(squash(r.Text), l) {
				s += 0.5
			}
		}
		s /= 1 + 0.05*float64(i)
		if s < 0.45 {
			continue
		}
		found := false
		for j := range cs {
			if cs[j].name == b {
				cs[j].s += 0.3 * s
				found = true
			}
		}
		if !found {
			cs = append(cs, c{b, s})
		}
	}
	for i := range cs {
		for j := i + 1; j < len(cs); j++ {
			if cs[j].s > cs[i].s {
				cs[i], cs[j] = cs[j], cs[i]
			}
		}
	}
	var out []string
	for i, x := range cs {
		if i < 2 && x.s >= 0.5*cs[0].s {
			out = append(out, x.name)
		}
	}
	return out
}

// ───────── 글 다루기 ─────────

// josa 는 앞말에 받침이 있으면 a, 없으면 b.
func josa(word, a, b string) string {
	r := []rune(strings.TrimSpace(word))
	if n := len(r); n > 0 && r[n-1] >= '가' && r[n-1] <= '힣' && (r[n-1]-'가')%28 == 0 {
		return b
	}
	return a
}

func overlaps(ls []resolved, x lawidx.NameAt) bool {
	for _, l := range ls {
		if x.From < l.End && l.End-len(l.Text) < x.To {
			return true
		}
	}
	return false
}

func children(m obj, key string) []obj {
	arr, _ := m[key].([]interface{})
	var out []obj
	for _, x := range arr {
		if o, ok := x.(obj); ok {
			out = append(out, o)
		}
	}
	return out
}

var (
	reAmend   = regexp.MustCompile(`<[^<>]{2,400}>|\[(?:전문개정|본조신설|제목개정|종전|제\d+조)[^\]]{0,200}\]`)
	reHeadArt = regexp.MustCompile(`^제\s*\d+조(?:의\d+)?\s*\([^)]{1,60}\)\s*`)
)

func uniq(s []string) []string {
	m := map[string]bool{}
	var o []string
	for _, x := range s {
		if !m[x] {
			m[x] = true
			o = append(o, x)
		}
	}
	return o
}

func str(v interface{}) string {
	switch x := v.(type) {
	case nil:
		return ""
	case string:
		return x
	case float64:
		if x == math.Trunc(x) {
			return fmt.Sprintf("%.0f", x)
		}
	}
	return fmt.Sprint(v)
}
