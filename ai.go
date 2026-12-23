package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"
	"time"
)

const defaultModel = "claude-sonnet-5-6"

// 선택 기능: Claude API 키가 있으면 법제처 MCP 검색 결과만 근거로 답변을 정리한다.
func askClaude(apiKey, model, user string) (string, error) {
	if model == "" {
		model = defaultModel
	}
	system := "당신은 한국 법령 검토를 돕는 도우미입니다. 사용자가 붙인 법제처 조문만 근거로 답하고, 없는 법령·조문·판례를 지어내지 않습니다. 한국어로 간결하게 쓰고, 마지막 줄에 '※ 법률 자문이 아닌 참고용 안내입니다.'를 붙입니다."
	body, _ := json.Marshal(map[string]interface{}{
		"model":      model,
		"max_tokens": 4000,
		"system":     system,
		"messages":   []map[string]string{{"role": "user", "content": user}},
	})
	req, _ := http.NewRequest("POST", "https://api.anthropic.com/v1/messages", bytes.NewReader(body))
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-api-key", apiKey)
	req.Header.Set("anthropic-version", "2023-06-01")
	cl := &http.Client{Timeout: 90 * time.Second}
	resp, err := cl.Do(req)
	if err != nil {
		return "", fmt.Errorf("Claude API 연결 실패: %v", err)
	}
	defer resp.Body.Close()
	raw, _ := io.ReadAll(resp.Body)
	var out struct {
		Content []struct {
			Type string `json:"type"`
			Text string `json:"text"`
		} `json:"content"`
		Error *struct {
			Message string `json:"message"`
		} `json:"error"`
	}
	json.Unmarshal(raw, &out)
	if resp.StatusCode != 200 {
		msg := truncate(string(raw), 300)
		if out.Error != nil {
			msg = out.Error.Message
		}
		return "", fmt.Errorf("Claude API 오류(%d): %s", resp.StatusCode, msg)
	}
	var sb strings.Builder
	for _, c := range out.Content {
		if c.Type == "text" {
			sb.WriteString(c.Text)
		}
	}
	return sb.String(), nil
}
