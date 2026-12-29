package lawidx

import (
	"math"
	"regexp"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
)

// Doc 은 검색 단위. 조문 하나 또는 별표·서식 하나다.
type Doc struct {
	ID    int
	Stat  int      // Index.Stats 위치
	Fam   int      // 법률 단위 묶음
	Art   *Article // 별표·서식이면 nil
	Tab   *Table
	Title string // 띄어쓰기를 없앤 제목
	Nick  string // 실무에서 부르는 말로 풀어 쓴 설명 (없으면 빈 글)
	nick  string
	Body  string // 띄어쓰기를 없앤 본문. 줄은 \n 으로 나뉜다
	Level int    // 0 법률(또는 단독 규정) 1 시행령 2 시행규칙 3 별표 4 서식

	Parents []int // 근거 조문 (법 제N조 → 시행령). 앞에 있을수록 직접적
	Kids    []int // 이 조문에서 이어지는 하위 조문·별표
	Pens    []Ref // 이 조문을 어겼을 때의 벌칙
	Refs    []Ref // 이 조문이 가리키는 조문 (다른 법령 포함). Line 은 이 조문의 줄
	By      []Ref // 이 조문을 가리키는 조문. Line 은 그 조문의 줄
	uses    bool  // 다른 조문을 '준용한다'
	deem    bool  // 다른 허가를 '받은 것으로 본다'
	pen     bool  // 벌칙·과태료 조문
	junk    bool  // 어느 질문에든 답이 되는 일이 거의 없는 조문
}

type Ref struct {
	Doc  int
	Line int
}

type Fam struct {
	Base  string
	Short string
	name  string // 띄어쓰기 없는 이름+줄임말
	subj  string // 이름에서 주제어만 ("전통사찰의 보존 및 지원에 관한 법률" → 전통사찰)
	twin  float64
	auth  float64 // 다른 법률들이 얼마나 가리키는가 (0~1)
	Stats []int
}

type artKey struct{ stat, no, br int }

type Index struct {
	Stats []Statute
	Docs  []Doc
	Fams  []Fam

	byName  map[string]int // 이름·줄임말(정규화) → Stats
	byArt   map[artKey]int
	byTab   map[string]int // "stat|별표|2"
	vocab   map[string]int // 제목에 쓰인 낱말 → 횟수
	avgLen  float64
	statFam []int
}

func Squash(s string) string {
	var b strings.Builder
	b.Grow(len(s))
	for _, r := range s {
		switch {
		case r == ' ' || r == '\t' || r == '\u00a0' || r == '\u3000':
		case r == '·' || r == '‧' || r == '･' || r == '・':
			b.WriteRune('ㆍ')
		case r >= 'A' && r <= 'Z':
			b.WriteRune(r + 32)
		default:
			b.WriteRune(r)
		}
	}
	return b.String()
}

// NormName 은 법령 이름 비교용 (띄어쓰기·가운뎃점·낫표 차이 무시).
func NormName(s string) string {
	return strings.NewReplacer("「", "", "」", "", "ㆍ", "").Replace(Squash(s))
}

var (
	reParen    = regexp.MustCompile(`\([^()]*\)`)
	reLawRef   = regexp.MustCompile(`(「[^」]{2,60}」|법|영|같은법|같은영)?(?:시행령|시행규칙)?제(\d+)조(?:의(\d+))?`)
	reTabTitle = regexp.MustCompile(`제(\d+)조(?:의(\d+))?`)
	reTabRef   = regexp.MustCompile(`(별표|별지)(?:제)?(\d+)?(?:호)?(?:의(\d+))?`)
	rePenTitle = regexp.MustCompile(`벌칙|과태료|양벌|벌금|과징금|이행강제금|가산금|(?:의|등의)죄$|죄$|일수죄|미수범|과실범`)
	reWordSep  = regexp.MustCompile(`[\sㆍ,()「」·]+`)
)

// Build 는 법령들을 검색할 수 있게 엮는다.
func Build(sts []Statute) *Index {
	ix := &Index{Stats: sts, byName: map[string]int{}, byArt: map[artKey]int{}, byTab: map[string]int{}, vocab: map[string]int{}}
	fam := map[string]int{}
	for i := range sts {
		s := &sts[i]
		f, ok := fam[s.Base]
		if !ok {
			f = len(ix.Fams)
			fam[s.Base] = f
			ix.Fams = append(ix.Fams, Fam{Base: s.Base, Short: s.Base})
		}
		F := &ix.Fams[f]
		F.Stats = append(F.Stats, i)
		ix.statFam = append(ix.statFam, f)
		if s.Name == s.Base && s.Short != "" {
			F.Short = s.Short
		}
		ix.byName[NormName(s.Name)] = i
		if s.Short != "" {
			if _, dup := ix.byName[NormName(s.Short)]; !dup {
				ix.byName[NormName(s.Short)] = i
			}
		}
		lv := 2
		switch {
		case s.Name == s.Base:
			lv = 0
		case s.Type == "대통령령":
			lv = 1
		}
		for j := range s.Arts {
			a := &s.Arts[j]
			id := len(ix.Docs)
			ix.byArt[artKey{i, a.No, a.Br}] = id
			ix.Docs = append(ix.Docs, Doc{ID: id, Stat: i, Fam: f, Art: a, Level: lv})
		}
		for j := range s.Tables {
			t := &s.Tables[j]
			id := len(ix.Docs)
			ix.byTab[tabKey(i, t.Kind, t.No)] = id
			l := 3
			if t.Kind != "별표" {
				l = 4
			}
			ix.Docs = append(ix.Docs, Doc{ID: id, Stat: i, Fam: f, Tab: t, Level: l})
		}
	}
	for i := range ix.Fams {
		F := &ix.Fams[i]
		F.name = NormName(F.Base) + "\n" + NormName(F.Short)
		if x := famAlias[F.Short]; x != "" {
			F.name += "\n" + x
		}
		F.subj = subject(F.Base, F.Short)
		F.twin = 1
		if national[F.Short] {
			F.twin = 0.86
		}
	}
	// 글 정리와 연결은 서로 독립이라 나눠서 한다.
	ix.parallel(func(d *Doc) {
		if d.Art != nil {
			d.Title = Squash(d.Art.Title)
			var b strings.Builder
			for k, l := range d.Art.Lines {
				if k > 0 {
					b.WriteByte('\n')
				}
				b.WriteString(Squash(l))
			}
			d.Body = b.String()
		} else {
			d.Title = Squash(d.Tab.Title)
		}
		d.deem = strings.Contains(d.Body, "받은것으로본다")
		d.pen = d.Art != nil && rePenTitle.MatchString(d.Title) && !strings.Contains(d.Title, "공무원의제")
		for _, j := range junkTitles {
			if strings.Contains(d.Title, j) {
				d.junk = true
			}
		}
	})
	n, arts := 0, 0
	for i := range ix.Docs {
		d := &ix.Docs[i]
		if d.Art != nil {
			n += len(d.Body)
			arts++
			for _, w := range titleWords(d.Art.Title) {
				ix.vocab[w]++
			}
		}
	}
	for i := range ix.Stats {
		for _, w := range titleWords(strings.NewReplacer("시행령", "", "시행규칙", "").Replace(ix.Stats[i].Name)) {
			ix.vocab[w]++
		}
	}
	for old, now := range renamed {
		for _, tail := range []string{"", " 시행령", " 시행규칙"} {
			if i, ok := ix.byName[NormName(now+tail)]; ok {
				k := NormName(old + tail)
				if _, dup := ix.byName[k]; !dup {
					ix.byName[k] = i
				}
			}
		}
	}
	ix.avgLen = float64(n) / math.Max(1, float64(arts))
	ix.nickname()
	ix.link()
	return ix
}

// 이름이 바뀐 법령과 흔히 부르는 이름
var renamed = map[string]string{
	"문화재보호법": "문화유산법", "문화유산보호법": "문화유산법", "매장문화재 보호 및 조사에 관한 법률": "매장유산법", "매장문화재법": "매장유산법", "매장문화유산법": "매장유산법",
	"문화재수리 등에 관한 법률": "국가유산수리법", "문화재수리법": "국가유산수리법", "문화유산수리법": "국가유산수리법", "무형문화재 보전 및 진흥에 관한 법률": "무형유산법", "무형문화재법": "무형유산법",
	"영향진단법": "국가유산영향진단법", "고도보존법": "고도육성법", "등록문화유산법": "근현대문화유산법", "신에너지 및 재생에너지 개발ㆍ이용ㆍ보급 촉진법": "재생에너지법", "신재생에너지법": "재생에너지법",
	"주택임대차보호법": "주택임대차법", "상가건물 임대차보호법": "상가임대차법", "상가임대차보호법": "상가임대차법", "공유재산 및 물품관리법": "공유재산법", "김영란법": "청탁금지법", "토지보상법": "토지보상법",
	"기부금품의 모집 및 사용에 관한 법률": "기부금품의 모집ㆍ사용 및 기부문화 활성화에 관한 법률", "기부금품법": "기부금품의 모집ㆍ사용 및 기부문화 활성화에 관한 법률",
	"지방공무원 여비규정": "공무원 여비 규정", "공무원여비규정": "공무원 여비 규정", "산재보험법": "산업재해보상보험법", "근기법": "근로기준법", "개보법": "개인정보 보호법", "국토법": "국토계획법",
}

// 지방자치단체에서 찾을 때는 짝이 되는 지방 법령이 먼저다. (질문에 '국가'가 있으면 적용하지 않는다)
var national = map[string]bool{"국가계약법": true, "보조금법": true, "국유재산법": true, "국가공무원법": true, "국가공무원 복무규정": true, "공무원수당규정": true, "공무원수당 등에 관한 규정": true}

var genericName = map[string]bool{"보존": true, "활용": true, "관리": true, "지원": true, "진흥": true, "이용": true, "보호": true, "조사": true, "설치": true, "운영": true, "육성": true, "처리": true, "사용": true, "특별": true, "방지": true, "금지": true, "촉진": true, "활성화": true, "보장": true, "처벌": true, "개발": true, "보급": true, "조성": true, "규제": true, "구축": true, "제한": true, "예방": true, "안전": true, "정비": true, "수리": true, "업무": true}

// subject 는 법령 이름이 다루는 대상을 뽑는다.
func subject(base, short string) string {
	x := strings.TrimSuffix(NormName(short), "법")
	for _, t := range []string{"보호", "관리", "육성", "진흥", "보존활용", "특별", "기본"} {
		if len([]rune(x))-len([]rune(t)) >= 2 {
			x = strings.TrimSuffix(x, t)
		}
	}
	if len([]rune(x)) >= 2 && !genericName[x] {
		return x
	}
	for _, w := range titleWords(base) {
		if !genericName[w] {
			return w
		}
	}
	return x
}

func tabKey(stat int, kind, no string) string { return strconv.Itoa(stat) + "|" + kind + "|" + no }

func (ix *Index) parallel(f func(*Doc)) {
	n := runtime.NumCPU()
	if n > 8 {
		n = 8
	}
	var wg sync.WaitGroup
	step := (len(ix.Docs) + n - 1) / max(n, 1)
	for s := 0; s < len(ix.Docs); s += max(step, 1) {
		wg.Add(1)
		go func(a, b int) {
			defer wg.Done()
			for i := a; i < b; i++ {
				f(&ix.Docs[i])
			}
		}(s, min(s+step, len(ix.Docs)))
	}
	wg.Wait()
}

var titleTail = []string{"에대한", "에서", "에게", "에게서", "까지", "부터", "에는", "에도", "에관한", "으로인한", "에따른", "에서의", "으로서의", "으로의", "에의한", "등에", "등의", "등을", "등", "의", "에", "을", "를", "과", "와", "이", "가", "은", "는", "으로", "로"}

// titleWords 는 제목을 낱말로 나눈다. 이 낱말들이 질문을 끊어 읽을 때의 사전이 된다.
func titleWords(t string) []string {
	var out []string
	for _, w := range reWordSep.Split(t, -1) {
		w = Squash(w)
		for _, s := range titleTail {
			if strings.HasSuffix(w, s) && len([]rune(w))-len([]rune(s)) >= 2 {
				w = strings.TrimSuffix(w, s)
				break
			}
		}
		if n := len([]rune(w)); n >= 2 && n <= 12 {
			out = append(out, w)
		}
	}
	return out
}

// link 는 조문 글에서 "법 제35조제1항에 따라" 같은 문구를 읽어 조문끼리 잇는다.
func (ix *Index) link() {
	// 같은 법률에 딸린 법률·시행령
	law := make([]int, len(ix.Fams))
	dec := make([]int, len(ix.Fams))
	for i := range law {
		law[i], dec[i] = -1, -1
		for _, s := range ix.Fams[i].Stats {
			switch {
			case ix.Stats[s].Name == ix.Stats[s].Base:
				law[i] = s
			case ix.Stats[s].Type == "대통령령":
				dec[i] = s
			}
		}
	}
	ix.parallel(func(d *Doc) {
		add := func(p int) {
			if p == d.ID {
				return
			}
			for _, x := range d.Parents {
				if x == p {
					return
				}
			}
			if len(d.Parents) < 6 {
				d.Parents = append(d.Parents, p)
			}
		}
		if d.Tab != nil {
			// "국내 여비 지급표(제10조부터 제13조까지 관련)"
			for _, m := range reTabTitle.FindAllStringSubmatch(d.Title, -1) {
				no, _ := strconv.Atoi(m[1])
				br, _ := strconv.Atoi(m[2])
				if p, ok := ix.byArt[artKey{d.Stat, no, br}]; ok {
					add(p)
				}
			}
			return
		}
		ext := false // 「다른 법」 제3조 및 제4조 처럼 다른 법령을 가리키는 중인지
		extStat := -1
		last, line := 0, 0
		ref := func(p int) {
			if p != d.ID && len(d.Refs) < 80 {
				r := Ref{p, line}
				for _, x := range d.Refs {
					if x == r {
						return
					}
				}
				d.Refs = append(d.Refs, r)
			}
		}
		d.uses = strings.Contains(d.Body, "준용한다") || strings.Contains(d.Body, "준용하")
		for _, m := range reLawRef.FindAllStringSubmatchIndex(d.Body, -1) {
			gap := d.Body[last:m[0]]
			line += strings.Count(d.Body[last:m[1]], "\n")
			last = m[1]
			pre := ""
			if m[2] >= 0 {
				pre = d.Body[m[2]:m[3]]
			}
			no, _ := strconv.Atoi(d.Body[m[4]:m[5]])
			br := 0
			if m[6] >= 0 {
				br, _ = strconv.Atoi(d.Body[m[6]:m[7]])
			}
			switch {
			case strings.HasPrefix(pre, "「"):
				ext, extStat = true, -1
				if i, ok := ix.byName[NormName(pre)]; ok {
					extStat = i
				}
				// 이 법률의 정식 이름을 적은 경우는 자기 법률이다.
				if NormName(pre) == NormName(ix.Fams[d.Fam].Base) && d.Level > 0 {
					ext = false
					pre = "법"
				}
			case strings.HasPrefix(pre, "같은법"), strings.HasPrefix(pre, "같은영"):
				if ext {
					continue
				}
			case pre == "법" || pre == "영":
				// "국가재정법 제3조" 처럼 이름 끝의 '법' 은 제외
				if r := lastRune(d.Body[:m[0]]); isHangul(r) && !strings.HasSuffix(gap, "에따라") && r != '및' && r != '는' && r != '과' && r != '와' && r != '의' && r != '한' {
					ext = true
				} else {
					ext = false
				}
			default:
				if ext && !connects(gap) {
					ext = false
				}
			}
			if ext {
				if extStat >= 0 {
					if p, ok := ix.byArt[artKey{extStat, no, br}]; ok {
						ref(p)
					}
				}
				continue
			}
			switch {
			case pre == "법" && d.Level > 0 && law[d.Fam] >= 0:
				if p, ok := ix.byArt[artKey{law[d.Fam], no, br}]; ok {
					add(p)
					ref(p)
				}
			case pre == "영" && d.Level == 2 && dec[d.Fam] >= 0:
				if p, ok := ix.byArt[artKey{dec[d.Fam], no, br}]; ok {
					add(p)
					ref(p)
				}
			case pre == "":
				if p, ok := ix.byArt[artKey{d.Stat, no, br}]; ok {
					ref(p)
				}
				// "제32조부터 제34조까지" 는 사이 조문도 가리킨다.
				if n := len(d.Refs); n >= 2 && gap == "부터" {
					a, b := ix.Docs[d.Refs[n-2].Doc].Art, ix.Docs[d.Refs[n-1].Doc].Art
					if a != nil && b != nil && b.No > a.No && b.No-a.No < 15 {
						for k := a.No + 1; k < b.No; k++ {
							if p, ok := ix.byArt[artKey{d.Stat, k, 0}]; ok {
								ref(p)
							}
						}
					}
				}
			}
		}
	})
	// 여러 조문을 가리키면 제목이 닮은 쪽을 근거로 본다.
	// (영 제15조 "발굴조사 보고서 제출" → 법 제11조 "발굴허가" 가 아니라 제15조 "발굴조사 보고서")
	ix.parallel(func(d *Doc) {
		if len(d.Parents) < 2 || d.Level > 2 {
			return
		}
		best, bv := 0, common(d.Title, ix.Docs[d.Parents[0]].Title)+1
		for k := 1; k < len(d.Parents) && k < 4; k++ {
			if v := common(d.Title, ix.Docs[d.Parents[k]].Title); v >= 4 && v > bv && ix.Docs[d.Parents[k]].Level <= ix.Docs[d.Parents[0]].Level {
				best, bv = k, v
			}
		}
		if best > 0 {
			p := append([]int{d.Parents[best]}, d.Parents[:best]...)
			d.Parents = append(p, d.Parents[best+1:]...)
		}
	})
	cited := make([]map[int]bool, len(ix.Fams))
	for i := range ix.Docs {
		for _, r := range ix.Docs[i].Refs {
			if f := ix.Docs[r.Doc].Fam; f != ix.Docs[i].Fam {
				if cited[f] == nil {
					cited[f] = map[int]bool{}
				}
				cited[f][ix.Docs[i].Fam] = true
			}
		}
	}
	for f := range ix.Fams {
		ix.Fams[f].auth = math.Min(1, math.Log(1+float64(len(cited[f])))/math.Log(1+40))
	}
	for i := range ix.Docs {
		for _, r := range ix.Docs[i].Refs {
			t := &ix.Docs[r.Doc]
			t.By = append(t.By, Ref{i, r.Line})
		}
	}
	for i := range ix.Docs {
		d := &ix.Docs[i]
		for k, p := range d.Parents {
			if k < 3 {
				ix.Docs[p].Kids = appendUniq(ix.Docs[p].Kids, i)
			}
		}
		if d.Art == nil {
			continue
		}
		// 본문에서 "별표 2" 를 가리키면 그 별표도 딸린 자료로 본다.
		for _, m := range reTabRef.FindAllStringSubmatch(d.Body, -1) {
			if m[1] != "별표" {
				continue
			}
			no := m[2]
			if m[3] != "" {
				no += "의" + m[3]
			}
			if t, ok := ix.byTab[tabKey(d.Stat, "별표", no)]; ok {
				d.Kids = appendUniq(d.Kids, t)
				ix.Docs[t].Parents = appendUniq(ix.Docs[t].Parents, i)
			}
		}
		// 벌칙 조문이 가리키는 조문
		if d.pen {
			for ln, l := range strings.Split(d.Body, "\n") {
				for _, m := range reLawRef.FindAllStringSubmatch(l, -1) {
					if m[1] != "" {
						continue
					}
					no, _ := strconv.Atoi(m[2])
					br, _ := strconv.Atoi(m[3])
					if p, ok := ix.byArt[artKey{d.Stat, no, br}]; ok && p != i {
						pd := &ix.Docs[p]
						if n := len(pd.Pens); n == 0 || pd.Pens[n-1].Doc != i || pd.Pens[n-1].Line != ln {
							pd.Pens = append(pd.Pens, Ref{i, ln})
						}
					}
				}
			}
		}
	}
}

// common 은 두 글이 함께 가진 가장 긴 토막의 글자 수.
func common(a, b string) int {
	x, y := []rune(a), []rune(b)
	prev, best := make([]int, len(y)+1), 0
	for i := range x {
		cur := make([]int, len(y)+1)
		for j := range y {
			if x[i] == y[j] {
				cur[j+1] = prev[j] + 1
				best = max(best, cur[j+1])
			}
		}
		prev = cur
	}
	return best
}

var reConn = regexp.MustCompile(`^(?:,|ㆍ|및|또는|와|과|부터|까지|내지|제\d+항|제\d+호|각호|외의부분|본문|단서|전단|후단|의|\([^)]{0,40}\))*$`)

func connects(gap string) bool { return len(gap) < 90 && reConn.MatchString(gap) }

func lastRune(s string) rune {
	if s == "" {
		return 0
	}
	r := []rune(s[max(0, len(s)-4):])
	return r[len(r)-1]
}

func isHangul(r rune) bool { return r >= 0xAC00 && r <= 0xD7A3 }

func appendUniq(l []int, x int) []int {
	for _, y := range l {
		if x == y {
			return l
		}
	}
	return append(l, x)
}

// ───────── 찾아보기 ─────────

func (ix *Index) Statute(name string) (*Statute, int) {
	if i, ok := ix.byName[NormName(name)]; ok {
		return &ix.Stats[i], i
	}
	return nil, -1
}

func (ix *Index) Article(stat, no, br int) *Doc {
	if i, ok := ix.byArt[artKey{stat, no, br}]; ok {
		return &ix.Docs[i]
	}
	return nil
}

func (ix *Index) StatOf(d *Doc) *Statute { return &ix.Stats[d.Stat] }

func (d *Doc) Label() string {
	if d.Art != nil {
		return d.Art.Label()
	}
	if d.Tab.Kind == "별표" {
		return strings.TrimSpace("별표 " + d.Tab.No)
	}
	return "별지 제" + strings.Replace(d.Tab.No, "의", "호의", 1) + map[bool]string{true: "", false: "호"}[strings.Contains(d.Tab.No, "의")] + "서식"
}

func (d *Doc) TitleText() string {
	if d.Art != nil {
		return d.Art.Title
	}
	return d.Tab.Title
}

// LawNames 는 이름에 q 가 든 법령을 이름이 짧은 순으로 준다.
func (ix *Index) LawNames(q string, max int) []*Statute {
	n := NormName(q)
	if n == "" {
		return nil
	}
	var out []*Statute
	for i := range ix.Stats {
		s := &ix.Stats[i]
		if strings.Contains(NormName(s.Name), n) || s.Short != "" && strings.Contains(NormName(s.Short), n) {
			out = append(out, s)
		}
	}
	sort.SliceStable(out, func(a, b int) bool { return len(out[a].Name) < len(out[b].Name) })
	if len(out) > max {
		out = out[:max]
	}
	return out
}

// FamsOf 는 법령 이름들이 속한 법률 묶음.
func (ix *Index) FamsOf(names []string) map[int]bool {
	o := map[int]bool{}
	for _, n := range names {
		if _, i := ix.Statute(n); i >= 0 {
			o[ix.statFam[i]] = true
		}
	}
	return o
}

// Scope 는 법령 이름들을 색인 번호 집합으로 바꾼다. sub 이면 같은 법률의 시행령·시행규칙도 넣는다.
func (ix *Index) Scope(names []string, sub bool) (in map[int]bool, missing []string) {
	in = map[int]bool{}
	for _, n := range names {
		_, i := ix.Statute(n)
		if i < 0 {
			missing = append(missing, n)
			continue
		}
		in[i] = true
		if s := &ix.Stats[i]; sub && s.Name == s.Base {
			for _, j := range ix.Fams[ix.statFam[i]].Stats {
				in[j] = true
			}
		}
	}
	return
}

// Table 은 별표나 서식.
func (ix *Index) Table(stat int, kind, no string) *Doc {
	if i, ok := ix.byTab[tabKey(stat, kind, no)]; ok {
		return &ix.Docs[i]
	}
	return nil
}

// ShortOf 는 화면에 쓸 짧은 이름 ("문화유산법 시행령").
func (ix *Index) ShortOf(stat int) string {
	s := &ix.Stats[stat]
	if s.Short != "" {
		return s.Short
	}
	if s.Name != s.Base { // 시행령에만 줄임말이 없는 경우
		if f := ix.Fams[ix.statFam[stat]].Short; f != s.Base && strings.HasPrefix(s.Name, s.Base) {
			return f + strings.TrimPrefix(s.Name, s.Base)
		}
	}
	return s.Name
}

func (ix *Index) Contents(stat int) []*Doc {
	var o []*Doc
	for i := range ix.Docs {
		if ix.Docs[i].Stat == stat {
			o = append(o, &ix.Docs[i])
		}
	}
	return o
}

// famAlias 는 법령 이름에는 없지만 그 법 전체가 다루는 대상.
var famAlias = map[string]string{
	"근현대문화유산법": "국가등록문화유산\n등록문화유산",
	"자연유산법":    "천연기념물\n명승",
}

// IsPenalty: 형량이나 과태료 금액을 정한 조문인지. 과태료의 징수·감경 절차, 과징금 조문은 아니다.
func (d *Doc) IsPenalty() bool { return d.pen && rePenBody.MatchString(d.Body) }

var rePenBody = regexp.MustCompile(`(?:징역|벌금|과료|금고|구류|형)에처(?:한다|하)|벌금형을과|과태료를부과한다|과태료에처한다|몰수한다|몰수할수있다|미수범은처벌한다|형을가중한다`)

func (d *Doc) IsJunk() bool { return d.junk }
