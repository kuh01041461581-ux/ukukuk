// 개발용: 색인에 든 조문을 줄 번호와 함께 본다.  go run ./cmd/art "건축법 79" ...
package main

import (
	"fmt"
	"os"
	"strconv"
	"strings"

	"lawfinder/lawidx"
)

func main() {
	b, _ := os.ReadFile("lawidx/data/laws.gz")
	sts, _ := lawidx.Unpack(b)
	ix := lawidx.Build(sts)
	for _, x := range os.Args[1:] {
		f := strings.Fields(x)
		no, br := f[len(f)-1], "0"
		if a, c, ok := strings.Cut(no, "의"); ok {
			no, br = a, c
		}
		n, _ := strconv.Atoi(no)
		m, _ := strconv.Atoi(br)
		_, i := ix.Statute(strings.Join(f[:len(f)-1], " "))
		d := ix.Article(i, n, m)
		if d == nil {
			fmt.Println("없음", x)
			continue
		}
		fmt.Printf("== %s %s(%s) 부모 %d 하위 %d 벌칙 %v\n", ix.StatOf(d).Name, d.Label(), d.Title, len(d.Parents), len(d.Kids), d.Pens)
		for k, l := range d.Art.Lines {
			fmt.Printf("%3d %s\n", k, l)
		}
	}
}
