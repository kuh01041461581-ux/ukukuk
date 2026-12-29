package main

import (
	"fmt"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	"lawfinder/lawidx"
)

// 화면에 보내는 모양. 조문마다 key("법령명|조|가지") 가 있어, 색인이 새로 만들어져도 같은 조문을 가리킨다.

type ArtView struct {
	Key    string   `json:"key"`
	Law    string   `json:"law"`
	Short  string   `json:"short"`
	Art    string   `json:"art"`
	Title  string   `json:"title"`
	Nick   string   `json:"nick,omitempty"`
	Kind   string   `json:"kind"`
	Ef     string   `json:"ef"`
	Role   string   `json:"role,omitempty"`
	Note   string   `json:"note,omitempty"` // 벌칙이면 형량
	Lines  []string `json:"lines,omitempty"`
	Show   []int    `json:"show,omitempty"`
	Chap   string   `json:"chap,omitempty"`
	Source string   `json:"source,omitempty"`
}

type GroupView struct {
	Hub  ArtView   `json:"hub"`
	Kids []ArtView `json:"kids"` // 이어지는 시행령·시행규칙·별표
	Open int       `json:"open"` // 처음부터 펼쳐 보일 개수
	Swap bool      `json:"swap"` // 하위 조문이 답에 더 가깝다
	Rels []ArtView `json:"rels"` // 허가기준·신고·취소·처분·벌칙·준용
	Near bool      `json:"near"` // 가장 가까운 조문
}

// roleOf: 과징금·이행강제금·과태료 절차까지 '벌칙'이라고 부르지 않는다.
func roleOf(d *lawidx.Doc, role string) string {
	if role != "벌칙" || d.IsPenalty() {
		return role
	}
	for _, w := range []string{"과징금", "이행강제금", "가산금", "과태료"} {
		if strings.Contains(d.Title, w) {
			return w
		}
	}
	return "제재"
}

func kindOf(ix *lawidx.Index, d *lawidx.Doc) string {
	switch d.Level {
	case 1:
		return "시행령"
	case 2:
		return "시행규칙"
	case 3:
		return "별표"
	case 4:
		return "서식"
	}
	if s := ix.StatOf(d); s.Type == "법률" {
		return "법률"
	}
	return "규정"
}

func artKey(law string, d *lawidx.Doc) string {
	if d.Art == nil {
		return law + "|" + d.Tab.Kind + "|" + d.Tab.No
	}
	return fmt.Sprintf("%s|%d|%d", law, d.Art.No, d.Art.Br)
}

func nameView(ix *lawidx.Index, d *lawidx.Doc) ArtView {
	st := ix.StatOf(d)
	return ArtView{Key: artKey(st.Name, d), Law: st.Name, Short: ix.ShortOf(d.Stat), Art: d.Label(), Title: d.TitleText(), Nick: d.Nick, Kind: kindOf(ix, d), Ef: st.Ef}
}

func artView(ix *lawidx.Index, q *lawidx.Query, d *lawidx.Doc, unit, max int) ArtView {
	v := nameView(ix, d)
	if d.Art != nil {
		v.Lines, v.Chap = d.Art.Lines, d.Art.Chap
		if q != nil {
			v.Show = q.Pick(d.Art.Lines, unit, max)
		}
	}
	return v
}

// CheckView 는 검토 목록의 한 줄: 어느 구역(시설) 때문에 어느 조문에서 무엇을 볼지.
type CheckView struct {
	On   string  `json:"on"`
	Why  string  `json:"why"`
	If   string  `json:"if"`
	View ArtView `json:"view"`
}

func checkViews(ix *lawidx.Index, q *lawidx.Query, in map[int]bool) []CheckView {
	out := []CheckView{}
	for _, c := range ix.Checks(q, 14) {
		if in != nil && !in[c.Doc.Stat] {
			continue // 고른 범위 밖
		}
		v := nameView(ix, c.Doc)
		v.Nick = ""
		if c.Doc.Art != nil {
			v.Lines, v.Chap, v.Show = c.Doc.Art.Lines, c.Doc.Art.Chap, c.Show(q, 3)
		}
		out = append(out, CheckView{c.On, c.Why, c.If, v})
	}
	return out
}

// nearest 는 카드로 펼칠 묶음(많아야 셋)을 고른다. 점수가 비슷하면 같은 법의 다른 조문보다
// 다른 법의 같은 제도를 먼저 보인다 (현상변경 허가: 문화유산법 → 근현대문화유산법 → 자연유산법).
func nearest(gs []*lawidx.Group) []bool {
	near := make([]bool, len(gs))
	n := 0
	fam := map[int]bool{}
	for i, g := range gs {
		if n == 3 || i > 6 {
			break
		}
		cut := 0.64
		if fam[g.Hub.Doc.Fam] {
			cut = 0.78
		}
		if i == 0 || g.Score >= cut*gs[0].Score {
			near[i] = true
			fam[g.Hub.Doc.Fam] = true
			n++
		}
	}
	return near
}

func groupViews(ix *lawidx.Index, q *lawidx.Query, gs []*lawidx.Group) (out []GroupView, rows []ArtView, hits []*lawidx.Hit) {
	out = []GroupView{}
	inCard := map[int]bool{}
	for _, g := range gs {
		inCard[g.Hub.Doc.ID] = true
	}
	near := nearest(gs)
	for i, g := range gs {
		v := GroupView{Kids: []ArtView{}, Rels: []ArtView{}, Swap: g.Swap(), Near: near[i]}
		v.Hub = artView(ix, q, g.Hub.Doc, g.Hub.Unit, 3)
		if g.Hub.Why != "" {
			v.Hub.Role = roleOf(g.Hub.Doc, g.Hub.Why)
			if g.Hub.Why == "벌칙" {
				v.Hub.Note = g.Hub.Doc.Punish(g.Hub.Unit)
			}
		} else if g.Hub.Doc.IsPenalty() {
			v.Hub.Role, v.Hub.Note = "벌칙", g.Hub.Doc.Punish(g.Hub.Unit)
		}
		hits = append(hits, g.Hub)
		rows = append(rows, v.Hub)
		seen := map[int]bool{g.Hub.Doc.ID: true}
		v.Open = g.Open(2)
		if q.Lead {
			v.Open = 0 // 검토 목록이 위에 있으니 하위 규정은 이름만 늘어놓는다
		}
		for j, k := range g.Kids {
			if seen[k.Doc.ID] || k.Doc.IsJunk() || k.Doc.Level == 4 && j >= v.Open {
				continue
			}
			seen[k.Doc.ID] = true
			if j < v.Open {
				kv := artView(ix, q, k.Doc, k.Unit, 3)
				v.Kids = append(v.Kids, kv)
				rows = append(rows, kv)
				hits = append(hits, k)
			} else if len(v.Kids) < 10 {
				v.Kids = append(v.Kids, nameView(ix, k.Doc))
			}
		}
		// 질문의 말은 없어도 근거 조문에서 바로 이어지는 하위 조문은 이름만 보여준다.
		var more []*lawidx.Doc
		for _, id := range g.Hub.Doc.Kids {
			d := &ix.Docs[id]
			if !seen[id] && d.Level <= 3 && !d.IsJunk() && len(d.Parents) > 0 && d.Parents[0] == g.Hub.Doc.ID {
				more = append(more, d)
			}
		}
		sort.SliceStable(more, func(a, b int) bool { return more[a].Level < more[b].Level })
		for _, d := range more {
			if len(v.Kids) < 12 {
				v.Kids = append(v.Kids, nameView(ix, d))
			}
		}
		if !g.Hub.Doc.IsPenalty() {
			v.Rels = linkViews(ix, q, g.Hub.Doc, 2, inCard)
			if v.Near {
				if d, ln := penaltyOf(ix, q, g.Hub.Doc, g.Hub.Unit); d != nil && !inCard[d.ID] {
					rows = append(rows, artView(ix, q, d, ln, 3)) // AI 에게 줄 때는 벌칙 조문도 함께
				}
			}
		}
		if i >= 6 {
			v.Hub.Lines, v.Hub.Show = nil, nil // 뒤쪽 조문의 글은 펼칠 때 보낸다
		}
		out = append(out, v)
	}
	return
}

// ───────── 글에 적힌 법령과 조문 ─────────

func lawOf(ix *lawidx.Index, i int) Law {
	s := &ix.Stats[i]
	return Law{Name: s.Name, Short: s.Short, Type: s.Type, Ministry: s.Ministry, MST: s.MST, EfYd: s.Ef}
}

func localLaws(ix *lawidx.Index, text string) []resolved {
	var out []resolved
	for _, n := range ix.NamesIn(text) {
		end := n.To
		if strings.HasPrefix(text[end:], "」") {
			end += len("」")
		}
		out = append(out, resolved{lawOf(ix, n.Stat), text[n.From:n.To], end})
	}
	return out
}

// unknownLaws 는 법령 이름처럼 보이지만 색인에 없는 말.
func (e *Engine) unknownLaws(ix *lawidx.Index, text string, known []resolved) []lawMention {
	var out []lawMention
next:
	for _, m := range findLawMentions(text) {
		b := squash(baseLaw(m.Ctx))
		if !strings.HasSuffix(b, "법") && !strings.HasSuffix(b, "법률") && !(m.Quoted && reRuleName.MatchString(b)) {
			continue // "내부 규정" 이나 「익산 미륵사지」 같은 말까지 물어보지 않는다
		}
		for _, k := range known {
			if d := k.End - m.End; d >= -6 && d <= 6 {
				continue next
			}
		}
		if len(out) < 3 {
			out = append(out, m)
		}
	}
	return out
}

var reRuleName = regexp.MustCompile(`(?:령|규칙|규정)$`)

// askNames 는 모르는 법령 이름을 법제처에 물어본다. 이름 목록은 프로그램에도 있어서 새로 생긴 법령이 아니면
// 여기까지 오지 않는다. 결과를 늦추지 않게 잠깐만 기다린다.
func (e *Engine) askNames(ms []lawMention) []resolved {
	c := make(chan []resolved, 1)
	go func() { c <- e.c.resolveMentions(ms) }()
	select {
	case r := <-c:
		return r
	case <-time.After(1500 * time.Millisecond):
		return nil
	}
}

func (e *Engine) lawCards(ix *lawidx.Index, laws []resolved, text string, short bool) []Law {
	out := []Law{}
	seen := map[string]bool{}
	for _, l := range laws {
		if k := normLaw(l.Law.Name); !seen[k] {
			seen[k] = true
			out = append(out, l.Law)
		}
	}
	// 짧게 적은 말이 법령 이름에 들어 있으면 그 법령도 바로 열 수 있게 한다 ("보조금" → 지방보조금법).
	if len(laws) == 0 && short && len([]rune(squash(text))) <= 8 {
		for _, s := range ix.LawNames(text, 12) {
			if s.Name == s.Base && len(out) < 4 {
				_, i := ix.Statute(s.Name)
				out = append(out, lawOf(ix, i))
			}
		}
	}
	return out
}

func shortName(ix *lawidx.Index, law string) string {
	if _, i := ix.Statute(law); i >= 0 {
		return ix.ShortOf(i)
	}
	return law
}

// stripLaws 는 조문 번호를 지운다. 색인에 있는 법령 이름은 lawidx 가 알아서 다룬다.
func stripLaws(text string, laws []resolved) string {
	text = reSubNo.ReplaceAllString(reArticle.ReplaceAllString(text, " "), " ")
	return strings.NewReplacer("「", " ", "」", " ").Replace(text)
}

// contentLen 은 법령 이름과 조문 번호를 뺀 글자 수.
func contentLen(ix *lawidx.Index, text string) int {
	n := len([]rune(squash(text)))
	for _, x := range ix.NamesIn(text) {
		n -= len([]rune(squash(text[x.From:x.To])))
	}
	return n
}

func (e *Engine) citeViews(ix *lawidx.Index, q *lawidx.Query, cites []Citation) []obj {
	out := []obj{}
	for _, c := range cites {
		o := obj{"label": c.Label, "law": c.Law, "no": c.No, "br": c.Branch, "key": fmt.Sprintf("%s|%d|%s", c.Law, c.No, zero(c.Branch))}
		if _, i := ix.Statute(c.Law); i >= 0 {
			br, _ := strconv.Atoi(c.Branch)
			if d := ix.Article(i, c.No, br); d != nil {
				v := artView(ix, q, d, citedUnit(q, d, c.Para), 3)
				o["key"], o["view"] = v.Key, v
				o["rels"], o["kids"] = linkViews(ix, q, d, 2, nil), kidNames(ix, d, 10)
			}
		}
		out = append(out, o)
	}
	return out
}

func zero(s string) string {
	if s == "" {
		return "0"
	}
	return s
}

func kidNames(ix *lawidx.Index, d *lawidx.Doc, max int) []ArtView {
	var ks []*lawidx.Doc
	for _, id := range d.Kids {
		k := &ix.Docs[id]
		if k.Level <= 3 && !k.IsJunk() && len(k.Parents) > 0 && k.Parents[0] == d.ID {
			ks = append(ks, k)
		}
	}
	sort.SliceStable(ks, func(a, b int) bool { return ks[a].Level < ks[b].Level }) // 시행령 → 시행규칙 → 별표
	out := []ArtView{}
	for i, k := range ks {
		if i < max {
			out = append(out, nameView(ix, k))
		}
	}
	return out
}

// linkOrder: 실무에서 먼저 보는 순서. 어긴 이야기를 물었으면 벌칙이 맨 앞이다.
var linkOrder = map[string]int{"기준": 1, "벌칙": 2, "절차": 3, "신고": 4, "취소": 5, "처분": 6, "의제": 7, "준용": 8}

func linkViews(ix *lawidx.Index, q *lawidx.Query, d *lawidx.Doc, per int, skip map[int]bool) []ArtView {
	ls := ix.Links(d, per)
	sort.SliceStable(ls, func(a, b int) bool { return linkOrder[ls[a].Role] < linkOrder[ls[b].Role] })
	if q != nil && q.Intent&(lawidx.Penalty|lawidx.Breach) != 0 {
		sort.SliceStable(ls, func(a, b int) bool { return ls[a].Role == "벌칙" && ls[b].Role != "벌칙" })
	}
	out := []ArtView{}
	for _, l := range ls {
		if skip[l.Doc.ID] && l.Role != "벌칙" {
			continue
		}
		x := nameView(ix, l.Doc)
		x.Role = roleOf(l.Doc, l.Role)
		if l.Role == "벌칙" {
			x.Note = l.Doc.Punish(l.Line)
		}
		out = append(out, x)
	}
	return out
}

// checkCites 는 글에 적힌 조문을 법제처에서 확인한다. 색인에 없던 조문은 이때 글이 채워진다.
func (e *Engine) checkCites(cited []obj, emit func(string, interface{}), alive func() bool) {
	ix := e.lib.Index()
	var wg sync.WaitGroup
	for _, c := range cited {
		wg.Add(1)
		go func() {
			defer wg.Done()
			key, law := str(c["key"]), str(c["law"])
			if v, ok := c["view"].(ArtView); ok {
				st, i := ix.Statute(v.Law)
				no, _ := c["no"].(int)
				br, _ := strconv.Atoi(str(c["br"]))
				if d := ix.Article(i, no, br); d != nil {
					e.verifyOne(key, st, d.Art, emit, alive)
				}
				return
			}
			no, _ := c["no"].(int)
			v, err := e.lib.Check(law, no, str(c["br"]), nil)
			if !alive() {
				return
			}
			if err == errNoArticle {
				emit("verify", obj{"key": key, "state": "missing", "msg": err.Error()})
				return
			}
			if err != nil {
				emit("verify", obj{"key": key, "state": "offline", "msg": "지금은 법제처에서 조문을 받지 못했어요. 잠시 뒤 다시 찾아 주세요."})
				return
			}
			emit("verify", obj{"key": key, "state": "filled", "ef": v.Ef, "lines": v.Lines, "title": v.Title})
		}()
	}
	wg.Wait()
}

// ───────── 카드 안에서 펼쳐 보기 ─────────

// Doc 은 key 가 가리키는 조문·별표의 전문을 준다. 색인에 있으면 바로, 별표는 법제처에서 받는다.
func (e *Engine) Doc(key string, emit func(string, interface{})) {
	f := strings.Split(key, "|")
	if len(f) != 3 {
		return
	}
	ix := e.lib.Index()
	st, i := ix.Statute(f[0])
	if f[1] == "별표" || f[1] == "서식" {
		e.table(ix, key, f[0], f[1], f[2], emit)
		return
	}
	no, _ := strconv.Atoi(f[1])
	br, _ := strconv.Atoi(f[2])
	always := func() bool { return true }
	if i >= 0 {
		if d := ix.Article(i, no, br); d != nil {
			v := artView(ix, nil, d, 0, 0)
			emit("doc", obj{"key": key, "view": v, "kids": kidNames(ix, d, 14), "rels": linkViews(ix, nil, d, 3, nil)})
			e.verifyOne(key, st, d.Art, emit, always)
			return
		}
	}
	b := f[2]
	if b == "0" {
		b = ""
	}
	v, err := e.lib.Check(f[0], no, b, nil)
	if err != nil {
		emit("doc", obj{"key": key, "error": err.Error()})
		return
	}
	emit("doc", obj{"key": key, "view": ArtView{Key: key, Law: f[0], Short: shortName(ix, f[0]), Art: artLabel(no, b), Title: v.Title, Ef: v.Ef, Lines: v.Lines}})
	emit("verify", obj{"key": key, "state": "ok", "ef": v.Ef})
}

func (e *Engine) table(ix *lawidx.Index, key, law, kind, no string, emit func(string, interface{})) {
	args := obj{"law_name": law}
	if no != "" {
		args["no"] = no
	}
	raw, err := e.c.CallTool("get_attached_form", args)
	if err != nil {
		emit("doc", obj{"key": key, "error": err.Error()})
		return
	}
	var best obj
	for _, t := range children(jsonObj(raw), "별표") {
		k := str(t["구분"])
		if kind == "별표" && k != "별표" || kind == "서식" && k == "별표" {
			continue
		}
		if best == nil {
			best = t
		}
		if x := strings.TrimSpace(strings.TrimPrefix(str(t["별표"]), "별표")); x == no {
			best = t
		}
	}
	if best == nil {
		emit("doc", obj{"key": key, "error": "법제처에서 이 " + kind + "의 본문을 찾지 못했어요. 법제처 원문에서 확인해 주세요."})
		return
	}
	emit("doc", obj{"key": key, "table": str(best["본문"]), "pdf": str(best["원문PDF"]), "url": str(best["별표주소"]), "title": str(best["제목"])})
}

// ───────── 목차와 법령 이름 ─────────

// TOC 는 법령의 목차. 색인에 없는 법령은 받아 온다.
func (e *Engine) TOC(law string) ([]obj, error) {
	ix := e.lib.Index()
	_, i := ix.Statute(law)
	if i < 0 {
		if _, err := e.lib.Fetch(law); err != nil {
			return nil, err
		}
		ix = e.lib.Index()
		if _, i = ix.Statute(law); i < 0 {
			return nil, fmt.Errorf("「%s」의 목차를 받지 못했어요", law)
		}
	}
	out := []obj{}
	name := ix.Stats[i].Name
	for _, d := range ix.Contents(i) {
		x := obj{"key": artKey(name, d), "art": d.Label(), "title": d.TitleText()}
		if d.Art != nil {
			x["chap"] = d.Art.Chap
		} else {
			x["chap"] = map[bool]string{true: "별표", false: "별지 서식"}[d.Tab.Kind == "별표"]
		}
		out = append(out, x)
	}
	return out, nil
}

// Suggest 는 적은 글자가 든 법령 이름 (현행 법령 전체에서, 인터넷 없이).
func (e *Engine) Suggest(q string) []Law {
	ix := e.lib.Index()
	out := []Law{}
	for _, n := range e.lib.Names().Suggest(q, 15) {
		l := Law{Name: n.Name, Short: n.Short, Type: n.Type, Ministry: n.Ministry}
		if _, i := ix.Statute(n.Name); i >= 0 {
			l = lawOf(ix, i)
		}
		out = append(out, l)
	}
	return out
}
