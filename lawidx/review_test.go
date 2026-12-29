package lawidx

import (
	"os"
	"strings"
	"testing"
)

// 검토 목록에 적은 줄은 모두 지금 조문에서 확인말을 찾을 수 있어야 한다.
func TestReviewRows(t *testing.T) {
	ix := load(t)
	n := 0
	for i := range things {
		for _, l := range append(append([]string{}, things[i].rows...), heightZone) {
			n++
			d, why, _ := ix.parseRow(l)
			if d == nil {
				t.Error("조문이나 확인말이 없음:", things[i].name, "|", l)
				continue
			}
			if why == "" {
				t.Error("볼 것이 비었음:", l)
			}
			if os.Getenv("SHOW") != "" {
				s := ""
				if d.Art != nil {
					k := Squash(strings.Split(l, "|")[3])
					for _, x := range d.Art.Lines {
						if strings.Contains(Squash(x), k) {
							s = x
							break
						}
					}
				}
				r := []rune(s)
				t.Logf("[%s] %s %s(%s) — %s\n        %s", things[i].name, ix.ShortOf(d.Stat), d.Label(), d.TitleText(), why, string(r[:min(len(r), 260)]))
			}
		}
	}
	t.Log("줄", n)
}
