package main

import (
	"regexp"
	"strconv"
	"strings"
	"unicode/utf8"

	"lawfinder/lawidx"
)

// 요점: 가장 가까운 조문에서 해야 할 일·기한·금액·예외·벌칙에 해당하는 구절을 그대로 옮겨 온다.
// 뜻을 풀어 쓰거나 지어내지 않는다. 괄호 속 풀이와 긴 앞부분만 줄이고, 구절마다 어느 조문에서 왔는지 붙인다.

type BriefRow struct {
	Label string `json:"label"`
	Text  string `json:"text"`
	Art   string `json:"art"`
	Key   string `json:"key"`
}

var (
	reDutyV  = regexp.MustCompile(`[가-힣]*(?:여야|아야|어야|해야|워야|내야|려야|춰야) (?:한다|하며|하고|하되)`)
	reBanV   = regexp.MustCompile(`[가-힣]*(?:서는|서도) 아니 ?된다|[가-힣]+ 수 없다|[가-힣]*지 (?:못한다|아니한다)|금지한다`)
	reMayV   = regexp.MustCompile(`[가-힣]+ 수 있다`)
	reDeemV  = regexp.MustCompile(`받은 것으로 본다`)
	reEndV   = regexp.MustCompile(`[가-힣]+다(?:\.|$)`)
	reTermV  = regexp.MustCompile(`\d+(?:일|개월|년|시간|주일?|근무시간)\s?(?:마다|이내|안에|전까지|전에|이상|이하|이전|의 범위|간|동안|을 넘|으로 (?:한다|하되|하며))|지체 없이|즉시`)
	reMoneyV = regexp.MustCompile(`[\d,]*\d(?:천|백)?(?:만|억)?\s?원|\d+분의\s?[\d.]+|[\d.]+퍼센트`)
	reAreaV  = regexp.MustCompile(`[\d,]*\d(?:만)?\s?(?:제곱미터|미터)`)
	reParen  = regexp.MustCompile(`\([^()]{5,}\)`)
	reMarkV  = regexp.MustCompile(`^(?:[①-⑳㉑-㉟]|\d+(?:의\d+)?\.|[가-하]\.|\d+\)|[가-하]\))\s*`)
)

// tidy 는 항 번호와 괄호 속 풀이를 떼고, 본문과 "다만" 뒤를 나눈다.
func tidy(l string) (main, except string) {
	for i := 0; i < 2; i++ {
		l = reParen.ReplaceAllString(l, "") // 겹친 괄호까지
	}
	l = reMarkV.ReplaceAllString(strings.Join(strings.Fields(l), " "), "")
	if a, b, ok := strings.Cut(l, "다만, "); ok {
		return strings.TrimSpace(a), "다만, " + b
	}
	return l, ""
}

// clip 은 길면 뒤쪽(서술부)을 남기고 앞을 끊는다. 어디부터 끊어도 말이 되는 자리를 고른다.
func clip(s string, max int) string {
	r := []rune(strings.TrimSpace(s))
	if len(r) <= max {
		return string(r)
	}
	for _, d := range []string{", ", "자는 ", "장은 ", "경우에는 ", "때에는 ", "경우 ", "에 대하여 ", "에 따라 ", " "} {
		t := string(r[len(r)-max:])
		if i := strings.Index(t, d); i >= 0 && utf8.RuneCountInString(t[i+len(d):]) >= 24 {
			return "…" + t[i+len(d):]
		}
	}
	return "…" + string(r[len(r)-max:])
}

func firstSentence(s string) string {
	if i := strings.Index(s, "다. "); i > 0 {
		return s[:i+len("다.")]
	}
	return s
}

// around 는 걸린 자리(a~b)가 든 절을 앞뒤로 넓혀 읽을 만하게 자른다.
func around(s string, a, b int) string {
	from := 0
	if i := strings.LastIndex(s[:a], "다. "); i >= 0 {
		from = i + len("다. ")
	}
	end := len(s)
	if i := strings.Index(s[b:], "다."); i >= 0 {
		end = b + i + len("다.")
	}
	tail := s[b:end]
	if utf8.RuneCountInString(tail) > 60 {
		cut := string([]rune(tail)[:60])
		if i := strings.LastIndexAny(cut, " ,"); i > 0 {
			cut = cut[:i]
		}
		tail = strings.TrimRight(cut, " ,") + "…"
	}
	return clip(s[from:b], 120-utf8.RuneCountInString(tail)) + tail
}

func unitNo(lines []string, i int) string {
	for ; i >= 0 && i < len(lines); i-- {
		r, _ := utf8.DecodeRuneInString(lines[i])
		if r >= 0x2460 && r <= 0x32BF {
			return " " + string(r)
		}
	}
	return ""
}

// paraIn 은 벌칙 줄이 그 조문의 몇 항을 위반한 것인지 적었는지 본다. 항을 적지 않았으면 nil.
func paraIn(line string, no, br int) (out []int) {
	art := "제" + strconv.Itoa(no) + "조"
	if br > 0 {
		art += "의" + strconv.Itoa(br)
	}
	for from := 0; ; {
		i := strings.Index(line[from:], art)
		if i < 0 {
			return
		}
		from += i + len(art)
		rest := line[from:]
		if br == 0 && strings.HasPrefix(rest, "의") && len(rest) > 3 && rest[3] >= '0' && rest[3] <= '9' {
			continue // 제35조의2
		}
		m := reParaNo.FindString(rest)
		for _, x := range reNum.FindAllString(m, -1) {
			n, _ := strconv.Atoi(x)
			out = append(out, n)
		}
	}
}

var (
	reParaNo = regexp.MustCompile(`^(?:제\d+항(?:부터 |까지|ㆍ| 및 | 또는 |, )*)+`)
	reNum    = regexp.MustCompile(`\d+`)
	reViol   = regexp.MustCompile(`^(?:다음 각 호|제1항)`)
)

func paraNo(lines []string, unit int) int {
	if unit < 0 || unit >= len(lines) {
		return 0
	}
	r, _ := utf8.DecodeRuneInString(lines[unit])
	if r >= 0x2460 && r <= 0x2473 {
		return int(r-0x2460) + 1
	}
	return 0
}

// lender 는 질문이 이 조문을 끌어다 쓰는(준용) 대상의 이야기인지 본다.
// 시ㆍ도지정문화유산의 현상변경처럼 국가지정 조문을 바꿔 읽어야 하는 경우다.
func lender(ix *lawidx.Index, q *lawidx.Query, act *lawidx.Group, gs []*lawidx.Group) (*lawidx.Doc, int) {
	hub := act.Hub.Doc
	para := paraText(hub, act.Hub.Unit)
	own, best := q.LineScore(para), 0.5
	var bd *lawidx.Doc
	bl := 0
	for _, l := range ix.Links(hub, 4) {
		if l.Role != "준용" || l.Line >= len(l.Doc.Art.Lines) {
			continue
		}
		t := l.Doc.Art.Lines[l.Line]
		v := q.LineScore(t+" "+para) - own
		for i, g := range gs {
			if i < 3 && g.Hub.Doc == l.Doc && q.LineScore(t) > 0 {
				v += 1 // 그 준용 조문이 앞자리에 함께 나왔다
			}
		}
		if v > best {
			best, bd, bl = v, l.Doc, l.Line
		}
	}
	return bd, bl
}

// focus 는 준용 대상의 질문이면, 준용 조문이 가리키는 항을 보여줄 항으로 삼는다.
func focus(ix *lawidx.Index, q *lawidx.Query, gs []*lawidx.Group) {
	if len(gs) == 0 || gs[0].Hub.Doc.Art == nil {
		return
	}
	h := gs[0].Hub
	d, ln := lender(ix, q, gs[0], gs)
	if d == nil {
		return
	}
	for _, g := range gs { // 준용 조문이 함께 나왔으면 끌어다 쓰는 항을 보인다
		if g.Hub.Doc == d {
			for g.Hub.Unit = ln; g.Hub.Unit > 0 && paraNo(d.Art.Lines, g.Hub.Unit) == 0; {
				g.Hub.Unit--
			}
		}
	}
	ps := paraIn(d.Art.Lines[ln], h.Doc.Art.No, h.Doc.Art.Br)
	for _, p := range ps {
		if p == paraNo(h.Doc.Art.Lines, h.Unit) {
			return
		}
	}
	if len(ps) > 0 {
		for i := range h.Doc.Art.Lines {
			if paraNo(h.Doc.Art.Lines, i) == ps[0] {
				h.Unit = i
				return
			}
		}
	}
}

func brief(ix *lawidx.Index, q *lawidx.Query, gs []*lawidx.Group) []BriefRow {
	out := []BriefRow{}
	if len(gs) == 0 {
		return out
	}
	// 벌칙을 물으면 벌칙 조문이 앞에 온다. 해야 할 일은 그 벌칙이 가리키는 조문에서 뽑는다.
	var act, pen *lawidx.Group
	for _, g := range gs {
		if g.Hub.Doc.IsPenalty() {
			if pen == nil {
				pen = g
			}
		} else if act == nil {
			act = g
		}
	}
	if pen != nil && gs[0] == pen {
	find:
		for _, g := range gs {
			if g.Hub.Doc.IsPenalty() {
				continue
			}
			for _, l := range ix.Links(g.Hub.Doc, 9) {
				if l.Doc == pen.Hub.Doc {
					act = g
					break find
				}
			}
		}
	}
	has := map[string]bool{}
	add := func(label, text string, d *lawidx.Doc, ln int) bool {
		text = strings.TrimSpace(text)
		if text == "" || has[label] || len(out) >= 6 {
			return false
		}
		for _, r := range out { // 같은 구절을 이름만 바꿔 두 번 보이지 않는다
			x, y := squash(strings.Trim(r.Text, "….")), squash(strings.Trim(text, "…."))
			if strings.Contains(x, y) || strings.Contains(y, x) {
				return false
			}
		}
		has[label] = true
		no := ""
		if d.Art != nil {
			no = unitNo(d.Art.Lines, ln)
		}
		out = append(out, BriefRow{label, text, ix.ShortOf(d.Stat) + " " + d.Label() + no, artKey(ix.StatOf(d).Name, d)})
		return true
	}
	punish := func(d *lawidx.Doc, ln int, also string) {
		p := d.Punish(ln)
		if p == "" {
			return
		}
		v := ""
		if ln < len(d.Art.Lines) {
			v, _ = tidy(d.Art.Lines[ln])
			if reViol.MatchString(v) || strings.Contains(v, p) {
				v = ""
			}
		}
		if v = truncate(v, 80); v != "" && also != "" {
			v += " / " + also
		} else if v == "" {
			v = also
		}
		if v != "" {
			p += " — " + v
		}
		add("어기면", p, d, ln)
	}
	in := q.Intent
	if pen != nil && gs[0] == pen && q.Lead && act != nil {
		// 구역 조문의 어느 항 이야기인지에 맞는 줄부터
		if bd, bl := penaltyOf(ix, q, act.Hub.Doc, act.Hub.Unit); bd != nil {
			punish(bd, bl, otherPens(act.Hub.Doc, bd, bl))
		}
	} else if pen != nil && gs[0] == pen {
		// 벌칙 조문 안에서 질문에 가장 가까운 줄
		d, best, at := pen.Hub.Doc, 0.0, pen.Hub.Unit
		if d.Art != nil {
			for i, l := range d.Art.Lines {
				if i < pen.Hub.Unit || i > pen.Hub.Unit && paraNo(d.Art.Lines, i) > 0 {
					continue
				}
				if v := q.LineScore(l); v > best {
					best, at = v, i
				}
			}
			punish(d, at, "")
		}
	}
	if act == nil {
		return out
	}
	// 볼 조문: 근거 조문과 펼쳐 보이는 하위 조문
	hs := []*lawidx.Hit{act.Hub}
	for i := 0; i < act.Open(2); i++ {
		hs = append(hs, act.Kids[i])
	}
	if act.Swap() {
		hs[0], hs[1] = hs[1], hs[0]
	}
	// 묻는 것이 분명하면(기한·금액·면적) 그 숫자가 질문의 말 가까이에 있는 구절을 찾는다.
	wide := append([]*lawidx.Hit{}, hs...)
	for i, g := range gs {
		if g != act && i < 3 && g.Score >= 0.6*gs[0].Score && !g.Hub.Doc.IsPenalty() {
			wide = append(wide, g.Hub)
		}
	}
	find := func(label string, re *regexp.Regexp) {
		best, bt := 0.0, ""
		var bd *lawidx.Doc
		bl := 0
		for n, h := range wide {
			if h.Doc.Art == nil {
				continue
			}
			for i, l := range h.Doc.Art.Lines {
				a, b := tidy(l)
				for _, s := range []string{a, b} {
					for _, m := range re.FindAllStringIndex(s, 6) {
						w := q.LineScore(cutAround(s, m[0], m[1], 32))
						if w == 0 {
							continue
						}
						if strings.HasPrefix(s[strings.LastIndex(s[:m[0]], "다. ")+1:], ". 이 경우") {
							w *= 0.8 // 앞 문장에 딸린 말
						}
						w += 0.3*q.LineScore(l) + 0.15*q.LineScore(h.Doc.Title)
						w *= 1 - 0.07*float64(min(n, 4))
						if h.Doc.Fam != act.Hub.Doc.Fam {
							w *= 0.55
						}
						if w > best {
							best, bt, bd, bl = w, around(s, m[0], m[1]), h.Doc, i
						}
					}
				}
			}
		}
		if bd != nil {
			if t := siblings(bd.Art.Lines, bl, re); t != "" {
				bt = t
			}
			add(label, bt, bd, bl)
		}
	}
	if in&lawidx.Deemed != 0 {
		for _, h := range hs {
			if h.Doc.Art == nil {
				continue
			}
			for i, l := range h.Doc.Art.Lines {
				s, _ := tidy(l)
				if m := reDeemV.FindStringIndex(s); m != nil && q.LineScore(l) > 0 {
					add("의제", around(s, m[0], m[1]), h.Doc, i)
					break
				}
			}
		}
	}
	// 금액·기준이 표에 있으면 표부터
	if in&(lawidx.Amount|lawidx.Criteria) != 0 {
		for _, h := range hs {
			if h.Doc.Tab != nil {
				add("표", h.Doc.TitleText(), h.Doc, 0)
			}
		}
	}
	if in&lawidx.Deadline != 0 {
		find("기한", reTermV)
	}
	if in&lawidx.Amount != 0 {
		find("금액ㆍ비율", reMoneyV)
	}
	if in&lawidx.Area != 0 {
		find("면적ㆍ거리", reAreaV)
	}
	// 가장 가까운 항의 본줄기 한 구절
	duty := false
	if d := hs[0].Doc; d.Art != nil && hs[0].Unit < len(d.Art.Lines) {
		unit := hs[0].Unit
		main, except := tidy(d.Art.Lines[unit])
		if label, t := mainClause(main); label != "" {
			duty = label == "해야 할 일" || label == "금지"
			add(label, t, d, unit)
		}
		if except != "" && (!strings.Contains(except, "다음 각 호") || in&lawidx.Exempt != 0 || q.LineScore(except) > 0.5*q.LineScore(main)) {
			add("예외", truncate(firstSentence(except), 130), d, unit)
		}
		// 이 항을 어겼을 때의 벌칙만 붙인다. 행정청이 '할 수 있다'는 조문에는 붙이지 않는다.
		if duty || in&(lawidx.Penalty|lawidx.Breach) != 0 {
			if bd, bl := penaltyOf(ix, q, d, unit); bd != nil {
				punish(bd, bl, otherPens(d, bd, bl))
			}
		}
	}
	if d, ln := lender(ix, q, act, gs); d != nil {
		s, _ := tidy(d.Art.Lines[ln])
		add("준용", lends(s, act.Hub.Doc.Label()), d, ln)
	}
	// 첫 조문에서 나온 것이 하나뿐이면, 비슷하게 가깝거나 빠진 말을 채워 주는 다음 조문의 본줄기도 한 구절씩
	near := nearest(gs)
	have := map[string]bool{}
	for _, h := range hs {
		for _, t := range h.Terms {
			have[t] = true
		}
	}
	for i, g := range gs {
		if len(out) == 0 || len(out) > 2 || i > 3 {
			break
		}
		d := g.Hub.Doc
		if g == act || d.Art == nil || d.IsPenalty() || g.Score < 0.4*gs[0].Score || g.Hub.Unit >= len(d.Art.Lines) || out[0].Label == d.Label() {
			continue
		}
		fills := false
		for _, t := range g.Hub.Terms {
			fills = fills || !have[t] && q.Weighty(t)
		}
		if !fills && !(near[i] && len(out) == 1 && d.Fam != act.Hub.Doc.Fam) {
			continue
		}
		main, _ := tidy(d.Art.Lines[g.Hub.Unit])
		if _, t := mainClause(main); t != "" {
			label := d.Label()
			if d.Fam >= 0 && d.Fam != act.Hub.Doc.Fam {
				label = ix.Fams[d.Fam].Short // 다른 법률의 이야기면 법률 이름으로 부른다
			}
			add(label, t, d, g.Hub.Unit)
		}
	}
	for _, h := range hs {
		if h.Doc.Art == nil {
			continue
		}
		for i, l := range h.Doc.Art.Lines {
			s, _ := tidy(l)
			if m := strings.Index(s, "조례로 정"); m >= 0 && q.LineScore(l) > 0 {
				add("조례 확인", around(s, m, m+len("조례로 정")), h.Doc, i)
				break
			}
		}
	}
	return out
}

// paraText 는 unit 줄에서 시작하는 항 전체의 글.
func paraText(d *lawidx.Doc, unit int) string {
	if d.Art == nil || unit >= len(d.Art.Lines) {
		return ""
	}
	b := unit + 1
	for b < len(d.Art.Lines) && paraNo(d.Art.Lines, b) == 0 {
		b++
	}
	return strings.Join(d.Art.Lines[unit:b], " ")
}

var reArtList = regexp.MustCompile(`제\d+조(?:의\d+)?(?:제\d+항)?(?:[ㆍ,및부터까지단서본문\s]|제\d+조(?:의\d+)?|제\d+항)*제\d+(?:조(?:의\d+)?(?:제\d+항)?|항)(?:까지)?`)

// lends 는 준용 조문이 길게 늘어놓은 조문 번호를 "제35조 등" 으로 줄이고, 무엇을 무엇으로 바꿔 읽는지까지 보인다.
func lends(s, art string) string {
	if reArtList.MatchString(s) {
		s = reArtList.ReplaceAllString(s, art+" 등")
		s = strings.NewReplacer(art+" 등를", art+" 등을", art+" 등는", art+" 등은").Replace(s)
	}
	return truncate(s, 170)
}

// siblings 는 "가. 4억원 이하인 공사 / 나. 2천만원 이하인 물품" 처럼 나란히 놓인 호·목을 이어 붙인다.
func siblings(lines []string, at int, re *regexp.Regexp) string {
	lv := markLevel(lines[at])
	if lv == 0 {
		return ""
	}
	from := at
	for from > 0 && at-from < 2 && markLevel(lines[from-1]) == lv {
		from--
	}
	var out []string
	for i := from; i < len(lines) && markLevel(lines[i]) == lv && len(out) < 3; i++ {
		s, _ := tidy(lines[i])
		if re.MatchString(s) {
			out = append(out, truncate(strings.TrimSuffix(s, "."), 95))
		}
	}
	if len(out) < 2 {
		return ""
	}
	return strings.Join(out, " / ")
}

var reLevels = []*regexp.Regexp{regexp.MustCompile(`^[①-⑳㉑-㉟]`), regexp.MustCompile(`^\d+(?:의\d+)?\.`), regexp.MustCompile(`^[가-하]\.`), regexp.MustCompile(`^\d+\)`), regexp.MustCompile(`^[가-하]\)`)}

// markLevel: 0 항(또는 첫머리), 1 호, 2 목, 3 세목
func markLevel(l string) int {
	for i, re := range reLevels {
		if re.MatchString(l) {
			return i
		}
	}
	return 0
}

// penaltyOf 는 d 의 unit 항을 어겼을 때 걸리는 벌칙 조문과 그 줄.
func penaltyOf(ix *lawidx.Index, q *lawidx.Query, d *lawidx.Doc, unit int) (*lawidx.Doc, int) {
	var bd *lawidx.Doc
	bl, bv := 0, 0.0
	if d.Art == nil {
		return nil, 0
	}
	for _, r := range d.Pens { // 한 벌칙 조문이 여러 줄로 가리키기도 한다 (제1항 위반은 3년, 제3항 위반은 2년)
		x := &ix.Docs[r.Doc]
		if x.Stat != d.Stat || !x.IsPenalty() || x.Art == nil || r.Line >= len(x.Art.Lines) || x.Punish(r.Line) == "" {
			continue
		}
		t := x.Art.Lines[r.Line]
		v := 1 + q.LineScore(t)
		if ps := paraIn(t, d.Art.No, d.Art.Br); len(ps) > 0 {
			same := false
			for _, p := range ps {
				same = same || p == paraNo(d.Art.Lines, unit)
			}
			if !same {
				continue
			}
			v *= 1.3
		}
		if v > bv {
			bd, bl, bv = x, r.Line, v
		}
	}
	return bd, bl
}

// otherPens 는 같은 조문의 다른 항을 어겼을 때 형량이 다르면 알려 준다
// (고도육성법 제11조: 특별보존지구인 제1항은 3년, 보존육성지구인 제3항은 2년).
func otherPens(d, bd *lawidx.Doc, bl int) string {
	if d.Art == nil {
		return ""
	}
	mine, has := bd.Punish(bl), map[int]bool{}
	for _, p := range paraIn(bd.Art.Lines[bl], d.Art.No, d.Art.Br) {
		has[p] = true
	}
	if len(has) == 0 {
		return ""
	}
	var out []string
	for _, r := range d.Pens {
		if r.Doc != bd.ID || r.Line == bl || r.Line >= len(bd.Art.Lines) {
			continue
		}
		p := bd.Punish(r.Line)
		for _, n := range paraIn(bd.Art.Lines[r.Line], d.Art.No, d.Art.Br) {
			if !has[n] && p != "" && p != mine && len(out) < 2 {
				has[n] = true
				out = append(out, "제"+strconv.Itoa(n)+"항을 어기면 "+p)
			}
		}
	}
	return strings.Join(out, ", ")
}

// mainClause 는 항의 첫 문장에서 서술부까지를 옮기고, 무엇에 관한 말인지 갈래를 붙인다.
func mainClause(main string) (label, text string) {
	s := firstSentence(main)
	at, end := len(s)+1, 0
	for _, x := range []struct {
		label string
		re    *regexp.Regexp
	}{{"해야 할 일", reDutyV}, {"금지", reBanV}, {"할 수 있는 일", reMayV}, {"내용", reEndV}} {
		if m := x.re.FindStringIndex(s); m != nil && m[0] < at {
			at, end, label = m[0], m[1], x.label
		}
	}
	if label == "" || strings.Contains(s[:end], "다음 각 호와 같") {
		return "", ""
	}
	t := clip(s[:end], 120)
	if !strings.HasSuffix(t, "다") && !strings.HasSuffix(t, "다.") {
		t += " …"
	}
	return label, t
}

func cutAround(s string, a, b, n int) string {
	x, y := []rune(s[:a]), []rune(s[b:])
	if len(x) > n {
		x = x[len(x)-n:]
	}
	if len(y) > n {
		y = y[:n]
	}
	return string(x) + s[a:b] + string(y)
}
