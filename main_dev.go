//go:build !windows

package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"reflect"
	"strings"
	"sync"
)

// 개발용: 윈도우가 아닌 곳에서 같은 화면과 같은 함수를 브라우저로 돌려 본다.
//   LAW_MCP=주소 go run . 127.0.0.1:9200 [설정폴더]

type devShell struct {
	mu   sync.Mutex
	outs map[chan string]bool
	log  []obj // 열기·복사처럼 밖으로 나가는 일
}

func (d *devShell) Eval(code string) {
	d.mu.Lock()
	defer d.mu.Unlock()
	for c := range d.outs {
		c <- code
	}
}
func (d *devShell) note(k string, v ...interface{}) {
	d.mu.Lock()
	d.log = append(d.log, obj{"do": k, "v": v})
	d.mu.Unlock()
}
func (d *devShell) Front(bool)      { d.note("front") }
func (d *devShell) Topmost(on bool) { d.note("topmost", on) }
func (d *devShell) Open(u string)   { d.note("open", u) }
func (d *devShell) Copy(t, h string) error {
	d.note("copy", t, h)
	return nil
}

func main() {
	addr, dir := "127.0.0.1:9200", ""
	if len(os.Args) > 1 {
		addr = os.Args[1]
	}
	if len(os.Args) > 2 {
		dir = os.Args[2]
	} else {
		dir, _ = os.MkdirTemp("", "lawfinder")
	}
	a := newApp(dir, os.Getenv("LAW_MCP"))
	a.hotkey = "Ctrl + Alt + L"
	d := &devShell{outs: map[chan string]bool{}}
	a.sh = d
	a.started()
	fs := a.bindings()
	var shim strings.Builder
	shim.WriteString("<script>const _call=async(n,a)=>{const r=await fetch('/call/'+n,{method:'POST',body:JSON.stringify(a)});const j=await r.json();if(j.error)throw j.error;return j.value};new EventSource('/events').onmessage=e=>(0,eval)(JSON.parse(e.data));")
	for n := range fs {
		fmt.Fprintf(&shim, "window.%s=(...a)=>_call('%s',a);", n, n)
	}
	shim.WriteString("</script>")
	http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		b, err := os.ReadFile("ui.html")
		if err != nil {
			b = []byte(uiHTML)
		}
		w.Write([]byte(strings.Replace(string(b), "<head>", "<head>"+shim.String(), 1)))
	})
	http.HandleFunc("/events", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		c := make(chan string, 1000)
		d.mu.Lock()
		d.outs[c] = true
		d.mu.Unlock()
		defer func() { d.mu.Lock(); delete(d.outs, c); d.mu.Unlock() }()
		w.(http.Flusher).Flush()
		for {
			select {
			case s := <-c:
				j, _ := json.Marshal(s)
				fmt.Fprintf(w, "data: %s\n\n", j)
				w.(http.Flusher).Flush()
			case <-r.Context().Done():
				return
			}
		}
	})
	http.HandleFunc("/log", func(w http.ResponseWriter, r *http.Request) {
		d.mu.Lock()
		defer d.mu.Unlock()
		json.NewEncoder(w).Encode(d.log)
	})
	http.HandleFunc("/capture", func(w http.ResponseWriter, r *http.Request) { // 긁어서 찾기 흉내
		a.runSearch(Input{Raw: r.FormValue("t")}, true)
	})
	http.HandleFunc("/call/", func(w http.ResponseWriter, r *http.Request) {
		f := reflect.ValueOf(fs[strings.TrimPrefix(r.URL.Path, "/call/")])
		var raw []json.RawMessage
		json.NewDecoder(r.Body).Decode(&raw)
		if len(raw) != f.Type().NumIn() { // 진짜 창(go-webview2)도 인자 수가 다르면 부르지 않는다
			json.NewEncoder(w).Encode(obj{"error": "인자 수가 다릅니다: " + r.URL.Path})
			return
		}
		in := make([]reflect.Value, f.Type().NumIn())
		for i := range in {
			p := reflect.New(f.Type().In(i))
			if i < len(raw) {
				if err := json.Unmarshal(raw[i], p.Interface()); err != nil {
					json.NewEncoder(w).Encode(obj{"error": err.Error()})
					return
				}
			}
			in[i] = p.Elem()
		}
		res := obj{"value": nil}
		for _, o := range f.Call(in) {
			if e, ok := o.Interface().(error); ok && e != nil {
				res["error"] = e.Error()
			} else if o.Type().Name() != "error" {
				res["value"] = o.Interface()
			}
		}
		json.NewEncoder(w).Encode(res)
	})
	fmt.Println("http://"+addr, dir)
	fmt.Println(http.ListenAndServe(addr, nil))
}
