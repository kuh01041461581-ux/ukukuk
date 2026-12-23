package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

// 법제처 공식 MCP 서버 (Streamable HTTP, 인증 없음)
const defaultMCPURL = "https://www.law.go.kr/lawmcp"

type MCPClient struct {
	URL       string
	http      *http.Client
	nextID    int64
	mu        sync.Mutex
	sessionID string
	inited    bool
	initMu    sync.Mutex
	sem       chan struct{}
	cacheMu   sync.Mutex
	cache     map[string]cached
}

type cached struct {
	s  string
	at time.Time
}

func NewMCPClient(url string) *MCPClient {
	if url == "" {
		url = defaultMCPURL
	}
	tr := http.DefaultTransport.(*http.Transport).Clone()
	tr.MaxIdleConnsPerHost = 6
	return &MCPClient{URL: url, http: &http.Client{Timeout: 25 * time.Second, Transport: tr}, sem: make(chan struct{}, 5), cache: map[string]cached{}}
}

type rpcReq struct {
	JSONRPC string      `json:"jsonrpc"`
	ID      *int64      `json:"id,omitempty"`
	Method  string      `json:"method"`
	Params  interface{} `json:"params,omitempty"`
}

type rpcResp struct {
	ID     json.RawMessage `json:"id"`
	Result json.RawMessage `json:"result"`
	Error  *struct {
		Code    int    `json:"code"`
		Message string `json:"message"`
	} `json:"error"`
}

func (c *MCPClient) post(method string, params interface{}, notify bool) (json.RawMessage, error) {
	req := rpcReq{JSONRPC: "2.0", Method: method, Params: params}
	if !notify {
		id := atomic.AddInt64(&c.nextID, 1)
		req.ID = &id
	}
	body, _ := json.Marshal(req)

	var lastErr error
	for attempt := 0; attempt < 2; attempt++ {
		if attempt > 0 {
			time.Sleep(time.Duration(attempt) * 800 * time.Millisecond)
		}
		hr, _ := http.NewRequest("POST", c.URL, bytes.NewReader(body))
		hr.Header.Set("Content-Type", "application/json")
		hr.Header.Set("Accept", "application/json, text/event-stream")
		hr.Header.Set("User-Agent", "LawFinder/1.0")
		c.mu.Lock()
		if c.sessionID != "" {
			hr.Header.Set("Mcp-Session-Id", c.sessionID)
		}
		c.mu.Unlock()

		resp, err := c.http.Do(hr)
		if err != nil {
			lastErr = err
			continue
		}
		if sid := resp.Header.Get("Mcp-Session-Id"); sid != "" {
			c.mu.Lock()
			c.sessionID = sid
			c.mu.Unlock()
		}
		raw, err := io.ReadAll(resp.Body)
		resp.Body.Close()
		if err != nil {
			lastErr = err
			continue
		}
		if notify {
			return nil, nil
		}
		if resp.StatusCode == 404 && c.sessionID != "" {
			// 세션 만료: 새로 시작
			c.mu.Lock()
			c.sessionID = ""
			c.inited = false
			c.mu.Unlock()
			lastErr = fmt.Errorf("세션 만료")
			continue
		}
		if resp.StatusCode >= 500 || resp.StatusCode == 429 {
			lastErr = fmt.Errorf("서버 응답 %d", resp.StatusCode)
			continue
		}
		if resp.StatusCode >= 400 {
			return nil, fmt.Errorf("서버 응답 %d: %s", resp.StatusCode, truncate(string(raw), 300))
		}

		payload := raw
		if strings.Contains(resp.Header.Get("Content-Type"), "text/event-stream") {
			payload = extractSSE(raw)
		}
		var r rpcResp
		if err := json.Unmarshal(payload, &r); err != nil {
			return nil, fmt.Errorf("응답 해석 실패: %v", err)
		}
		if r.Error != nil {
			return nil, fmt.Errorf("MCP 오류 %d: %s", r.Error.Code, r.Error.Message)
		}
		return r.Result, nil
	}
	return nil, &netError{fmt.Sprintf("법제처 서버가 응답하지 않습니다. 잠시 뒤 다시 검색해 주세요. (%v)", lastErr)}
}

// SSE 응답에서 JSON-RPC 응답(result/error 포함)을 골라낸다.
func extractSSE(raw []byte) []byte {
	sc := bufio.NewScanner(bytes.NewReader(raw))
	sc.Buffer(make([]byte, 1024*1024), 32*1024*1024)
	var data strings.Builder
	var last []byte
	flush := func() {
		if data.Len() > 0 {
			s := data.String()
			if strings.Contains(s, "\"result\"") || strings.Contains(s, "\"error\"") {
				last = []byte(s)
			}
			data.Reset()
		}
	}
	for sc.Scan() {
		line := sc.Text()
		if strings.HasPrefix(line, "data:") {
			if data.Len() > 0 {
				data.WriteByte('\n')
			}
			data.WriteString(strings.TrimSpace(strings.TrimPrefix(line, "data:")))
		} else if line == "" {
			flush()
		}
	}
	flush()
	if last == nil {
		return raw
	}
	return last
}

func (c *MCPClient) ensureInit() {
	c.initMu.Lock()
	defer c.initMu.Unlock()
	c.mu.Lock()
	done := c.inited
	c.mu.Unlock()
	if done {
		return
	}
	_, err := c.post("initialize", map[string]interface{}{
		"protocolVersion": "2025-03-26",
		"capabilities":    map[string]interface{}{},
		"clientInfo":      map[string]string{"name": "LawFinder", "version": "1.0"},
	}, false)
	if err == nil {
		c.post("notifications/initialized", map[string]interface{}{}, true)
		c.mu.Lock()
		c.inited = true
		c.mu.Unlock()
	}
	// 초기화 실패해도 서버가 무상태로 동작하므로 tools/call은 그대로 시도한다.
}

// CallTool 은 MCP 도구를 호출하고 첫 번째 text 콘텐츠를 돌려준다.
// 같은 요청은 30분 동안 다시 묻지 않고, 동시에 5건까지만 보낸다.
func (c *MCPClient) CallTool(name string, args map[string]interface{}) (string, error) {
	kb, _ := json.Marshal(args)
	key := name + string(kb)
	c.cacheMu.Lock()
	e, ok := c.cache[key]
	c.cacheMu.Unlock()
	if ok && time.Since(e.at) < 30*time.Minute {
		return e.s, nil
	}
	c.sem <- struct{}{}
	defer func() { <-c.sem }()
	s, err := c.callTool(name, args)
	if err == nil {
		c.cacheMu.Lock()
		if len(c.cache) > 1500 {
			c.cache = map[string]cached{}
		}
		c.cache[key] = cached{s, time.Now()}
		c.cacheMu.Unlock()
	}
	return s, err
}

func (c *MCPClient) callTool(name string, args map[string]interface{}) (string, error) {
	c.ensureInit()
	res, err := c.post("tools/call", map[string]interface{}{"name": name, "arguments": args}, false)
	if err != nil {
		return "", err
	}
	var tr struct {
		Content []struct {
			Type string `json:"type"`
			Text string `json:"text"`
		} `json:"content"`
		IsError bool `json:"isError"`
	}
	if err := json.Unmarshal(res, &tr); err != nil {
		return "", fmt.Errorf("도구 응답 해석 실패: %v", err)
	}
	var sb strings.Builder
	for _, ct := range tr.Content {
		if ct.Type == "text" {
			sb.WriteString(ct.Text)
		}
	}
	if tr.IsError {
		return "", errors.New(truncate(sb.String(), 500))
	}
	return sb.String(), nil
}

// netError 는 서버에 닿지 못한 오류. '그런 법령 없음' 같은 도구 오류와 구별한다.
type netError struct{ s string }

func (e *netError) Error() string { return e.s }

func isNet(err error) bool {
	var n *netError
	return errors.As(err, &n)
}
