package main

import (
	"strconv"

	"lawfinder/lawidx"
)

// 글에 조문이 적혀 있으면 ("문화유산법 제35조제1항에 따른 허가를 받지 않고 …") 질문은 그 조문을 두고 하는 말이다.
// 그 조문의 벌칙·하위 규정을 앞세우고, 요점도 그 조문에서 뽑는다.

func citedGroups(ix *lawidx.Index, q *lawidx.Query, cites []Citation) []*lawidx.Group {
	var out []*lawidx.Group
	for _, c := range cites {
		_, i := ix.Statute(c.Law)
		if i < 0 {
			continue
		}
		br, _ := strconv.Atoi(c.Branch)
		d := ix.Article(i, c.No, br)
		if d == nil {
			continue
		}
		out = append(out, &lawidx.Group{Hub: &lawidx.Hit{Doc: d, Unit: citedUnit(q, d, c.Para)}})
	}
	return out
}

// citedUnit: 몇 항이라고 적었으면 그 항, 아니면 질문에 가장 가까운 항
func citedUnit(q *lawidx.Query, d *lawidx.Doc, para int) int {
	if para > 0 {
		for i := range d.Art.Lines {
			if paraNo(d.Art.Lines, i) == para {
				return i
			}
		}
	}
	return q.Best(d.Art.Lines)
}

// besideCited 는 글에 적힌 조문을 결과에서 빼고, 어긴 이야기면 그 조문의 벌칙을 맨 앞에 세운다.
func besideCited(ix *lawidx.Index, q *lawidx.Query, gs, ctx []*lawidx.Group) []*lawidx.Group {
	shown := map[int]bool{}
	for _, c := range ctx {
		shown[c.Hub.Doc.ID] = true
	}
	var out []*lawidx.Group
	top := 0.5
	if len(gs) > 0 {
		top = max(top, gs[0].Score)
	}
	if q.Intent&(lawidx.Penalty|lawidx.Breach) != 0 {
		for _, c := range ctx {
			if d, ln := penaltyOf(ix, q, c.Hub.Doc, c.Hub.Unit); d != nil && !shown[d.ID] {
				shown[d.ID] = true
				out = append(out, &lawidx.Group{Hub: &lawidx.Hit{Doc: d, Unit: ln, Why: "벌칙", Score: top, Cover: 1}, Score: top})
			}
		}
	}
	for _, g := range gs {
		if !shown[g.Hub.Doc.ID] {
			out = append(out, g)
			continue
		}
		if g.Open(1) > 0 && !shown[g.Kids[0].Doc.ID] { // 적힌 조문의 하위 규정이 답에 가까우면 그것을 보인다
			out = append(out, &lawidx.Group{Hub: g.Kids[0], Score: g.Score})
		}
	}
	return out
}

// briefCited 는 적힌 조문마다 본줄기를 한 구절씩 옮긴다. 하나뿐이면 보통 요점과 같은 모양이다.
func briefCited(ix *lawidx.Index, q *lawidx.Query, ctx, gs []*lawidx.Group) []BriefRow {
	if len(ctx) == 1 {
		return brief(ix, q, append(append([]*lawidx.Group{}, ctx...), gs...))
	}
	out := []BriefRow{}
	pen := false
	for i, c := range ctx {
		if i == 4 {
			break
		}
		for _, r := range brief(ix, q, []*lawidx.Group{c}) {
			switch r.Label {
			case "해야 할 일", "금지", "할 수 있는 일", "내용":
				r.Label = c.Hub.Doc.Label()
				out = append(out, r)
			case "어기면":
				if !pen {
					pen = true
					out = append(out, r)
				}
			}
		}
	}
	return out
}
