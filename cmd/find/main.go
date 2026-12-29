// find 는 담아 둔 법령에서 낱말이 나오는 조문을 찾아 보여준다 (사전을 만들 때 쓴다).
//
//	find [-l 법령이름일부] 낱말…
package main

import (
	"fmt"
	"os"
	"strings"

	"lawfinder/lawidx"
)

func main() {
	args, law, max := os.Args[1:], "", 14
	for len(args) > 2 && strings.HasPrefix(args[0], "-") {
		switch args[0] {
		case "-l":
			law = args[1]
		case "-n":
			fmt.Sscan(args[1], &max)
		}
		args = args[2:]
	}
	b, err := os.ReadFile("lawidx/data/laws.gz")
	if err != nil {
		panic(err)
	}
	sts, _ := lawidx.Unpack(b)
	for _, w := range args {
		k, n := lawidx.Squash(w), 0
		fmt.Println("##", w)
		for _, s := range sts {
			if law != "" && !strings.Contains(s.Name+s.Short, law) {
				continue
			}
			name := s.Short
			if name == "" {
				name = s.Name
			}
			for _, a := range s.Arts {
				for i, l := range append([]string{a.Title}, a.Lines...) {
					sq := lawidx.Squash(l)
					j := strings.Index(sq, k)
					if j < 0 {
						continue
					}
					if n++; n <= max {
						where := "제목"
						if i > 0 {
							where = "본문"
						}
						r := []rune(l)
						c := strings.Index(l, strings.Fields(w)[0])
						from := 0
						if c > 0 {
							from = len([]rune(l[:c])) - 30
						}
						from = min(len(r), max0(from))
						fmt.Printf("  %s %s(%s) [%s] …%s\n", name, a.Label(), a.Title, where, string(r[from:min(len(r), from+100)]))
					}
					break
				}
			}
			for _, t := range s.Tables {
				if strings.Contains(lawidx.Squash(t.Title), k) {
					if n++; n <= max {
						fmt.Printf("  %s %s%s [표] %s\n", name, t.Kind, t.No, t.Title)
					}
				}
			}
		}
		fmt.Println("  합계", n)
	}
}

func max0(x int) int {
	if x < 0 {
		return 0
	}
	return x
}
