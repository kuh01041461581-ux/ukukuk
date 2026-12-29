package lawidx

import (
	"strings"
	"testing"
)

func TestAreaOf(t *testing.T) {
	for in, want := range map[string]float64{
		"부지면적: 1,250㎡ (지목: 전)": 1250, "면적 3만㎡ 이상": 0, "사업면적 4.5ha": 45000, "3만 5천": 0,
		"건축면적 100㎡, 부지면적 40,000제곱미터": 40000, "약 300평 규모": 991.74, "5만㎡ 규모 단지": 50000, "평가 3평가": 0, "면적 없음": 0,
		"부지 3,000 m2": 3000, "2026. 12. 29.": 0, "사업면적 2.5만㎡": 25000,
	} {
		if g := areaOf(in); g < want-0.01 || g > want+0.01 {
			t.Errorf("%q: %v, 바라는 값 %v", in, g, want)
		}
	}
}

// 지목란에 적힌 땅과 면적이 검토할 법령에 드러나는지
func TestLot(t *testing.T) {
	ix := load(t)
	for _, c := range []struct{ in, want, not string }{
		{"고도 보존육성지구 태양광 설치 검토. 부지면적: 1,250㎡ (지목: 전)", "농지법 제36조[]", "농지라면"},
		{"고도지구 태양광 설치 검토, 금마면 동고도리 12-3(답)", "농지법 제36조[]", "산지라면"},
		{"고도지구 태양광 설치 검토, 지목 임야", "산지관리법 제15조의2[]", "농지라면"},
		{"고도지구 태양광 설치 검토, 지목 전체 변경", "농지법 제36조[농지라면]", ""},
		{"고도지구 태양광 설치 검토, 부지면적 1,250㎡", "국가유산영향진단법 시행령 제5조[3만㎡ 미만이어도]", "사업 면적이 3만㎡ 이상이면"},
		{"고도지구 태양광 설치 검토, 부지면적 45,000㎡", "국가유산영향진단법 시행령 제5조[사업 면적이 3만㎡ 이상이면]", "3만㎡ 미만"},
	} {
		q := ix.Analyze(c.in)
		var b strings.Builder
		for _, k := range ix.Checks(&q, 14) {
			b.WriteString(ix.ShortOf(k.Doc.Stat) + " " + k.Doc.Label() + "[" + k.If + "]\n")
		}
		if got := b.String(); !strings.Contains(got, c.want) || c.not != "" && strings.Contains(got, c.not) {
			t.Errorf("%s\n바라는 것 %q, 없어야 할 것 %q\n%s", c.in, c.want, c.not, got)
		}
	}
}
