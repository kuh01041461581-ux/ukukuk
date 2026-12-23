package main

import (
	"regexp"
	"strings"
	"unicode"
)

// ───────── 글 정리: 표 테두리·글머리표·한글(HWP) 특수문자 제거 ─────────

func isBox(r rune) bool { return r >= 0x2500 && r <= 0x259F }

func isJunk(r rune) bool {
	switch {
	case isBox(r),
		r >= 0x25A0 && r <= 0x27BF, // ■ □ ○ ● ▶ ◆ ☞ ✓ 등
		r >= 0x2190 && r <= 0x21FF, // 화살표
		r >= 0x2B00 && r <= 0x2BFF, // ⬛ 등
		r >= 0xE000 && r <= 0xF8FF, // 한글(HWP) 글머리표가 쓰는 사용자 정의 영역
		r >= 0xF0000 && r <= 0x10FFFF,
		r >= 0x200B && r <= 0x200F, r == 0xFEFF, r == 0x2060, r == 0xFFFC, r == 0xFFFD,
		r == '|', r == '¦', r == '※', r == '•', r == '‣', r == '◦', r == '∙', r == '`', r == '*', r == '#', r == '_', r == '=':
		return true
	}
	return unicode.IsControl(r)
}

var (
	reDashRun   = regexp.MustCompile(`[-+~─―—]{3,}`)
	reLoneJamo  = regexp.MustCompile(`(^|\s)[ㅇㅁㆍ·\-–](\s|$)`)
	reLineBull  = regexp.MustCompile(`(?m)^[\s]*(?:[ㅇㅁㆍ·\-–]|\(?\d{1,2}[.)]|[가-하][.)])\s+`)
	reBoxBorder = regexp.MustCompile(`[┌┬┐├┼┤└┴┘╔╦╗╠╬╣╚╩╝]`)
)

// normalizeText 는 줄 구분은 살리면서 표 테두리와 기호를 지운다.
func normalizeText(s string) string {
	s = strings.ReplaceAll(s, "\r\n", "\n")
	s = strings.ReplaceAll(s, "\r", "\n")
	s = strings.NewReplacer("｢", "「", "｣", "」", "『", "「", "』", "」", "\u00a0", " ", "\u3000", " ", "‧", "ㆍ", "･", "ㆍ", "・", "ㆍ", "&nbsp;", " ").Replace(s)
	s = strings.Map(func(r rune) rune {
		if r == '\n' {
			return r
		}
		if isJunk(r) {
			return ' '
		}
		return r
	}, s)
	s = reDashRun.ReplaceAllString(s, " ")
	s = reLineBull.ReplaceAllString(s, "")
	s = reLoneJamo.ReplaceAllString(s, " ")
	var lines []string
	for _, l := range strings.Split(s, "\n") {
		if l = strings.Join(strings.Fields(l), " "); l != "" {
			lines = append(lines, l)
		}
	}
	return strings.Join(lines, "\n")
}

// cleanQuery 는 긁어온 텍스트를 한 줄짜리 검색어로 다듬는다.
func cleanQuery(s string) string {
	return truncate(strings.Join(strings.Fields(normalizeText(s)), " "), 1500)
}

// cleanLawText 는 조문 글에서 개정 표시와 표 테두리를 뺀다. 표나 계산식이 있었는지도 알려준다.
func cleanLawText(s string) (string, bool) {
	hasTable := false
	for _, r := range s {
		if isBox(r) {
			hasTable = true
			break
		}
	}
	s = reAmend.ReplaceAllString(s, "")
	s = strings.Map(func(r rune) rune {
		if isBox(r) {
			return ' '
		}
		return r
	}, s)
	return strings.Join(strings.Fields(s), " "), hasTable
}

// normLaw 는 법령명 비교용으로 띄어쓰기와 가운뎃점 차이를 없앤다.
func normLaw(s string) string {
	s = strings.Join(strings.Fields(s), "")
	return strings.NewReplacer("·", "ㆍ", "‧", "ㆍ", "･", "ㆍ", "・", "ㆍ", "「", "", "」", "").Replace(s)
}

func squash(s string) string { return strings.Join(strings.Fields(s), "") }

func truncate(s string, n int) string {
	r := []rune(s)
	if len(r) <= n {
		return s
	}
	return string(r[:n]) + "…"
}

// splitQueries 는 긴 글을 뜻이 있는 문장 몇 개로 나눈다.
func splitQueries(s string, max int) []string {
	s = strings.NewReplacer("다. ", "다.\n", "요. ", "요.\n", "? ", "?\n", "; ", "\n").Replace(s)
	var out []string
	buf := ""
	for _, l := range strings.Split(s, "\n") {
		l = strings.TrimSpace(l)
		if l == "" {
			continue
		}
		if buf != "" {
			l = buf + " " + l
			buf = ""
		}
		if len([]rune(l)) < 18 {
			buf = l
			continue
		}
		out = append(out, truncate(l, 300))
	}
	if buf != "" {
		out = append(out, buf)
	}
	if len(out) <= max {
		return out
	}
	// 글 전체에서 고르게 뽑는다.
	pick := make([]string, 0, max)
	for i := 0; i < max; i++ {
		pick = append(pick, out[i*len(out)/max])
	}
	return pick
}
