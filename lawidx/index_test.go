package lawidx

import (
	"fmt"
	"os"
	"testing"
	"time"
)

func load(t testing.TB) *Index {
	b, err := os.ReadFile("data/laws.gz")
	if err != nil {
		t.Skip(err)
	}
	s := time.Now()
	sts, err := Unpack(b)
	if err != nil {
		t.Fatal(err)
	}
	m := time.Now()
	ix := Build(sts)
	fmt.Println("풀기", m.Sub(s), "엮기", time.Since(m), "문서", len(ix.Docs), "낱말", len(ix.vocab))
	return ix
}

func TestLinks(t *testing.T) {
	ix := load(t)
	show := func(law string, no, br int) {
		_, si := ix.Statute(law)
		d := ix.Article(si, no, br)
		if d == nil {
			t.Error("없음", law, no, br)
			return
		}
		fmt.Println("\n#", law, d.Label(), d.TitleText())
		for _, k := range d.Kids {
			x := &ix.Docs[k]
			fmt.Println("   하위", ix.Stats[x.Stat].Name, x.Label(), x.TitleText())
		}
		for _, p := range d.Pens {
			x := &ix.Docs[p.Doc]
			fmt.Printf("   벌칙 %s %s | %.80s\n", x.Label(), x.TitleText(), x.Art.Lines[p.Line])
		}
		for _, p := range d.Parents {
			x := &ix.Docs[p]
			fmt.Println("   근거", ix.Stats[x.Stat].Name, x.Label(), x.TitleText())
		}
	}
	show("문화유산법", 35, 0)
	show("자연유산법", 17, 0)
	show("도로법", 61, 0)
	show("지방보조금법", 13, 0)
	show("공무원 여비 규정", 16, 0)
	show("문화유산법 시행령", 21, 2)
	show("국가유산영향진단법", 9, 0)
}

func TestNicks(t *testing.T) {
	ix := load(t)
	for _, l := range ix.nickname() {
		t.Error("설명을 붙일 수 없음:", l)
	}
}
