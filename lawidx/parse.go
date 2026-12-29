// Package lawidx 는 자주 쓰는 법령의 조문 전체를 담은 색인과, 그 안을 찾는 검색기다.
// 색인은 어떤 조문을 볼지 고르는 데만 쓰고, 화면에 보여주는 문구는 법제처의 현재 조문으로 확인한다.
package lawidx

import (
	"fmt"
	"html"
	"regexp"
	"strconv"
	"strings"
)

type Article struct {
	No    int
	Br    int
	Title string
	Chap  string   // "제4장 국가지정문화유산 / 제2절 관리 및 보호"
	Lines []string // 항·호·목마다 한 줄. 첫 줄은 조문 첫머리
}

// Table 은 별표나 별지 서식.
type Table struct {
	Kind  string // 별표 | 서식
	No    string // "2", "6의2"
	Title string
}

type Statute struct {
	Base     string // 이 법령이 속한 법률 이름
	Name     string
	Short    string
	Type     string // 법률, 대통령령, …부령
	Ministry string
	MST      string
	Ef       string
	Arts     []Article
	Tables   []Table
}

var (
	reTag    = regexp.MustCompile(`(?s)<[^>]*>`)
	rePara   = regexp.MustCompile(`(?s)<p[^>]*>(.*?)</p>`)
	reSfon   = regexp.MustCompile(`(?s)<span class="sfon">(.*?)</span>`)
	reLabel  = regexp.MustCompile(`(?s)<label for="Y\d+">\s*(.*?)\s*</label>`)
	reJoHead = regexp.MustCompile(`^제\s*(\d+)조(?:의\s*(\d+))?\s*(?:\((.*)\))?`)
	reTok    = regexp.MustCompile(`(?s)<p class="gtit"[^>]*>(.*?)</p>|class="lawcon"\s*>`)
	reByl    = regexp.MustCompile(`(?s)bylInfoDiv\('\d+'\);"[^>]*>\s*\[(별표|별지|서식)([^\]]*)\]\s*(.*?)\s*</a>`)
	reSpace  = regexp.MustCompile(`\s+`)
	reNote   = regexp.MustCompile(`<(?:개정|신설|단서 생략|각 호|종전|시행일)[^<>]{0,400}>|\[(?:전문개정|본조신설|제목개정|종전|시행일|제\d+조)[^\]]{0,300}\]`)
	reForm   = regexp.MustCompile(`^제?(\d+)호?((?:호?의\d+)?)`)
	reLsNm   = regexp.MustCompile(`id="lsNm"[^>]*value="([^"]*)"`)
)

func plain(s string) string {
	s = reSfon.ReplaceAllStringFunc(s, func(x string) string {
		t := html.UnescapeString(reTag.ReplaceAllString(x, ""))
		t = strings.TrimSpace(t)
		// 개정 이력은 버리고, 그 밖의 글(연결 표시 등)은 살린다.
		if strings.HasPrefix(t, "<") || strings.HasPrefix(t, "[") {
			return " "
		}
		return t
	})
	s = html.UnescapeString(reTag.ReplaceAllString(s, ""))
	s = reNote.ReplaceAllString(s, " ")
	s = strings.NewReplacer("\u00a0", " ", "·", "ㆍ", "‧", "ㆍ", "･", "ㆍ", "・", "ㆍ").Replace(s) // 가운뎃점은 한 가지로
	return strings.TrimSpace(reSpace.ReplaceAllString(s, " "))
}

// Parse 는 국가법령정보센터의 법령 본문 화면을 조문 단위로 푼다.
func Parse(h string) (st Statute, err error) {
	if m := reLsNm.FindStringSubmatch(h); m != nil {
		st.Name = html.UnescapeString(m[1])
	}
	body, tail := h, ""
	if i := strings.Index(h, `id="arDivArea"`); i > 0 {
		body, tail = h[:i], h[i:]
	}
	if i := strings.Index(h, `<a name="byl">`); i > 0 {
		tail = h[i:]
		if i < len(body) {
			body = h[:i]
		}
	}
	chap := [3]string{}
	toks := reTok.FindAllStringSubmatchIndex(body, -1)
	for i, t := range toks {
		if t[2] >= 0 {
			c := plain(body[t[2]:t[3]])
			switch {
			case regexp.MustCompile(`^제\d+(?:의\d+)?편`).MatchString(c):
				chap = [3]string{c}
			case regexp.MustCompile(`^제\d+(?:의\d+)?장`).MatchString(c):
				chap[1], chap[2] = c, ""
			case regexp.MustCompile(`^제\d+(?:의\d+)?(?:절|관)`).MatchString(c):
				chap[2] = c
			}
			continue
		}
		end := len(body)
		if i+1 < len(toks) {
			end = toks[i+1][0]
		}
		blk := body[t[1]:end]
		if j := strings.Index(blk, `<div class="pgroup"`); j > 0 {
			blk = blk[:j]
		}
		lm := reLabel.FindStringSubmatch(blk)
		if lm == nil {
			continue
		}
		label := plain(lm[1])
		m := reJoHead.FindStringSubmatch(label)
		if m == nil {
			continue
		}
		a := Article{Title: strings.TrimSpace(m[3])}
		a.No, _ = strconv.Atoi(m[1])
		a.Br, _ = strconv.Atoi(m[2])
		var cs []string
		for _, c := range chap {
			if c != "" {
				cs = append(cs, c)
			}
		}
		a.Chap = strings.Join(cs, " / ")
		blk = strings.Replace(blk, lm[0], "", 1)
		for _, p := range rePara.FindAllStringSubmatch(blk, -1) {
			if x := plain(p[1]); x != "" {
				a.Lines = append(a.Lines, x)
			}
		}
		if a.Title == "" && (len(a.Lines) == 0 || strings.HasPrefix(a.Lines[0], "삭제")) {
			continue // 삭제된 조문
		}
		st.Arts = append(st.Arts, a)
	}
	for _, m := range reByl.FindAllStringSubmatch(tail, -1) {
		title := plain(m[3])
		no := strings.TrimSpace(m[2])
		if title == "" || strings.HasPrefix(title, "삭제") {
			continue
		}
		k := "별표"
		if m[1] != "별표" {
			k = "서식"
			if x := reForm.FindStringSubmatch(strings.ReplaceAll(no, " ", "")); x != nil {
				no = x[1] + replaceHo(x[2])
			} else {
				no = ""
			}
		}
		st.Tables = append(st.Tables, Table{k, no, title})
	}
	if len(st.Arts) == 0 {
		return st, fmt.Errorf("조문을 찾지 못했습니다")
	}
	return st, nil
}

func (a Article) Label() string {
	if a.Br > 0 {
		return fmt.Sprintf("제%d조의%d", a.No, a.Br)
	}
	return fmt.Sprintf("제%d조", a.No)
}

func replaceHo(s string) string { return strings.TrimPrefix(s, "호") }
