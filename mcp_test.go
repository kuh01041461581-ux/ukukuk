package main

import (
	"encoding/json"
	"os"
	"strings"
	"testing"
)

// TestLive 는 실제 법제처에 물어본다: LAW_LIVE=1 go test -run TestLive
func TestLive(t *testing.T) {
	if os.Getenv("LAW_LIVE") == "" {
		t.Skip("LAW_LIVE 없음")
	}
	c := NewMCPClient("")
	res, err := c.CallTool("search_situation", map[string]interface{}{"query": cleanQuery("회사가 갑자기\n 그만두래요")})
	if err != nil {
		t.Fatal(err)
	}
	var d map[string]interface{}
	if err := json.Unmarshal([]byte(res), &d); err != nil {
		t.Fatal(err)
	}
	rs := d["결과"].([]interface{})
	t.Logf("results=%d first=%v %v sid=%q", len(rs), rs[0].(map[string]interface{})["법령명"], rs[0].(map[string]interface{})["조문"], c.sessionID)
	art, err := c.CallTool("get_article", map[string]interface{}{"mst": "276291", "ef_yd": "20260102", "no": 3, "branch": "3"})
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(art, "임차권등기명령") {
		t.Fatal("bad article")
	}
	_, err = c.CallTool("search_situation", map[string]interface{}{"query": "부당해고", "terms": "부당해고"})
	if err != nil {
		t.Fatal(err)
	}
}

func TestSSE(t *testing.T) {
	b := extractSSE([]byte("event: message\ndata: {\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{\"x\":1}}\n\n"))
	if !strings.HasPrefix(string(b), "{") {
		t.Fatal(string(b))
	}
}
