package main

import (
	"encoding/json"
	"fmt"
	"math"
	"regexp"
	"sort"
	"strings"
	"sync"
	"unicode"
)

type obj = map[string]interface{}

type kw struct {
	w      string
	weight float64
	alt    []string // 법령에서 같은 뜻으로 쓰는 말
	topic  bool     // 분야 이름 (쟁점이 아님)
	added  bool     // 글에 없지만 덧붙인 말
}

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

func inScope(name string, targets []string, sub bool) bool {
	n := normLaw(name)
	for _, t := range targets {
		tn := normLaw(t)
		if n == tn || sub && (n == tn+"시행령" || n == tn+"시행규칙") {
			return true
		}
	}
	return false
}

// ───────── 핵심어 ─────────

var (
	josa = []string{"에서는", "으로는", "에게서", "이라는", "으로서", "으로써", "에서", "에게", "한테", "으로", "로서", "로써", "부터", "까지", "이나", "이며", "처럼", "보다", "에는", "에도",
		"은", "는", "이", "가", "을", "를", "에", "의", "와", "과", "로", "도", "만"}
	// 명사 뒤에 붙는 '하다/되다' 꼴 ("환수하여", "위탁받은", "부과되는")
	verbTail = []string{"하였는데", "했는데", "하는데", "하려는", "하려면", "하려고", "하고자", "하거나", "하면서", "하여야", "하여", "해서", "하면", "하는", "하지", "하고", "하게", "하기", "하도록", "하며", "했을", "한다", "했다", "하다", "해야", "해도", "해요",
		"되었는데", "되는데", "되는", "되어", "되면", "되지", "된다", "됐다", "된", "돼서", "받은", "받는", "받을", "받아", "시킨", "시키는", "한", "할", "함", "됨", "될"}
	dropTail = []string{"는데", "어요", "아요", "줘요", "나요", "까요", "네요", "세요", "니다", "었다", "았다", "는다", "는지", "은지", "인지", "ㄴ지", "대요", "래요", "거든", "는데요"}
	stop     = map[string]bool{}
	weak     = map[string]bool{}
	keepWord = map[string]bool{"과태료": true, "공고": true, "신고": true, "광고": true, "보고": true, "경고": true, "해고": true, "권고": true, "재고": true, "사고": true, "창고": true, "항고": true, "상고": true, "고의": true, "합의": true, "협의": true, "심의": true, "동의": true, "이의": true, "결의": true, "회의": true, "주의": true, "명의": true,
		"평가": true, "허가": true, "인가": true, "국가": true, "휴가": true, "대가": true, "물가": true, "원가": true, "추가": true, "증가": true, "전문가": true, "부가": true, "불가": true, "시가": true, "제재부가": true, "정가": true, "지가": true, "결과": true, "효과": true, "부과": true, "경과": true, "초과": true, "통과": true, "성과": true,
		"조례": true, "용도": true, "제도": true, "속도": true, "한도": true, "농도": true, "정도": true, "지도": true, "도로": true, "선로": true, "통로": true, "진로": true, "근로": true, "피로": true, "폐기물처리": true, "기한": true, "권한": true, "제한": true, "시한": true, "위한": true, "포함": true, "할인": true, "회사": true, "건강보험료": true,
		"회계": true, "토지": true, "금지": true, "정지": true, "해지": true, "방지": true, "폐지": true, "유지": true, "농지": true, "산지": true, "휴지": true, "번지": true, "수의": true, "감면": true, "도면": true, "서면": true, "계약": true, "분할": true, "관할": true, "역할": true, "행위": true, "어린이": true, "차이": true, "길이": true, "높이": true, "놀이": true, "임원": true, "사은": true, "은행": true}
)

func init() {
	for _, w := range strings.Fields("그리고 그러나 하지만 그런데 경우 관련 관한 대한 대하여 대해 있는 없는 있다 없다 있을 없을 있어 없어 어떻게 무엇 어떤 이것 그것 저것 우리 저희 제가 내가 너무 정말 갑자기 계속 다음 해당 사항 등의 등을 등에 같은 따른 따라 위한 위해 통해 그러면 어디 언제 이하 이상 각호 어느 하나 하나에 때문에 때문 내용 부분 정도 여부 위의 아래 및 또는 해야 하는 되는 한다 된다 인한 의한 의하여 의해 관하여 넣어야 받은 받는 받을 많은 모든 이런 그런 저런 지금 이번 작성 붙임 참고 끝 안녕하세요 문의 질문 궁금 알려 알고 싶어 싶습니다 받아야 받아 지으려 지으려는데 없이 하려는 하려고 해야하는지 주변 받아야하는지 가능 방법 법률 법령 시행령 시행규칙 규정 조항 조문 본문 단서 제정 개정 개정안 신설 시행") {
		stop[w] = true
	}
	for _, w := range strings.Fields("신청 기준 대상 절차 사업 관리 지원 기관 업무 처리 운영 실시 계획 필요 사용 이용 변경 결정 제출 검토 자료 사람 기간 금액 국가 시장 군수 장관 대통령령 거짓 부정 부과") {
		weak[w] = true
	}
}

func hasAnySuffix(s string, suf []string) bool {
	for _, x := range suf {
		if strings.HasSuffix(s, x) {
			return true
		}
	}
	return false
}

func stripTail(w string, tails []string) string {
	best := w
	for _, t := range tails {
		if strings.HasSuffix(w, t) && len([]rune(w))-len([]rune(t)) >= 2 {
			if x := strings.TrimSuffix(w, t); len(x) < len(best) {
				best = x
			}
		}
	}
	return best
}

var keepTail = []string{"허가", "평가", "휴가", "국가", "전문가", "불가", "부과", "초과", "효과", "권한", "제한", "기한", "시한", "제도", "한도", "도로", "근로", "역할", "분할", "협의", "심의"}

func stem(f string) string {
	keep := func(w string) bool { return keepWord[w] || hasAnySuffix(w, keepTail) }
	if keep(f) {
		return f
	}
	if w := stripTail(f, verbTail); w != f {
		return w
	}
	w := stripTail(f, josa)
	if w != f && !keep(w) {
		w = stripTail(w, verbTail)
	}
	return w
}

var reSubNo = regexp.MustCompile(`제\s*\d+\s*(?:항|호|목|장|절)`)

// extractKeywords 는 핵심어를 중요한 순서로 뽑는다.
func extractKeywords(text string, max int) []kw {
	text = reSubNo.ReplaceAllString(reArticle.ReplaceAllString(text, " "), " ")
	fields := strings.FieldsFunc(text, func(r rune) bool {
		return !(unicode.IsLetter(r) || unicode.IsDigit(r) || r == 'ㆍ' || r == '·')
	})
	type e struct {
		kw
		first int
	}
	m := map[string]*e{}
	for i, f := range fields {
		if stop[f] || hasAnySuffix(f, dropTail) {
			continue
		}
		w := stem(f)
		r := []rune(w)
		hasH := false
		digits := true
		for _, x := range r {
			if !unicode.IsDigit(x) {
				digits = false
			}
			if unicode.IsLetter(x) {
				hasH = true
			}
		}
		if len(r) < 2 || len(r) > 14 || stop[w] || digits || !hasH {
			continue
		}
		wt := 1.0 + 0.15*float64(min(len(r), 7)-2)
		if weak[w] {
			wt = 0.45
		}
		if x := m[w]; x != nil {
			x.weight += 0.25
		} else {
			m[w] = &e{kw{w: w, weight: wt, alt: aliases[w], topic: topicWords[w]}, i}
		}
	}
	var l []*e
	for _, x := range m {
		l = append(l, x)
	}
	sort.Slice(l, func(a, b int) bool {
		if l[a].weight != l[b].weight {
			return l[a].weight > l[b].weight
		}
		return l[a].first < l[b].first
	})
	var out []kw
	for _, x := range l {
		if len(out) < max {
			out = append(out, x.kw)
		}
	}
	return out
}

// 일상어 → 법률용어. 원래 검색과 따로 한 번 더 찾을 때만 쓴다.
var synonyms = []struct {
	any   []string
	terms string
}{
	{[]string{"그만두라", "그만두래", "잘렸", "짤렸", "나가라고", "권고사직"}, "부당해고 해고예고"},
	{[]string{"월급", "급여를 안", "알바비", "임금체불", "돈을 안 줘"}, "임금 지급 체불"},
	{[]string{"보증금"}, "보증금 반환 임차권등기명령"},
	{[]string{"월세", "전세", "세입자", "집주인"}, "임대차 임차인"},
	{[]string{"부정수급", "거짓으로 받", "거짓으로 신청", "허위로 신청"}, "부정청구 환수 제재부가금"},
	{[]string{"개인정보 유출", "정보가 유출", "개인정보가 유출"}, "개인정보 유출 통지 신고"},
	{[]string{"CCTV", "씨씨티비", "카메라 설치"}, "고정형 영상정보처리기기"},
	{[]string{"왕따", "갑질", "괴롭힘"}, "직장 내 괴롭힘"},
	{[]string{"산재", "일하다 다"}, "업무상 재해 요양급여"},
	{[]string{"육아휴직", "출산휴가"}, "육아휴직 출산전후휴가"},
	{[]string{"불법건축", "무단증축", "불법 증축"}, "위반 건축물 이행강제금"},
	{[]string{"음주운전", "술 먹고 운전"}, "술에 취한 상태 운전 금지"},
	{[]string{"환불", "반품"}, "청약철회"},
	{[]string{"수의계약"}, "수의계약 계약의 방법"},
	{[]string{"정보공개"}, "정보공개 청구 비공개 대상 정보"},
	{[]string{"청탁", "접대", "선물"}, "부정청탁 금품등 수수 금지"},
	{[]string{"민원"}, "민원 처리 기간"},
}

func legalTerms(q string) string {
	var t []string
	for _, s := range synonyms {
		if containsAny(q, s.any) && len(t) < 2 {
			t = append(t, s.terms)
		}
	}
	return strings.Join(t, " ")
}

// ───────── 조문 읽기 ─────────

func articlePlainText(a obj) string {
	var sb strings.Builder
	sb.WriteString(str(a["본문"]))
	var walk func(m obj)
	walk = func(m obj) {
		for _, key := range []string{"항", "호", "목"} {
			for _, c := range children(m, key) {
				sb.WriteString(" ")
				sb.WriteString(str(c["내용"]))
				walk(c)
			}
		}
	}
	walk(a)
	return strings.TrimSpace(sb.String())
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

func resultFromArticle(a obj, law string) obj {
	n, b := parseArticleNo(str(a["조문"]))
	name := str(a["법령명"])
	if name == "" {
		name = law
	}
	ef := str(a["시행일자"])
	if ef == "" {
		ef = str(a["법령_시행일자"])
	}
	return obj{"법령명": name, "조문": artLabel(n, b), "조문제목": str(a["제목"]), "조문번호": n, "가지번호": b, "시행일자": ef, "article": a}
}

type Passage struct {
	Text  string   `json:"t"`
	Items []string `json:"items,omitempty"`
}

// wordHit 는 낱말이 그대로 있으면 1, 조사만 끼어 있으면 0.9 ("현상변경" ↔ "현상을 변경"),
// 떨어져 있으면 0.4 를 준다.
func wordHit(sq, w string) float64 {
	w = squash(w)
	if strings.Contains(sq, w) {
		return 1
	}
	r := []rune(w)
	best := 0.0
	for i := 2; i <= len(r)-2; i++ {
		a, b := string(r[:i]), string(r[i:])
		for rest := sq; ; {
			j := strings.Index(rest, a)
			if j < 0 {
				break
			}
			rest = rest[j+len(a):]
			near := []rune(rest[:min(len(rest), 40)])
			if strings.Contains(string(near[:min(len(near), len(r)-i+2)]), b) {
				return 0.9
			}
			if len(r) >= 5 && strings.Contains(rest, b) {
				best = 0.4
			}
		}
	}
	return best
}

func keyHit(sq string, k kw) float64 {
	h := wordHit(sq, k.w)
	for _, a := range k.alt {
		if h < 0.9 && strings.Contains(sq, squash(a)) {
			h = 0.9
		}
	}
	return h
}

func scoreText(t string, ks []kw) float64 {
	sq := squash(t)
	s := 0.0
	for _, k := range ks {
		s += k.weight * keyHit(sq, k)
	}
	return s
}

// passagesFor 는 질문과 가장 가까운 항을 고르고, 그 항의 본문과 걸린 호를 함께 준다.
// 호만 떼어 보여주면 '그래서 어떻게 된다'가 빠지므로 항의 본문을 항상 앞에 둔다.
func passagesFor(a obj, ks []kw) []Passage {
	type cand struct {
		p   Passage
		s   float64
		pos int
	}
	var cs []cand
	add := func(head string, m obj, pos int) {
		t, _ := cleanLawText(head)
		t = strings.TrimSpace(reHeadArt.ReplaceAllString(t, ""))
		s := scoreText(t, ks)
		type it struct {
			t string
			s float64
			i int
		}
		var its []it
		for i, h := range children(m, "호") {
			x := str(h["내용"])
			for _, g := range children(h, "목") {
				x += " " + str(g["내용"])
			}
			x, _ = cleanLawText(x)
			if v := scoreText(x, ks); v > 0 {
				its = append(its, it{truncate(x, 200), v, i})
			}
		}
		sort.SliceStable(its, func(i, j int) bool { return its[i].s > its[j].s })
		if len(its) > 3 {
			its = its[:3]
		}
		all := t
		for _, x := range its {
			all += " " + x.t
		}
		s = scoreText(all, ks) + s*0.3
		if pos == 0 {
			s += 0.3 // 첫 항은 대개 원칙 규정
		}
		if strings.Contains(t, "불구하고") && !strings.HasPrefix(t, "①") {
			s -= 0.3
		}
		sort.Slice(its, func(i, j int) bool { return its[i].i < its[j].i })
		p := Passage{Text: truncate(t, 320)}
		for _, x := range its {
			p.Items = append(p.Items, x.t)
		}
		if t != "" && !strings.Contains(truncate(t, 12), "삭제") {
			cs = append(cs, cand{p, s, pos})
		}
	}
	ps := children(a, "항")
	if len(ps) == 0 {
		add(str(a["본문"]), a, 0)
	} else {
		for i, h := range ps {
			t := str(h["내용"])
			if t == "" {
				t = str(a["본문"])
			}
			add(t, h, i)
		}
	}
	sort.SliceStable(cs, func(i, j int) bool { return cs[i].s > cs[j].s })
	var top []cand
	for i, x := range cs {
		if i == 0 || i == 1 && x.s >= cs[0].s*0.7 && x.s > 0 {
			top = append(top, x)
		}
	}
	sort.Slice(top, func(i, j int) bool { return top[i].pos < top[j].pos })
	out := []Passage{}
	for _, x := range top {
		out = append(out, x.p)
	}
	return out
}

func excerptPassage(ex string, ks []kw) []Passage {
	t, _ := cleanLawText(ex)
	t = strings.TrimSpace(reHeadArt.ReplaceAllString(t, ""))
	parts := strings.Split(reCircled.ReplaceAllStringFunc(t, func(s string) string { return "\n" + s }), "\n")
	best, bs := "", -1.0
	for _, p := range parts {
		if p = strings.TrimSpace(p); p != "" {
			if s := scoreText(p, ks); s > bs {
				best, bs = p, s
			}
		}
	}
	if best == "" {
		return []Passage{}
	}
	return []Passage{{Text: truncate(best, 240)}}
}

var (
	reAmend   = regexp.MustCompile(`<[^<>]{2,400}>|\[(?:전문개정|본조신설|제목개정|종전|제\d+조)[^\]]{0,200}\]`)
	reHeadArt = regexp.MustCompile(`^제\s*\d+조(?:의\d+)?\s*\([^)]{1,60}\)\s*`)
	reCircled = regexp.MustCompile(`[①-⑳]`)
)

// ───────── 역할 분류 ─────────

const (
	rolePenalty = "위반 시 처벌·과태료"
	roleSanct   = "취소·환수·제재"
	roleDuty    = "해야 할 일·금지"
	roleProc    = "절차·기한"
	roleBase    = "기준·근거"
	roleScope   = "적용 대상·용어"
)

var (
	reDuty     = regexp.MustCompile(`(?:하|해)여?야 한다|아니 ?된다|못한다`)
	rePenalTxt = regexp.MustCompile(`징역|벌금에 처|과태료를 부과|벌금형을 과`)
	reDeadline = regexp.MustCompile(`\d+\s*(?:일|개월|시간|년)\s*(?:이내|전까지|이상 (?:공고|예고|게시)|전에)|지체\s*없이`)
)

func classify(title, text string) string {
	switch {
	case containsAny(title, []string{"벌칙", "과태료", "양벌"}) || rePenalTxt.MatchString(truncate(text, 400)) && strings.Contains(title, "죄"):
		return rolePenalty
	case containsAny(title, []string{"정의", "적용범위", "적용 범위", "적용대상", "적용 대상", "적용 제외", "다른 법률과의", "다른 법령과의", "목적"}):
		return roleScope
	case containsAny(title, []string{"취소", "환수", "반환", "제재", "과징금", "부가금", "이행강제금", "영업정지", "정지", "배제", "시정명령", "회수", "말소", "참가자격 제한"}):
		return roleSanct
	case containsAny(title, []string{"의무", "금지", "준수", "제한", "책무", "조치"}):
		return roleDuty
	case containsAny(title, []string{"신청", "신고", "절차", "통지", "통보", "공고", "고지", "제출", "예고", "이의", "청문", "심의", "협의", "승인", "허가", "인가", "등록", "조정", "명령"}):
		return roleProc
	case containsAny(title, []string{"기준", "권한", "위임", "위탁", "방법", "산정", "위원회"}):
		return roleBase
	case reDuty.MatchString(text):
		return roleDuty
	case reDeadline.MatchString(text):
		return roleProc
	}
	return roleBase
}

// ───────── 검색 ─────────

type Input struct {
	Raw   string
	Terms string
	Scope Scope
	Limit int
	Wide  bool // 글에 적힌 법령으로 좁히지 않고 전체에서 찾기
}

type row struct {
	r      obj
	rrf    float64
	inKw   map[string]bool
	score  float64
	cover  float64
	titled bool
	pin    float64
	issue  bool
	text   string
	hits   []string
}

type pool struct {
	mu   sync.Mutex
	rows map[string]*row
	errs []error
	ok   int
	home map[string]bool // 알아본 제도의 근거 법령
}

func (p *pool) add(list []obj, w float64) {
	p.mu.Lock()
	defer p.mu.Unlock()
	for i, r := range list {
		k := normLaw(str(r["법령명"])) + "|" + squash(str(r["조문"]))
		x := p.rows[k]
		if x == nil {
			x = &row{r: r, inKw: map[string]bool{}}
			p.rows[k] = x
		} else if x.r["mst"] == nil && r["mst"] != nil {
			x.r = r
		}
		x.rrf += w / float64(12+i)
	}
}

func (p *pool) done(err error) {
	p.mu.Lock()
	if isNet(err) {
		p.errs = append(p.errs, err)
	} else {
		p.ok++
	}
	p.mu.Unlock()
}

func (c *MCPClient) semantic(p *pool, q, terms string, w float64, keep func(string) bool) {
	args := obj{"query": q}
	if terms != "" {
		args["terms"] = terms
	}
	raw, err := c.CallTool("search_situation", args)
	var d struct {
		R []obj `json:"결과"`
	}
	if err == nil {
		err = json.Unmarshal([]byte(raw), &d)
	}
	p.done(err)
	var l []obj
	for _, r := range d.R {
		if keep == nil || keep(str(r["법령명"])) {
			l = append(l, r)
		}
	}
	p.add(l, w)
}

func (c *MCPClient) keywordIn(p *pool, law string, ks []kw, w float64) {
	var wg sync.WaitGroup
	for _, k := range ks {
		wg.Add(1)
		go func(k kw) {
			defer wg.Done()
			hits, name, err := c.inLaw(obj{"law_name": law, "query": k.w, "limit": 20})
			p.done(err)
			if err != nil || normLaw(name) != normLaw(law) {
				return // 없는 시행규칙 등을 다른 법령으로 잘못 잡은 경우
			}
			var l []obj
			// 제목에 걸린 조문을 앞에 둔다.
			sort.SliceStable(hits, func(i, j int) bool {
				return strings.Contains(squash(hits[i].Title), k.w) && !strings.Contains(squash(hits[j].Title), k.w)
			})
			for _, h := range hits {
				n, b := parseArticleNo(h.Art)
				l = append(l, obj{"법령명": name, "조문": artLabel(n, b), "조문제목": h.Title, "조문번호": n, "가지번호": b})
			}
			p.add(l, w*math.Min(k.weight, 1.6))
		}(k)
	}
	wg.Wait()
}

func family(law string, sub bool) []string {
	if !sub || subPart(law) != "" || !strings.HasSuffix(strings.TrimSpace(law), "법") && !strings.HasSuffix(strings.TrimSpace(law), "법률") {
		return []string{law}
	}
	return []string{law, law + " 시행령", law + " 시행규칙"}
}

func newPool() *pool { return &pool{rows: map[string]*row{}} }

var noiseTitles = []string{"서식", "권한의 위임", "권한의 위탁", "규제의 재검토", "시행일", "경과조치", "고유식별정보의 처리", "벌칙 적용에서 공무원 의제"}
var noiseLaws = []string{"직제", "정원", "사무분장"}

// rank 는 핵심어가 조문 전문에 얼마나 들어 있는지와 검색 순위를 합쳐 줄을 세운다.
func (p *pool) rank(ks []kw, q string, main map[string]bool) []*row {
	p.mu.Lock()
	defer p.mu.Unlock()
	var l []*row
	maxR := 0.0
	for _, x := range p.rows {
		t := str(x.r["발췌"])
		if a, ok := x.r["article"].(obj); ok {
			t = articlePlainText(a)
		}
		x.text, _ = cleanLawText(t)
		if n := len([]rune(x.text)); strings.Contains(x.text, "삭제") && n < 40 {
			continue
		}
		maxR = math.Max(maxR, x.rrf)
		l = append(l, x)
	}
	// 후보 조문 대부분에 나오는 낱말은 덜 중요하게 본다.
	df := make([]float64, len(ks))
	sq := make([]string, len(l))
	avg := 1.0
	for _, x := range l {
		avg += float64(len(x.text)) / float64(len(l))
	}
	for i, x := range l {
		sq[i] = squash(str(x.r["조문제목"]) + " " + x.text)
		for j, k := range ks {
			if keyHit(sq[i], k) > 0 {
				df[j]++
			}
		}
	}
	w := make([]float64, len(ks))
	tot := 0.0
	// 주제(분야)와 쟁점을 나눈다. 법령 이름에 거듭 나오면서 후보 절반 이상에 든 말은 주제로 본다.
	topic := make([]bool, len(ks))
	issues := 0
	for j, k := range ks {
		names := map[string]bool{}
		for _, x := range l {
			if n := squash(baseLaw(str(x.r["법령명"]))); strings.Contains(n, squash(k.w)) {
				names[n] = true
			}
		}
		topic[j] = k.topic || !k.added && len(names) >= 2 && df[j] >= 0.5*float64(len(l))
		if !topic[j] && k.weight >= 0.65 {
			issues++
		}
	}
	if issues == 0 {
		topic = make([]bool, len(ks))
	}
	for j, k := range ks {
		w[j] = k.weight * (0.4 + math.Log(1+float64(len(l))/(1+df[j]))/2)
		if df[j] == 0 {
			w[j] = 0
		}
		if topic[j] {
			w[j] *= 0.35
		}
		tot += w[j]
	}
	for i, x := range l {
		title := squash(str(x.r["조문제목"]))
		cov, ti, dens := 0.0, 0.0, 0.0
		norm := 0.4 + 0.6*float64(len(x.text))/avg
		x.hits = nil
		x.issue = issues == 0
		// 낱말들이 조문 여기저기가 아니라 한 항 안에서 함께 나오는지 본다.
		unit := 0.0
		if len(ks) > 1 {
			for _, u := range reCircled.Split(x.text, -1) {
				us, s := squash(u), 0.0
				for j, k := range ks {
					s += w[j] * keyHit(us, k)
				}
				unit = math.Max(unit, s)
			}
		}
		for j, k := range ks {
			h := keyHit(sq[i], k)
			if h > 0 {
				x.hits = append(x.hits, k.w)
				if h >= 0.9 && !topic[j] && k.weight >= 0.65 {
					x.issue = true
				}
			}
			cov += w[j] * h
			// 긴 조문에 한 번 스친 낱말보다, 조문 전체가 그 이야기인 쪽을 높인다.
			tf := math.Max(float64(strings.Count(sq[i], squash(k.w))), h)
			for _, a := range k.alt {
				tf += float64(strings.Count(sq[i], squash(a)))
			}
			dens += w[j] * tf / (tf + 1.2*norm)
			ti += w[j] * keyHit(title, k)
		}
		// 제목이 핵심어로 얼마나 설명되는지 ("보조금수령자에 대한 보조금의 환수" ← 보조금, 환수)
		tl, strong := 0.0, false
		if n := len([]rune(title)); n > 0 {
			cut := title
			for j, k := range ks {
				if w := squash(k.w); !topic[j] && strings.Contains(cut, w) {
					cut = strings.ReplaceAll(cut, w, "")
					strong = strong || k.weight >= 0.9
				}
			}
			tl = 1 - float64(len([]rune(cut)))/float64(n)
		}
		x.titled = strong
		if tot > 0 {
			cov = (cov + math.Max(unit, cov*0.5)) / 2 / tot
			if len(ks) == 1 {
				cov = math.Min(1, cov*2)
			}
			ti /= tot
			dens /= tot
		}
		x.cover = cov
		x.score = 0.18*cov + 0.24*dens + 0.13*math.Min(1, ti*2) + 0.15*tl + 0.3*x.rrf/math.Max(maxR, 1e-9)
		law := str(x.r["법령명"])
		if main[normLaw(baseLaw(law))] {
			x.score += 0.15
		}
		if containsAny(str(x.r["조문제목"]), noiseTitles) && !containsAny(q, noiseTitles) || containsAny(law, noiseLaws) && !containsAny(q, noiseLaws) {
			x.score *= 0.4
		}
		// 다른 조문 번호만 죽 늘어놓은 조문은 여러 낱말이 걸려도 답이 되는 경우가 드물다.
		if !strong && len(reArticle.FindAllString(x.text, 8)) >= 5 {
			x.score *= 0.7
		}
		if !x.issue {
			x.score *= 0.35 // 분야만 같고 물어본 쟁점은 없는 조문
		}
		if strong && x.pin < 0.9 && p.home[normLaw(baseLaw(law))] {
			x.pin = 0.9 // 근거 법령에서 제목에 그 쟁점이 적힌 조문
		}
		if x.pin > 0 {
			x.score = 0.75 + 0.35*x.pin + 0.1*x.score
			x.issue = true
		}
		if t := str(x.r["조문제목"]); t == "목적" {
			x.score *= 0.6
		}
	}
	sort.SliceStable(l, func(a, b int) bool {
		if l[a].score != l[b].score {
			return l[a].score > l[b].score
		}
		return str(l[a].r["법령명"])+str(l[a].r["조문"]) < str(l[b].r["법령명"])+str(l[b].r["조문"])
	})
	return l
}

func (c *MCPClient) fillArticles(l []*row, n int) {
	var wg sync.WaitGroup
	for i, x := range l {
		if i >= n {
			break
		}
		if x.r["article"] != nil {
			continue
		}
		wg.Add(1)
		go func(x *row) {
			defer wg.Done()
			no, br := parseArticleNo(str(x.r["조문"]))
			a, err := c.article(str(x.r["법령명"]), no, br)
			if err != nil || normLaw(str(a["법령명"])) != normLaw(str(x.r["법령명"])) {
				return
			}
			x.r["article"] = a
			x.r["시행일자"] = resultFromArticle(a, "")["시행일자"]
		}(x)
	}
	wg.Wait()
}

func present(l []*row, ks []kw, limit int) (core, all []obj) {
	core, all = []obj{}, []obj{}
	top := 0.0
	if len(l) > 0 {
		top = l[0].score
	}
	for i, x := range l {
		if i >= 60 {
			break
		}
		r := x.r
		if a, ok := r["article"].(obj); ok {
			r["요지"] = passagesFor(a, ks)
		} else {
			r["요지"] = excerptPassage(str(r["발췌"]), ks)
		}
		r["본문"] = x.text
		r["일치"] = x.hits
		r["역할"] = classify(str(r["조문제목"]), x.text)
		r["관련도"] = "낮음"
		if x.pin > 0 {
			r["관련도"], r["근거조문"] = "높음", true
		} else if !x.issue {
			// 낮음
		} else if x.cover >= 0.6 && (x.titled || len(ks) <= 2) || x.titled && x.cover >= 0.35 {
			r["관련도"] = "높음"
		} else if x.titled || x.cover >= 0.3 {
			r["관련도"] = "보통"
		}
		all = append(all, r)
		if len(core) < limit && x.score >= math.Min(top, 0.9)*0.5 && (len(ks) == 0 || x.issue && (len(x.hits) > 0 || x.pin > 0)) {
			core = append(core, r)
		}
	}
	return
}

// Search 는 단계별로 결과를 내보낸다. emit(이벤트, 값). alive 가 false 면 멈춘다.
func (c *MCPClient) Search(in Input, emit func(string, interface{}), alive func() bool) {
	text := fixArticleNo(normalizeText(in.Raw))
	oneline := truncate(strings.Join(strings.Fields(text), " "), 1500)
	if oneline == "" {
		emit("error", "검색할 글자가 없습니다. 표 테두리나 기호만 선택된 것 같아요.")
		return
	}
	if in.Limit <= 0 {
		in.Limit = 8
	}

	// 1) 글에 적힌 법령명을 정식 이름으로 확인
	laws := c.resolveLaws(oneline, 6)
	if !alive() {
		return
	}
	home := ""
	if in.Scope.Mode == "law" {
		home = in.Scope.Law
	}
	cites := detectCitations(oneline, laws, home)

	// 2) 법령명·조문번호를 뺀 나머지가 '찾는 내용'
	rest := oneline
	for _, l := range laws {
		rest = removeLawName(rest, l)
	}
	rest = reQuoted.ReplaceAllString(rest, " ")
	rest = strings.Join(strings.Fields(reArticle.ReplaceAllString(rest, " ")), " ")
	ks := extractKeywords(rest, 10)
	for _, t := range strings.FieldsFunc(in.Terms, func(r rune) bool { return r == ',' || r == ' ' || r == '/' }) {
		if len([]rune(t)) >= 2 {
			ks = append([]kw{{w: t, weight: 2.2, alt: aliases[t]}}, ks...)
		}
	}
	if len(ks) > 0 && in.Terms == "" {
		for _, t := range strings.Fields(legalTerms(oneline)) {
			ks = append(ks, kw{w: t, weight: 0.7, added: true})
		}
	}
	cons := matchConcepts(oneline)
	for _, cc := range cons {
		for _, w := range cc.words {
			ks = append(ks, kw{w: w, weight: 0.9, alt: aliases[w], added: true})
		}
	}
	ks = uniqKw(ks)

	// 3) 짧게 적은 말은 법령 이름으로도 찾아본다 ("보조금", "개인정보 보호")
	var cards []Law
	seenLaw := map[string]bool{}
	addCard := func(l Law) {
		if k := normLaw(l.Name); !seenLaw[k] {
			seenLaw[k] = true
			cards = append(cards, l)
		}
	}
	for _, l := range laws {
		addCard(l.Law)
	}
	short := len([]rune(squash(oneline))) <= 14
	if len(laws) == 0 && short && len(cites) == 0 {
		if ls, err := c.lawNames(oneline, 12); err == nil {
			for _, l := range ls {
				addCard(l)
			}
		}
	}
	if !alive() {
		return
	}
	if len(cards) == 0 {
		// 제도의 근거 법령을 바로 열 수 있게 보여준다.
		for _, cc := range cons {
			for _, r := range cc.refs {
				if len(cards) < 4 {
					addCard(c.lawInfo(r.law))
				}
			}
		}
	}
	emit("laws", cards)

	var cited []obj
	var cwg sync.WaitGroup
	if len(cites) > 0 {
		cwg.Add(1)
		go func() {
			defer cwg.Done()
			cited = c.FetchCitations(cites)
			for _, x := range cited {
				if a, ok := x["article"].(obj); ok {
					r := resultFromArticle(a, str(x["law"]))
					t, _ := cleanLawText(articlePlainText(a))
					r["요지"], r["본문"], r["역할"] = passagesFor(a, ks), t, classify(str(a["제목"]), t)
					x["row"] = r
				}
			}
			if alive() {
				emit("cited", cited)
			}
		}()
	}

	// 4) 찾을 범위 정하기
	targets, sub, label := in.Scope.targets(), in.Scope.Sub, in.Scope.Label()
	narrowed := false
	if len(targets) == 0 && len(laws) > 0 && !in.Wide && len([]rune(rest)) <= 60 {
		// 법령명을 직접 적은 짧은 검색은 그 법령 안에서 찾는다.
		for _, l := range laws {
			targets = append(targets, l.Law.Name)
		}
		targets, sub, narrowed = uniq(targets), true, true
		label = "「" + strings.Join(targets, "」·「") + "」"
	}
	main := map[string]bool{}
	for _, l := range laws {
		main[normLaw(baseLaw(l.Law.Name))] = true
	}

	base := obj{"범위": label, "좁힘": narrowed, "키워드": kwWords(ks), "강조": kwAlts(ks), "이해": conceptNames(cons)}
	if len(ks) == 0 {
		// 법령명이나 조문번호만 적은 경우: 의미검색으로 엉뚱한 조문을 늘어놓지 않는다.
		cwg.Wait()
		if !alive() {
			return
		}
		base["결과"], base["전체결과"], base["단계"] = []obj{}, []obj{}, "끝"
		if len(cards) > 0 {
			base["목차법령"] = cards[0].Name
			if len(cites) > 0 {
				base["목차법령"] = ""
			}
		} else if len(cites) == 0 {
			base["안내"] = "법령 이름이나 찾을 내용을 알아보지 못했어요. 조금 더 길게 적어 주세요."
		}
		emit("result", base)
		emit("answer", buildAnswer(nil, cited, nil))
		return
	}

	var keep func(string) bool
	if len(targets) > 0 {
		keep = func(n string) bool { return inScope(n, targets, sub) }
	}

	// 5) 여러 갈래로 한꺼번에 검색
	p := newPool()
	p.home = map[string]bool{}
	outside := len(cons) > 0 && keep != nil
	for _, cc := range cons {
		for i, r := range cc.refs {
			if i == 0 {
				p.home[normLaw(r.law)] = true
			}
			if keep != nil && keep(r.law) {
				outside = false
			}
		}
	}
	var wg sync.WaitGroup
	run := func(f func()) { wg.Add(1); go func() { defer wg.Done(); f() }() }
	run(func() { c.semantic(p, truncate(oneline, 600), in.Terms, 1.3, keep) })
	for _, cc := range cons {
		run(func() { c.semantic(p, cc.query, "", 0.8, keep) })
		run(func() { c.pinConcept(p, cc, keep) })
	}
	// 법령에서 쓰는 말로 바꿔 한 번 더 ("국가유산 현상변경" → "문화유산 현상변경")
	alt := rest
	for _, k := range ks {
		if len(k.alt) > 0 && !k.added {
			alt = strings.ReplaceAll(alt, k.w, k.alt[0])
		}
	}
	if alt != rest {
		run(func() { c.semantic(p, truncate(alt, 300), "", 0.8, keep) })
	}
	if len(targets) == 0 && len(cons) == 0 && len(ks) > 1 {
		run(func() { c.topicLaws(p, ks) })
	}
	kwq := strings.Join(kwWords(ks[:min(len(ks), 6)]), " ")
	if squash(kwq) != squash(oneline) {
		run(func() { c.semantic(p, kwq, "", 0.9, keep) })
	}
	if t := legalTerms(oneline); t != "" && in.Terms == "" {
		run(func() { c.semantic(p, truncate(oneline, 300), t, 0.8, keep) })
	}
	if len([]rune(oneline)) > 90 {
		for _, s := range splitQueries(text, 4) {
			run(func() { c.semantic(p, strings.Join(strings.Fields(s), " "), "", 0.7, keep) })
		}
	}
	if len(targets) > 0 {
		n := 5
		if len(targets) > 3 {
			n = 3
		}
		for _, t := range targets[:min(len(targets), 10)] {
			for _, l := range family(t, sub) {
				run(func() { c.keywordIn(p, l, ks[:min(len(ks), n)], 0.6) })
			}
		}
	}
	wg.Wait()
	if !alive() {
		return
	}
	if p.ok == 0 && len(p.errs) > 0 {
		cwg.Wait()
		emit("error", p.errs[0].Error())
		return
	}
	l := p.rank(ks, oneline, main)

	first := obj{}
	for k, v := range base {
		first[k] = v
	}
	first["결과"], first["전체결과"] = present(l, ks, in.Limit)
	first["단계"] = "정밀"
	emit("result", snapshot(first))

	// 6) 관련이 커 보이는 법령 안을 핵심어로 한 번 더 훑는다.
	if len(targets) == 0 {
		sum := map[string]float64{}
		for i, x := range l {
			if i < 15 {
				sum[str(x.r["법령명"])] += x.score
			}
		}
		var names []string
		for n := range sum {
			names = append(names, n)
		}
		sort.Slice(names, func(a, b int) bool {
			if sum[names[a]] != sum[names[b]] {
				return sum[names[a]] > sum[names[b]]
			}
			return names[a] < names[b]
		})
		for _, n := range names[:min(len(names), 3)] {
			run(func() { c.keywordIn(p, n, ks[:min(len(ks), 3)], 0.35) })
		}
		wg.Wait()
		l = p.rank(ks, oneline, main)
	}
	if !alive() {
		return
	}

	// 7) 상위 조문은 전문을 읽고 다시 줄을 세운다.
	c.fillArticles(l, 24)
	l = p.rank(ks, oneline, main)
	c.fillArticles(l, in.Limit+4)
	l = p.rank(ks, oneline, main)
	cwg.Wait()
	if !alive() {
		return
	}
	core, all := present(l, ks, in.Limit)
	base["결과"], base["전체결과"], base["단계"] = core, all, "끝"
	if len(all) == 0 {
		base["안내"] = "이 범위에서 맞는 조문을 찾지 못했어요. 범위를 '전체 법령'으로 바꾸거나 핵심 낱말만 넣어 보세요."
	} else if len(p.errs) > 0 {
		base["안내"] = "법제처 서버가 일부 요청에 응답하지 않아 결과가 덜 나왔을 수 있어요."
	}
	if outside {
		base["안내"] = "지금 고른 검색 범위에 이 제도의 근거 법령(" + cons[0].refs[0].law + ")이 들어 있지 않아요. 범위를 '전체 법령'으로 바꿔 보세요."
		base["좁힘"] = narrowed
	}
	emit("result", base)
	emit("answer", buildAnswer(core, cited, ks))
}

func snapshot(o obj) json.RawMessage {
	b, _ := json.Marshal(o)
	return b
}

// removeLawName 은 글에서 법령명(정식·약칭)을 띄어쓰기 차이와 상관없이 지운다.
func removeLawName(s string, l resolved) string {
	for _, n := range []string{l.Law.Name, l.Law.Short, baseLaw(l.Law.Name)} {
		if n == "" {
			continue
		}
		var sb strings.Builder
		sb.WriteString("「?")
		for i, r := range []rune(squash(n)) {
			if i > 0 {
				sb.WriteString(`\s*`)
			}
			if r == 'ㆍ' || r == '·' {
				sb.WriteString(`[ㆍ·]`)
			} else {
				sb.WriteString(regexp.QuoteMeta(string(r)))
			}
		}
		sb.WriteString(`」?(?:상의|상|에서|에게|에|의|은|는|을|를|과|와)?(\s|$|제)`)
		s = regexp.MustCompile(sb.String()).ReplaceAllString(s, " $1")
	}
	return s
}

func uniqKw(ks []kw) []kw {
	seen := map[string]bool{}
	var o []kw
	for _, k := range ks {
		if !seen[k.w] {
			seen[k.w] = true
			o = append(o, k)
		}
	}
	return o
}

func kwWords(ks []kw) []string {
	o := []string{}
	for _, k := range ks {
		o = append(o, k.w)
	}
	return o
}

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

func containsAny(s string, ks []string) bool {
	for _, k := range ks {
		if strings.Contains(s, k) {
			return true
		}
	}
	return false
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

func sortLinked(l []obj) {
	ord := map[string]int{"시행령": 0, "시행규칙": 1, "벌칙": 2}
	sort.SliceStable(l, func(a, b int) bool {
		x, y := ord[str(l[a]["구분"])], ord[str(l[b]["구분"])]
		if x != y {
			return x < y
		}
		n, bn := parseArticleNo(str(l[a]["조문"]))
		m, bm := parseArticleNo(str(l[b]["조문"]))
		if n != m {
			return n < m
		}
		return bn < bm
	})
}

func conceptNames(cs []concept) []string {
	o := []string{}
	for _, c := range cs {
		o = append(o, c.name)
	}
	return o
}

func kwAlts(ks []kw) []string {
	o := []string{}
	for _, k := range ks {
		o = append(o, k.w)
		o = append(o, k.alt...)
	}
	return uniq(o)
}
