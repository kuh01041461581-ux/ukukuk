package lawidx

import (
	"bytes"
	"compress/gzip"
	"io"
	"math"
	"regexp"
	"sort"
	"strings"
	"unicode/utf8"
)

// Names 는 현행 법령 전체의 이름표. 색인에 조문을 담지 않은 법령도 이름은 알고 있어야
// "관세 환급" 을 물었을 때 엉뚱한 법에서 답을 고르지 않고 관세법을 받아 오게 할 수 있다.
type Names struct {
	List []LawName
	by   map[string]int
	df   map[string]int
}

type LawName struct {
	Name, Short, Type, Ministry string
	words                       []string
}

func LoadNames(gz []byte) *Names {
	r, err := gzip.NewReader(bytes.NewReader(gz))
	if err != nil {
		return ParseNames("")
	}
	b, _ := io.ReadAll(io.LimitReader(r, 8<<20))
	return ParseNames(string(b))
}

// ParseNames 는 "이름\t약칭\t종류\t소관" 줄들을 읽는다.
func ParseNames(tsv string) *Names {
	n := &Names{by: map[string]int{}, df: map[string]int{}}
	for _, l := range strings.Split(tsv, "\n") {
		f := strings.Split(l, "\t")
		if len(f) != 4 {
			continue
		}
		x := LawName{Name: f[0], Short: f[1], Type: f[2], Ministry: f[3], words: subjectWords(f[0])}
		i := len(n.List)
		n.List = append(n.List, x)
		n.by[NormName(x.Name)] = i
		if s := NormName(x.Short); s != "" {
			if _, ok := n.by[s]; !ok {
				n.by[s] = i
			}
		}
	}
	// 낱말이 얼마나 흔한지: 이름 어딘가에 그 낱말이 든 법률의 수 ("지역" 은 흔하고 "낚시" 는 드물다)
	for i := range n.List {
		if n.List[i].Type != "법률" {
			continue
		}
		for _, w := range n.List[i].words {
			if _, ok := n.df[w]; ok {
				continue
			}
			c := 0
			for j := range n.List {
				if n.List[j].Type == "법률" && strings.Contains(n.List[j].Name, w) {
					c++
				}
			}
			n.df[w] = c
		}
	}
	return n
}

var (
	reNameTail = regexp.MustCompile(`(?:에\s*(?:관한|대한|따른)\s*)?(?:특별조치법|특별법|특례법|기본법|임시조치법|조치법|처벌법|촉진법|지원법|진흥법|관리법|보호법|육성법|법률|법|규정|규칙|직제|령)$`)
	reNameSep  = regexp.MustCompile(`[\sㆍ·,]+|에\s*관한|에\s*대한|에\s*따른`)
	// "종자산업", "축산물위생관리" 처럼 붙은 말의 뒤쪽 흔한 말
	reNameGen  = regexp.MustCompile(`^(\p{L}{2,}?)(산업|사업|관리|안전|보호|보전|진흥|육성|지원|위생|개발|이용|운영|시설|복지|예방)+$`)
	reNameWord = regexp.MustCompile(`(?:의|을|를|등|및|에|한|하는|위한|와|과)$`)
	nameStop   = map[string]bool{"및": true, "등": true, "의": true, "관한": true, "대한": true, "따른": true, "위한": true, "국가": true, "특례": true, "일부": true, "기타": true}
)

// subjectWords 는 법령 이름에서 주제를 나타내는 낱말들.
func subjectWords(name string) []string {
	s := reNameTail.ReplaceAllString(name, "")
	var out []string
	for _, w := range reNameSep.Split(s, -1) {
		if utf8.RuneCountInString(w) > 2 {
			w = reNameWord.ReplaceAllString(w, "")
		}
		if m := reNameGen.FindStringSubmatch(w); m != nil {
			w = m[1]
		}
		if !nameStop[w] && !contains(out, w) && w != "" {
			out = append(out, w) // 한 글자 낱말("섬")도 이름의 일부로 센다
		}
	}
	return out
}

func (n *Names) weight(w string) float64 {
	return math.Max(0.2, math.Log(float64(len(n.List)+1)/float64(3*n.df[w]+1)))
}

// match 는 글에 법령 이름의 주제어가 얼마나 나오는지: 나온 낱말의 무게, 이름 전체에서 차지하는 비율, 가장 드문 낱말
func (n *Names) match(words []string, flat string, starts map[int]bool, known func(string) bool) (hit, part, rare float64, got []string) {
	sum := 0.0
	for _, w := range words {
		v := n.weight(w)
		sum += v
		if utf8.RuneCountInString(w) < 2 {
			continue
		}
		for from := 0; ; {
			i := strings.Index(flat[from:], w)
			if i < 0 {
				break
			}
			i += from
			e := i + len(w)
			from = e
			if !starts[i] || !starts[e] && !nameTail(flat[e:], known) {
				continue // "어린이집" 속의 "어린이", "약사" 앞의 "한"
			}
			hit += v
			rare = math.Max(rare, v)
			got = append(got, w)
			starts[e] = true // 붙여 쓴 말의 다음 토막도 낱말의 시작으로 본다
			break
		}
	}
	if sum > 0 {
		part = hit / sum
	}
	return
}

var reNameJosa = regexp.MustCompile(`^(?:$|은|는|이|가|을|를|에|의|와|과|로|도|만|나|으로|에서|이나|법)`)

// nameTail 은 낱말 뒤에 붙은 말이 조사이거나 색인에 있는 다른 낱말인지 본다.
func nameTail(rest string, known func(string) bool) bool {
	if reNameJosa.MatchString(rest) {
		return true
	}
	r := []rune(rest)
	for l := 2; l <= 4 && l <= len(r); l++ {
		if known(string(r[:l])) {
			return true
		}
	}
	return false
}

func wordStarts(text string) (flat string, starts map[int]bool) {
	var b strings.Builder
	starts = map[int]bool{}
	fresh := true
	for _, r := range text {
		if r == ' ' || r == '\n' || r == '\t' || r == 'ㆍ' || r == '·' || r == ',' || r == '(' || r == '"' || r == '/' {
			fresh = true
			continue
		}
		if fresh {
			starts[b.Len()] = true
			fresh = false
		}
		b.WriteRune(r)
	}
	return b.String(), starts
}

// Outside 는 색인에 없는 법률 가운데 이름이 질문의 주제와 맞는 것 (많아야 둘).
// 색인에 있는 법률이 그 주제를 이미 다루면 고르지 않는다.
func (n *Names) Outside(ix *Index, text string) []string {
	if utf8.RuneCountInString(text) > 400 {
		text = string([]rune(text)[:400])
	}
	flat, starts := wordStarts(text)
	first := ""
	for _, w := range strings.Fields(text) {
		first = w // 질문의 첫 낱말이 대개 주제다
		break
	}
	try := func(words []string) (float64, float64, float64, []string) {
		c := make(map[int]bool, len(starts)+4)
		for k := range starts {
			c[k] = true
		}
		return n.match(words, flat, c, ix.known)
	}
	type cand struct {
		name   string
		s, hit float64
	}
	var cs []cand
	var in []cand
	for i := range n.List {
		x := &n.List[i]
		if x.Type != "법률" || len(x.words) == 0 {
			continue
		}
		hit, part, rare, got := try(x.words)
		if hit == 0 {
			continue
		}
		if _, k := ix.Statute(x.Name); k >= 0 {
			s := hit * part
			if strings.HasPrefix(first, got[0]) {
				s *= 1.5
			}
			in = append(in, cand{x.Name, s, hit})
			continue
		}
		// 이름의 첫 낱말이 그 법의 주제다. 뒤쪽 흔한 말 하나만 겹친 것은 버린다.
		s := hit * part
		if strings.HasPrefix(first, got[0]) {
			s *= 1.5
			if got[0] == x.words[0] && rare > 5.5 {
				part = math.Max(part, 0.45) // "대부업 최고 이자" → 대부업 등의 등록 및 금융이용자 보호에 관한 법률
			}
		}
		if len(got) < 2 && (part < 0.45 || got[0] != x.words[0]) || part < 0.25 || rare < 4 {
			continue
		}
		cs = append(cs, cand{x.Name, s, hit})
	}
	top := 0.0
	for _, c := range in {
		top = math.Max(top, c.s)
	}
	sort.SliceStable(cs, func(a, b int) bool { return cs[a].s > cs[b].s })
	var out []string
	for _, tp := range topics {
		if tp.re.MatchString(text) {
			for _, l := range tp.laws {
				if _, k := ix.Statute(l); k < 0 && !contains(out, l) && len(out) < 2 {
					out = append(out, l)
				}
			}
		}
	}
	for _, c := range cs {
		if contains(out, c.name) {
			continue
		}
		if len(out) == 2 || c.s < 0.4*cs[0].s || c.s <= 1.05*top {
			break
		}
		out = append(out, c.name)
	}
	return out
}

type topic struct {
	re   *regexp.Regexp
	laws []string
}

func tp(re string, laws ...string) topic { return topic{regexp.MustCompile(re), laws} }

// topics 는 법령 이름에 그 말이 없어 이름만으로는 못 찾는 주제들. 색인에 없을 때만 쓴다.
var topics = []topic{
	tp(`연말\s*정산|종합\s*소득세?|양도\s*(?:소득)?세|근로\s*소득|사업\s*소득|원천\s*징수`, "소득세법"),
	tp(`부가(?:가치)?\s*세|세금\s*계산서`, "부가가치세법"),
	tp(`상속세|증여세`, "상속세 및 증여세법"),
	tp(`종합\s*부동산\s*세|종부세`, "종합부동산세법"),
	tp(`인지세`, "인지세법"),
	tp(`비자|체류\s*(?:자격|기간|연장)?|불법\s*체류|강제\s*퇴거|출입국`, "출입국관리법"),
	tp(`귀화|국적\s*(?:취득|상실|회복)`, "국적법"),
	tp(`도축|축산물`, "축산물 위생관리법"),
	tp(`정신\s*(?:병원|질환|건강)`, "정신건강증진 및 정신질환자 복지서비스 지원에 관한 법률"),
	tp(`광업권|채굴`, "광업법"),
	tp(`이자\s*(?:제한|율)?\s*(?:최고|상한|한도)|최고\s*이자`, "이자제한법", "대부업 등의 등록 및 금융이용자 보호에 관한 법률"),
	tp(`주주\s*총회|이사회\s*(?:결의|소집)|법인\s*등기|회사\s*설립|주식회사|보험\s*계약|운송인`, "상법"),
	tp(`어린이집|보육\s*(?:교사|료|교직원)`, "영유아보육법"),
	tp(`유치원`, "유아교육법"),
	tp(`개인\s*회생|파산`, "채무자 회생 및 파산에 관한 법률"),
	tp(`등기\s*(?:부|신청|말소|이전)|소유권\s*이전\s*등기`, "부동산등기법"),
	tp(`특허|실용\s*신안`, "특허법"),
	tp(`디자인\s*등록`, "디자인보호법"),
	tp(`영업\s*비밀|부정\s*경쟁`, "부정경쟁방지 및 영업비밀보호에 관한 법률"),
	tp(`스토킹`, "스토킹범죄의 처벌 등에 관한 법률"),
	tp(`음주\s*운항|선박\s*검사`, "선박안전법"),
	tp(`허위\s*광고|과장\s*광고`, "표시ㆍ광고의 공정화에 관한 법률"),
	tp(`전자\s*상거래|청약\s*철회|온라인\s*쇼핑`, "전자상거래 등에서의 소비자보호에 관한 법률"),
	tp(`할부`, "할부거래에 관한 법률"),
	tp(`방문\s*판매|다단계`, "방문판매 등에 관한 법률"),
	tp(`약관`, "약관의 규제에 관한 법률"),
	tp(`신용\s*(?:정보|카드)`, "신용정보의 이용 및 보호에 관한 법률"),
	tp(`최저\s*임금`, "최저임금법"),
	tp(`퇴직\s*(?:금|연금)`, "근로자퇴직급여 보장법"),
	tp(`육아\s*휴직|성희롱`, "남녀고용평등과 일ㆍ가정 양립 지원에 관한 법률"),
	tp(`비정규직|기간제`, "기간제 및 단시간근로자 보호 등에 관한 법률"),
	tp(`노동\s*조합|단체\s*교섭|파업`, "노동조합 및 노동관계조정법"),
	tp(`임금\s*체불|체당금|대지급금`, "임금채권보장법"),
	tp(`전기차\s*충전|친환경\s*(?:자동차|차)`, "환경친화적 자동차의 개발 및 보급 촉진에 관한 법률"),
	tp(`석면`, "석면안전관리법"),
	tp(`수목장|화장\s*(?:시설|장)|봉안`, "장사 등에 관한 법률"),
}

// Get 은 이름이나 약칭이 딱 맞는 법령.
func (n *Names) Get(name string) *LawName {
	if i, ok := n.by[NormName(name)]; ok {
		return &n.List[i]
	}
	return nil
}

// In 은 글에 이름이 그대로 나온 법령들 (긴 이름 먼저, 겹치지 않게). To 는 이름이 끝난 자리.
func (n *Names) In(text string) []NameAt {
	var b strings.Builder
	var at []int
	for i, r := range text {
		k := NormName(string(r))
		if k == "" || r == '\n' {
			continue
		}
		b.WriteString(k)
		for j := 0; j < len(k); j++ {
			at = append(at, i)
		}
	}
	flat := b.String()
	var out []NameAt
	for k, i := range n.by {
		if utf8.RuneCountInString(k) < 3 {
			continue
		}
		for from := 0; ; {
			j := strings.Index(flat[from:], k)
			if j < 0 {
				break
			}
			j += from
			from = j + len(k)
			_, w := utf8.DecodeRuneInString(text[at[from-1]:])
			a := at[j]
			if r, _ := utf8.DecodeLastRuneInString(text[:a]); a > 0 && isHangul(r) {
				continue
			}
			out = append(out, NameAt{i, a, at[from-1] + w})
		}
	}
	sort.Slice(out, func(i, j int) bool {
		if x, y := out[i].To-out[i].From, out[j].To-out[j].From; x != y {
			return x > y
		}
		return out[i].From < out[j].From
	})
	var keep []NameAt
	for _, s := range out {
		ok := true
		for _, k := range keep {
			if s.From < k.To && k.From < s.To {
				ok = false
			}
		}
		if ok {
			keep = append(keep, s)
		}
	}
	sort.Slice(keep, func(i, j int) bool { return keep[i].From < keep[j].From })
	return keep
}

// Suggest 는 적은 글자가 들어간 법령 이름. 앞에서부터 맞는 것, 짧은 것이 먼저 온다.
func (n *Names) Suggest(q string, max int) []LawName {
	k := NormName(q)
	if k == "" {
		return nil
	}
	type x struct {
		i, s int
	}
	var xs []x
	for i := range n.List {
		a, b := NormName(n.List[i].Name), NormName(n.List[i].Short)
		s := -1
		switch {
		case a == k || b == k:
			s = 0
		case strings.HasPrefix(a, k) || b != "" && strings.HasPrefix(b, k):
			s = 100 + utf8.RuneCountInString(a)
		case strings.Contains(a, k) || strings.Contains(b, k):
			s = 300 + utf8.RuneCountInString(a)
		}
		if s < 0 {
			continue
		}
		if n.List[i].Type != "법률" {
			s += 60
		}
		xs = append(xs, x{i, s})
	}
	sort.SliceStable(xs, func(a, b int) bool { return xs[a].s < xs[b].s })
	var out []LawName
	for _, y := range xs {
		if len(out) < max {
			out = append(out, n.List[y.i])
		}
	}
	return out
}
