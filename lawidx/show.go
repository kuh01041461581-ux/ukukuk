package lawidx

import (
	"math"
	"regexp"
	"sort"
	"strings"
	"unicode/utf8"
)

// 화면에 보여줄 줄을 고르는 일. 조문 전체가 아니라 질문에 답하는 항과 호만 보인다.

var reItem = regexp.MustCompile(`^(?:\d+(?:의\d+)?\.|[가-하]\.|\d+\)|[가-하]\))\s*`)

// Pick 은 lines 에서 unit 줄이 든 항의 첫머리와, 그 항 안에서 질문의 말이 걸린 호를 고른다.
func (q *Query) Pick(lines []string, unit, max int) []int {
	if len(lines) == 0 {
		return nil
	}
	if unit < 0 || unit >= len(lines) {
		unit = 0
	}
	a := unit
	for a > 0 && !startsUnit(lines[a]) {
		a--
	}
	b := a + 1
	for b < len(lines) && !startsUnit(lines[b]) {
		b++
	}
	type it struct {
		i int
		s float64
	}
	var its []it
	for i := a + 1; i < b; i++ {
		s := q.LineScore(lines[i])
		if s > 0 {
			its = append(its, it{i, s})
		}
	}
	sort.SliceStable(its, func(x, y int) bool { return its[x].s > its[y].s })
	if len(its) > max {
		its = its[:max]
	}
	out := []int{a}
	for _, x := range its {
		out = append(out, x.i)
	}
	// 호가 하나도 안 걸렸는데 "다음 각 호" 라면 앞의 몇 개를 보인다.
	if len(its) == 0 && strings.Contains(lines[a], "다음 각 호") {
		for i := a + 1; i < b && len(out) < 4; i++ {
			if reItem.MatchString(lines[i]) && !strings.Contains(lines[i], "삭제") {
				out = append(out, i)
			}
		}
	}
	sort.Ints(out)
	return out
}

func (q *Query) LineScore(l string) float64 {
	x, s := Squash(l), 0.0
	for i := range q.Terms {
		t := &q.Terms[i]
		if t.idf < 1.5 && len(q.Terms) > 1 {
			continue // "대상", "다음 각 호" 같은 흔한 말만 걸린 호는 뺀다
		}
		s += t.Weight * hitIn(x, t)
	}
	return s
}

// Best 는 색인에 없는 글(법제처에서 막 받은 조문)에서 질문에 가장 잘 맞는 항의 첫 줄을 찾는다.
func (q *Query) Best(lines []string) int {
	best, at, unit, sum := -1.0, 0, 0, 0.0
	for i := 0; i <= len(lines); i++ {
		if i == len(lines) || i > 0 && startsUnit(lines[i]) {
			if sum > best {
				best, at = sum, unit
			}
			unit, sum = i, 0
		}
		if i < len(lines) {
			sum += q.LineScore(lines[i])
		}
	}
	return at
}

var rePunishText = regexp.MustCompile(`(?:사형|무기)[^.]{0,30}징역|\d+년 이[하상]의 (?:유기)?징역(?:(?:이나|이거나|나| 또는|,)\s*[^.]{0,60}?벌금)?|[\d,]*\d(?:백|천)?(?:만|억)?\s?원 이하의 (?:벌금|과태료)`)

// Punish 는 벌칙 조문에서 ln 줄에 걸리는 형량을 뽑는다 ("5년 이하의 징역이나 5천만원 이하의 벌금").
func (d *Doc) Punish(ln int) string {
	if d.Art == nil || len(d.Art.Lines) == 0 {
		return ""
	}
	if ln >= len(d.Art.Lines) {
		ln = 0
	}
	for i := ln; i >= 0; i-- {
		if m := rePunishText.FindString(d.Art.Lines[i]); m != "" {
			return m
		}
		if startsUnit(d.Art.Lines[i]) {
			break
		}
	}
	return ""
}

// Names 는 질문에서 알아본 말들 (질문에 나온 순서).
func (q *Query) Names() []string {
	o := []string{}
	for _, t := range q.Terms {
		o = append(o, t.Name)
	}
	return o
}

// CoverOf 는 색인에 없는 글이 질문의 뜻을 얼마나 담았는지 (0~1).
func (q *Query) CoverOf(ix *Index, title, text string) float64 {
	a, b := Squash(title), Squash(text)
	tot, got := 1e-9, 0.0
	for i := range q.Terms {
		t := &q.Terms[i]
		w := t.Weight * math.Pow(math.Max(t.idf, 0.5), 0.9)
		tot += w
		got += w * math.Max(hitIn(a, t), hitIn(b, t))
	}
	for _, l := range q.Lost {
		tot += 5
		if strings.Contains(a, l) || strings.Contains(b, l) {
			got += 5
		}
	}
	return got / tot
}

// NameAt 은 글에 나온 법령 이름의 자리.
type NameAt struct{ Stat, From, To int }

func (ix *Index) NamesIn(text string) []NameAt {
	var o []NameAt
	for _, s := range ix.lawNamesIn(text) {
		o = append(o, NameAt{s.ru, s.a, s.b})
	}
	sort.Slice(o, func(i, j int) bool { return o[i].From < o[j].From })
	return o
}

// Open 은 펼쳐 보일 하위 조문의 수 (많아야 n).
func (g *Group) Open(n int) int {
	c := 0
	for _, k := range g.Kids {
		if c >= n || k.pick < tune.kid*g.Score {
			break
		}
		c++
	}
	return c
}

// Swap: 근거 조문보다 하위 조문이 훨씬 잘 맞는가
func (g *Group) Swap() bool {
	return !g.fixed && len(g.Kids) > 0 && (g.Kids[0].lead || g.Hub.Score < 0.55*g.Kids[0].Score)
}

// Link 는 어떤 조문과 이어진 조문.
type Link struct {
	Doc  *Doc
	Role string
	Line int // 그 조문을 가리키는 줄
}

// Links 는 이 조문을 가리키는 같은 법령의 조문을 역할별로 모은다 (기준·신고·취소·처분·벌칙·준용·의제).
func (ix *Index) Links(d *Doc, per int) []Link {
	var o []Link
	n := map[string]int{}
	seen := map[int]bool{d.ID: true}
	add := func(id, ln int) {
		x := &ix.Docs[id]
		if seen[id] || x.Stat != d.Stat || x.junk || x.Art == nil {
			return
		}
		r := x.Role()
		if r == "" || n[r] >= per {
			return
		}
		seen[id] = true
		n[r]++
		o = append(o, Link{x, r, ln})
	}
	for _, r := range d.Pens {
		add(r.Doc, r.Line)
	}
	for _, r := range d.By {
		add(r.Doc, r.Line)
	}
	sort.SliceStable(o, func(a, b int) bool { return roleRank(o[a].Role) < roleRank(o[b].Role) })
	return o
}

// Heavy 는 질문에서 가장 무거운 법률 용어 n개. Heavier 는 두 글자 낱말까지 넣는다.
func (q *Query) Heavy(n int) []string   { return q.heavy(n, 3) }
func (q *Query) Heavier(n int) []string { return q.heavy(n, 2) }

func (q *Query) heavy(n, least int) []string {
	type x struct {
		s string
		w float64
	}
	var xs []x
	for _, t := range q.Terms {
		name := t.Name
		if strings.ContainsAny(name, "ㆍ ") && len(t.Alts) > 0 {
			name = t.Alts[0].w
		}
		if t.Known && !t.ask && utf8.RuneCountInString(name) >= least && utf8.RuneCountInString(name) <= 9 {
			xs = append(xs, x{name, t.Weight * t.idf})
		}
	}
	sort.SliceStable(xs, func(a, b int) bool { return xs[a].w > xs[b].w })
	var o []string
	for _, y := range xs {
		if len(o) < n && y.w > 4 {
			o = append(o, y.s)
		}
	}
	return o
}

// Touch 는 글이 질문의 뜻 가운데 몇 가지를 건드리는지, 건드릴 수 있는 것이 몇 가지인지 센다. 묻는 말("기한", "대상")은 세지 않는다.
func (q *Query) Touch(s string) (hit, all int) {
	s = Squash(s)
	for i := range q.Terms {
		t := &q.Terms[i]
		if t.ask {
			continue
		}
		all++
		if hitIn(s, t) >= 0.7 {
			hit++
		}
	}
	return
}

// Weighty: 그 이름의 뜻이 질문에서 무겁게 다뤄지는지
func (q *Query) Weighty(name string) bool {
	top, v := 0.0, 0.0
	for _, t := range q.Terms {
		w := t.Weight * t.idf
		top = math.Max(top, w)
		if t.Name == name {
			v = w
		}
	}
	return v > 0 && v >= 0.33*top
}
