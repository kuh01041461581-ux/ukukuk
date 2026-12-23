package main

import (
	"fmt"
	"strings"
	"testing"
)

// 조문 제목은 실제 목차, 본문은 시험용으로 줄여 쓴 글이다 (법령 원문이 아님).
func addHeritage() {
	for _, m := range corpus {
		if m.law == lawCH {
			return
		}
	}
	a := func(law, art, title, text string) {
		corpus = append(corpus, mart{law: law, art: art, title: title, ef: "20260101", mst: "2", text: fmt.Sprintf("%s(%s) %s", art, title, text)})
	}
	a(lawCH, "제13조", "역사문화환경 보존지역의 보호", "① 시ㆍ도지사는 지정문화유산의 역사문화환경 보호를 위하여 조례로 역사문화환경 보존지역을 정하여야 한다. ② 행위기준을 고시하여야 한다.")
	a(lawCH, "제23조", "보물 및 국보의 지정", "① 국가유산청장은 유형문화유산 중 중요한 것을 보물로 지정할 수 있다.")
	a(lawCH, "제35조", "허가사항", "① 국가지정문화유산에 대하여 다음 각 호의 행위를 하려는 자는 국가유산청장의 허가를 받아야 한다. 1. 국가지정문화유산의 현상을 변경하는 행위 2. 보존에 영향을 미칠 우려가 있는 행위")
	a(lawCH, "제36조", "허가기준", "① 허가신청 대상 행위가 다음 각 호의 기준에 맞는 경우에만 허가하여야 한다. 1. 보존과 관리에 영향을 미치지 아니할 것")
	a(lawCH, "제37조", "허가사항의 취소", "① 허가를 받은 자가 허가조건을 위반한 때에는 허가를 취소할 수 있다.")
	a(lawCH, "제42조", "행정명령", "① 허가 없이 한 행위에 대하여 원상회복을 명할 수 있다.")
	a(lawCH, "제51조", "보조금", "① 국가는 관리단체에 경비를 보조할 수 있다.")
	a(lawCH, "제99조", "무허가 행위 등의 죄", "① 허가 없이 지정문화유산의 현상을 변경한 자는 5년 이하의 징역에 처한다.")
	a(lawCH+" 시행령", "제21조의2", "국가지정문화유산 등의 현상변경 등의 행위", "① 법 제35조제1항제1호에서 대통령령으로 정하는 행위란 수리, 정비, 철거하는 행위를 말한다.")
	a(lawNH, "제17조", "천연기념물등의 허가", "① 천연기념물등의 현상을 변경하는 행위를 하려는 자는 허가를 받아야 한다.")
	a(lawHIA, "제15조", "허가의제", "① 검토결과를 통보받은 경우 허가를 받은 것으로 본다.")
	a(lawHIA, "제17조", "약식영향진단의 대상 등", "① 역사문화환경 보존지역에서 시행하는 건설공사에 대하여 약식영향진단을 하여야 한다.")
	a(lawHIA, "제18조", "약식영향진단의 결정", "① 약식영향진단 결과 허가 대상인지 결정하여 통보하여야 한다.")
	for i, t := range []string{"목적", "기본이념", "국가유산의 정의", "국가유산 보호 정책의 기본원칙", "국가유산 기본계획", "국가유산의 날", "국가유산 향유", "국가유산 산업의 육성", "국가유산 국제교류", "국가유산 통계"} {
		a("국가유산기본법", fmt.Sprintf("제%d조", i+1), t, "① 국가유산의 가치를 보존하고 국가유산을 활용하여 국민의 문화향유에 이바지하여야 한다. 국가유산 국가유산청장 국가유산")
	}
	for i, t := range []string{"국가유산수리의 기본원칙", "국가유산수리 품질", "국가유산수리업의 변경등록"} {
		a(lawFix, fmt.Sprintf("제%d조", i+3), t, "① 국가유산수리를 하려는 자는 국가유산의 원형 보존에 적합하게 하여야 한다. 변경할 수 있다.")
	}
}

func arts(o outcome) string {
	var s []string
	cs, _ := o.res["결과"].([]obj)
	for _, r := range cs {
		s = append(s, strings.NewReplacer(lawCH, "문화유산법", lawNH, "자연유산법").Replace(str(r["법령명"]))+" "+str(r["조문"])+"("+str(r["조문제목"])+")")
	}
	return strings.Join(s, "\n     ")
}

func TestHeritage(t *testing.T) {
	c := mock(t)
	addHeritage()
	all := Scope{Mode: "all", Sub: true}
	for _, q := range []string{"국가유산 현상변경", "사적지 주변에 건물을 지으려는데 국가유산 현상변경 허가를 받아야 하는지", "문화재보호법 제35조 현상변경", "약식영향진단", "국가지정문화유산을 허가 없이 훼손한 경우", "국가유산"} {
		o := doSearch(c, Input{Raw: q, Scope: all, Limit: 8})
		fmt.Printf("\n## %s  이해=%v 키워드=%v 인용=%d\n     %s\n     → %s\n", q, o.res["이해"], o.res["키워드"], len(o.cited), arts(o), o.ans.Headline)
	}
	top := arts(doSearch(c, Input{Raw: "국가유산 현상변경", Scope: all, Limit: 8}))
	if !strings.HasPrefix(top, "문화유산법 제35조") || strings.Contains(top, "국가유산기본법") || !strings.Contains(top, "제21조의2") || !strings.Contains(top, "제36조") {
		t.Error("현상변경 결과가 틀림")
	}
	o := doSearch(c, Input{Raw: "국가유산 현상변경", Scope: Scope{Mode: "law", Law: "민법"}, Limit: 8})
	if !strings.Contains(str(o.res["안내"]), "근거 법령") {
		t.Error("범위 안내 없음", o.res["안내"])
	}

	// 업무 지식이 없어도 주제·쟁점 구분만으로 찾아야 한다.
	save := concepts
	concepts = nil
	defer func() { concepts = save }()
	top = arts(doSearch(mock(t), Input{Raw: "국가유산 현상변경", Scope: all, Limit: 8}))
	fmt.Println("\n## 업무 지식 끔\n    ", top)
	if !strings.Contains(top, "제35조") || strings.Contains(top, "국가유산기본법") {
		t.Error("일반 규칙 실패")
	}
}

func TestConceptsNoFalse(t *testing.T) {
	for q, w := range map[string]string{"임대인이 보증금을 안 돌려줘요": "[]", "회사에서 해고 통보": "[]", "민간단체 보조금 정산": "[지방보조금]", "관외출장 숙박비": "[출장 여비]", "계약 연장": "[]", "국가유산 보조금 정산": "[국가유산 보조금 지방보조금]", "건축물 형질변경 없이 증축": "[개발행위허가]", "이수자 명단": "[무형유산 전승]"} {
		if g := fmt.Sprint(conceptNames(matchConcepts(q))); g != w {
			t.Errorf("%s: %s", q, g)
		}
	}
}
