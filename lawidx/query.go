package lawidx

import (
	"math"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"unicode"
	"unicode/utf8"
)

// Term 은 질문에서 뽑은 뜻 하나. 여러 표현 가운데 하나만 맞아도 된다.
type Term struct {
	Name   string
	Alts   []alt
	Weight float64 // 질문 안에서의 중요도
	Known  bool    // 법령에서 쓰는 말로 확인된 것
	pos    int     // 질문에서 처음 나온 자리
	n      int     // 나온 횟수
	parts  []string
	ask    bool // 묻는 것(처리기간, 예외, 비용 부담 …)을 가리키는 말. 조문 제목이 아니라 항에서 찾아야 한다
	idf    float64
	df     int
}

type Query struct {
	Text   string
	Terms  []Term
	Intent Intent
	Laws   map[int]float64 // 먼저 볼 법률(묶음 번호) → 정도
	Named  []int           // 질문에 이름이 나온 법령 (Stats 번호)
	Lost   []string        // 색인 어디에도 없는 말. 색인 밖 법령의 이야기일 수 있다
	Notes  []string        // 결과와 함께 알릴 말 ("향토유산은 조례로 정해요")
	Hush   bool            // 법률 조문이 답이 아니다. 요점을 뽑지 않는다

	National bool      // 국가기관 쪽 법령을 물었다 (아니면 지방 법령이 먼저)
	Short    bool      // 짧은 질문 (긴 문서가 아니라)
	flat     string    // 띄어쓰기 없는 질문
	head     int       // 질문의 마지막 낱말. 우리말은 맨 뒤 말이 중심이다
	sides    [2]uint32 // "A 및 B" 의 A 쪽 낱말과 B 쪽 낱말 (없으면 0)

	List          bool    // 검토 목록을 함께 보인다 (구역이나 시설이 나오는 질문)
	Lead          bool    // 구역과 시설만 물은 질문. 결과 순서도 검토 목록을 따른다
	zones, acts   []int   // 글에 나온 구역과 시설 (things 번호)
	ask           bool    // "법적 검토", "인허가", "가능한지" 처럼 검토를 부탁했다
	roof          bool    // 지붕ㆍ옥상에 얹는 이야기
	area          float64 // 글에 적힌 가장 넓은 면적(㎡). 없으면 0
	height, ruled bool    // 높이 이야기인가, 고도(古都) 이야기라고 드러났는가
}

var (
	reNational = regexp.MustCompile(`국가(?:계약|공무원|재정|기관|사무|직|를\s*당사자)|국고|국유|중앙\s*(?:행정|부처)`)
	particles  = []string{"에서는", "으로는", "에게서", "이라는", "으로서", "으로써", "에서의", "에서", "에게", "한테", "으로", "로서", "로써", "부터", "까지", "이나", "이며", "이고", "처럼", "보다", "에는", "에도", "라고", "이란", "란", "마다", "조차", "밖에",
		"은", "는", "이", "가", "을", "를", "에", "의", "와", "과", "로", "도", "만", "나"}
	endings = []string{"하였는데", "했는데", "하는데", "하려는데", "하려는", "하려면", "하려고", "하고자", "하거나", "하면서", "하여야", "해야", "하여", "해서", "하면", "하는", "하지", "하고", "하게", "하기", "하도록", "하며", "했을", "한다", "했다", "하다", "해도", "해요", "합니다", "하나", "할지", "한지", "하라고", "하라는", "하고있는", "하자고", "한", "할", "함", "해",
		"되었는데", "되는데", "되는", "되어", "되면", "되지", "된다", "됐다", "되나", "될", "된", "돼서", "됨", "받은", "받는", "받을", "받아", "받으면", "받으려면", "시킨", "시키는", "이란", "인지", "인가", "인", "임", "시에는", "시에", "시"}
	stopWords = map[string]bool{}
	verbLike  = regexp.MustCompile(`(?:어요|아요|줘요|나요|까요|네요|세요|니다|었다|았다|는다|는지|은지|을지|대요|래요|거든|는데|으면|려고|려면|는가|은가|던데|라고|다고|냐고|자고|하고|이고|지만|아서|어서|므로|니까|습니까|합니까|는중|싶어|싶은|주세요|했음|있음|없음|바람|바랍|다가|려는|다면|어도|아도|거나|도록|면서)$`)
	reTokSep  = regexp.MustCompile(`[^\p{L}\p{N}ㆍ·]+`)
	reNumUnit = regexp.MustCompile(`^\d+[\p{L}㎡%]*$`)
	// 낱말 뒤에 이런 말이 붙으면 같은 낱말로 본다 ("대상"+"인지"). "대부"+"분", "사유"+"지" 는 다른 말이다.
	reTail  = regexp.MustCompile(`^(?:(?:자|들|님|별|시|중|건|등|상|간|비|당|법|법령|령|영|규정|여부|관련|내|안|외|밖|옆|앞|뒤|위|변|주변|인근|부근|일원|일대|내부|외부)?(?:은|는|이|가|을|를|에|의|와|과|로|도|만|나|란)?(?:서|게|게서|부터|까지|서는|서의|는|도|요|야|고|며|라고|라는|라도)?|(?:하|해|했|할|한|함|합|되|된|될|됨|됐|돼|받|당|시키|시킨|인|임|이|으로|에|라|든|안|못|때|때문)\p{L}{0,8})$`)
	reScrap = regexp.MustCompile(`^(?:지|자|시|건|분|상|중|별|등|용|부|측|간)?(?:은|는|이|가|을|를|에|의|와|과|로|도|만|에서|에는|으로|까지|부터|이며|이고|이나)?$`)
	reCue   = regexp.MustCompile(`검토|여부|대상|문의|요청|질의|가능|저촉|해당|협의|\?`)
)

func init() {
	for _, w := range strings.Fields(`그리고 내에 내의 외에 도지정 시도지정 시군지정 국가지정 그러나 하지만 그런데 경우 경우에 관련 관련된 관한 관하여 대한 대하여 대해 대해서 있는 없는 있다 없다 있을 없을 있어 없어 있나 없나 있으면 없으면 무엇 무슨 어떤 이것 그것 저것 우리 저희 제가 내가 너무 정말 갑자기 계속 자꾸 다음 해당 사항 같은 따른 따라 따라서 위한 위해 위하여 통해 통하여 그러면 어디 언제 이내 이하 이상 미만 초과 각호 어느 하나 하나에 때문에 때문 내용 부분 정도 여부 위의 아래 및 또는 해야 하는 되는 한다 된다 인한 의한 의하여 의해 넣어야 많은 모든 이런 그런 저런 지금 이번 붙임 참고 끝 안녕하세요 문의 질문 궁금 알려 알고 싶어 싶습니다 가능 가능한지 가능한가 법률 법령 시행령 시행규칙 규정 조항 조문 본문 단서 제정 개정 신설 시행 안에 안에서 밖에 주변 인근 근처 옆에 하려고 받아야 받는 받을 받으면 받으려면 해주 해줘야 줘야 되나 되는지 하나요 되나요 합니다 됩니다 입니다 있습니다 없습니다 것은 것이 것을 수도 등의 등을 등에 등이 전에 후에 이후 이전 때는 때에 할때 문제 상황 추진 추진배경 개요 사업개요 위치 면적 일원 향후계획 계획안 추진근거 검토사항 검토 보고 붙임자료 하면 하고 한번 바로 직접 전체 각각 모두 일부 기타 등등 관계 관계자 담당 담당자 부탁 부탁드립니다 드립니다 말씀 확인 필요 필요한 필요한지 예정 예정임 실시 농업용 높이 바뀌면 하나 나와야 나오는 나오면 쓴 쓰면 내는 준 준다 주는 되고 되어 되면 신청하여 신청해서 받은 줄여 넘게 있는데 없는데 있어서 없어서 해당함 계획하고 하고자 하니 하오니 주시기 바랍니다 대상지는 신청인은 의뢰한 귀 기관 기관에서 지상 지하 떨어진 누가 누구 얼마 어떻게 왜 며칠 그냥 원래 아직 이미 먼저 나중에 오늘 어제 내일 올해 작년 현재 당시 회사 회사에서 사람 사람이 분들 어르신 아버지 어머니 남편 아내 친구 이웃 옆집 앞집 뒷집 저 나 거 것 수 할 줄 좀 더 또 잘 안 못 해요 돼요 되죠 인가요 건가요 할까요 될까요 해도 없이 있음 없음 요건 사례 결과 의견 안내 자료 업무 처리 시 때 후 전 중 내 외`) {
		stopWords[w] = true
	}
	for _, l := range [][]string{particles, endings} {
		for _, w := range l {
			stopWords[w] = true
		}
	}
}

func (ix *Index) known(w string) bool { return ix.vocab[w] > 0 }

// segment 는 붙여 쓴 말을 제목에 쓰이는 낱말로 끊는다 ("도로점용허가" → 도로·점용·허가).
func (ix *Index) segment(w string) []string {
	r := []rune(w)
	n := len(r)
	if n < 4 || n > 16 {
		return nil
	}
	type st struct {
		cost float64
		prev int
	}
	best := make([]st, n+1)
	for i := 1; i <= n; i++ {
		best[i] = st{1e9, -1}
	}
	for i := 0; i < n; i++ {
		if best[i].cost >= 1e9 {
			continue
		}
		for l := 2; l <= 7 && i+l <= n; l++ {
			if i == 0 && l == n {
				continue
			}
			if ix.vocab[string(r[i:i+l])] > 0 {
				if c := best[i].cost + 1 + 0.15*float64(7-l); c < best[i+l].cost {
					best[i+l] = st{c, i}
				}
			}
		}
	}
	if best[n].cost >= 1e9 {
		return nil
	}
	var out []string
	for i := n; i > 0; i = best[i].prev {
		out = append([]string{string(r[best[i].prev:i])}, out...)
	}
	return out
}

func cut(w string, tails []string) []string {
	var out []string
	for _, t := range tails {
		if strings.HasSuffix(w, t) && len([]rune(w))-len([]rune(t)) >= 2 {
			out = append(out, strings.TrimSuffix(w, t))
		}
	}
	return out
}

// noun 은 어절에서 뜻이 있는 말을 고른다. 못 고르면 빈 글.
func (ix *Index) noun(tok string) (w string, known bool, lost string) {
	if stopWords[tok] {
		return
	}
	cands := []string{tok}
	for _, x := range cut(tok, particles) {
		cands = append(cands, x)
		cands = append(cands, cut(x, endings)...)
	}
	for _, x := range cut(tok, endings) {
		cands = append(cands, x)
		cands = append(cands, cut(x, particles)...)
	}
	sort.SliceStable(cands, func(i, j int) bool { return len(cands[i]) > len(cands[j]) })
	best := ""
	for _, c := range cands {
		if stopWords[c] {
			return
		}
		// "보호구역에" 같은 찌꺼기보다 자주 쓰는 "보호구역" 을 고른다.
		if v := ix.vocab[c]; v > 0 && (best == "" || v > 3*ix.vocab[best]) {
			best = c
		}
	}
	if best != "" {
		return best, true, ""
	}
	for _, c := range cands {
		if len(ix.segment(c)) > 0 && !verbLike.MatchString(c) {
			return c, true, ""
		}
	}
	if verbLike.MatchString(tok) {
		return
	}
	// 제목에는 없는 말: 조사만 떼고, 본문에 낱말로 나오는 것만 쓴다.
	w = tok
	for _, x := range cut(tok, particles) {
		if len(x) < len(w) {
			w = x
		}
	}
	if utf8.RuneCountInString(w) == 2 && w == tok {
		r := []rune(w)
		for _, p := range particles {
			if string(r[1]) == p {
				return "", false, "" // "집이", "땅을"
			}
		}
	}
	if ix.inBodies(w) || ix.within(w) {
		return w, false, ""
	}
	if a, b := ix.halves(w); a != "" { // "발굴조사단" 에서 "발굴조사" 만이라도 알아듣는다
		return a, false, b
	}
	return "", false, w
}

// within: 제목에 쓰인 더 긴 낱말의 뒷부분인가 ("동물치료소" 의 "치료소")
func (ix *Index) within(w string) bool {
	if utf8.RuneCountInString(w) < 3 {
		return false
	}
	for v := range ix.vocab {
		if len(v) > len(w) && strings.HasSuffix(v, w) {
			return true
		}
	}
	return false
}

// halves 는 모르는 말에서 아는 앞부분이나 뒷부분을 떼어 낸다. 더 드문 쪽이 뜻이 뚜렷하다.
func (ix *Index) halves(w string) (known, rest string) {
	r := []rune(w)
	best := 0
	try := func(a, b string) {
		v := ix.vocab[a]
		if v == 0 && len(ix.segment(a)) > 0 {
			v = 1
		}
		n := utf8.RuneCountInString(a)
		if v == 0 || n < 2 || stopWords[a] {
			return
		}
		if s := n*100 - min(v, 90); s > best {
			best, known, rest = s, a, b
		}
	}
	for i := 2; i < len(r); i++ {
		try(string(r[:i]), string(r[i:]))
		if len(r)-i >= 2 {
			try(string(r[i:]), string(r[:i]))
		}
	}
	return
}

// inBodies: 본문 어딘가에 낱말 첫머리로 나오는가
func (ix *Index) inBodies(w string) bool {
	n := 0
	for i := range ix.Docs {
		a := ix.Docs[i].Art
		if a == nil || !strings.Contains(ix.Docs[i].Body, w) {
			continue
		}
		for _, l := range a.Lines {
			for from := 0; ; {
				j := strings.Index(l[from:], w)
				if j < 0 {
					break
				}
				j += from
				r, _ := utf8.DecodeLastRuneInString(l[:j])
				if j == 0 || !unicode.IsLetter(r) && !unicode.IsDigit(r) {
					if n++; n >= 2 {
						return true
					}
					break
				}
				from = j + len(w)
			}
		}
	}
	return false
}

type span struct {
	a, b int
	ru   int
}

// Analyze 는 질문에서 뜻(Term)과 의도를 뽑는다. drop 에 든 이름의 뜻은 뺀다.
func (ix *Index) Analyze(text string, drop ...string) Query {
	q := Query{Text: text, Laws: map[int]float64{}, National: reNational.MatchString(text), flat: Squash(text)}
	q.Short = utf8.RuneCountInString(q.flat) <= 45 && strings.Count(strings.TrimSpace(text), "\n") == 0
	cue := cueLines(text)
	buf := []byte(text)
	blank := func(a, b int) {
		for i := a; i < b; i++ {
			if buf[i] != '\n' {
				buf[i] = ' '
			}
		}
		if a < b && b < len(buf) {
			buf[a] = '/'
		}
	}
	prior := func(l string, v float64) {
		if _, si := ix.Statute(l); si >= 0 {
			if f := ix.famOf(si); v > q.Laws[f] {
				q.Laws[f] = v
			} else {
				q.Laws[f] += 0.05
			}
		}
	}
	// 1) 법령 이름
	for _, m := range ix.lawNamesIn(text) {
		q.Named = append(q.Named, m.ru)
		f := ix.famOf(m.ru)
		q.Laws[f] = 1.3
		blank(m.a, m.b)
	}
	work := string(buf)

	seen := map[string]int{}
	add := func(t Term) {
		if t.Weight == 0 {
			t.Weight = 1
		}
		if cue != nil && t.pos < len(cue) && cue[t.pos] {
			t.Weight *= 1.25
		}
		t.n = 1
		k := Squash(t.Name)
		if i, ok := seen[k]; ok {
			q.Terms[i].n++
			if t.Weight > q.Terms[i].Weight {
				q.Terms[i].Weight = t.Weight
			}
			return
		}
		seen[k] = len(q.Terms)
		q.Terms = append(q.Terms, t)
	}
	// 2) 규칙: 겹치면 긴 쪽이 이긴다
	var spans, soft []span
	for i := range rules {
		for _, m := range rules[i].re.FindAllStringSubmatchIndex(work, -1) {
			a, b := m[0], m[1]
			if len(m) > 2 && m[2] >= 0 {
				a, b = m[2], m[3]
			}
			for a < b && work[a] == ' ' {
				a++
			}
			for b > a && work[b-1] == ' ' {
				b--
			}
			if a == b || rules[i].skip != nil && rules[i].skip.MatchString(work[a:b]) || !ix.fits(work, a, b) {
				continue
			}
			if rules[i].keep {
				soft = append(soft, span{a, b, i})
			} else {
				spans = append(spans, span{a, b, i})
			}
		}
	}
	sort.SliceStable(spans, func(i, j int) bool { return spans[i].b-spans[i].a > spans[j].b-spans[j].a })
	var used []span
	for _, s := range spans {
		ok := true
		for _, u := range used {
			if s.a < u.b && u.a < s.b {
				ok = false
			}
		}
		if ok {
			used = append(used, s)
		}
	}
	used = append(used, soft...)
	sort.SliceStable(used, func(i, j int) bool { return used[i].a < used[j].a })
	for _, s := range used {
		ru := &rules[s.ru]
		if !(ru.intent&Penalty != 0 && !q.Short && (cue == nil || !cue[s.a])) {
			q.Intent |= ru.intent
		}
		if ru.say != "" && !contains(q.Notes, ru.say) {
			q.Notes = append(q.Notes, ru.say)
		}
		q.Hush = q.Hush || ru.hush
		for k, l := range ru.laws {
			v := 1 - 0.2*float64(min(k, 3))
			if n, x, ok := strings.Cut(l, ":"); ok {
				l = n
				v, _ = strconv.ParseFloat(x, 64)
			}
			if strings.HasPrefix(l, "~") { // 참고할 만한 정도
				l, v = l[1:], v*0.5
			}
			prior(l, v)
		}
		for _, rt := range ru.terms {
			add(Term{Name: rt.name, Alts: rt.alts, Weight: rt.v, pos: s.a, Known: true, ask: ru.intent&^(Penalty|Breach|Cancel) != 0})
		}
		if !ru.keep {
			blank(s.a, s.b)
		}
	}
	// 3) 남은 낱말
	work = string(buf)
	for from := 0; from < len(work); {
		loc := reTokSep.FindStringIndex(work[from:])
		end, next := len(work), len(work)
		if loc != nil {
			end, next = from+loc[0], from+loc[1]
		}
		tok, at := Squash(work[from:end]), from
		from = next
		n := utf8.RuneCountInString(tok)
		if n < 2 || n > 20 || reNumUnit.MatchString(tok) || !strings.ContainsFunc(tok, unicode.IsLetter) {
			continue
		}
		// "대상지는" 에서 "대상" 을 떼고 남은 "지는" 같은 꼬리는 버린다.
		if r, _ := utf8.DecodeLastRuneInString(text[:at]); at > 0 && isHangul(r) && reScrap.MatchString(tok) {
			continue
		}
		w, known, lost := ix.noun(tok)
		if utf8.RuneCountInString(lost) >= 2 {
			q.Lost = append(q.Lost, lost)
		}
		if utf8.RuneCountInString(w) < 2 {
			continue
		}
		v := 1.0
		if !known {
			v = 0.6
		}
		add(Term{Name: w, Alts: []alt{{w: w, v: 1}}, Weight: v, pos: at, Known: known, parts: ix.segment(w)})
	}
	sort.SliceStable(q.Terms, func(i, j int) bool { return q.Terms[i].pos < q.Terms[j].pos })
	var gone []int
	if len(drop) > 0 {
		var keep []Term
		for _, t := range q.Terms {
			if !contains(drop, t.Name) {
				keep = append(keep, t)
			} else {
				gone = append(gone, t.pos)
			}
		}
		q.Terms = keep
	}
	ix.review(&q, text, gone, drop)
	ix.kindOfHeritage(&q, text)
	q.trim()
	q.head = len(q.Terms) - 1
	if q.Short {
		q.sides = sides(text, q.Terms)
	}
	if n := len(q.Terms); q.Short && n > 1 {
		for i := range q.Terms {
			q.Terms[i].Weight *= 0.92 + 0.2*float64(i)/float64(n-1)
		}
	} else if !q.Short {
		q.head = -1
		for i := range q.Terms {
			q.Terms[i].Weight *= 1 + 0.15*float64(min(q.Terms[i].n-1, 4))
		}
	}
	return q
}

var (
	reBuilt = regexp.MustCompile(`사적(?:지|[^인으]|$)|유적|고분|보물|국보|석탑|산성|읍성|토성|성곽|향교|서원|고택|종택|사지|왕릉|궁궐|건조물|목조`)
	reLive  = regexp.MustCompile(`천연\s*기념물|명승|자연\s*유산|노거수|은행나무|느티나무|소나무|동굴|서식지|자생지|번식지|도래지|화석|지질`)
)

// kindOfHeritage: 사적·유적 이야기면 자연유산법을, 천연기념물·명승 이야기면 문화유산법을 뒤로 물린다.
func (ix *Index) kindOfHeritage(q *Query, text string) {
	built, live := reBuilt.MatchString(text), reLive.MatchString(text)
	if built && live {
		return
	}
	// 어느 쪽인지 말하지 않았으면 훨씬 흔한 쪽(문화유산)을 조금 앞세운다.
	back, v := "자연유산법", 0.5
	if live {
		back = "문화유산법"
	} else if !built {
		v = 0.8
	}
	if _, i := ix.Statute(back); i >= 0 {
		if f := ix.famOf(i); q.Laws[f] > 0 && q.Laws[f] < 1.3 {
			q.Laws[f] *= v
		}
	}
}

var reAnd = regexp.MustCompile(`\s(?:및|또는|그리고)\s|[가-힣](?:과|와|이나|하고)\s|,|/|\s·\s`)

// sides 는 "환수 및 제재부가금 부과" 를 {환수} 와 {제재부가금, 부과} 로 나눈다.
// 둘 다 담은 조문만이 아니라 한쪽만 다루는 조문도 답이 되기 때문이다.
func sides(text string, ts []Term) (o [2]uint32) {
	ms := reAnd.FindAllStringIndex(text, -1)
	if len(ms) != 1 || len(ts) < 2 || len(ts) > 31 {
		return
	}
	at := ms[0][1]
	l := -1
	for i := range ts {
		if ts[i].pos < at {
			l = i
		}
	}
	// 양쪽에 뜻이 있는 말이 있어야 한다. "기준과 절차" 처럼 곁말끼리 이은 것은 나누지 않는다.
	if l < 0 || l == len(ts)-1 || ts[l].Weight < 0.6 || ts[l+1].Weight < 0.6 {
		return
	}
	o[0] = 1 << uint(l)
	for i := l + 1; i < len(ts); i++ {
		o[1] |= 1 << uint(i)
	}
	return
}

func contains(l []string, x string) bool {
	for _, y := range l {
		if x == y {
			return true
		}
	}
	return false
}

// trim: 긴 글에서는 자주 나오거나 묻는 줄에 있는 말 위주로 추린다.
func (q *Query) trim() {
	const max = 12
	if len(q.Terms) <= max {
		return
	}
	w := make([]float64, len(q.Terms))
	for i, t := range q.Terms {
		w[i] = t.Weight * (1 + 0.4*float64(min(t.n-1, 4)))
		if !t.Known {
			w[i] *= 0.5
		}
	}
	s := append([]float64{}, w...)
	sort.Sort(sort.Reverse(sort.Float64Slice(s)))
	var keep []Term
	for i, t := range q.Terms {
		if w[i] >= s[max-1] && len(keep) < max {
			keep = append(keep, t)
		}
	}
	q.Terms = keep
}

// Mention 은 글에 이름이 나온 법령을 먼저 볼 법률로 삼는다. Analyze 에 이름을 뺀 글을 준 경우에 쓴다.
func (ix *Index) Mention(q *Query, stat int) {
	q.Named = append(q.Named, stat)
	q.Laws[ix.famOf(stat)] = 1.3
}

// Add 는 사용자가 따로 적은 말을 더 무겁게 보탠다.
func (ix *Index) Add(q *Query, word string) {
	w := Squash(word)
	if utf8.RuneCountInString(w) < 2 {
		return
	}
	for i := range q.Terms {
		if Squash(q.Terms[i].Name) == w {
			q.Terms[i].Weight = 2
			return
		}
	}
	q.Terms = append(q.Terms, Term{Name: word, Alts: []alt{{w: w, v: 1}}, Weight: 1.8, Known: ix.known(w), n: 1, parts: ix.segment(w)})
	q.head = -1
}

// Words 는 화면에서 강조할 말 (띄어쓰기 없는 꼴). 글마다 나오는 가벼운 말("문화유산")은 뺀다.
func (q *Query) Words() []string {
	top := 0.0
	for i := range q.Terms {
		if q.Terms[i].Weight > top {
			top = q.Terms[i].Weight
		}
	}
	var o []string
	for _, t := range q.Terms {
		if t.Weight < 0.55*top && len(q.Terms) > 1 {
			continue
		}
		for _, a := range t.Alts {
			if a.v >= 0.7 && utf8.RuneCountInString(a.w) >= 2 && !contains(o, a.w) {
				o = append(o, a.w)
			}
		}
		if len(t.parts) > 1 {
			for _, p := range t.parts {
				if !contains(o, p) {
					o = append(o, p)
				}
			}
		}
	}
	return o
}

// Missing 은 짧은 질문에서 법령에 나오지 않는 말이 차지하는 비중 (0~1). skip 이 참인 말(땅 이름)은 세지 않는다.
func (q *Query) Missing(skip func(string) bool) float64 {
	if !q.Short {
		return 0
	}
	lost, known := 0.0, 0.0
	for _, l := range q.Lost {
		if !skip(l) {
			lost += 5
		}
	}
	for _, t := range q.Terms {
		known += t.Weight * math.Pow(t.idf, 0.9)
	}
	if lost == 0 {
		return 0
	}
	return lost / (lost + known)
}

// Legal 은 법제처 의미검색에 덧붙일 법률 용어.
func (q *Query) Legal() []string {
	var o []string
	for _, t := range q.Terms {
		if t.Known && t.Weight >= 0.6 && !strings.ContainsAny(t.Name, "ㆍ ") {
			o = append(o, t.Name)
		}
	}
	return o
}

var intentNames = []struct {
	in Intent
	s  string
}{{Penalty, "처벌ㆍ과태료"}, {Breach, "어겼을 때"}, {Deadline, "기한"}, {Amount, "금액ㆍ비율"}, {Area, "면적ㆍ거리"}, {Target, "대상"}, {Procedure, "절차"}, {Papers, "서류"}, {Criteria, "기준"}, {Exempt, "예외ㆍ면제"}, {Deemed, "허가 의제"}, {Cancel, "취소"}, {Who, "누가"}}

func (in Intent) Names() []string {
	var o []string
	for _, x := range intentNames {
		if in&x.in != 0 {
			o = append(o, x.s)
		}
	}
	return o
}

// cueLines: 긴 글에서 무엇을 묻는지 드러나는 줄
func cueLines(text string) []bool {
	if !strings.Contains(strings.TrimSpace(text), "\n") {
		return nil
	}
	out := make([]bool, len(text))
	at := 0
	for _, l := range strings.SplitAfter(text, "\n") {
		if reCue.MatchString(l) {
			for i := at; i < at+len(l); i++ {
				out[i] = true
			}
		}
		at += len(l)
	}
	return out
}

// fits 는 규칙에 걸린 자리가 낱말 하나로 볼 만한지 본다.
// "역사적" 속의 '사적', "대부분" 속의 '대부', "이의제기" 속의 '의제' 를 거른다.
func (ix *Index) fits(s string, a, b int) bool {
	h := a
	for h > 0 {
		r, n := utf8.DecodeLastRuneInString(s[:h])
		if !unicode.IsLetter(r) && !unicode.IsDigit(r) {
			break
		}
		h -= n
	}
	// 석 자가 넘는 말은 다른 낱말 속에 우연히 들어가는 일이 드물다 ("생생문화재", "전승지원금")
	if head := s[h:a]; head != "" && utf8.RuneCountInString(s[a:b]) < 3 && !ix.known(head) && len(ix.segment(head)) == 0 {
		return false
	}
	e := b
	for e < len(s) {
		r, n := utf8.DecodeRuneInString(s[e:])
		if !unicode.IsLetter(r) && !unicode.IsDigit(r) {
			break
		}
		e += n
	}
	tail := s[b:e]
	if tail == "" || reTail.MatchString(tail) || ix.known(tail) || len(ix.segment(tail)) > 0 {
		return true
	}
	for _, x := range append(cut(tail, particles), cut(tail, endings)...) {
		if ix.known(x) || len(ix.segment(x)) > 0 {
			return true
		}
	}
	return false
}

// lawNamesIn 은 글에 나온 법령 이름의 자리를 찾는다. ru 에는 법령 번호가 들어간다.
func (ix *Index) lawNamesIn(text string) []span {
	// 띄어쓰기를 무시한 글과 원래 자리
	var b strings.Builder
	var at []int
	for i, r := range text {
		n := NormName(string(r))
		if n == "" || r == '\n' {
			continue
		}
		b.WriteString(n)
		for k := 0; k < len(n); k++ {
			at = append(at, i)
		}
	}
	flat := b.String()
	var out []span
	for n, st := range ix.byName {
		if utf8.RuneCountInString(n) < 3 {
			continue
		}
		for from := 0; ; {
			i := strings.Index(flat[from:], n)
			if i < 0 {
				break
			}
			i += from
			from = i + len(n)
			end := at[from-1]
			_, w := utf8.DecodeRuneInString(text[end:])
			out = append(out, span{at[i], end + w, st})
		}
	}
	sort.Slice(out, func(i, j int) bool {
		if x, y := out[i].b-out[i].a, out[j].b-out[j].a; x != y {
			return x > y
		}
		return out[i].a < out[j].a
	})
	var keep []span
	for _, s := range out {
		ok := true
		for _, k := range keep {
			if s.a < k.b && k.a < s.b {
				ok = false
			}
		}
		if !ok {
			continue
		}
		// "농지법" 이 "산지농지법" 안에 있는 식의 토막은 버린다.
		if r, _ := utf8.DecodeLastRuneInString(text[:s.a]); s.a > 0 && isHangul(r) {
			continue
		}
		keep = append(keep, s)
	}
	return keep
}

func (ix *Index) famOf(stat int) int { return ix.statFam[stat] }
