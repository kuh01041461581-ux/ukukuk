// buildindex 는 내려받은 법령 본문 화면(html/<일련번호>.html)과 목록(family.json)으로 색인 파일을 만든다.
package main

import (
	"encoding/json"
	"fmt"
	"os"

	"lawfinder/lawidx"
)

type fam struct{ Base, Name, Short, Type, Min, Mst, Ef string }

func main() {
	dir, out := os.Args[1], os.Args[2]
	b, err := os.ReadFile(dir + "/family.json")
	if err != nil {
		panic(err)
	}
	var fs []fam
	json.Unmarshal(b, &fs)
	var sts []lawidx.Statute
	arts, tabs := 0, 0
	for _, f := range fs {
		h, err := os.ReadFile(dir + "/html2/" + f.Mst + ".html")
		if err != nil {
			fmt.Println("없음", f.Name)
			continue
		}
		s, err := lawidx.Parse(string(h))
		if err != nil {
			fmt.Println("실패", f.Name, err)
			continue
		}
		if s.Name != f.Name {
			fmt.Println("이름 다름", s.Name, f.Name)
		}
		s.Base, s.Name, s.Short, s.Type, s.Ministry, s.MST, s.Ef = f.Base, f.Name, f.Short, f.Type, f.Min, f.Mst, f.Ef
		arts += len(s.Arts)
		tabs += len(s.Tables)
		sts = append(sts, s)
	}
	p, err := lawidx.Pack(sts)
	if err != nil {
		panic(err)
	}
	os.MkdirAll(out[:len(out)-len("/laws.gz")], 0o755)
	if err := os.WriteFile(out, p, 0o644); err != nil {
		panic(err)
	}
	fmt.Println("법령", len(sts), "조문", arts, "별표·서식", tabs, "크기", len(p))
}
