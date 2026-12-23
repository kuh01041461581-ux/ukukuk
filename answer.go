package main

import (
	"fmt"
	"strings"
)

// 쟁점별 정리: 찾은 조문을 역할(적용 대상, 의무, 절차, 제재, 처벌)로 나눠 보여준다.
// 조문을 해석해 지어내지 않고, 원문 문장만 옮긴다.

type AnswerPoint struct {
	Law   string    `json:"law"`
	Art   string    `json:"art"`
	Title string    `json:"title"`
	Pass  []Passage `json:"pass"`
	Cited bool      `json:"cited"`
}

type AnswerGroup struct {
	Role   string        `json:"role"`
	Points []AnswerPoint `json:"points"`
}

type Answer struct {
	Headline string        `json:"headline"`
	Weak     bool          `json:"weak"`
	Groups   []AnswerGroup `json:"groups"`
	Checks   []string      `json:"checks"`
}

func buildAnswer(core, cited []obj, ks []kw) Answer {
	ans := Answer{Groups: []AnswerGroup{}, Checks: []string{}}
	by := map[string][]AnswerPoint{}
	seen := map[string]bool{}
	strong := 0
	var laws, order []string
	add := func(r obj, c bool) {
		law, art := str(r["법령명"]), str(r["조문"])
		k := normLaw(law) + art
		role := str(r["역할"])
		if seen[k] || len(by[role]) >= 3 {
			return
		}
		seen[k] = true
		laws = append(laws, law)
		order = append(order, role)
		var p []Passage
		if all, _ := r["요지"].([]Passage); len(all) > 0 {
			p = []Passage{{Text: truncate(all[0].Text, 170)}}
			for i, x := range all[0].Items {
				if i < 2 {
					p[0].Items = append(p[0].Items, truncate(x, 110))
				}
			}
		}
		by[role] = append(by[role], AnswerPoint{law, art, str(r["조문제목"]), p, c})
		t := str(r["본문"])
		if subPart(law) == "" && !strings.HasSuffix(law, "규칙") && !strings.HasSuffix(law, "령") && (strings.Contains(t, "대통령령으로 정") || strings.Contains(t, "부령으로 정") || strings.Contains(t, "총리령으로 정")) {
			if len(ans.Checks) < 3 {
				ans.Checks = append(ans.Checks, fmt.Sprintf("「%s」 %s는 세부 내용을 하위법령에 맡기고 있어요. 카드의 '하위법령·벌칙'에서 이어지는 조문을 확인하세요.", law, art))
			}
		}
		if strings.Contains(t, "조례로 정") && len(ans.Checks) < 4 {
			ans.Checks = append(ans.Checks, fmt.Sprintf("「%s」 %s는 조례로 정하도록 한 부분이 있어요. 해당 지자체 조례도 확인하세요.", law, art))
		}
	}
	for _, c := range cited {
		if r, ok := c["row"].(obj); ok {
			add(r, true)
		}
	}
	nCited := len(seen)
	for _, r := range core {
		if len(seen)-nCited >= 5 {
			break
		}
		if g := str(r["관련도"]); g == "낮음" {
			continue
		} else if g == "높음" {
			strong++
		}
		add(r, false)
	}
	for _, role := range uniq(order) { // 가장 관련 있는 조문이 속한 묶음부터
		ans.Groups = append(ans.Groups, AnswerGroup{role, by[role]})
	}
	laws = uniq(laws)
	switch {
	case len(seen) == 0:
		ans.Weak = true
		if len(core) > 0 {
			ans.Headline = "내용이 뚜렷하게 겹치는 조문은 없어요. 아래 목록은 뜻이 비슷한 조문이니 참고만 하세요."
		}
	case nCited > 0 && nCited == len(seen):
		ans.Headline = fmt.Sprintf("글에 적힌 조문 %d개를 열었어요.", nCited)
	case nCited > 0:
		ans.Headline = fmt.Sprintf("글에 적힌 조문 %d개와, 내용이 겹치는 조문 %d개를 역할별로 나눴어요.", nCited, len(seen)-nCited)
	case strong == 0:
		ans.Weak = true
		ans.Headline = fmt.Sprintf("일부 낱말만 겹치는 조문 %d개예요. 핵심 낱말을 더 넣으면 정확해집니다.", len(seen))
	default:
		ans.Headline = fmt.Sprintf("「%s」 등 %d개 법령에서 내용이 겹치는 조문 %d개를 역할별로 나눴어요.", laws[0], len(laws), len(seen))
		if len(laws) == 1 {
			ans.Headline = fmt.Sprintf("「%s」에서 내용이 겹치는 조문 %d개를 역할별로 나눴어요.", laws[0], len(seen))
		}
	}
	return ans
}

// buildPrompt 는 AI 에게 줄 질문과 조문 전문을 만든다 (API 호출과 'Claude에 붙여넣기'가 함께 쓴다).
func buildPrompt(q string, rows []obj) string {
	var sb strings.Builder
	sb.WriteString("아래 '검토할 내용'에 적용되는 법령을 검토해 주세요. 함께 붙인 법제처 조문만 근거로 쓰고, 없는 조문은 지어내지 마세요.\n\n")
	sb.WriteString("다음 순서로 정리해 주세요.\n1. 핵심 결론 (2~3문장)\n2. 적용되는 조문과 이유 (법령명, 조·항·호, 우리 사안에 어떻게 적용되는지)\n3. 지켜야 할 의무·절차·기한\n4. 위반 시 제재·처벌\n5. 붙인 조문만으로 판단하기 어려워 더 확인할 점\n관련 없는 조문은 빼고, 불확실한 부분은 불확실하다고 적어 주세요.\n\n")
	sb.WriteString("[검토할 내용]\n" + q + "\n\n[법제처 조문]\n")
	n := 0
	for _, r := range rows {
		t := str(r["본문"])
		if t == "" || n >= 14 {
			continue
		}
		n++
		fmt.Fprintf(&sb, "\n■ 「%s」 %s(%s) 시행 %s\n%s\n", str(r["법령명"]), str(r["조문"]), str(r["조문제목"]), str(r["시행일자"]), truncate(t, 2500))
	}
	return sb.String()
}
