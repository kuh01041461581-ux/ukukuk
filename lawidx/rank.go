package lawidx

import (
	"fmt"
	"math"
	"regexp"
	"runtime"
	"sort"
	"strings"
	"sync"
	"unicode/utf8"
)

// Hit 은 찾은 조문 하나.
type Hit struct {
	Doc   *Doc
	Score float64
	Cover float64  // 질문의 뜻 가운데 이 조문이 담은 비율
	Unit  int      // 가장 잘 맞는 항이 시작하는 줄
	Terms []string // 걸린 말
	Why   string   // "" 직접 맞음, "벌칙", "처분"
	pick  float64
	lead  bool // 검토 목록에 적힌 하위 조문
	at    bool // 보여줄 항(Unit)이 정해져 있다
}

// Group 은 근거 법률 조문 하나와 거기서 이어지는 시행령·시행규칙·별표.
type Group struct {
	Hub   *Hit
	Kids  []*Hit
	Rels  []*Hit // 이 조문을 가리키는 같은 법의 조문 (허가기준, 취소, 신고, 벌칙…). 따로 물은 것이 아니면 여기로 접는다
	Score float64
	fixed bool // 검토 목록이 근거 조문을 가리킨다. 하위 조문과 자리를 바꾸지 않는다
}

type Options struct {
	Prefer   map[int]bool    // 조금 앞세울 법률 묶음 (즐겨찾기 법령)
	Stats    map[int]bool    // 이 법령들 안에서만 (nil 이면 전체)
	Boost    map[int]float64 // 문서 → 덧점 (법제처 의미검색 순위 등)
	MaxGroup int
	Extra    []*Doc // 색인에 없는 법령의 조문 (법제처 검색 결과). ID 는 -1
}

var (
	reDays    = regexp.MustCompile(`\d+(?:일|개월|년|시간)(?:이내|전까지|이상|간|을|의범위|이|마다|동안)|지체없이|즉시|\d+일`)
	reMoney   = regexp.MustCompile(`\d[\d,]*(?:만|천만|억)?원|\d+(?:퍼센트|%)|상한액|가액범위`)
	reArea    = regexp.MustCompile(`\d[\d,]*(?:만)?제곱미터|\d+미터`)
	reInParen = regexp.MustCompile(`\([^()]*\)`)
	reDueBy   = regexp.MustCompile(`(?:이내에|전까지|전에|지체없이)[^\n.]{0,80}?(?:하여야|해야)(?:한다|하며|하고)|\d+(?:일|개월|년)(?:이내|이상)?(?:으로|로)한다`)
	reDeleg   = regexp.MustCompile(`^[^\n]{0,200}(?:령으로|조례로|규칙으로)[^\n]{0,40}?정(?:한다|하여야한다|해야한다)|^[^\n]{0,160}정하여고시`)
	reDespite = regexp.MustCompile(`^.{0,40}?제\d+항(?:부터제\d+항까지)?(?:본문|단서|전단|후단)?(?:의규정)?에도불구하고`)
	reDepend  = regexp.MustCompile(`^.{0,60}?제\d+항(?:제\d+호)?(?:본문|단서|전단|후단)?(?:에따|에해당|및|또는|부터|각호)`)
	// "…하려는 자는 … 허가를 받아야 한다" 처럼 그 조문의 본규칙이 되는 항
	reDoorway = regexp.MustCompile(`(?:하려는|려는|하고자하는)(?:자|경우)[^\n]{0,420}?(?:허가|신고|승인|등록|신청|협의|인가|검사)[^\n]{0,90}?(?:받아야|하여야|해야)`)
	rePunish  = regexp.MustCompile(`징역|벌금에처|과태료를부과|벌금형을과`)
	reSanct   = regexp.MustCompile(`원상회복|이행강제금|행위의중지|시정을명|취소할수있|취소하여야|정지를명|공사를중지|환수하|변상금|과징금|대집행`)
	reFill    = regexp.MustCompile(`등의|등에|등을|등이|에대한|에관한|에따른|에의한|으로인한|할수있는경우|[의등및과와을를에ㆍ,()]`)
	reBare    = regexp.MustCompile(`^(?:허가|승인|신고|인가|지정|등록|변경|취소)?(?:사항|준용규정|준용|절차|기준|등)?$`)
)

const unitMark = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳㉑㉒㉓㉔㉕㉖㉗㉘㉙㉚"

func startsUnit(l string) bool {
	r, _ := utf8.DecodeRuneInString(l)
	return r >= 0x2460 && r <= 0x32BF && strings.ContainsRune(unitMark, r)
}

// in 은 표현이 글에 있는지. not 에 적힌 말("역사적") 속에만 있으면 없는 것으로 본다.
func (x *alt) in(s string) bool {
	if !strings.Contains(s, x.w) {
		return false
	}
	return len(x.not) == 0 || x.count(s) > 0
}

func (x *alt) count(s string) int {
	n := strings.Count(s, x.w)
	for _, w := range x.not {
		n -= strings.Count(s, w)
	}
	return n
}

// hitIn 은 뜻이 글에 얼마나 들어 있는지. 띄어 쓴 합성어도 잡는다.
func hitIn(s string, tm *Term) float64 {
	best := 0.0
	for i := range tm.Alts {
		if v := tm.Alts[i].v; v > best && tm.Alts[i].in(s) {
			best = v
		}
	}
	if best < 0.8 && len(tm.parts) > 1 {
		if p := partsHit(s, tm.parts); p > best {
			best = p
		}
	}
	return best
}

// partsHit: 도로|점용|허가 → "도로의점용허가" 0.95, 순서대로 가까이 0.8, 흩어져 있으면 낮게
func partsHit(s string, parts []string) float64 {
	n := 0
	for _, p := range parts {
		if strings.Contains(s, p) {
			n++
		}
	}
	if n < len(parts) {
		if n == 0 || len(parts) < 3 {
			return 0
		}
		return 0.3 * float64(n) / float64(len(parts))
	}
	first := parts[0]
	for from := 0; from < len(s); {
		i := strings.Index(s[from:], first)
		if i < 0 {
			break
		}
		pos := from + i + len(first)
		gapTot, ok := 0, true
		for _, p := range parts[1:] {
			end := min(len(s), pos+len(p)+18)
			j := strings.Index(s[pos:end], p)
			if j < 0 {
				ok = false
				break
			}
			gapTot += j
			pos += j + len(p)
		}
		if ok {
			if gapTot <= 6 {
				return 0.95
			}
			return 0.8
		}
		from += i + len(first)
	}
	return 0.4
}

func countIn(s string, tm *Term) float64 {
	n := 0.0
	for i := range tm.Alts {
		n += tm.Alts[i].v * float64(max(0, tm.Alts[i].count(s)))
	}
	if n == 0 && len(tm.parts) > 1 {
		n = partsHit(s, tm.parts)
	}
	return n
}

// tune 은 순위 계산의 비중. 연습용 질문으로 맞췄다.
var tune = struct {
	vTitle, vOwn, vAct, vAns, vNth, vDoor, vDep, vHead float64 // 보여줄 항 고르기
	title, prec, unit, near, act, dens, head           float64
	local                                              float64 // 그 법률 안에서 흔한 말의 비중을 낮추는 정도
	law                                                float64 // 법령 이름에 든 말을 제목에 든 것처럼 보는 정도
	auth                                               float64 // 다른 법률이 많이 가리키는 기본법을 앞세우는 정도
	prior, subj                                        float64
	chain, chainAll                                    float64
	cutSame, cutOther                                  float64
	aspect                                             float64
	kid, more, item                                    float64
}{
	vTitle: 1, vOwn: 0.3, vAct: 0.15, vAns: 2.2, vNth: 0.03, vDoor: 1.22, vDep: 0.84, vHead: 1.1,
	title: 0.25, prec: 0.12, unit: 0.34, near: 0.09, act: 0.07, dens: 0.04, head: 0.06,
	local: 0.35, law: 0.8, auth: 0.10, prior: 0.48, subj: 0.15, chain: 0.65, chainAll: 0.25,
	cutSame: 0.40, cutOther: 0.70, aspect: 0.5, kid: 0.45, more: 1.0, item: 0.15,
}

type docEval struct {
	s, cover float64
	near     float64
	unit     int
	hits     uint32
}

// search 는 질문 하나를 푸는 동안 쓰는 표.
type search struct {
	ix         *Index
	q          *Query
	opt        Options
	docs       []*Doc
	pos        []int32     // 문서 번호 → docs 위치
	th, bh, ch [][]float32 // 제목, 본문, 하위 조문 제목에서 넘어온 것
	W          []float64
	tot, maxW  float64
	df         [][]float64 // 묶음별 낱말이 든 조문 수
	nd         []float64   // 묶음별 조문 수
	fw         [][]float64 // 법률 묶음별 낱말 비중 (합 1). 그 법률에 흔한 말은 가볍다
	law        [][]float64 // 법령 이름에 든 정도 [낱말][묶음]
	fam        []float64   // 묶음별 배수
	ev         []docEval
}

func parallel(n int, f func(a, b int)) {
	k := max(1, min(8, runtime.NumCPU()))
	step := max(1, (n+k*4-1)/(k*4))
	var wg sync.WaitGroup
	sem := make(chan struct{}, k)
	for s := 0; s < n; s += step {
		wg.Add(1)
		sem <- struct{}{}
		go func(a, b int) {
			defer func() { <-sem; wg.Done() }()
			f(a, b)
		}(s, min(s+step, n))
	}
	wg.Wait()
}

// Search 는 질문에 맞는 조문을 찾아 근거 조문별로 묶는다.
func (ix *Index) Search(q *Query, opt Options) []*Group {
	if s := ix.prepare(q, opt); s != nil {
		return s.run()
	}
	return nil
}

func (ix *Index) prepare(q *Query, opt Options) *search {
	if len(q.Terms) == 0 {
		return nil
	}
	s := &search{ix: ix, q: q, opt: opt, pos: make([]int32, len(ix.Docs))}
	for i := range ix.Docs {
		d := &ix.Docs[i]
		s.pos[i] = -1
		if opt.Stats != nil && !opt.Stats[d.Stat] {
			continue
		}
		s.pos[i] = int32(len(s.docs))
		s.docs = append(s.docs, d)
	}
	s.docs = append(s.docs, opt.Extra...)
	if len(s.docs) == 0 {
		return nil
	}
	s.match()
	return s
}

func (s *search) run() []*Group {
	s.chain()
	if s.weigh(); s.tot == 0 {
		return nil
	}
	s.families()
	s.ev = make([]docEval, len(s.docs))
	pass := func(k float64) {
		parallel(len(s.docs), func(a, b int) {
			for i := a; i < b; i++ {
				if e := s.eval(i); k*e.s > s.ev[i].s {
					e.s *= k
					s.ev[i] = e
				}
			}
		})
	}
	pass(1)
	if s.q.sides[0] != 0 { // "A 및 B": 한쪽만 다루는 조문도 본다
		full := s.fw
		for _, skip := range s.q.sides {
			s.weights(skip)
			pass(0.92)
		}
		s.fw = full
	}
	return s.group()
}

// match: 낱말마다 어느 조문에 있는지
func (s *search) match() {
	n := len(s.q.Terms)
	s.th, s.bh, s.ch = make([][]float32, n), make([][]float32, n), make([][]float32, n)
	for t := range s.q.Terms {
		s.th[t], s.bh[t], s.ch[t] = make([]float32, len(s.docs)), make([]float32, len(s.docs)), make([]float32, len(s.docs))
	}
	parallel(len(s.docs), func(a, b int) {
		for i := a; i < b; i++ {
			d := s.docs[i]
			for t := range s.q.Terms {
				tm := &s.q.Terms[t]
				h := hitIn(d.Title, tm)
				if h < 0.9 && d.nick != "" {
					h = math.Max(h, 0.9*hitIn(d.nick, tm))
				}
				s.th[t][i] = float32(h)
				if d.Body != "" {
					s.bh[t][i] = float32(hitIn(d.Body, tm))
				}
			}
		}
	})
}

// chain: 시행령·시행규칙 제목은 근거 조문이 무엇에 관한 것인지 알려 준다.
// ("허가사항"(법 제35조) ← "국가지정문화유산 등의 현상변경 등의 행위"(영 제21조의2))
func (s *search) chain() {
	for t := range s.ch {
		clear(s.ch[t])
	}
	for lv := 2; lv >= 1; lv-- {
		for i, d := range s.docs {
			if d.ID < 0 || d.Level != lv || len(d.Parents) == 0 || d.junk {
				continue
			}
			p := &s.ix.Docs[d.Parents[0]]
			j := s.pos[p.ID]
			if j < 0 || p.Level >= d.Level {
				continue
			}
			v := float32(tune.chain)
			if n := len(p.Kids); n > 12 {
				v *= float32(math.Sqrt(12 / float64(n)))
			}
			for t := range s.ch {
				if x := v * max(s.th[t][i], s.ch[t][i]); x > s.ch[t][j] {
					s.ch[t][j] = x
				}
			}
		}
	}
}

// weigh: 드문 낱말일수록 중요하다
func (s *search) weigh() {
	n := float64(len(s.docs))
	s.W = make([]float64, len(s.q.Terms))
	for t := range s.q.Terms {
		df := 0
		for i := range s.docs {
			if s.th[t][i] >= 0.5 || s.bh[t][i] >= 0.5 {
				df++
			}
		}
		tm := &s.q.Terms[t]
		tm.df = df
		tm.idf = 0
		if df > 0 {
			tm.idf = math.Max(0.15, math.Min(7, math.Log((n+1)/(float64(df)+1))))
		}
		s.W[t] = tm.Weight * math.Pow(tm.idf, 0.9)
		s.tot += s.W[t]
		s.maxW = math.Max(s.maxW, s.W[t])
	}
}

// families: 법률마다 이 질문을 다루는 정도 (전체 범위, 이름의 주제, 업무 지식)
var heritage = map[string]bool{"문화유산법": true, "자연유산법": true, "매장유산법": true, "국가유산영향진단법": true, "근현대문화유산법": true, "국가유산수리법": true, "고도육성법": true, "무형유산법": true, "국가유산기본법": true, "세계유산법": true}

func (s *search) families() {
	ix, nT := s.ix, len(s.W)
	s.law = make([][]float64, nT)
	cov := make([][]float64, len(ix.Fams))
	df := make([][]float64, len(ix.Fams))
	nd := make([]float64, len(ix.Fams))
	for f := range cov {
		cov[f], df[f] = make([]float64, nT), make([]float64, nT)
	}
	for t := range s.W {
		s.law[t] = make([]float64, len(ix.Fams))
		for f := range ix.Fams {
			s.law[t][f] = hitIn(ix.Fams[f].name, &s.q.Terms[t])
			cov[f][t] = s.law[t][f]
		}
	}
	for i, d := range s.docs {
		if d.Fam < 0 {
			continue
		}
		c := cov[d.Fam]
		if d.Tab == nil {
			nd[d.Fam]++
		}
		for t := range s.W {
			h, b := float64(s.th[t][i]), float64(s.bh[t][i])
			if d.Tab == nil && math.Max(h, b) >= 0.5 {
				df[d.Fam][t]++
			}
			if v := math.Max(h, 0.7*b); v > c[t] {
				c[t] = v
			}
		}
	}
	s.facts(cov)
	s.fam = make([]float64, len(ix.Fams))
	subj := make([]float64, len(ix.Fams))
	topCov, topSubj, topPrior := 1e-9, 0.0, 0.0
	named := map[int]bool{}
	for _, i := range s.q.Named {
		named[ix.famOf(i)] = true
	}
	for f := range s.fam {
		for t := range s.W {
			s.fam[f] += s.W[t] * cov[f][t]
		}
		subj[f] = s.q.subjectMatch(ix.Fams[f].subj)
		topCov = math.Max(topCov, s.fam[f])
		topSubj = math.Max(topSubj, subj[f])
		topPrior = math.Max(topPrior, math.Min(1, s.q.Laws[f]))
	}
	for f := range s.fam {
		v := 0.45 + 0.55*s.fam[f]/topCov
		if topSubj >= 0.5 {
			v *= 1 - tune.subj + tune.subj*subj[f]/topSubj
		}
		if topPrior > 0 {
			v *= 1 - tune.prior + tune.prior*math.Min(1, s.q.Laws[f])
		}
		if len(named) > 0 && !s.q.Short && !named[f] {
			v *= 0.7 // 긴 글에 법령 이름이 적혀 있으면 그 법이 본론일 때가 많다
		}
		if !s.q.National {
			v *= ix.Fams[f].twin
		}
		v *= 1 - tune.auth*(1-ix.Fams[f].auth)
		// 어느 법 이야기인지 드러나지 않으면 국가유산 쪽을, 즐겨찾기에 넣어 둔 법령을 조금 앞세운다.
		if topPrior == 0 && heritage[ix.Fams[f].Short] {
			v *= 1.05
		}
		if s.opt.Prefer[f] {
			v *= 1.08
		}
		s.fam[f] = v
	}
	s.df, s.nd = df, nd
	s.weights(0)
}

// facts: 먼저 볼 법률이 정해졌는데 그 법률들 어디에도 안 나오는 말은 쟁점이 아니라 사정이다.
// ("시유지에 무단으로 비닐하우스" → 공유재산법에는 비닐하우스가 없다)
func (s *search) facts(cov [][]float64) {
	var main []int
	for f, v := range s.q.Laws {
		if v >= 0.8 {
			main = append(main, f)
		}
	}
	if len(main) == 0 {
		return
	}
	s.tot, s.maxW = 0, 0
	for t := range s.W {
		best := 0.0
		for _, f := range main {
			best = math.Max(best, cov[f][t])
		}
		if best < 0.4 {
			s.W[t] *= 0.3
		}
		s.tot += s.W[t]
		s.maxW = math.Max(s.maxW, s.W[t])
	}
}

// weights: 묶음별 낱말 비중. skip 에 든 낱말은 뺀다.
func (s *search) weights(skip uint32) {
	nF := len(s.ix.Fams)
	s.fw = make([][]float64, nF+1)
	for f := range s.fw {
		w := make([]float64, len(s.W))
		sum := 0.0
		for t := range w {
			if skip&(1<<uint(t)) != 0 {
				continue
			}
			w[t] = s.W[t]
			if f < nF && s.nd[f] > 0 {
				// 그 법률 거의 모든 조문에 나오는 말("국가유산수리법"의 국가유산수리)로는 조문을 가릴 수 없다.
				l := math.Log((s.nd[f]+1)/(s.df[f][t]+1)) / math.Log(s.nd[f]+2)
				w[t] *= 1 - tune.local*(1-math.Min(1, 1.6*l))
			}
			sum += w[t]
		}
		if sum > 0 {
			for t := range w {
				w[t] /= sum
			}
		}
		s.fw[f] = w
	}
}

func (s *search) eval(i int) docEval {
	var e docEval
	d := s.docs[i]
	nT := len(s.W)
	W := s.fw[len(s.fw)-1]
	if d.Fam >= 0 {
		W = s.fw[d.Fam]
	}
	own, dens, title, cover, core := false, 0.0, 0.0, 0.0, 0.0
	norm := 0.35 + 0.65*float64(len(d.Body))/s.ix.avgLen
	for t := 0; t < nT; t++ {
		h, b, c := float64(s.th[t][i]), float64(s.bh[t][i]), float64(s.ch[t][i])
		lh := 0.0
		if d.Fam >= 0 {
			lh = s.law[t][d.Fam]
		}
		if h == 0 && b == 0 && c == 0 && lh == 0 {
			continue
		}
		title += W[t] * math.Max(math.Max(h, c), tune.law*lh)
		cover += W[t] * math.Max(math.Max(h, b), math.Max(c, 0.6*lh))
		if v := math.Max(h, math.Max(b, c)); v >= 0.4 {
			e.hits |= 1 << uint(t)
			if s.W[t] >= 0.5*s.maxW {
				core = math.Max(core, v)
			}
		}
		if h >= 0.4 || b >= 0.4 {
			own = true
		}
		if b > 0 {
			tf := countIn(d.Body, &s.q.Terms[t])
			dens += W[t] * tf / (tf + 1.1*norm)
		}
	}
	borrow := len(d.Refs) > 0 && (d.uses || d.deem || d.pen)
	if core == 0 && !borrow || !own && !borrow {
		return e // 쟁점 낱말이 하나도 없다
	}
	prec := s.precision(i)

	// 한 항 안에 함께 나오는가. 다른 조문을 가리키면 그 조문이 말하는 것도 함께 본다.
	unit, unitCover, near, act := 0.0, 0.0, 0.0, 0.0
	if d.Body != "" {
		ev := make([]float64, nT)
		s.units(d, func(u string, a, b int) {
			v, c := 0.0, 0.0
			strong := borrow && (strings.Contains(u, "준용") || strings.Contains(u, "것으로본다") || d.pen)
			for t := 0; t < nT; t++ {
				x := 0.0
				if s.bh[t][i] > 0 {
					x = hitIn(u, &s.q.Terms[t])
				}
				ev[t] = x
				if x < 0.9 {
					wr := 0.45
					if strong {
						wr = 0.95
					}
					for _, r := range d.Refs {
						if r.Line < a || r.Line >= b {
							continue
						}
						if j := s.pos[r.Doc]; j >= 0 {
							x = math.Max(x, wr*math.Max(float64(s.th[t][j]), 1.4*float64(s.ch[t][j])))
						}
					}
				}
				if x >= 0.4 && s.W[t] >= 0.5*s.maxW {
					core = math.Max(core, x)
				}
				c += W[t] * x
				x = math.Max(x, 0.75*math.Max(float64(s.th[t][i]), float64(s.ch[t][i])))
				if d.Fam >= 0 {
					x = math.Max(x, 0.45*s.law[t][d.Fam])
				}
				v += W[t] * x
			}
			v += s.q.answers(u, d)
			if v > unit {
				unit, unitCover, e.unit = v, c, a
				near, act = s.phrase(u, ev, W)
			}
		})
	}
	if core == 0 {
		return e
	}
	e.cover = math.Min(1, math.Max(cover, unitCover))
	if borrow && (d.uses || d.deem) && reBare.MatchString(d.Title) {
		title, prec = math.Max(title, 0.8*unitCover), 0.8
	}
	T := &tune
	v := T.title*title*(0.55+0.45*prec) + T.prec*title*prec + T.unit*unit + T.near*near + T.act*act + T.dens*dens
	if s.headed(d.Title) || d.nick != "" && s.headed(d.nick) {
		v += T.head
	}
	if d.Tab != nil {
		v = 0.62*title*(0.6+0.4*prec) + 0.25*cover
	}
	v *= 0.35 + 0.65*e.cover
	if d.Fam >= 0 {
		v *= s.fam[d.Fam]
	} else {
		v *= 0.6
	}
	switch d.Level {
	case 1:
		v *= 0.94
	case 2:
		v *= 0.86
	case 3:
		v *= 0.95
		if s.q.Intent&(Amount|Criteria) != 0 {
			v *= 1.12
		}
	case 4:
		v *= 0.5
		if s.q.Intent&Papers != 0 {
			v *= 1.5
		}
	}
	if d.junk {
		v *= 0.35
	}
	if d.Title == "목적" || d.Title == "정의" {
		v *= 0.6
	}
	if s.q.Intent&Penalty != 0 && d.pen {
		v *= 1.12
	} else {
		for _, st := range sideTitles {
			if strings.Contains(d.Title, st.w) && (st.in == 0 || s.q.Intent&st.in == 0) && !s.q.has(st.w) {
				v *= 0.82
				break
			}
		}
	}
	if d.ID >= 0 {
		v += s.opt.Boost[d.ID]
	}
	e.s, e.near = v, near
	return e
}

// phrase 는 항 안에서 질문의 말들이 한 구절에 모여 있는 정도(near)와,
// 문장 끝 서술부("…육아시간을 사용할 수 있다")에 나오는 정도(act)를 잰다.
func (s *search) phrase(u string, ev, W []float64) (near, act float64) {
	const win = 40 * 3 // 40자
	for len(u) > 0 {
		l := u
		if n := strings.IndexByte(u, '\n'); n >= 0 {
			l, u = u[:n], u[n+1:]
		} else {
			u = ""
		}
		// 서술부
		for rest := l; ; {
			k := strings.Index(rest, "다.")
			end := len(rest)
			if k >= 0 {
				end = k + 3
			}
			from := max(0, end-66)
			for from < end && !utf8.RuneStart(rest[from]) {
				from++
			}
			if strings.HasSuffix(rest[from:end], "다") {
				x := 0.0
				for t := range ev {
					if ev[t] > 0 {
						x += W[t] * hitIn(rest[from:end], &s.q.Terms[t])
					}
				}
				act = math.Max(act, x)
			}
			if k < 0 {
				break
			}
			rest = rest[k+4:]
		}
		// 가장 드문 말 둘레로 창을 놓는다
		best, bw := -1, 0.0
		for t := range ev {
			if ev[t] >= 0.5 && W[t] > bw && s.q.Terms[t].first(l) >= 0 {
				best, bw = t, W[t]
			}
		}
		if best < 0 {
			continue
		}
		for from := 0; ; {
			p := s.q.Terms[best].first(l[from:])
			if p < 0 {
				break
			}
			p += from
			a, b := max(0, p-win), min(len(l), p+win)
			for a < p && !utf8.RuneStart(l[a]) {
				a++
			}
			for b < len(l) && !utf8.RuneStart(l[b]) {
				b++
			}
			x := 0.0
			for t := range ev {
				if ev[t] > 0 {
					x += W[t] * hitIn(l[a:b], &s.q.Terms[t])
				}
			}
			near = math.Max(near, x)
			from = p + 3
		}
	}
	return near, act
}

func (tm *Term) first(s string) int {
	at := -1
	for i := range tm.Alts {
		if tm.Alts[i].v < 0.6 {
			continue
		}
		if k := strings.Index(s, tm.Alts[i].w); k >= 0 && (at < 0 || k < at) {
			at = k
		}
	}
	return at
}

var reTitleTail = regexp.MustCompile(`(?:등의?|및통지|및공고|및고시|의?절차|의?방법|하는경우|할수있는경우)+$`)

// headed: 제목의 중심말(맨 뒤)이 질문의 중심말과 같은가
func (s *search) headed(title string) bool {
	if s.q.head < 0 || title == "" {
		return false
	}
	tm := &s.q.Terms[s.q.head]
	x := reTitleTail.ReplaceAllString(title, "")
	for i := range tm.Alts {
		if tm.Alts[i].v >= 0.9 && (strings.HasSuffix(title, tm.Alts[i].w) || strings.HasSuffix(x, tm.Alts[i].w)) {
			return true
		}
	}
	return false
}

// precision: 제목을 질문의 낱말이 얼마나 설명하나
var reNickNote = regexp.MustCompile(`\([^()]*\)`)

func (s *search) precision(i int) float64 {
	d := s.docs[i]
	p := s.explained(i, d.Title)
	if d.nick != "" {
		for _, x := range strings.FieldsFunc(reNickNote.ReplaceAllString(d.nick, ""), func(r rune) bool { return r == ',' || r == 'ㆍ' }) {
			p = math.Max(p, 0.9*s.explained(i, x))
		}
	}
	return p
}

func (s *search) explained(i int, title string) float64 {
	left, any := title, false
	for t := range s.W {
		if s.th[t][i] <= 0 {
			continue
		}
		any = true
		tm := &s.q.Terms[t]
		for k := range tm.Alts {
			left = strings.ReplaceAll(left, tm.Alts[k].w, "")
		}
		for _, p := range tm.parts {
			left = strings.ReplaceAll(left, p, "")
		}
	}
	if !any {
		return 0
	}
	full := reFill.ReplaceAllString(title, "")
	if len(full) == 0 || len(left) == len(title) {
		return 0
	}
	return 1 - float64(len(reFill.ReplaceAllString(left, "")))/float64(len(full))
}

// units 는 본문을 항으로 나눠 (글, 첫 줄, 끝 줄+1) 을 준다.
func (s *search) units(d *Doc, f func(u string, a, b int)) {
	body := d.Body
	from, start, line := 0, 0, 0
	for p := 0; p < len(body); {
		end := len(body)
		if n := strings.IndexByte(body[p:], '\n'); n >= 0 {
			end = p + n
		}
		if p > from && startsUnit(body[p:]) {
			f(body[from:p-1], start, line)
			from, start = p, line
		}
		line++
		p = end + 1
	}
	f(body[from:], start, line)
}

// answers: 묻는 것(기간, 금액, 대상…)에 답하는 모양의 항을 조금 높인다.
func (q *Query) answers(u string, d *Doc) float64 {
	in, b := q.Intent, 0.0
	if in&Deadline != 0 && reDays.MatchString(u) {
		b += 0.06
	}
	if in&Amount != 0 && reMoney.MatchString(u) {
		b += 0.10
	}
	if in&Area != 0 && reArea.MatchString(u) {
		b += 0.12
	}
	if in&Penalty != 0 && rePunish.MatchString(u) {
		b += 0.05
	}
	if in&Target != 0 && (strings.Contains(u, "다음각호") || strings.Contains(d.Title, "대상") || strings.Contains(d.Title, "범위")) {
		b += 0.04
	}
	if in&Deemed != 0 && strings.Contains(u, "받은것으로본다") {
		b += 0.25
	}
	if in&Exempt != 0 && (strings.Contains(u, "아니할수있다") || strings.Contains(u, "아니하여도") || strings.Contains(u, "그러하지아니하다") || strings.Contains(u, "생략할수있다") || strings.Contains(u, "제외한다")) {
		b += 0.05
	}
	return b
}

// headIn: 질문의 마지막 말("감면", "제한", "신청")이 첫 문장의 서술부에 있는지
func (q *Query) headIn(u string) bool {
	if q.head < 0 || q.head >= len(q.Terms) {
		return false
	}
	i := strings.Index(u, "다.")
	if i < 0 {
		return false
	}
	from := max(0, i-42)
	for from < i && !utf8.RuneStart(u[from]) {
		from++
	}
	for _, a := range q.Terms[q.head].Alts {
		if a.v >= 0.7 && strings.Contains(u[from:i], a.w) {
			return true
		}
	}
	return false
}

func (q *Query) has(w string) bool {
	if strings.Contains(q.flat, w) {
		return true
	}
	for i := range q.Terms {
		for _, a := range q.Terms[i].Alts {
			if a.v >= 0.8 && strings.Contains(a.w, w) {
				return true
			}
		}
	}
	return false
}

// subjectMatch 는 법령의 주제어가 질문에 나오는 정도.
func (q *Query) subjectMatch(subj string) float64 {
	if subj == "" {
		return 0
	}
	best := 0.0
	for i := range q.Terms {
		for _, a := range q.Terms[i].Alts {
			v := 0.0
			switch {
			case a.w == subj:
				v = a.v
			case strings.Contains(a.w, subj):
				v = 0.9 * a.v
			case len(a.w) >= 6 && strings.Contains(subj, a.w):
				v = a.v * (0.25 + 0.6*float64(len(a.w))/float64(len(subj)))
			}
			best = math.Max(best, v)
		}
		for _, p := range q.Terms[i].parts {
			if p == subj {
				best = math.Max(best, 0.9)
			}
		}
	}
	return best
}

func (s *search) hit(d *Doc) *Hit {
	h := &Hit{Doc: d}
	i := -1
	if d.ID >= 0 {
		i = int(s.pos[d.ID])
	} else {
		for k := len(s.docs) - len(s.opt.Extra); k < len(s.docs); k++ {
			if s.docs[k] == d {
				i = k
			}
		}
	}
	if i >= 0 {
		e := s.ev[i]
		h.Score, h.Cover, h.Unit = e.s, e.cover, e.unit
		for t := range s.q.Terms {
			if e.hits&(1<<uint(t)) != 0 {
				h.Terms = append(h.Terms, s.q.Terms[t].Name)
			}
		}
	}
	return h
}

func (s *search) score(id int) float64 {
	if j := s.pos[id]; j >= 0 {
		return s.ev[j].s
	}
	return 0
}

func (s *search) group() []*Group {
	var cs []int
	for i := range s.ev {
		if s.ev[i].s > 0 {
			cs = append(cs, i)
		}
	}
	sort.SliceStable(cs, func(a, b int) bool { return s.ev[cs[a]].s > s.ev[cs[b]].s })
	if len(cs) > 400 {
		cs = cs[:400]
	}
	groups := map[*Doc]*Group{}
	var order []*Group
	for _, i := range cs {
		d := s.docs[i]
		hub := s.hub(d)
		g := groups[hub]
		if g == nil {
			g = &Group{Hub: s.hit(hub)}
			groups[hub] = g
			order = append(order, g)
		}
		if d != hub {
			g.Kids = append(g.Kids, s.hit(d))
		}
	}
	for _, g := range order {
		g.Score = g.Hub.Score
		best := g.Hub
		n := 0.0
		for _, k := range g.Kids {
			v := k.Score * 0.97
			if k.Doc.Level == 4 {
				v = k.Score * 0.8
			}
			if v > g.Score {
				g.Score, best = v, k
			}
			if k.Score > 0.5*g.Score {
				n++
			}
		}
		// 법률 조문과 하위 조문이 함께 질문을 다 설명하면 조금 더 믿을 만하다.
		if len(g.Kids) > 0 {
			if c := s.together(g); c > best.Cover {
				g.Score *= 1 + tune.chainAll*(c-best.Cover)
			}
		}
		g.Score *= 1 + 0.03*math.Min(n, 4)
	}
	sort.SliceStable(order, func(a, b int) bool { return order[a].Score > order[b].Score })
	order = s.lead(order)
	if s.q.Intent&(Penalty|Breach) != 0 {
		order = s.penalties(order)
	}
	if len(order) == 0 {
		return nil
	}
	mg := s.opt.MaxGroup
	if mg <= 0 {
		mg = 8
	}
	if !s.q.Lead {
		order = s.mix(s.fold(s.aspects(order)))
	}
	for _, g := range order[:min(len(order), 24)] {
		s.pickKids(g)
	}
	var out []*Group
	top := order[0]
	for _, g := range order {
		cut := tune.cutOther
		if f := g.Hub.Doc.Fam; f == top.Hub.Doc.Fam || f >= 0 && s.q.Laws[f] >= 0.5 {
			cut = tune.cutSame
		}
		if g.Score < top.Score*cut {
			continue
		}
		if out = append(out, g); len(out) >= mg {
			break
		}
	}
	for _, g := range out {
		for i, h := range append([]*Hit{g.Hub}, g.Kids...) {
			if h.Why == "" && !h.at && h.Doc.ID >= 0 && i < 7 {
				if j := s.pos[h.Doc.ID]; j >= 0 {
					h.Unit = s.showUnit(int(j))
				}
			}
		}
	}
	return out
}

var dbgUnit func(line int, own, show, rest, v float64) // 시험할 때만 쓴다

// showUnit 은 조문 안에서 보여줄 항을 고른다. 순위를 매길 때와 달리, 제목이 이미 말한 것은 항에 다시 나오지
// 않아도 되고, 비슷하면 그 조문의 본줄기가 되는 항("…하려는 자는 … 허가를 받아야 한다")을 앞세운다.
func (s *search) showUnit(i int) int {
	d := s.docs[i]
	if d.Body == "" {
		return 0
	}
	nT := len(s.W)
	W := s.fw[len(s.fw)-1]
	if d.Fam >= 0 {
		W = s.fw[d.Fam]
	}
	in := s.q.Intent
	ban := s.q.has("금지") || s.q.has("제한")
	plain := in&(Deadline|Amount|Area|Exempt|Deemed|Who|Cancel) == 0
	rules4 := s.q.has("기준") || s.q.has("고시") || s.q.has("조례") || s.q.has("지정")
	T := &tune
	best, at, nth, first := -1.0, 0, 0, 0.0
	ev := make([]float64, nT)
	s.units(d, func(u string, a, b int) {
		// 괄호 속 풀이가 말을 끊어 놓기도 한다 ("도로(도로구역을 포함한다)를 점용", "30일(…)이내에")
		bare := reInParen.ReplaceAllString(reInParen.ReplaceAllString(u, ""), "")
		own, show, rest := 0.0, 0.0, 0.0
		for t := 0; t < nT; t++ {
			x := hitIn(bare, &s.q.Terms[t])
			if x < 0.9 && s.bh[t][i] > 0 {
				x = math.Max(x, hitIn(u, &s.q.Terms[t]))
			}
			ev[t] = x
			if x < 0.9 {
				for _, r := range d.Refs {
					if r.Line >= a && r.Line < b {
						if j := s.pos[r.Doc]; j >= 0 {
							x = math.Max(x, 0.45*math.Max(float64(s.th[t][j]), 1.4*float64(s.ch[t][j])))
						}
					}
				}
			}
			tl := math.Max(float64(s.th[t][i]), 0.7*float64(s.ch[t][i]))
			if s.q.Terms[t].ask {
				tl *= 0.4
			}
			own += W[t] * x
			show += W[t] * math.Max(x, T.vTitle*tl)
			if tl < 0.5 {
				rest += W[t] * x // 제목이 말하지 않은 것
			}
		}
		_, act := s.phrase(bare, ev, W)
		v := T.vOwn*own + (1-T.vOwn)*show + T.vAct*act + T.vAns*s.q.answers(bare, d)
		if in&Who != 0 && (strings.Contains(bare, "부담") || strings.Contains(bare, "비용")) {
			v += 0.1
		}
		if in&Deadline != 0 && reDueBy.MatchString(bare) {
			v += 0.06
		}
		v *= 1 - T.vNth*float64(min(nth, 6))
		if nth == 0 {
			first = rest
			if plain {
				v *= 1.05
			}
		} else if rest < first+0.08 {
			if reDepend.MatchString(bare) {
				v *= T.vDep // "제1항에 따른 …" 은 앞 항에 딸린 이야기다
			} else if in&Exempt == 0 && reDespite.MatchString(bare) {
				v *= 0.93
			}
		}
		if in&Criteria == 0 && !rules4 && reDeleg.MatchString(bare) {
			v *= 0.82 // "필요한 사항은 대통령령으로 정한다" 는 답이 아니다
		}
		if s.q.headIn(bare) {
			v *= T.vHead // 묻는 행위가 서술부에 있다 ("… 공개를 제한할 수 있다")
		}
		if plain && reDoorway.MatchString(bare) || ban && (strings.Contains(bare, "하여서는아니된다") || strings.Contains(bare, "할수없다")) {
			v *= T.vDoor
		}
		if dbgUnit != nil {
			dbgUnit(a, own, show, rest, v)
		}
		if v > best {
			best, at = v, a
		}
		nth++
	})
	return at
}

var relOrder = []struct{ role, words string }{
	{"기준", "기준"}, {"절차", "절차|신청"}, {"신고", "신고|보고"}, {"취소", "취소|정지|철회"}, {"처분", "명령|처분|조치|원상회복|변상금|이행강제금|환수"}, {"벌칙", ""}, {"준용", "준용"}, {"의제", "의제"},
}

// Role 은 d 가 근거 조문과 어떤 사이인지 말한다.
func (d *Doc) Role() string {
	if d.pen {
		return "벌칙"
	}
	for _, r := range relOrder {
		for _, w := range strings.Split(r.words, "|") {
			if w != "" && strings.Contains(d.Title, w) {
				return r.role
			}
		}
	}
	if d.uses && reBare.MatchString(d.Title) {
		return "준용"
	}
	return ""
}

func roleRank(r string) int {
	for i, x := range relOrder {
		if x.role == r {
			return i
		}
	}
	return len(relOrder)
}

// fold: 앞선 결과 조문을 가리키기만 하는 같은 법의 조문은 따로 늘어놓지 않고 그 조문 아래로 접는다.
// (제35조 허가사항 ← 제36조 허가기준, 제37조 취소, 제40조 신고, 제42조 행정명령, 제99조 벌칙)
func (s *search) fold(order []*Group) []*Group {
	var out []*Group
	n := min(len(order), 24)
next:
	for i, g := range order {
		d := g.Hub.Doc
		if i == 0 || i >= n || d.ID < 0 || g.Hub.Why != "" {
			out = append(out, g)
			continue
		}
		role := d.Role()
		for _, u := range out {
			h := u.Hub.Doc
			if h.ID < 0 || h.Stat != d.Stat || role == "" || !d.cites(h.ID) || g.Score > 0.95*u.Score && len(u.Kids) == 0 {
				continue
			}
			// 질문에 그 조문만의 말이 있으면 접지 않는다 ("현상변경 허가 취소" 의 제37조)
			own := false
			for t := range s.W {
				if a, b := s.th[t][s.pos[d.ID]], s.th[t][s.pos[h.ID]]; a >= 0.8 && b < 0.4 && s.W[t] > 0.12*s.tot {
					own = true
				}
			}
			if own {
				break
			}
			g.Hub.Why = role
			u.Rels = append(u.Rels, g.Hub)
			continue next
		}
		out = append(out, g)
	}
	for _, u := range out {
		sort.SliceStable(u.Rels, func(a, b int) bool { return roleRank(u.Rels[a].Why) < roleRank(u.Rels[b].Why) })
	}
	return out
}

// mix: 여러 제도가 얽힌 질문("유물산포지 내 건축허가")은 제도마다 가장 맞는 조문을 앞의 셋 안에 하나씩 세운다.
// 국가유산 쪽 법률들은 한 제도로 본다.
func (s *search) mix(order []*Group) []*Group {
	field := func(g *Group) int {
		f := g.Hub.Doc.Fam
		if f >= 0 && heritage[s.ix.Fams[f].Short] {
			return -2
		}
		return f
	}
	if len(order) < 3 {
		return order
	}
	seen, at := map[int]bool{field(order[0]): true}, 1
	for i := 1; i < min(len(order), 24) && at < 3; i++ {
		g := order[i]
		f := g.Hub.Doc.Fam
		if f < 0 || seen[field(g)] || g.Score < 0.4*order[0].Score || s.q.Laws[f] < 0.9 && s.q.subjectMatch(s.ix.Fams[f].subj) < 0.9 {
			continue
		}
		seen[field(g)] = true
		if i > at {
			g.Score = math.Max(g.Score, order[at].Score)
			copy(order[at+1:i+1], order[at:i])
			order[at] = g
		}
		at++
	}
	return order
}

func (d *Doc) cites(id int) bool {
	for _, r := range d.Refs {
		if r.Doc == id {
			return true
		}
	}
	return false
}

// aspects: "환수 및 제재부가금" 처럼 두 가지를 물으면 앞 결과가 다루지 않은 쪽을 끌어올린다.
func (s *search) aspects(order []*Group) []*Group {
	n := min(len(order), 24)
	left := append([]*Group{}, order[:n]...)
	done := make([]float64, len(s.W))
	var out []*Group
	for len(left) > 0 {
		bi, bv := 0, -1.0
		for i, g := range left {
			gain := 0.0
			for t := range s.W {
				gain += s.W[t] * math.Max(0, s.titled(g, t)-done[t])
			}
			if len(out) == 0 {
				gain = 0
			}
			if v := g.Score * (1 + tune.aspect*gain/s.tot); v > bv {
				bi, bv = i, v
			}
		}
		g := left[bi]
		if len(out) > 0 {
			g.Score = math.Min(bv, out[len(out)-1].Score)
		}
		for t := range s.W {
			done[t] = math.Max(done[t], s.titled(g, t))
		}
		out = append(out, g)
		left = append(left[:bi], left[bi+1:]...)
	}
	return append(out, order[n:]...)
}

func (s *search) titled(g *Group, t int) float64 {
	d := g.Hub.Doc
	if d.ID < 0 || s.pos[d.ID] < 0 {
		return 0
	}
	x := float64(max(s.th[t][s.pos[d.ID]], s.ch[t][s.pos[d.ID]]))
	return math.Max(x, tune.law*s.law[t][d.Fam])
}

// List 는 보여줄 순서대로 늘어놓은 조문 (근거 조문 → 하위 조문 n개).
func (g *Group) List(n int) []*Hit {
	out := []*Hit{g.Hub}
	for _, k := range g.Kids {
		if len(out) > n || k.pick < tune.kid*g.Score {
			break
		}
		out = append(out, k)
	}
	// 하위 조문이 훨씬 잘 맞으면 그것부터 보인다.
	if len(out) > 1 && g.Swap() && out[1] == g.Kids[0] {
		out[0], out[1] = out[1], out[0]
	}
	return append(out, g.Rels[:min(len(g.Rels), 3)]...)
}

// pickKids: 하위 조문 순서를 정한다. 근거 조문에 없는 말("안내판")을 담고 있거나
// 묻는 것(면제되는 경우, 금액표)에 답하는 하위 조문을 앞세운다.
func (s *search) pickKids(g *Group) {
	h := int32(-1)
	if g.Hub.Doc.ID >= 0 {
		h = s.pos[g.Hub.Doc.ID]
	}
	W := s.fw[len(s.fw)-1]
	if g.Hub.Doc.Fam >= 0 {
		W = s.fw[g.Hub.Doc.Fam]
	}
	for _, k := range g.Kids {
		k.pick = k.Score
		j := s.pos[k.Doc.ID]
		more := 0.0
		for t := range W {
			hub := float32(0)
			if h >= 0 {
				hub = max(s.th[t][h], s.bh[t][h])
			}
			if x := max(s.th[t][j], s.bh[t][j]); x > hub {
				more += W[t] * float64(x-hub)
			}
		}
		in, ti := s.q.Intent, k.Doc.Title
		if in&(Target|Exempt) != 0 && (strings.Contains(ti, "경미한") || strings.Contains(ti, "제외") || strings.Contains(ti, "면제") || strings.Contains(ti, "아니하")) ||
			in&(Amount|Criteria|Area) != 0 && k.Doc.Level == 3 || in&Papers != 0 && k.Doc.Level == 2 || in&Procedure != 0 && strings.Contains(ti, "절차") {
			more += 0.25
		}
		k.pick += (tune.more*more + tune.item*s.ev[j].near) * g.Score
		if k.Doc.Level == 4 {
			k.pick *= 0.6
		}
		if k.lead {
			k.pick = max(k.pick, 2*g.Score)
		}
	}
	sort.SliceStable(g.Kids, func(a, b int) bool { return g.Kids[a].pick > g.Kids[b].pick })
}

func (s *search) together(g *Group) float64 {
	c := 0.0
	hs := append([]*Hit{g.Hub}, g.Kids...)
	for t := range s.W {
		x := float32(0)
		for _, h := range hs {
			if h.Doc.ID >= 0 {
				if j := s.pos[h.Doc.ID]; j >= 0 {
					x = max(x, s.th[t][j], s.bh[t][j])
				}
			}
		}
		c += s.W[t] * float64(x)
	}
	return c / s.tot
}

// hub 은 하위 조문의 근거 법률 조문을 찾는다 (시행규칙 → 시행령 → 법).
func (s *search) hub(d *Doc) *Doc {
	if d.ID < 0 {
		return d
	}
	docs := s.ix.Docs
	cur := d
	for step := 0; step < 3 && cur.Level > 0 && len(cur.Parents) > 0; step++ {
		// 첫 번째로 가리킨 조문을 근거로 보되, 질문에 훨씬 잘 맞는 근거가 있으면 그쪽으로 묶는다.
		best := cur.Parents[0]
		for k, p := range cur.Parents {
			if k > 2 {
				break
			}
			if docs[p].Level < docs[best].Level || docs[p].Level == docs[best].Level && s.score(p) > 1.6*s.score(best)+0.05 {
				best = p
			}
		}
		if docs[best].Level > cur.Level || best == cur.ID || docs[best].Level == cur.Level && cur.Level != 3 {
			break
		}
		if s.pos[best] < 0 { // 범위 밖
			break
		}
		cur = &docs[best]
	}
	return cur
}

// penalties 는 "어기면?" 을 물었을 때 그 행위를 정한 조문의 벌칙과 처분 조문을 앞으로 가져온다.
func (s *search) penalties(order []*Group) []*Group {
	if len(order) == 0 {
		return order
	}
	docs := s.ix.Docs
	have := map[int]*Group{}
	for _, g := range order {
		if g.Hub.Doc.ID >= 0 {
			have[g.Hub.Doc.ID] = g
		}
	}
	// 가장 잘 맞는 '행위' 조문 (벌칙 조문이 아닌 것)
	var acts []*Group
	for _, g := range order {
		if !g.Hub.Doc.pen && g.Hub.Doc.ID >= 0 && len(g.Hub.Doc.Pens) > 0 && (len(acts) == 0 || g.Score > 0.7*acts[0].Score) {
			if acts = append(acts, g); len(acts) == 3 {
				break
			}
		}
	}
	// 그 조문들을 가리키는 벌칙 줄 가운데 질문과 가장 가까운 것
	type cand struct {
		r Ref
		v float64
	}
	var ps []cand
	for rank, act := range acts {
		for _, r := range act.Hub.Doc.Pens {
			if s.pos[r.Doc] < 0 {
				continue
			}
			l, v := line(docs[r.Doc].Body, r.Line), 0.0
			for t := range s.W {
				v += s.W[t] / s.tot * hitIn(l, &s.q.Terms[t])
			}
			if strings.Contains(docs[r.Doc].Title, "과태료") && !strings.Contains(s.q.flat, "과태료") {
				v *= 0.6
			}
			v = (0.35 + v) * act.Score / acts[0].Score
			if s.q.Lead { // 구역 조문의 벌칙이 먼저, 시설 조문의 벌칙이 다음
				v = 1 - 0.1*float64(rank) + 0.01*v
			}
			dup := false
			for i := range ps {
				if ps[i].r.Doc == r.Doc {
					if dup = true; v > ps[i].v {
						ps[i] = cand{r, v}
					}
				}
			}
			if !dup {
				ps = append(ps, cand{r, v})
			}
		}
	}
	sort.SliceStable(ps, func(a, b int) bool { return ps[a].v > ps[b].v })
	for n, p := range ps {
		if n > 1 || p.v < 0.7*ps[0].v {
			break
		}
		g := have[p.r.Doc]
		if g == nil {
			g = &Group{Hub: s.hit(&docs[p.r.Doc])}
			have[p.r.Doc] = g
			order = append(order, g)
		}
		g.Hub.Why, g.Hub.Unit = "벌칙", s.unitOf(&docs[p.r.Doc], p.r.Line)
		f := 1.06
		if s.q.Intent&Penalty == 0 {
			f = 0.9
		}
		g.Score = math.Max(g.Score, acts[0].Score*(f-0.12*float64(n)))
	}
	// 맨 앞 벌칙이 가리키는 행위 조문을 바로 뒤에 세우고, 그 조문의 처분을 찾는다.
	k := 0
	if len(ps) > 0 {
	seek:
		for i, act := range acts {
			for _, r := range act.Hub.Doc.Pens {
				if r.Doc == ps[0].r.Doc {
					k = i
					act.Score = math.Max(act.Score, acts[0].Score*1.02)
					break seek
				}
			}
		}
	}
	if len(acts) > 0 {
		act := acts[k]
		// 원상회복·취소·환수 같은 행정처분: 질문과 가장 가까운 줄로 하나만
		bestR, bestV := Ref{-1, 0}, 0.0
		for _, r := range act.Hub.Doc.By {
			x := &docs[r.Doc]
			if s.pos[r.Doc] < 0 || x.Stat != act.Hub.Doc.Stat || x.pen || x.junk {
				continue
			}
			l := line(x.Body, r.Line)
			if !reSanct.MatchString(l) && !reSanct.MatchString(x.Title) {
				continue
			}
			v := 0.2
			for t := range s.W {
				v += s.W[t] / s.tot * hitIn(l, &s.q.Terms[t])
			}
			if reSanct.MatchString(l) {
				v += 0.3
			}
			if v > bestV {
				bestR, bestV = r, v
			}
		}
		if bestR.Doc >= 0 {
			x := &docs[bestR.Doc]
			g := have[x.ID]
			if g == nil {
				g = &Group{Hub: s.hit(x)}
				have[x.ID] = g
				order = append(order, g)
			}
			g.Hub.Why, g.Hub.Unit = "처분", s.unitOf(x, bestR.Line)
			g.Score = math.Max(g.Score, act.Score*0.95)
		}
	}
	sort.SliceStable(order, func(a, b int) bool { return order[a].Score > order[b].Score })
	return order
}

func line(body string, n int) string {
	for ; n > 0; n-- {
		i := strings.IndexByte(body, '\n')
		if i < 0 {
			return ""
		}
		body = body[i+1:]
	}
	if i := strings.IndexByte(body, '\n'); i >= 0 {
		return body[:i]
	}
	return body
}

func (s *search) unitOf(d *Doc, ln int) int {
	at := 0
	s.units(d, func(_ string, a, b int) {
		if ln >= a && ln < b {
			at = a
		}
	})
	return at
}

// Explain 은 개발용 풀이.
func (ix *Index) Explain(q *Query, gs []*Group, kids int) string {
	var b strings.Builder
	for f, v := range q.Laws {
		fmt.Fprintf(&b, "   <%s %.2f>", ix.Fams[f].Short, v)
	}
	b.WriteByte('\n')
	for _, t := range q.Terms {
		fmt.Fprintf(&b, "   [%s] w%.2f idf%.1f df%d %v\n", t.Name, t.Weight, t.idf, t.df, t.parts)
	}
	name := func(d *Doc) string {
		s := ix.Stats[d.Stat]
		n := s.Short
		if n == "" {
			n = s.Name
		}
		return n + " " + d.Label() + "(" + d.TitleText() + ")"
	}
	for _, g := range gs {
		fmt.Fprintf(&b, " ■ %.3f %s 자체%.3f 담음%.2f %v %s\n", g.Score, name(g.Hub.Doc), g.Hub.Score, g.Hub.Cover, g.Hub.Terms, g.Hub.Why)
		for i, k := range g.Kids {
			if i < kids {
				fmt.Fprintf(&b, "      %.3f→%.3f %s %v\n", k.Score, k.pick, name(k.Doc), k.Terms)
			}
		}
	}
	return b.String()
}

// Brief 는 개발용 한 줄 풀이.
func (ix *Index) Brief(q *Query, gs []*Group, n int) string {
	var b strings.Builder
	for _, t := range q.Terms {
		fmt.Fprintf(&b, "[%s] ", t.Name)
	}
	b.WriteByte('\n')
	name := func(d *Doc) string {
		s := ix.Stats[d.Stat]
		n := s.Short
		if n == "" {
			n = s.Name
		}
		return n + " " + d.Label() + "(" + d.TitleText() + ")"
	}
	for i, g := range gs {
		if i < n {
			fmt.Fprintf(&b, "     %.2f %s", g.Score, name(g.Hub.Doc))
			if len(g.Kids) > 0 && g.Kids[0].Score > g.Hub.Score {
				fmt.Fprintf(&b, "  ← %s", name(g.Kids[0].Doc))
			}
			b.WriteByte('\n')
		}
	}
	return b.String()
}
