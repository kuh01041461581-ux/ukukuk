package lawidx

import "testing"

func TestFormNo(t *testing.T) {
	for in, w := range map[string]string{"제3호서식": "3", "제3호의2서식": "3의2", "제35호서식": "35", "제23호의7서식": "23의7", "제1호의3서식": "1의3"} {
		m := reForm.FindStringSubmatch(in)
		if m == nil || m[1]+replaceHo(m[2]) != w {
			t.Error(in, m)
		}
	}
	d := Doc{Tab: &Table{Kind: "서식", No: "3의2"}}
	if d.Label() != "별지 제3호의2서식" {
		t.Error(d.Label())
	}
	d.Tab.No = "35"
	if d.Label() != "별지 제35호서식" {
		t.Error(d.Label())
	}
}
