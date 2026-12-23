package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"regexp"
	"sort"
	"strings"
	"testing"
)

type mart struct {
	law, art, title, ef, mst, text string
	full                           obj
}

var corpus []mart

func loadCorpus() {
	seen := map[string]bool{}
	add := func(r obj) {
		k := str(r["법령명"]) + str(r["조문"])
		if seen[k] || str(r["발췌"]) == "" {
			return
		}
		seen[k] = true
		corpus = append(corpus, mart{str(r["법령명"]), str(r["조문"]), str(r["조문제목"]), str(r["시행일자"]), "1", str(r["발췌"]), nil})
	}
	for _, f := range []string{"search.json", "s.json"} {
		b, _ := os.ReadFile("testdata/" + f)
		var d obj
		json.Unmarshal(b, &d)
		for _, k := range []string{"결과", "전체결과"} {
			for _, r := range children(d, k) {
				add(r)
			}
		}
	}
	full := func(a obj) {
		for i := range corpus {
			if corpus[i].law == str(a["법령명"]) && corpus[i].art == str(a["조문"]) {
				corpus[i].full = a
				return
			}
		}
		corpus = append(corpus, mart{str(a["법령명"]), str(a["조문"]), str(a["제목"]), "", "1", articlePlainText(a), a})
	}
	for _, f := range []string{"article.json", "art.json"} {
		b, _ := os.ReadFile("testdata/" + f)
		var a obj
		json.Unmarshal(b, &a)
		full(a)
	}
	b, _ := os.ReadFile("testdata/c.json")
	var cs []obj
	json.Unmarshal(b, &cs)
	for _, c := range cs {
		full(c["article"].(obj))
	}
}

var shorts = map[string]string{"보조금 관리에 관한 법률": "보조금법", "보조금 관리에 관한 법률 시행령": "보조금법 시행령"}

func mock(t *testing.T) *MCPClient {
	if corpus == nil {
		loadCorpus()
	}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var q struct {
			ID     int64
			Method string
			Params struct {
				Name      string
				Arguments obj
			}
		}
		json.NewDecoder(r.Body).Decode(&q)
		var out interface{}
		A := q.Params.Arguments
		bad := false
		full := func(n string) string {
			for l, s := range shorts {
				if n == s {
					return l
				}
			}
			return n
		}
		switch q.Params.Name {
		case "search_law_name":
			seen := map[string]bool{}
			l := []obj{}
			for _, m := range corpus {
				if !seen[m.law] && (strings.Contains(m.law, str(A["query"])) || shorts[m.law] == str(A["query"])) {
					seen[m.law] = true
					l = append(l, obj{"법령명": m.law, "약칭": shorts[m.law], "법령구분": "법률", "MST": "1", "ef_yd": m.ef})
				}
			}
			out = obj{"결과": l}
		case "search_situation":
			qs := str(A["query"]) + str(A["terms"])
			if strings.ContainsAny(qs, "┌│┘└┐─") {
				t.Errorf("표 문자가 서버로 나감: %q", qs)
			}
			type sc struct {
				m mart
				s int
			}
			var l []sc
			rs := []rune(squash(qs))
			for _, m := range corpus {
				s, x := 0, squash(m.text)
				for i := 0; i+2 <= len(rs); i++ {
					if strings.Contains(x, string(rs[i:i+2])) {
						s++
					}
				}
				l = append(l, sc{m, s})
			}
			sort.SliceStable(l, func(a, b int) bool { return l[a].s > l[b].s })
			rr := []obj{}
			for i, x := range l {
				if i < 30 {
					rr = append(rr, obj{"법령명": x.m.law, "조문": x.m.art, "조문제목": x.m.title, "시행일자": x.m.ef, "ef_yd": x.m.ef, "mst": "1", "발췌": x.m.text})
				}
			}
			out = obj{"결과": rr}
		case "search_articles_in_law":
			l := []obj{}
			ln := full(str(A["law_name"]))
			for _, m := range corpus {
				if m.law != ln {
					continue
				}
				h := m.title
				if A["title_only"] != true {
					h += m.text
				}
				if strings.Contains(h, str(A["query"])) {
					l = append(l, obj{"조문": m.art, "제목": m.title})
				}
			}
			out = obj{"법령명": ln, "결과": l}
		case "get_article_list":
			l := []obj{}
			for _, m := range corpus {
				if m.law == full(str(A["law_name"])) {
					l = append(l, obj{"조문": m.art, "제목": m.title})
				}
			}
			out = obj{"법령명": A["law_name"], "조문목차": l}
		case "get_article":
			bad = true
			for _, m := range corpus {
				n, b := parseArticleNo(m.art)
				if m.law == full(str(A["law_name"])) && float64(n) == A["no"] && b == str(A["branch"]) {
					bad = false
					if m.full != nil {
						out = m.full
						break
					}
					out = obj{"법령명": m.law, "조문": m.art, "제목": m.title, "본문": m.text, "시행일자": m.ef}
				}
			}
		}
		b, _ := json.Marshal(out)
		json.NewEncoder(w).Encode(obj{"jsonrpc": "2.0", "id": q.ID, "result": obj{"isError": bad, "content": []obj{{"type": "text", "text": string(b)}}}})
	}))
	t.Cleanup(srv.Close)
	return NewMCPClient(srv.URL)
}

type outcome struct {
	laws  []Law
	cited []obj
	res   obj
	ans   Answer
	err   string
}

func doSearch(c *MCPClient, in Input) outcome {
	var o outcome
	c.Search(in, func(e string, v interface{}) {
		switch e {
		case "laws":
			o.laws = v.([]Law)
		case "cited":
			o.cited = v.([]obj)
		case "result":
			if m, ok := v.(obj); ok {
				o.res = m
			}
		case "answer":
			o.ans = v.(Answer)
		case "error":
			o.err = v.(string)
		}
	}, func() bool { return true })
	return o
}

func show(q string, o outcome) {
	fmt.Printf("\n### %q\n", q)
	if o.err != "" {
		fmt.Println("  오류:", o.err)
		return
	}
	for i, l := range o.laws {
		if i < 4 {
			fmt.Print("  [법령] ", l.Name)
		}
	}
	for _, c := range o.cited {
		fmt.Print("  [인용] ", c["label"], " ", c["error"])
	}
	fmt.Println("\n  범위:", o.res["범위"], "키워드:", o.res["키워드"], "목차:", o.res["목차법령"], "안내:", o.res["안내"])
	fmt.Println("  답변:", o.ans.Headline)
	cs, _ := o.res["결과"].([]obj)
	for _, r := range cs {
		fmt.Printf("   - %v %v(%v) <%v> %v 일치%v\n", r["법령명"], r["조문"], r["조문제목"], r["역할"], r["관련도"], r["일치"])
		if p, _ := r["요지"].([]Passage); len(p) > 0 {
			fmt.Printf("       %.150s | 호 %d\n", p[0].Text, len(p[0].Items))
		}
	}
}

var cases = []string{
	"보조금법",
	"┌──────────────┬────────┐\n│ 보조금 관리에 관한 법률 │ 제33조 │\n└──────────────┴────────┘",
	"│보조금법 제33조의2│제재부가금│",
	"보조금법 제재부가금",
	"보조금 관리에 관한 법률 제33조제1항 및 제33조의2에 따라 환수하고 제재부가금을 부과",
	"주택임대차보호법 3조의3",
	"임대인이 계약 끝났는데 보증금을 안 돌려줘요",
	"□ 보조금을 거짓으로 신청하여 받은 경우 환수 및 제재부가금 부과\n  ㅇ 부정수급자 수행 배제 여부",
	"임대차",
	"┌─┐\n└─┘",
}

func TestMockSearch(t *testing.T) {
	c := mock(t)
	for _, q := range cases {
		show(q, doSearch(c, Input{Raw: q, Scope: Scope{Mode: "all", Sub: true}, Limit: 6}))
	}
	o := doSearch(c, Input{Raw: cases[1], Scope: Scope{Mode: "all"}})
	if len(o.cited) != 1 || o.cited[0]["label"] != "「보조금 관리에 관한 법률」 제33조" {
		t.Error("표 안 인용 실패", o.cited)
	}
	o = doSearch(c, Input{Raw: cases[0], Scope: Scope{Mode: "all"}})
	if o.res["목차법령"] != "보조금 관리에 관한 법률" {
		t.Error("법령명 직접 검색 실패")
	}
	o = doSearch(c, Input{Raw: "제33조", Scope: Scope{Mode: "law", Law: "보조금 관리에 관한 법률"}})
	if len(o.cited) != 1 {
		t.Error("범위 안 조문번호 실패")
	}
	r, err := c.Linked("보조금 관리에 관한 법률", 33, "")
	fmt.Println("\n연결:", err)
	for _, x := range r["items"].([]obj) {
		fmt.Println("  ", x["구분"], x["법령명"], x["조문"], x["조문제목"])
	}
}

func TestRefRe(t *testing.T) {
	re := articleRefRe(`(?:법|영)\s*`, 33, "")
	for s, w := range map[string]bool{"법 제33조제1항에서": true, "법 제33조의2제1항": false, "법 제33조의 규정": true, "법 제33조": true, "법 제330조": false} {
		if re.MatchString(s) != w {
			t.Error(s)
		}
	}
	if b := regexp.MustCompile(`[┌│─]`); b.MatchString(cleanQuery(cases[1])) {
		t.Error("box")
	}
	for _, s := range []string{"개인정보 처리 위탁 시 계약서에 넣어야 하는 내용", "도시계획시설 사업 시행 시 개발행위허가 대상 여부", "조례 개정안에 과태료 부과 규정을 신설하는 경우", "회사에서 갑자기 해고 통보를 받았어요", "공공재정 부정청구 신고자에게 포상금을 지급하려고 하는데 기준이 어떻게 되는지", "공유재산을 수의계약으로 매각할 수 있는지"} {
		fmt.Println(s, "→", extractKeywords(s, 8))
	}
}
