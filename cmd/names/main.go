package main

import (
	"fmt"
	"os"
	"strings"

	"lawfinder/lawidx"
)

func main() {
	b, _ := os.ReadFile("lawidx/data/laws.gz")
	sts, _ := lawidx.Unpack(b)
	ix := lawidx.Build(sts)
	g, _ := os.ReadFile("lawidx/data/names.gz")
	n := lawidx.LoadNames(g)
	f, _ := os.ReadFile(os.Args[1])
	for _, q := range strings.Split(strings.TrimSpace(string(f)), "\n") {
		if o := n.Outside(ix, strings.ReplaceAll(q, "\\n", "\n")); len(o) > 0 || len(os.Args) > 2 {
			fmt.Println(q, "→", strings.Join(o, " | "))
		}
	}
}
