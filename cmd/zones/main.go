// 개발용: 제목이 정규식에 맞는 조문을 늘어놓는다.  go run ./cmd/zones '행위.{0,3}제한'
package main

import (
	"fmt"
	"os"
	"regexp"

	"lawfinder/lawidx"
)

func main() {
	b, _ := os.ReadFile("lawidx/data/laws.gz")
	sts, _ := lawidx.Unpack(b)
	re := regexp.MustCompile(os.Args[1])
	for _, s := range sts {
		n := s.Short
		if n == "" {
			n = s.Name
		}
		for _, a := range s.Arts {
			if re.MatchString(a.Title) {
				l := ""
				if len(a.Lines) > 0 {
					l = a.Lines[0]
				}
				r := []rune(l)
				fmt.Printf("%s|%s|%s|%s\n", n, a.Label(), a.Title, string(r[:min(len(r), 90)]))
			}
		}
	}
}
