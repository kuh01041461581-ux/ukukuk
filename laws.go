package main

import (
	"encoding/json"
	"fmt"
	"regexp"
	"strconv"
	"strings"
	"sync"
)

// ───────── 법령명 찾기 ─────────

type Law struct {
	Name     string `json:"name"`
	Short    string `json:"short"`
	Type     string `json:"type"`
	Ministry string `json:"ministry"`
	MST      string `json:"mst"`
	EfYd     string `json:"ef_yd"`
}

func (c *MCPClient) lawNames(query string, n int) ([]Law, error) {
	raw, err := c.CallTool("search_law_name", map[string]interface{}{"query": query, "display": n})
	if err != nil {
		return nil, err
	}
	var d struct {
		R []map[string]interface{} `json:"결과"`
	}
	if err := json.Unmarshal([]byte(raw), &d); err != nil {
		return nil, err
	}
	var out []Law
	for _, r := range d.R {
		out = append(out, Law{str(r["법령명"]), str(r["약칭"]), str(r["법령구분"]), str(r["소관부처"]), str(r["MST"]), str(r["ef_yd"])})
	}
	return out, nil
}

// lawMention 은 글에서 법령명처럼 보이는 부분. Ctx 는 그 이름으로 끝나는 앞 글이다.
type lawMention struct {
	Ctx     string
	Quoted  bool
	End     int // 글에서 이름이 끝나는 위치
	NoPlain bool
}

var (
	reQuoted  = regexp.MustCompile(`「([^」]{2,90})」(?:\s*(시행령|시행규칙))?`)
	reLawWord = regexp.MustCompile(`([가-힣A-Za-z0-9·ㆍ]*(?:특별법|특례법|기본법|법률|법))((?:\s*(?:시행령|시행규칙))?)|([가-힣A-Za-z0-9·ㆍ]{2,}(?:규정|규칙|령))`)
	// 법령명 뒤에 바로 붙는 말 ("근로기준법에", "보조금법상")
	reAfterLaw = regexp.MustCompile(`^(?:$|[^가-힣]|에|의|은|는|이|가|을|를|상|과|와|도|및|로|으로|만|에서|제\d)`)
	notLawName = map[string]bool{"방법": true, "불법": true, "위법": true, "적법": true, "편법": true, "문법": true,
		"기법": true, "해법": true, "용법": true, "수법": true, "어법": true, "작법": true, "필법": true, "명령": true, "법령": true, "지령": true, "가령": true,
		"이법": true, "동법": true, "같은법": true, "현행법": true, "관련법": true, "관계법": true, "개별법": true, "상위법": true, "하위법": true, "모법": true, "사법": true, "입법": true, "합법": true, "탈법": true, "준법": true,
		"관련규정": true, "이규정": true, "관계규정": true, "내부규정": true, "동규정": true, "상기규정": true, "연령": true, "수령": true, "발령": true, "대통령": true, "대통령령": true, "부령": true, "총리령": true, "하위법령": true, "관계법령": true, "관련법령": true, "자치법규": true, "시행규칙": true, "시행령": true, "훈령": true, "조례규칙": true,
		"산정방법": true, "처리방법": true, "신청방법": true, "계산방법": true, "부과방법": true}
)

func findLawMentions(text string) []lawMention {
	var out []lawMention
	var spans [][2]int
	for _, m := range reQuoted.FindAllStringSubmatchIndex(text, -1) {
		n := text[m[2]:m[3]]
		if m[4] >= 0 {
			n += " " + text[m[4]:m[5]]
		}
		if strings.HasPrefix(squash(n), "같은법") || strings.HasPrefix(squash(n), "동법") {
			continue
		}
		out = append(out, lawMention{Ctx: n, Quoted: true, End: m[1]})
		spans = append(spans, [2]int{m[0], m[1]})
	}
next:
	for _, m := range reLawWord.FindAllStringIndex(text, -1) {
		for _, s := range spans {
			if m[0] >= s[0] && m[0] < s[1] {
				continue next
			}
		}
		word := strings.TrimSpace(text[m[0]:m[1]])
		sq := squash(word)
		base := baseLaw(word)
		if notLawName[sq] || notLawName[squash(base)] || strings.HasSuffix(squash(base), "방법") || !reAfterLaw.MatchString(text[m[1]:]) {
			continue
		}
		if squash(base) == "법" || len([]rune(sq)) < 2 {
			continue
		}
		// 앞쪽 글까지 함께 본다 (법령명에 띄어쓰기가 있으므로).
		start := 0
		for _, s := range spans {
			if s[1] <= m[0] && s[1] > start {
				start = s[1]
			}
		}
		ctx := text[start:m[1]]
		if r := []rune(ctx); len(r) > 90 {
			ctx = string(r[len(r)-90:])
		}
		out = append(out, lawMention{Ctx: ctx, End: m[1]})
	}
	return out
}

func baseLaw(l string) string {
	l = strings.TrimSpace(l)
	l = strings.TrimSuffix(l, "시행령")
	l = strings.TrimSuffix(l, "시행규칙")
	return strings.TrimSpace(l)
}

func subPart(l string) string {
	for _, s := range []string{"시행령", "시행규칙"} {
		if strings.HasSuffix(strings.TrimSpace(l), s) && baseLaw(l) != "" {
			return s
		}
	}
	return ""
}

// resolveMention 은 법제처 법령명 목록과 맞춰 정식 이름을 찾는다. 못 찾으면 ok=false.
func (c *MCPClient) resolveMention(m lawMention) (Law, bool) {
	ctx := strings.TrimSpace(m.Ctx)
	// 옛 이름과 줄임말을 지금 이름으로 바꾼다 (문화재보호법 → 문화유산의 보존 및 활용에 관한 법률).
	for old, now := range renamed {
		for _, s := range []string{"", "시행령", "시행규칙"} {
			if b := squash(ctx); b == old+s || strings.HasSuffix(b, old+s) && strings.HasSuffix(squash(strings.Join(lastWords(ctx, 1+min(len(s), 1)), "")), old+s) {
				l := c.lawInfo(strings.TrimSpace(now + " " + s))
				l.Short = strings.TrimSpace(old + " " + s)
				return l, true
			}
		}
	}
	words := strings.Fields(ctx)
	if len(words) == 0 {
		return Law{}, false
	}
	var qs []string
	add := func(q string) {
		q = strings.TrimSpace(q)
		if len([]rune(q)) >= 2 {
			qs = append(qs, q)
		}
	}
	if m.Quoted {
		add(ctx)
	}
	last := words[len(words)-1]
	tail := func(n int) string {
		if n > len(words) {
			n = len(words)
		}
		return strings.Join(words[len(words)-n:], " ")
	}
	sub := last == "시행령" || last == "시행규칙"
	k := 1
	if sub {
		k = 2
	}
	switch {
	case strings.HasPrefix(tail(k), "법률") || len([]rune(squash(baseLaw(tail(k))))) <= 3 && len(words) > k:
		// "…에 관한 법률", "개인정보 보호법", "… 특별법"
		add(tail(k + 3))
		add(tail(k + 2))
		add(tail(k + 1))
		add(tail(k))
	default:
		add(tail(k))
		add(tail(k + 1))
		add(tail(k + 2))
	}
	// 띄어쓰기가 다를 때를 대비해 앞 글자 몇 개로도 찾는다 ("개인정보보호법" → "개인정보").
	if r := []rune(squash(baseLaw(tail(k)))); len(r) >= 5 {
		add(string(r[:4]))
		add(string(r[:2]))
	}
	want := normLaw(ctx)
	var best Law
	bestLen := 0
	for _, q := range uniq(qs) {
		laws, err := c.lawNames(q, 100)
		if err != nil {
			return Law{}, false
		}
		for _, l := range laws {
			for _, n := range []string{normLaw(l.Name), normLaw(l.Short)} {
				if n == "" || !strings.HasSuffix(want, n) || len(n) <= bestLen {
					continue
				}
				best, bestLen = l, len(n)
			}
		}
		if bestLen > 0 && (m.Quoted || q != tail(k) || len(words) <= k) {
			break
		}
	}
	return best, bestLen > 0
}

type resolved struct {
	Law  Law
	Text string // 글에 적힌 이름
	End  int
}

// resolveLaws 는 글에 나온 법령들을 정식 이름으로 바꾼다.
func (c *MCPClient) resolveLaws(text string, max int) []resolved {
	ms := findLawMentions(text)
	if len(ms) > max {
		ms = ms[:max]
	}
	res := make([]resolved, len(ms))
	var wg sync.WaitGroup
	for i, m := range ms {
		wg.Add(1)
		go func(i int, m lawMention) {
			defer wg.Done()
			if l, ok := c.resolveMention(m); ok {
				res[i] = resolved{l, m.Ctx, m.End}
			}
		}(i, m)
	}
	wg.Wait()
	var out []resolved
	for _, r := range res {
		if r.Law.Name != "" {
			out = append(out, r)
		}
	}
	return out
}

// ───────── 조문 인용 ─────────

type Citation struct {
	Law    string `json:"law"`
	No     int    `json:"no"`
	Branch string `json:"branch"`
	Label  string `json:"label"`
}

var (
	reArticle  = regexp.MustCompile(`제\s*(\d{1,4})\s*조(?:\s*의\s*(\d{1,3}))?`)
	reLooseNo  = regexp.MustCompile(`(^|[\s」법령칙])(\d{1,4})\s*조(?:\s*의\s*(\d{1,3}))?($|[\s,.제에의을는와및])`)
	reShortRef = regexp.MustCompile(`(?:^|[\s,(])(법|영|시행령|규칙|시행규칙|같은\s*법|동법|이\s*법|같은\s*법\s*시행령|같은\s*법\s*시행규칙|동법\s*시행령|동법\s*시행규칙|같은\s*영|같은\s*규칙)\s*$`)
	reConnect  = regexp.MustCompile(`^(?:\s|,|ㆍ|·|및|또는|와|과|부터|까지|내지|~|-|제\d+항|제\d+호|단서|본문|각|호|의|\([^)]{0,30}\))*$`)
	reTitleGap = regexp.MustCompile(`^[\s,:)]*(?:\([^)]{0,40}\))?[\s,:]*$`)
)

// fixArticleNo 는 "33조의2" 처럼 '제'를 빼고 쓴 것을 '제33조의2' 로 맞춘다.
func fixArticleNo(s string) string {
	return reLooseNo.ReplaceAllStringFunc(s, func(x string) string {
		m := reLooseNo.FindStringSubmatch(x)
		o := m[1] + "제" + m[2] + "조"
		if m[3] != "" {
			o += "의" + m[3]
		}
		return o + m[4]
	})
}

// detectCitations 는 글 속 조문 인용을 찾는다. laws 는 resolveLaws 결과,
// home 은 법령명이 없을 때 쓸 법령(범위로 고른 법령 등)이다.
func detectCitations(text string, laws []resolved, home string) []Citation {
	var out []Citation
	seen := map[string]bool{}
	prevLaw, lastEnd := "", -1
	if home == "" {
		names := map[string]bool{}
		for _, l := range laws {
			names[baseLaw(l.Law.Name)] = true
		}
		if len(names) == 1 {
			for n := range names {
				home = n
			}
		}
	}
	for _, m := range reArticle.FindAllStringSubmatchIndex(text, -1) {
		law := ""
		for _, l := range laws {
			if l.End <= m[0] && l.End > lastEnd && reTitleGap.MatchString(text[l.End:m[0]]) {
				law = l.Law.Name
			}
		}
		if law == "" {
			if s := reShortRef.FindStringSubmatch(text[:m[0]]); s != nil {
				ref := squash(s[1])
				base := baseLaw(prevLaw)
				if base == "" {
					base = home
				}
				switch {
				case base == "":
				case strings.HasSuffix(ref, "시행규칙") || ref == "규칙" || ref == "같은규칙":
					law = base + " 시행규칙"
				case strings.HasSuffix(ref, "시행령") || ref == "영" || ref == "같은영":
					law = base + " 시행령"
				default:
					law = base
				}
			} else if prevLaw != "" && lastEnd >= 0 && reConnect.MatchString(text[lastEnd:m[0]]) {
				law = prevLaw // "제23조제1항 및 제24조"
			} else if home != "" && strings.TrimSpace(text[:m[0]]) == "" {
				law = home // 범위로 고른 법령에서 "제33조" 만 적은 경우
			}
		}
		lastEnd = m[1]
		if law == "" {
			prevLaw = ""
			continue
		}
		prevLaw = law
		no, _ := strconv.Atoi(text[m[2]:m[3]])
		br := ""
		if m[4] >= 0 {
			br = text[m[4]:m[5]]
		}
		key := fmt.Sprintf("%s|%d|%s", normLaw(law), no, br)
		if no == 0 || seen[key] || len(out) >= 12 {
			continue
		}
		seen[key] = true
		out = append(out, Citation{Law: law, No: no, Branch: br, Label: fmt.Sprintf("「%s」 %s", law, artLabel(no, br))})
	}
	return out
}

func artLabel(no int, br string) string {
	s := fmt.Sprintf("제%d조", no)
	if br != "" && br != "0" {
		s += "의" + br
	}
	return s
}

func parseArticleNo(s string) (int, string) {
	m := reArticle.FindStringSubmatch(s)
	if m == nil {
		return 0, ""
	}
	n, _ := strconv.Atoi(m[1])
	return n, m[2]
}

func (c *MCPClient) article(law string, no int, br string) (map[string]interface{}, error) {
	args := map[string]interface{}{"law_name": law, "no": no}
	if br != "" && br != "0" {
		args["branch"] = br
	}
	raw, err := c.CallTool("get_article", args)
	if err != nil {
		return nil, err
	}
	var a map[string]interface{}
	if err := json.Unmarshal([]byte(raw), &a); err != nil {
		return nil, fmt.Errorf("조문을 읽지 못했습니다")
	}
	if e := str(a["error"]) + str(a["오류"]); e != "" {
		return nil, fmt.Errorf("%s", truncate(e, 150))
	}
	return a, nil
}

func (c *MCPClient) FetchCitations(cites []Citation) []map[string]interface{} {
	out := make([]map[string]interface{}, len(cites))
	var wg sync.WaitGroup
	for i, ct := range cites {
		wg.Add(1)
		go func(i int, ct Citation) {
			defer wg.Done()
			r := map[string]interface{}{"label": ct.Label, "law": ct.Law, "no": ct.No, "branch": ct.Branch}
			if a, err := c.article(ct.Law, ct.No, ct.Branch); err != nil {
				r["error"] = err.Error()
			} else {
				r["article"] = a
			}
			out[i] = r
		}(i, ct)
	}
	wg.Wait()
	return out
}

// ───────── 연결 조문: 시행령·시행규칙 위임 규정과 벌칙 ─────────

func articleRefRe(prefix string, no int, br string) *regexp.Regexp {
	p := prefix + fmt.Sprintf(`제%d조`, no)
	if br != "" && br != "0" {
		return regexp.MustCompile(p + "의" + br + `(?:[^\d]|$)`)
	}
	return regexp.MustCompile(p + `(?:[^의]|의[^\d]|$)`)
}

// Linked 는 어떤 조문을 이어받은 하위법령 조문과, 그 조문을 위반했을 때의 벌칙 조문을 찾는다.
func (c *MCPClient) Linked(law string, no int, br string) (map[string]interface{}, error) {
	base, sub := baseLaw(law), subPart(law)
	label := artLabel(no, br)
	type job struct{ law, q, kind string }
	var jobs []job
	switch sub {
	case "":
		jobs = []job{{base + " 시행령", "법 " + label, "시행령"}, {base + " 시행규칙", "법 " + label, "시행규칙"}}
	case "시행령":
		jobs = []job{{base + " 시행규칙", "영 " + label, "시행규칙"}}
	}
	if sub == "" {
		for _, t := range []string{"벌칙", "과태료"} {
			jobs = append(jobs, job{base, t, "벌칙"})
		}
	}
	var (
		mu   sync.Mutex
		wg   sync.WaitGroup
		errs []error
		ok   int
	)
	out := []map[string]interface{}{}
	seen := map[string]bool{}
	for _, j := range jobs {
		wg.Add(1)
		go func(j job) {
			defer wg.Done()
			args := map[string]interface{}{"law_name": j.law, "query": j.q, "limit": 12}
			if j.kind == "벌칙" {
				args["title_only"] = true
			}
			hits, name, err := c.inLaw(args)
			mu.Lock()
			if isNet(err) {
				errs = append(errs, err)
			} else {
				ok++
			}
			mu.Unlock()
			if err != nil || normLaw(name) != normLaw(j.law) {
				return
			}
			prefix := `(?:법|영)\s*`
			if j.kind == "벌칙" {
				prefix = `(?:^|[^법령칙」]\s?)`
			}
			re := articleRefRe(prefix, no, br)
			var wg2 sync.WaitGroup
			for _, h := range hits {
				wg2.Add(1)
				go func(h artHit) {
					defer wg2.Done()
					n, b := parseArticleNo(h.Art)
					a, err := c.article(j.law, n, b)
					if err != nil || !re.MatchString(articlePlainText(a)) {
						return
					}
					r := resultFromArticle(a, j.law)
					r["구분"] = j.kind
					r["요지"] = passagesFor(a, []kw{{w: label, weight: 3}})
					k := normLaw(j.law) + h.Art
					mu.Lock()
					if !seen[k] {
						seen[k] = true
						out = append(out, r)
					}
					mu.Unlock()
				}(h)
			}
			wg2.Wait()
		}(j)
	}
	wg.Wait()
	if ok == 0 && len(errs) > 0 {
		return nil, errs[0]
	}
	sortLinked(out)
	return map[string]interface{}{"items": out, "partial": len(errs) > 0}, nil
}

type artHit struct{ Art, Title string }

func (c *MCPClient) inLaw(args map[string]interface{}) ([]artHit, string, error) {
	raw, err := c.CallTool("search_articles_in_law", args)
	if err != nil {
		return nil, "", err
	}
	var d struct {
		Law string `json:"법령명"`
		R   []struct {
			Art   string `json:"조문"`
			Title string `json:"제목"`
		} `json:"결과"`
	}
	if err := json.Unmarshal([]byte(raw), &d); err != nil {
		return nil, "", err
	}
	var out []artHit
	for _, r := range d.R {
		out = append(out, artHit{r.Art, r.Title})
	}
	return out, d.Law, nil
}

// TOC 는 법령의 조문 목차를 준다.
func (c *MCPClient) TOC(law string, offset int) ([]map[string]string, error) {
	raw, err := c.CallTool("get_article_list", map[string]interface{}{"law_name": law, "limit": 200, "offset": offset})
	if err != nil {
		return nil, err
	}
	var d interface{}
	if err := json.Unmarshal([]byte(raw), &d); err != nil {
		return nil, err
	}
	out := []map[string]string{}
	var walk func(v interface{})
	walk = func(v interface{}) {
		switch x := v.(type) {
		case []interface{}:
			for _, e := range x {
				walk(e)
			}
		case map[string]interface{}:
			art := str(x["조문"])
			if n, b := parseArticleNo(art); n > 0 {
				t := str(x["제목"])
				if t == "" {
					t = str(x["조문제목"])
				}
				out = append(out, map[string]string{"art": artLabel(n, b), "title": t})
				return
			}
			for _, e := range x {
				walk(e)
			}
		}
	}
	walk(d)
	return out, nil
}

func lastWords(s string, n int) []string {
	w := strings.Fields(s)
	return w[max(0, len(w)-n):]
}

// lawInfo 는 정식 이름을 아는 법령의 시행일 등을 채운다.
func (c *MCPClient) lawInfo(name string) Law {
	ls, _ := c.lawNames(name, 20)
	for _, l := range ls {
		if normLaw(l.Name) == normLaw(name) {
			return l
		}
	}
	return Law{Name: name}
}
