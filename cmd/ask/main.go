// 개발용: 색인만으로 질문을 찾아 본다.  go run ./cmd/ask [-f 파일] "질문" ...
package main

import (
	"fmt"
	"os"
	"strings"
	"time"

	"lawfinder/lawidx"
)

func main() {
	b, err := os.ReadFile("lawidx/data/laws.gz")
	if err != nil {
		panic(err)
	}
	sts, err := lawidx.Unpack(b)
	if err != nil {
		panic(err)
	}
	ix := lawidx.Build(sts)
	qs, brief := os.Args[1:], false
	if len(qs) > 1 && qs[0] == "-f" {
		f, _ := os.ReadFile(qs[1])
		qs, brief = strings.Split(strings.TrimSpace(string(f)), "\n"), true
	}
	for _, text := range qs {
		text = strings.ReplaceAll(text, "\\n", "\n")
		s := time.Now()
		q := ix.Analyze(text)
		gs := ix.Search(&q, lawidx.Options{})
		if brief {
			fmt.Println("#", strings.ReplaceAll(text, "\n", " / "))
			fmt.Print("   ", ix.Brief(&q, gs, 4))
			continue
		}
		fmt.Printf("\n## %s (%.0fms) 의도 %b\n", text, time.Since(s).Seconds()*1000, q.Intent)
		fmt.Println(ix.Explain(&q, gs, 5))
		for _, c := range ix.Checks(&q, 14) {
			fmt.Printf("   ▷ [%s] %s %s — %s\n", c.On+map[bool]string{true: " / " + c.If}[c.If != ""], ix.ShortOf(c.Doc.Stat), c.Doc.Label(), c.Why)
		}
	}
}
