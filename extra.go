package main

import (
	"encoding/json"
	"regexp"
	"sort"
	"strings"
	"sync"

	"lawfinder/lawidx"
)

// 함께 볼 자료: 고시·예규(행정규칙), 법제처 법령해석례, 우리 지자체 조례.
// 법률·시행령만으로는 답이 안 나는 실무 기준이 여기 있는 경우가 많다.

type ExtraItem struct {
	Name string `json:"name"`
	Kind string `json:"kind"`
	Org  string `json:"org"`
	Date string `json:"date"`
	URL  string `json:"url"`
}

type look struct {
	re   *regexp.Regexp
	adm  []string // 고시·예규 이름에서 찾을 말
	exp  string   // 해석례 안건명에서 찾을 말
	ord  string   // 조례 이름에서 찾을 말
	must string   // 고시 이름이나 소관에 있어야 하는 말 (정규식)
}

func lk(re string, exp, ord, must string, adm ...string) look {
	return look{regexp.MustCompile(re), adm, exp, ord, must}
}

// 실무에서 늘 함께 펴는 고시·예규. 위에서부터 걸리는 것 둘까지만 찾는다.
var looks = []look{
	lk(`영향\s*진단|영향\s*검토|지표\s*조사`, "영향진단", "", `국가유산`, "영향진단"),
	lk(`허용\s*기준|행위\s*기준|보존\s*지역|(?:문화재|문화유산|국가유산|유적|사적)[가-힣\s]{0,4}(?:주변|구역|인근|근처)|안내\s*판|경미`, "현상변경", "문화유산", `국가유산청|문화재청`, "보존지역 경미한 행위 기준", "허용기준 작성 지침"),
	lk(`현상\s*변경`, "현상변경", "문화유산", `국가(?:지정|등록)?(?:문화)?유산.*(?:규정|기준|지침)`, "국가유산 현상변경"),
	lk(`(?:유산|문화재|사적|보물)[가-힣\s]{0,12}보조|국고\s*보조|보수\s*정비`, "문화유산 보조금", "문화유산", `국가유산|문화재`, "국고보조사업 운영"),
	lk(`수리\s*업|수리\s*기술|유산\s*수리|문화재\s*수리|설계\s*승인|보존\s*처리`, "국가유산수리", "", `국가유산|문화재`, "국가유산수리"),
	lk(`발굴|매장|유물|유구|출토`, "매장유산", "", `국가유산|문화재|매장`, "매장유산", "발굴조사"),
	lk(`고도\s*(?:보존|육성|지정|지구|지역)|(?:특별\s*보존|보존\s*육성)\s*지구`, "고도", "고도", `고도`, "고도보존", "고도 지정지구"),
	lk(`태양광|풍력|재생\s*에너지`, "태양광", "도시계획", `이격거리|발전사업세부허가기준|개발행위허가`, "재생에너지 이격거리", "발전사업세부허가기준", "개발행위허가"),
	lk(`무형`, "무형유산", "무형유산", `무형`, "무형유산"),
	lk(`수의\s*계약|입찰|낙찰|견적|지연\s*배상|지체\s*상금|하자|선금|물가\s*변동|설계\s*변경|적격\s*심사|공동\s*도급|지방\s*계약|준공|검수`, "지방자치단체를 당사자로 하는 계약", "계약", `지방자치단체`, "지방자치단체 입찰"),
	lk(`보조금|보조\s*사업`, "지방보조금", "지방보조금", `지방보조금`, "지방보조금"),
	lk(`공유\s*재산|시유지|행정\s*재산|일반\s*재산|변상금|기부\s*채납`, "공유재산", "공유재산 관리", `공유재산`, "공유재산 운영기준"),
	lk(`연가|병가|공가|육아\s*시간|유연\s*근무|복무|겸직|출장|특별\s*휴가`, "지방공무원 복무", "지방공무원 복무", `지방공무원`, "지방공무원 복무"),
	lk(`시간\s*외|초과\s*근무|수당`, "지방공무원 수당", "", `지방공무원`, "지방공무원 수당", "지방공무원 보수업무"),
	lk(`여비|숙박비|일비|식비`, "공무원 여비", "여비", `여비|보수`, "공무원보수 업무지침"),
	lk(`민원`, "민원 처리", "민원", `민원`, "민원처리기준표"),
	lk(`개인\s*정보|CCTV|씨씨티비`, "개인정보 보호법", "", `개인정보`, "개인정보 보호지침", "개인정보 안전성"),
	lk(`축제|행사\s*안전`, "지역축제", "축제", `안전|축제`, "지역축제"),
	lk(`개발\s*행위|형질\s*변경|주차장|야영장|부지\s*조성`, "개발행위허가", "도시계획", `개발행위`, "개발행위허가"),
	lk(`농지`, "농지전용", "", `농지`, "농지업무", "농지전용"),
	lk(`산지`, "산지전용", "", `산지`, "산지전용"),
	lk(`현수막|간판|광고물`, "옥외광고물", "옥외광고물", `광고물`, "옥외광고물"),
	lk(`건축|증축|용도\s*변경|가설`, "건축법", "건축", `건축`, "건축행정"),
	lk(`도로\s*점용|점용료`, "도로점용", "도로점용", `도로`, "도로점용"),
}

// looks 앞쪽의 셋은 문화유산 구역 이야기면 따로 정해 둔 것으로 갈음한다.
const heritageLooks = 2

// ownRule: 그 기관 안에서만 쓰는 규정인지 ("국가공무원인재개발원 시설물사용료 징수 규정")
func ownRule(name, kind, org string) bool {
	if strings.Contains(org, "국가유산청") {
		return false
	}
	if reCourt.MatchString(org + kind) {
		return true
	}
	base := reKindTail.ReplaceAllString(kind, "")
	return len([]rune(base)) >= 3 && strings.HasPrefix(squash(name), squash(base)) || reInHouse.MatchString(name)
}

var (
	reKindTail = regexp.MustCompile(`(?:훈령|예규|고시|공고|지침|규정)+$`)
	reCourt    = regexp.MustCompile(`대법원|법원행정처|헌법재판소|국회`)
	reInHouse  = regexp.MustCompile(`직제|위임\s*전결|가상자산|이해충돌|행동\s*강령|당직|청사\s*(?:관리|출입)|인사\s*관리\s*규정|교육훈련\s*지침|소속\s*공무원|산업단지|외국인투자지역|대법원`)
)

// 물어본 것이 아니면 곁가지인 고시들 ("매장유산 조사용역 적격심사 세부기준")
var reDull = regexp.MustCompile(`과태료|가중\s*처분|적격\s*심사|대가|수수료|포상|위원회|자격\s*시험|교육|평가|인증|표창|시스템`)

func (e *Engine) admRules(text, q, must string, max int) []ExtraItem {
	raw, err := e.c.CallTool("search_admin_rules", obj{"query": q, "display": 60})
	if err != nil {
		return nil
	}
	re := regexp.MustCompile(must)
	var out []ExtraItem
	for _, r := range children(jsonObj(raw), "행정규칙") {
		n, org := str(r["이름"]), str(r["소관"])
		if s := str(r["현행연혁"]); s != "" && s != "현행" || !re.MatchString(n+" "+org) || reSite.MatchString(n) || ownRule(n, str(r["종류"]), org) {
			continue
		}
		if d := reDull.FindString(n); d != "" && !strings.Contains(squash(text), squash(d)) {
			continue
		}
		out = append(out, ExtraItem{n, str(r["종류"]), org, str(r["시행일자"]), lawBase + "/LSW/admRulInfoP.do?admRulSeq=" + str(r["일련번호"])})
		if len(out) >= max {
			break
		}
	}
	return out
}

// 개별 유산 한 곳의 허용기준 고시는 그 유산을 찾을 때만 보여준다.
var (
	reSite = regexp.MustCompile(`「.{2,40}」|제\d+호|허용기준.{0,12}(?:조정|변경|고시|지형도면)|지형\s*도면|보호구역.{0,14}지정`)
	// 글에 나온 유산 이름: "왕궁리 유적", "익산 쌍릉", "감은사지"
	reHeritageName = regexp.MustCompile(`(?:[가-힣]{2,8}\s)?[가-힣]{0,8}(?:사지|유적|산성|토성|읍성|고분군|고분|왕릉|쌍릉|향교|서원|고택|종택|석탑|석불|마애불|당간지주|은행나무|느티나무|소나무|비자나무|동굴|지석묘|고인돌|패총|도요지|가마터|객사|관아|봉수대?|성당|대웅전|극락전|궁궐)(?:$|[^가-힣]|지?(?:\s|에|의|은|는|이|가|을|를|과|와|주변|인근|일원|내|안|옆|앞))`)
	reNamePart     = regexp.MustCompile(`^[가-힣]*?(?:사지|유적|산성|토성|읍성|고분군|고분|왕릉|쌍릉|향교|서원|고택|종택|석탑|석불|마애불|당간지주|은행나무|느티나무|소나무|비자나무|동굴|지석묘|고인돌|패총|도요지|가마터|객사|관아|봉수대?|성당|대웅전|극락전|궁궐)`)
	reGenericName  = regexp.MustCompile(`^(?:국가|시도|지정|매장|문화|자연|무형|주변|인근|해당|이번|본|위|그|이|저|모든|각종|관내|세계|발굴|조사|보호|보존|천연|신규|기존|공사|건설|옛|오래된|우리|동네|마을|근처|중요|주요|일부|다른|어떤|여러)`)
)

// heritageName 은 글에 나온 유산의 이름과, 고시를 찾을 때 쓸 낱말.
func heritageName(text string) (name, word string) {
	for _, m := range reHeritageName.FindAllString(text, 8) {
		f := strings.Fields(m)
		for i := range f {
			p := reNamePart.FindString(f[i])
			if p == "" {
				continue
			}
			suffix := reNamePart.FindStringSubmatch(p)[0]
			own := []rune(suffix)
			// "유적", "고분군" 처럼 갈래만 적힌 낱말이면 앞 낱말이 이름이다.
			if generic[suffix] {
				if i > 0 && len([]rune(f[i-1])) >= 2 && !reGenericName.MatchString(f[i-1]) && !strings.HasSuffix(f[i-1], "의") && !strings.HasSuffix(f[i-1], "는") && !strings.HasSuffix(f[i-1], "한") {
					return f[i-1] + " " + suffix, f[i-1]
				}
				continue
			}
			if len(own) >= 3 && !reGenericName.MatchString(suffix) || suffix == "쌍릉" {
				if i > 0 && len([]rune(f[i-1])) == 2 && !reGenericName.MatchString(f[i-1]) {
					return f[i-1] + " " + suffix, suffix
				}
				return suffix, suffix
			}
		}
	}
	return "", ""
}

var generic = map[string]bool{"사지": true, "유적": true, "산성": true, "토성": true, "읍성": true, "고분군": true, "고분": true, "왕릉": true, "향교": true, "서원": true, "고택": true, "종택": true, "석탑": true, "석불": true, "마애불": true, "당간지주": true, "은행나무": true, "느티나무": true, "소나무": true, "비자나무": true, "동굴": true, "지석묘": true, "고인돌": true, "패총": true, "도요지": true, "가마터": true, "객사": true, "관아": true, "봉수": true, "봉수대": true, "성당": true, "대웅전": true, "극락전": true, "궁궐": true}

func (e *Engine) extras(ix *lawidx.Index, q *lawidx.Query, text string, res Result, region string, emit func(string, interface{}), alive func() bool) {
	var hit []look
	n := 2
	if built, live := q.OnHeritage(); built || live { // 시ㆍ군ㆍ구가 바로 허가할 수 있는 행위의 기준부터
		n = 3
		if built {
			hit = append(hit, lk(``, "현상변경", "문화유산", `국가유산청|문화재청`, "보존지역 경미한 행위 기준", "현상변경 등 허가 절차"))
		} else {
			hit = append(hit, lk(``, "현상변경", "자연유산", `국가유산청|문화재청`, "천연기념물 경미한 행위"))
		}
	}
	for i, l := range looks {
		if len(hit) > 0 && n == 3 && i <= heritageLooks {
			continue
		}
		if l.re.MatchString(text) && len(hit) < n {
			hit = append(hit, l)
		}
	}
	laws := lawsOf(ix, res)
	key := q.Heavy(2)
	both := q.Heavier(2) // 정해 둔 말이 없으면 가장 무거운 용어 둘이 모두 이름에 든 것만 찾는다
	var mu sync.Mutex
	rules, exps, ords, site := []ExtraItem{}, []ExtraItem{}, []ExtraItem{}, []ExtraItem{}
	siteName, siteWord := heritageName(text)
	region = strings.TrimSpace(region)
	if region == "" {
		region = reCity.FindString(text) // 글에 적힌 지자체 ("익산시 고도지구 …")
	}
	oldCity := len(hit) > 0 && hit[0].ord == "고도"
	if region == "" && oldCity {
		region = oldCities[reOldCity.FindString(text)]
	}
	bundled := false
	show := func() { // 한 곳이 늦어도 먼저 온 자료부터 보인다. mu 를 쥐고 부른다
		if alive() && (len(rules)+len(exps)+len(ords)+len(site) > 0 || bundled) {
			c := func(x []ExtraItem) []ExtraItem { return append([]ExtraItem{}, x...) }
			emit("extra", obj{"rules": c(rules), "interps": c(exps), "ords": c(ords), "site": c(site), "siteName": siteName, "bundled": bundled, "region": region})
		}
	}
	var wg sync.WaitGroup
	run := func(f func()) { wg.Add(1); go func() { defer wg.Done(); f() }() }
	put := func(dst *[]ExtraItem, xs []ExtraItem, max int) {
		mu.Lock()
		defer mu.Unlock()
		n := len(*dst)
		defer func() {
			if len(*dst) > n {
				show()
			}
		}()
		for _, x := range xs {
			dup := false
			for _, y := range *dst {
				if squash(y.Name) == squash(x.Name) {
					dup = true
				}
			}
			if !dup && len(*dst) < max {
				*dst = append(*dst, x)
			}
		}
	}
	if len(hit) == 0 && (len(both) == 2 || len(both) == 1 && len([]rune(both[0])) >= 4) {
		run(func() {
			var xs []ExtraItem
			for _, x := range e.admRules(text, both[0], `.`, 60) {
				all := true
				for _, k := range both {
					all = all && strings.Contains(squash(x.Name), squash(k))
				}
				if all && len(xs) < 3 {
					xs = append(xs, x)
				}
			}
			put(&rules, xs, 3)
		})
	}
	for _, l := range hit {
		for _, a := range l.adm {
			run(func() { put(&rules, otherCity(e.admRules(text, a, l.must, 4), text+region), 5) })
		}
	}
	for _, w := range key {
		run(func() { put(&exps, e.interps(q, w, laws, 3), 5) })
	}
	if len(key) == 0 && len(hit) > 0 {
		run(func() { put(&exps, e.interps(q, hit[0].exp, laws, 4), 5) })
	}
	if siteWord != "" {
		run(func() { put(&site, e.siteRules(siteWord), 5) })
	}
	if region == "" && oldCity { // 고도가 있는 곳은 다섯 곳뿐이라 지자체를 몰라도 모두 보인다
		run(func() { put(&ords, e.ordins("", "고도 보존"), 5) })
	}
	if region != "" {
		for _, l := range hit {
			if l.ord != "" {
				run(func() { put(&ords, e.ordins(region, l.ord), 6) })
			}
		}
		if len(hit) == 0 && len(both) > 0 {
			run(func() { put(&ords, e.ordins(region, both[0]), 4) })
		}
	}
	wg.Wait()
	// 허용기준을 물었는데 그 유산 이름의 고시가 없으면, 묶어서 고시했을 수 있다고 알려 준다.
	if siteWord != "" && len(site) == 0 && reStandard.MatchString(text) {
		mu.Lock()
		bundled = true
		show()
		mu.Unlock()
	}
}

var reStandard = regexp.MustCompile(`허용\s*기준|행위\s*기준|현상\s*변경|주변|인근|보존\s*지역`)

// siteRules 는 글에 나온 유산의 이름이 들어간 고시(허용기준, 보호구역 지정 등)를 찾는다.
func (e *Engine) siteRules(word string) []ExtraItem {
	raw, err := e.c.CallTool("search_admin_rules", obj{"query": word, "display": 20})
	if err != nil {
		return nil
	}
	var std, etc []ExtraItem
	for _, r := range children(jsonObj(raw), "행정규칙") {
		n, org := str(r["이름"]), str(r["소관"])
		if !strings.Contains(squash(n), squash(word)) || !strings.Contains(org, "국가유산청") && !strings.Contains(org, "문화재청") {
			continue
		}
		x := ExtraItem{n, str(r["종류"]), org, str(r["시행일자"]), lawBase + "/LSW/admRulInfoP.do?admRulSeq=" + str(r["일련번호"])}
		if strings.Contains(squash(n), "허용기준") {
			std = append(std, x)
		} else {
			etc = append(etc, x)
		}
	}
	return append(std, etc...)
}

// interps 는 법제처 법령해석례. 찾은 조문의 법률을 다룬 안건만 남긴다.
func (e *Engine) interps(q *lawidx.Query, word string, laws []string, max int) []ExtraItem {
	raw, err := e.c.CallTool("search_law_interpretation", obj{"query": word, "display": 40})
	if err != nil {
		return nil
	}
	var out []ExtraItem
	seen := map[string]bool{}
	for _, r := range children(jsonObj(raw), "결과") {
		n, org := str(r["안건명"]), ""
		ok := false
		for _, l := range laws {
			if strings.Contains(squash(n), l) {
				ok = true
			}
		}
		if a, b, cut := strings.Cut(n, " - "); cut && len([]rune(a)) < 24 {
			org, n = a, b
		}
		k := truncate(squash(n), 40)
		if !ok || seen[k] {
			continue // 다른 법 이야기이거나, 같은 안건이 번호만 달리 나온 것
		}
		// 안건명이 질문의 뜻 둘 이상(하나뿐이면 그 하나)을 건드려야 한다
		if hit, all := q.Touch(oldTerms.Replace(n)); hit < min(2, all) {
			continue
		}
		seen[k] = true
		if out = append(out, ExtraItem{n, "해석례 " + str(r["안건번호"]), org, str(r["해석일자"]), lawBase + "/LSW/expcInfoP.do?expcSeq=" + str(r["interpretation_id"])}); len(out) >= max {
			break
		}
	}
	return out
}

// 해석례 안건명은 예전 용어로 적혀 있다.
var oldTerms = strings.NewReplacer("매장문화재", "매장유산", "무형문화재", "무형유산", "문화재", "문화유산")

// lawsOf 는 결과 앞쪽 조문의 법률 이름들 (해석례 안건명과 견줄 수 있게 띄어쓰기를 없앤다).
func lawsOf(ix *lawidx.Index, res Result) []string {
	var out []string
	for i, g := range res.Groups {
		if i >= 4 {
			break
		}
		if st, _ := ix.Statute(g.Hub.Law); st != nil {
			out = append(out, "「"+squash(st.Base))
			out = append(out, oldNames[squash(st.Base)]...)
		}
	}
	return uniq(out)
}

var oldNames = map[string][]string{
	"문화유산의보존및활용에관한법률": {"「문화재보호법"}, "매장유산보호및조사에관한법률": {"「매장문화재보호및조사에관한법률"}, "국가유산수리등에관한법률": {"「문화재수리등에관한법률"},
	"무형유산의보전및진흥에관한법률": {"「무형문화재보전및진흥에관한법률"}, "근현대문화유산의보존및활용에관한법률": {"「문화재보호법"}, "자연유산의보존및활용에관한법률": {"「문화재보호법"},
}

func (e *Engine) ordins(region, word string) []ExtraItem {
	raw, err := e.c.CallTool("search_ordinances", obj{"query": strings.TrimSpace(region + " " + word), "display": 12})
	if err != nil {
		return nil
	}
	var out []ExtraItem
	for _, r := range children(jsonObj(raw), "자치법규") {
		if !strings.Contains(squash(str(r["지자체"])+str(r["자치법규명"])), squash(region)) {
			continue
		}
		out = append(out, ExtraItem{str(r["자치법규명"]), str(r["종류"]), str(r["지자체"]), str(r["시행일자"]), lawBase + "/LSW/ordinInfoP.do?ordinSeq=" + str(r["자치법규일련번호"])})
	}
	// 시설 하나나 행사를 다룬 조례보다 제도를 정한 조례를 앞에
	rank := func(x ExtraItem) int {
		n := 0
		if !reOrdMain.MatchString(x.Name) {
			n += 2
		}
		if !strings.HasSuffix(x.Name, "조례") { // 위원회 운영규칙 같은 것
			n++
		}
		return n
	}
	sort.SliceStable(out, func(a, b int) bool { return rank(out[a]) < rank(out[b]) })
	return out[:min(len(out), map[bool]int{true: 5, false: 4}[region == ""])]
}

// 고도(古都)가 있는 지자체. 다른 곳의 지정지구 고시는 보이지 않는다.
var (
	oldCities = map[string]string{"경주": "경주시", "공주": "공주시", "부여": "부여군", "익산": "익산시", "고령": "고령군"}
	reOldCity = regexp.MustCompile(`경주|공주|부여|익산|고령`)
	reCity    = regexp.MustCompile(`(?:수원|성남|의정부|안양|부천|광명|평택|동두천|안산|고양|과천|구리|남양주|오산|시흥|군포|의왕|하남|용인|파주|이천|안성|김포|화성|광주|양주|포천|여주|춘천|원주|강릉|동해|태백|속초|삼척|청주|충주|제천|천안|공주|보령|아산|서산|논산|계룡|당진|전주|군산|익산|정읍|남원|김제|목포|여수|순천|나주|광양|포항|경주|김천|안동|구미|영주|영천|상주|문경|경산|창원|진주|통영|사천|김해|밀양|거제|양산|서귀포)시|(?:연천|가평|양평|홍천|횡성|영월|평창|정선|철원|화천|양구|인제|고성|양양|보은|옥천|영동|증평|진천|괴산|음성|단양|금산|부여|서천|청양|홍성|예산|태안|완주|진안|무주|장수|임실|순창|고창|부안|담양|곡성|구례|고흥|보성|화순|장흥|강진|해남|영암|무안|함평|영광|장성|완도|진도|신안|의성|청송|영양|영덕|청도|고령|성주|칠곡|예천|봉화|울진|울릉|의령|함안|창녕|남해|하동|산청|함양|거창|합천|기장|달성|군위|강화|옹진|울주)군`)
)

func otherCity(xs []ExtraItem, here string) []ExtraItem {
	var out []ExtraItem
	for _, x := range xs {
		if c := reOldCity.FindString(x.Name); c != "" && strings.Contains(x.Name, "고도") && !strings.Contains(here, c) {
			continue
		}
		out = append(out, x)
	}
	return out
}

var reOrdMain = regexp.MustCompile(`(?:유산|문화재)\s*(?:의\s*)?(?:보호|보존|관리)|고도\s*보존|(?:도시\s*계획|건축|옥외\s*광고물|공유\s*재산(?:\s*관리)?|지방\s*보조금(?:\s*관리)?|계약[가-힣\s]{0,20}|주차장|도로\s*점용[가-힣\s]{0,12})\s*조례$`)

func toJSON(v interface{}) string { b, _ := json.Marshal(v); return string(b) }
