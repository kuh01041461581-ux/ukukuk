package main

import (
	"fmt"
	"strings"
	"time"
)

// buildPrompt 는 AI 에게 줄 질문과 조문 전문을 만든다 (API 호출과 'Claude에 붙여넣기'가 함께 쓴다).
func buildPrompt(q string, checks []CheckView, rows []ArtView) string {
	var sb strings.Builder
	sb.WriteString("아래 '검토할 내용'에 적용되는 법령을 검토해 주세요. 함께 붙인 조문만 근거로 쓰고, 없는 조문은 지어내지 마세요.\n\n")
	sb.WriteString("다음 순서로 정리해 주세요.\n1. 핵심 결론 (2~3문장)\n2. 적용되는 조문과 이유 (법령명, 조·항·호, 우리 사안에 어떻게 적용되는지)\n3. 지켜야 할 의무·절차·기한\n4. 위반 시 제재·처벌\n5. 붙인 조문만으로 판단하기 어려워 더 확인할 점\n관련 없는 조문은 빼고, 불확실한 부분은 불확실하다고 적어 주세요.\n\n")
	sb.WriteString("[검토할 내용]\n" + q + "\n\n")
	if len(checks) > 0 {
		sb.WriteString("[구역과 시설에 따라 검토할 조문 목록]\n")
		for _, c := range checks {
			on := c.On
			if c.If != "" {
				on = c.If
			}
			fmt.Fprintf(&sb, "- (%s) %s %s: %s\n", on, c.View.Law, c.View.Art, c.Why)
		}
		sb.WriteString("\n")
	}
	sb.WriteString("[국가법령정보센터 조문]\n")
	seen := map[string]bool{}
	n, size := 0, 0
	for _, r := range rows {
		if len(r.Lines) == 0 || seen[r.Key] || n >= 14 || size > 28000 {
			continue
		}
		seen[r.Key] = true
		n++
		t := truncate(strings.Join(r.Lines, "\n"), 3500)
		size += len([]rune(t))
		fmt.Fprintf(&sb, "\n■ 「%s」 %s(%s) 시행 %s\n%s\n", r.Law, r.Art, r.Title, dateText(r.Ef), t)
	}
	return sb.String()
}

func dateText(d string) string {
	if t, err := time.Parse("20060102", d); err == nil {
		return t.Format("2006. 1. 2.")
	}
	return d
}
