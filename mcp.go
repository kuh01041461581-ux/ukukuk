package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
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
	initTry   time.Time // 마지막으로 인사(initialize)를 건넨 때
	initMu    sync.Mutex
	fails     int32 // 잇달아 연결하지 못한 횟수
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
	// 접속이 막히는 망에서는 한 번에 오래 기다리는 것보다 짧게 끊고 다시 거는 편이 빠르다.
	tr := http.DefaultTransport.(*http.Transport).Clone()
	tr.DialContext = (&net.Dialer{Timeout: 4 * time.Second, KeepAlive: 30 * time.Second}).DialContext
	tr.TLSHandshakeTimeout = 4 * time.Second
	tr.ResponseHeaderTimeout = 25 * time.Second
	tr.IdleConnTimeout = 90 * time.Second
	tr.MaxIdleConnsPerHost = 6
	return &MCPClient{URL: url, http: &http.Client{Timeout: 40 * time.Second, Transport: tr}, sem: make(chan struct{}, 5), cache: map[string]cached{}}
}

// retry 는 연결 단계의 실패(접속·TLS·끊김)만 빠르게 다시 시도한다.
// 잇달아 실패하면 망이 끊긴 것으로 보고, 다시 이어질 때까지는 한 번씩만 걸어 본다.
func (c *MCPClient) retry(do func() (*http.Response, error)) (*http.Response, error) {
	var last error
	begin := time.Now()
	for i := 0; i < 5; i++ {
		if i > 0 {
			if time.Since(begin) > 22*time.Second || atomic.LoadInt32(&c.fails) >= 2 {
				break
			}
			time.Sleep(time.Duration(i) * 250 * time.Millisecond)
		}
		r, err := do()
		if err == nil {
			atomic.StoreInt32(&c.fails, 0)
			return r, nil
		}
		last = err
	}
	atomic.AddInt32(&c.fails, 1)
	return nil, last
}

// Get 은 법제처 화면(법령 본문)을 받는다.
func (c *MCPClient) Get(u string) (string, error) {
	c.sem <- struct{}{}
	defer func() { <-c.sem }()
	r, err := c.retry(func() (*http.Response, error) {
		q, err := http.NewRequest("GET", u, nil)
		if err != nil {
			return nil, err
		}
		q.Header.Set("User-Agent", userAgent)
		return c.http.Do(q)
	})
	if err != nil {
		return "", &netError{"법제처에 연결하지 못했습니다."}
	}
	defer r.Body.Close()
	b, err := io.ReadAll(io.LimitReader(r.Body, 40<<20))
	if err != nil || r.StatusCode != 200 {
		return "", &netError{fmt.Sprintf("법제처 응답을 받지 못했습니다 (%d).", r.StatusCode)}
	}
	return string(b), nil
}

const userAgent = "LawFinder/5.0"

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
		resp, err := c.retry(func() (*http.Response, error) {
			hr, err := http.NewRequest("POST", c.URL, bytes.NewReader(body))
			if err != nil {
				return nil, err
			}
			hr.Header.Set("Content-Type", "application/json")
			hr.Header.Set("Accept", "application/json, text/event-stream")
			hr.Header.Set("User-Agent", userAgent)
			c.mu.Lock()
			if c.sessionID != "" {
				hr.Header.Set("Mcp-Session-Id", c.sessionID)
			}
			c.mu.Unlock()
			return c.http.Do(hr)
		})
		if err != nil {
			lastErr = err
			break // 연결은 retry 가 이미 여러 번 시도했다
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
		if resp.StatusCode == 404 {
			c.mu.Lock()
			old := c.sessionID != ""
			if old { // 세션 만료: 새로 시작
				c.sessionID, c.inited = "", false
			}
			c.mu.Unlock()
			if old {
				lastErr = fmt.Errorf("세션 만료")
				continue
			}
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
	return nil, &netError{fmt.Sprintf("법제처 서버가 응답하지 않습니다. (%v)", lastErr)}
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
	done := c.inited || time.Since(c.initTry) < time.Minute
	c.mu.Unlock()
	if done {
		return
	}
	_, err := c.post("initialize", map[string]interface{}{
		"protocolVersion": "2025-03-26",
		"capabilities":    map[string]interface{}{},
		"clientInfo":      map[string]string{"name": "LawFinder", "version": "5.0"},
	}, false)
	c.mu.Lock()
	c.inited, c.initTry = err == nil, time.Now()
	c.mu.Unlock()
	if err == nil {
		c.post("notifications/initialized", map[string]interface{}{}, true)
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
	for i := 1; i <= 2 && busy(err); i++ {
		time.Sleep(time.Duration(i) * 700 * time.Millisecond)
		s, err = c.callTool(name, args)
	}
	if busy(err) {
		err = &netError{"법제처 서버가 잠시 답하지 않아요."}
	}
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

// busy: 법제처 쪽의 일시 장애 ("자료가 없다는 뜻이 아니다. 잠시 후 다시 시도할 것")
func busy(err error) bool {
	return err != nil && !isNet(err) && (strings.Contains(err.Error(), "법제처 API 오류") || strings.Contains(err.Error(), "잠시 후 다시"))
}

// netError 는 서버에 닿지 못한 오류. '그런 법령 없음' 같은 도구 오류와 구별한다.
type netError struct{ s string }

func (e *netError) Error() string { return e.s }

func isNet(err error) bool {
	var n *netError
	return errors.As(err, &n)
}
