package main

import (
	"strings"
	"sync"
)

// 업무 지식: 실무에서 쓰는 제도 이름과, 그 제도의 근거 법령·조문 제목.
// 조문 번호는 개정으로 바뀔 수 있어 적지 않고, 제목으로 현행 조문을 그때그때 찾는다.
// 내용은 언제나 법제처에서 받은 원문만 보여주므로, 여기 적힌 제목이 없으면 그냥 건너뛴다.

type lawRef struct {
	law    string
	titles []string // 이 제목의 조문을 먼저 연다
	words  []string // 이 법(시행령·시행규칙 포함) 안에서 찾을 말
}

type concept struct {
	name  string
	all   [][]string // 묶음마다 하나 이상 들어 있어야 한다 (띄어쓰기 무시)
	words []string   // 쟁점 낱말
	query string     // 법령 용어로 고쳐 쓴 의미검색 문장
	refs  []lawRef
}

const (
	lawCH  = "문화유산의 보존 및 활용에 관한 법률"
	lawNH  = "자연유산의 보존 및 활용에 관한 법률"
	lawMH  = "근현대문화유산의 보존 및 활용에 관한 법률"
	lawBH  = "매장유산 보호 및 조사에 관한 법률"
	lawIH  = "무형유산의 보전 및 진흥에 관한 법률"
	lawHIA = "국가유산영향진단법"
	lawFix = "국가유산수리 등에 관한 법률"
	lawSub = "지방자치단체 보조금 관리에 관한 법률"
	lawCon = "지방자치단체를 당사자로 하는 계약에 관한 법률"
	lawPub = "공유재산 및 물품 관리법"
	lawUse = "국토의 계획 및 이용에 관한 법률"
)

var heritage = []string{"유산", "문화재", "사적", "보물", "국보", "천연기념물", "명승"}

var concepts = []concept{
	{"국가유산 현상변경", [][]string{{"현상변경", "현상을변경", "현상변경허가"}}, []string{"현상변경"},
		"국가지정문화유산의 현상을 변경하는 행위와 보존에 영향을 미칠 우려가 있는 행위의 허가, 허가기준",
		[]lawRef{{lawCH, []string{"허가사항", "허가기준", "허가사항의 취소", "역사문화환경 보존지역의 보호", "무허가 행위 등의 죄"}, []string{"현상변경", "현상을 변경"}},
			{lawNH, []string{"허가기준"}, []string{"현상변경", "현상을 변경"}},
			{lawHIA, []string{"허가의제", "약식영향진단의 결정"}, nil},
			{lawMH, nil, []string{"현상변경", "현상을 변경"}}}},
	{"약식영향진단", [][]string{{"약식영향진단", "약식진단", "보존영향검토", "영향검토"}}, []string{"약식영향진단"},
		"역사문화환경 보존지역 건설공사의 약식영향진단 대상과 결정, 생략",
		[]lawRef{{lawHIA, []string{"약식영향진단의 대상 등", "약식영향진단의 결정", "약식영향진단의 대행", "과태료"}, []string{"약식영향진단"}},
			{lawCH, []string{"역사문화환경 보존지역의 보호", "허가사항"}, nil}}},
	{"국가유산영향진단", [][]string{{"영향진단", "사전영향협의", "진단보고서"}}, []string{"영향진단"},
		"건설공사 시행자의 국가유산 영향진단 대상 시기 절차 진단보고서 제출",
		[]lawRef{{lawHIA, []string{"영향진단의 대상 및 시기", "영향진단의 절차 등", "진단보고서의 제출 및 검토", "진단보고서의 검토결과 통보", "검토결과에 따른 건설공사 시행자의 의무 등", "사전영향협의 대상 및 시기", "허가의제"}, []string{"영향진단"}}}},
	{"역사문화환경 보존지역·행위기준", [][]string{{"역사문화환경", "행위기준", "허용기준", "500m", "500미터", "앙각"}}, []string{"역사문화환경 보존지역", "행위기준"},
		"역사문화환경 보존지역에서 보존에 영향을 미칠 우려가 있는 행위와 행위기준 고시",
		[]lawRef{{lawCH, []string{"역사문화환경 보존지역의 보호", "허가사항", "허가기준"}, []string{"역사문화환경 보존지역", "행위기준"}},
			{lawHIA, []string{"약식영향진단의 대상 등", "약식영향진단의 결정"}, nil},
			{lawNH, nil, []string{"행위기준", "보존지역"}}}},
	{"매장유산 조사·발굴", [][]string{{"매장유산", "매장문화재", "지표조사", "발굴", "유존지역", "시굴", "참관조사"}}, []string{"지표조사", "발굴"},
		"매장유산 유존지역의 지표조사와 발굴허가, 발견신고, 보존조치",
		[]lawRef{{lawBH, nil, []string{"발굴", "유존지역", "지표조사", "발견신고"}}, {lawHIA, []string{"영향진단의 대상 및 시기"}, nil}}},
	{"문화유산 무허가 행위·원상회복", [][]string{heritage, {"무허가", "허가없이", "허가를받지", "원상회복", "원상복구", "훼손", "불법"}}, []string{"허가", "원상회복"},
		"허가를 받지 아니하고 지정문화유산의 현상을 변경한 자에 대한 원상회복 명령과 벌칙",
		[]lawRef{{lawCH, []string{"행정명령", "무허가 행위 등의 죄", "허가사항", "손상 또는 은닉 등의 죄", "행정명령 위반 등의 죄", "허가사항의 취소"}, []string{"원상회복"}}}},
	{"문화유산 지정·해제", [][]string{heritage, {"지정하", "지정절차", "지정해제", "지정신청", "지정기준", "의지정", "의해제", "지정과정", "유산지정", "문화재지정", "사적지정"}}, []string{"지정", "해제"},
		"국가지정문화유산과 시도지정문화유산의 지정 기준과 절차, 해제",
		[]lawRef{{lawCH, []string{"보물 및 국보의 지정", "사적의 지정", "국가민속문화유산 지정", "지정의 고시 및 통지", "지정의 해제", "시ㆍ도지정문화유산의 지정 등"}, nil}}},
	{"보호물·보호구역", [][]string{heritage, {"보호구역", "보호물"}}, []string{"보호구역", "보호물"}, "문화유산 보호물 또는 보호구역의 지정과 조정",
		[]lawRef{{lawCH, []string{"보호물 또는 보호구역의 지정", "시ㆍ도지정문화유산 또는 문화유산자료의 보호물 또는 보호구역의 지정", "허가사항"}, []string{"보호구역"}}}},
	{"국가유산 보조금", [][]string{heritage, {"보조금", "국고보조", "경비부담", "국비"}}, []string{"보조금", "보조"}, "문화유산 관리 보호 수리에 필요한 경비의 보조",
		[]lawRef{{lawCH, []string{"보조금", "지방자치단체의 경비 부담", "경비부담"}, nil}, {lawSub, nil, []string{"정산", "교부신청"}}}},
	{"국가유산수리", [][]string{{"유산수리", "문화재수리", "수리기술자", "수리업"}}, []string{"수리"}, "국가유산수리 설계승인 수리업자 수리기술자 감리",
		[]lawRef{{lawFix, nil, []string{"설계승인", "수리업", "감리", "수리의 제한"}}}},
	{"문화유산 신고 사항", [][]string{heritage, {"소유자변경", "신고사항", "신고해야", "변경신고"}}, []string{"신고"}, "국가지정문화유산 소유자 관리자의 신고 사항",
		[]lawRef{{lawCH, []string{"신고 사항", "소유자관리의 원칙", "관리단체에 의한 관리"}, nil}}},
	{"근현대·등록문화유산", [][]string{{"등록문화유산", "등록문화재", "근현대문화유산", "근대문화유산", "근대건축"}}, []string{"등록"}, "국가등록문화유산의 등록 기준과 현상변경 신고",
		[]lawRef{{lawMH, nil, []string{"등록기준", "현상변경", "신고", "등록의 말소"}}}},
	{"무형유산 전승", [][]string{{"무형유산", "무형문화재", "전수교육", "보유자", "이수증", "이수자", "이수심사"}}, []string{"전수교육", "보유자"}, "국가무형유산 보유자 인정 전수교육 이수증 전승",
		[]lawRef{{lawIH, nil, []string{"전수교육", "이수증", "보유자", "전수교육관"}}}},

	{"지방보조금", [][]string{{"보조금"}, {"지방보조", "민간보조", "민간단체", "보조사업자", "교부결정", "정산", "시보조", "도보조"}}, []string{"보조금"}, "지방보조금 교부신청 교부결정 정산 실적보고 용도 외 사용 반환",
		[]lawRef{{lawSub, nil, []string{"교부", "정산", "실적보고", "용도 외"}}}},
	{"수의계약", [][]string{{"수의계약", "수의로계약", "1인견적"}}, []string{"수의계약"}, "지방자치단체 수의계약에 의할 수 있는 경우",
		[]lawRef{{lawCon, []string{"계약의 방법"}, []string{"수의계약"}}}},
	{"공유재산 사용·대부", [][]string{{"공유재산", "시유지", "도유지", "행정재산", "일반재산"}}, []string{"사용허가", "대부"}, "공유재산 행정재산 사용허가 일반재산 대부 매각 변상금",
		[]lawRef{{lawPub, []string{"사용허가", "변상금"}, []string{"대부", "변상금", "사용허가"}}}},
	{"개발행위허가", [][]string{{"개발행위", "토지형질변경", "형질변경"}}, []string{"개발행위"}, "개발행위의 허가 대상과 허가기준",
		[]lawRef{{lawUse, []string{"개발행위의 허가", "개발행위허가의 기준", "개발행위허가의 절차"}, []string{"개발행위"}}}},
	{"개인정보 처리위탁", [][]string{{"개인정보"}, {"위탁", "수탁"}}, []string{"위탁"}, "개인정보 처리업무 위탁 문서 공개 수탁자 감독",
		[]lawRef{{"개인정보 보호법", nil, []string{"위탁", "수탁자"}}}},
	{"정보공개", [][]string{{"정보공개", "비공개대상", "비공개결정"}}, []string{"공개", "비공개"}, "정보공개 청구 비공개 대상 정보 공개 여부 결정 이의신청",
		[]lawRef{{"공공기관의 정보공개에 관한 법률", []string{"비공개 대상 정보", "정보공개 여부의 결정", "이의신청"}, []string{"비공개"}}}},
	{"민원 처리", [][]string{{"민원"}, {"처리기간", "처리기한", "연장", "반복", "거부", "이송", "접수"}}, []string{"민원", "처리기간"}, "민원 처리기간 산정과 연장 반복 민원 거부처분 이의신청",
		[]lawRef{{"민원 처리에 관한 법률", nil, []string{"처리기간", "반복", "이의신청"}}}},
	{"출장 여비", [][]string{{"출장", "여비"}, {"여비", "일비", "식비", "숙박비", "운임", "관외", "관내"}}, []string{"여비", "출장"}, "공무원 국내 출장 여비 운임 일비 식비 숙박비 지급",
		[]lawRef{{"공무원 여비 규정", nil, []string{"국내", "근무지내", "숙박비", "일비"}}}},
	{"초과근무·유연근무", [][]string{{"초과근무", "시간외근무", "유연근무"}}, []string{"시간외근무", "초과근무"}, "지방공무원 시간외근무 명령 시간외근무수당 지급",
		[]lawRef{{"지방공무원 수당 등에 관한 규정", nil, []string{"시간외근무수당", "시간외근무"}}, {"지방공무원 복무규정", nil, []string{"시간외근무", "근무시간"}}}},
	{"과태료 부과·징수", [][]string{{"과태료"}, {"부과절차", "사전통지", "의견제출", "이의제기", "체납", "감경", "징수", "부과하려"}}, []string{"과태료"}, "과태료 부과 사전통지 의견제출 이의제기 가산금",
		[]lawRef{{"질서위반행위규제법", []string{"사전통지 및 의견 제출 등", "과태료의 부과", "이의제기"}, []string{"과태료"}}}},
	{"처분 사전통지·청문", [][]string{{"처분"}, {"사전통지", "청문", "의견제출", "의견청취"}}, []string{"사전통지", "청문"}, "행정처분 사전통지 의견청취 청문 이유제시",
		[]lawRef{{"행정절차법", []string{"처분의 사전 통지", "의견청취", "처분의 이유 제시"}, []string{"청문"}}}},
}

func matchConcepts(text string) []concept {
	sq := squash(text)
	var out []concept
next:
	for _, c := range concepts {
		for _, g := range c.all {
			ok := false
			for _, w := range g {
				if strings.Contains(sq, w) {
					ok = true
					break
				}
			}
			if !ok {
				continue next
			}
		}
		if c.name == "국가유산영향진단" && len(out) > 0 && out[len(out)-1].name == "약식영향진단" {
			continue
		}
		if len(out) < 3 {
			out = append(out, c)
		}
	}
	return out
}

// 같은 것을 가리키는 말. 법령에는 뒤쪽 말로 적힌 경우가 많다.
var aliases = map[string][]string{
	"국가유산": {"문화유산", "자연유산", "지정유산", "매장유산", "무형유산", "문화재"},
	"문화재":  {"문화유산", "국가유산", "자연유산", "매장유산"},
	"문화유산": {"국가유산"},
	"현상변경": {"현상을 변경"},
	"사적지":  {"사적", "지정문화유산"}, "세입자": {"임차인"}, "집주인": {"임대인"}, "월세": {"차임"}, "전세금": {"보증금"},
	"회사": {"사용자", "사업주"}, "직원": {"근로자", "공무원"}, "월급": {"임금", "보수"},
	"땅": {"토지"}, "건물": {"건축물"}, "공사": {"건설공사"}, "시청": {"지방자치단체"}, "시유지": {"공유재산"},
	"원상복구": {"원상회복"}, "허용기준": {"행위기준"}, "초과근무": {"시간외근무"}, "부정수급": {"부정한 방법", "부정청구"},
}

// 분야 이름일 뿐 무엇을 묻는지는 알려주지 않는 말
var topicWords = map[string]bool{"국가유산": true, "문화유산": true, "문화재": true, "국가지정문화유산": true, "자연유산": true, "공무원": true, "지방공무원": true, "근로자": true, "회사": true, "직원": true, "지방자치단체": true, "공공기관": true, "행정기관": true, "국가유산청": true, "문화재청": true, "익산시": true, "주민": true, "시민": true, "국민": true}

// 이름이 바뀐 법령
var renamed = map[string]string{
	"문화재보호법": lawCH, "문화유산법": lawCH, "문화유산보호법": lawCH, "자연유산법": lawNH, "매장문화재보호및조사에관한법률": lawBH, "매장문화재법": lawBH, "매장유산법": lawBH,
	"문화재수리등에관한법률": lawFix, "문화재수리법": lawFix, "국가유산수리법": lawFix, "무형문화재법": lawIH, "무형유산법": lawIH, "영향진단법": lawHIA, "지방보조금법": lawSub, "지방계약법": lawCon, "공유재산법": lawPub, "국토계획법": lawUse,
}

// pinConcept 은 제도의 근거 조문을 제목으로 찾아 맨 앞 후보로 넣고, 관련 법령 안을 쟁점 낱말로 훑는다.
func (c *MCPClient) pinConcept(p *pool, cs concept, keep func(string) bool) {
	var wg sync.WaitGroup
	pos := 0
	for _, ref := range cs.refs {
		if keep != nil && !keep(ref.law) {
			continue
		}
		for _, t := range ref.titles {
			wg.Add(1)
			go func(law, t string, pos int) {
				defer wg.Done()
				hits, name, err := c.inLaw(obj{"law_name": law, "query": t, "title_only": true, "limit": 10})
				p.done(err)
				if err != nil || normLaw(name) != normLaw(law) {
					return
				}
				for _, h := range hits {
					if normLaw(h.Title) == normLaw(t) {
						n, b := parseArticleNo(h.Art)
						p.pin(obj{"법령명": name, "조문": artLabel(n, b), "조문제목": h.Title, "조문번호": n, "가지번호": b}, 1/(1+0.12*float64(pos)))
						return
					}
				}
			}(ref.law, t, pos)
			pos++
		}
		for _, l := range family(ref.law, true) {
			if keep != nil && !keep(l) {
				continue
			}
			for _, w := range ref.words {
				wg.Add(1)
				go func(l, w string) {
					defer wg.Done()
					c.keywordIn(p, l, []kw{{w: w, weight: 1.5}}, 0.6)
				}(l, w)
			}
		}
	}
	wg.Wait()
}

func (p *pool) pin(r obj, w float64) {
	p.add([]obj{r}, 0.3)
	p.mu.Lock()
	x := p.rows[normLaw(str(r["법령명"]))+"|"+squash(str(r["조문"]))]
	if w > x.pin {
		x.pin = w
	}
	p.mu.Unlock()
}

// topicLaws 는 업무 지식에 없는 말일 때, 핵심어가 이름에 든 법령을 찾아 나머지 낱말로 그 안을 뒤진다.
func (c *MCPClient) topicLaws(p *pool, ks []kw) {
	var wg sync.WaitGroup
	n := 0
	for i, k := range ks {
		if k.added || n >= 3 {
			continue
		}
		n++
		wg.Add(1)
		go func(i int, k kw) {
			defer wg.Done()
			var laws []string
			for _, q := range append([]string{k.w}, k.alt...)[:min(3, 1+len(k.alt))] {
				ls, err := c.lawNames(q, 40)
				p.done(err)
				m := 0
				for _, l := range ls {
					if subPart(l.Name) == "" && !containsAny(l.Name, noiseLaws) && (strings.HasSuffix(l.Name, "법") || strings.HasSuffix(l.Name, "법률")) && m < 2 {
						laws = append(laws, l.Name)
						m++
					}
				}
			}
			var rest []kw
			for j, o := range ks {
				if j != i && !o.topic && o.weight >= 0.9 && len(rest) < 2 {
					rest = append(rest, o)
				}
			}
			for _, l := range uniq(laws) {
				for _, f := range family(l, true)[:2] {
					c.keywordIn(p, f, rest, 0.45)
				}
			}
		}(i, k)
	}
	wg.Wait()
}
