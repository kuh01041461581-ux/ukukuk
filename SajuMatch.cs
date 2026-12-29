using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;

// ── 궁합: 저장한 두 사람의 사주를 견주어요. 관계(연인·부부 / 가족 / 친구 / 동료)마다 크게 보는 자리와 글이 달라요 ─────────────────
internal sealed partial class FortuneForm
{
	private sealed class Mt { public int S1, S2, S3, S4, S5 = -1, S6, Score, Lv, Q2, Q3, K1, Kin, Fe; public string N1, N2, N3, N4, N5; public List<string> Cross; }
	private readonly Dictionary<string, Mt> mc = new Dictionary<string, Mt>();
	// 관계별 비중: 성향(일간) · 중심 자리 · 띠 · 필요한 기운 · 네 기둥. 중심 자리는 연인·부부면 배우자궁(일지), 나머지는 부모·형제와 사회생활을 보는 월지예요
	private static readonly double[][] MW = { null, new[] { .26, .26, .11, .22, .15 }, new[] { .24, .20, .16, .22, .18 }, new[] { .28, .16, .16, .20, .20 }, new[] { .24, .20, .08, .26, .22 } };
	private static readonly string[] SeatNm = { "", "배우자궁(일지)", "부모·형제 자리", "사회생활 자리", "사회생활 자리" }, SeatWhy = { "", "배우자궁(일지)을 가장 크게 봤어요", "부모·형제 자리(월지)를 함께 봤어요", "사회생활 자리(월지)를 함께 봤어요", "사회생활 자리(월지)를 함께 봤어요" };
	private static readonly string[] MLvNm = { "서로 맞춰 가는 궁합", "노력이 필요한 궁합", "무난한 궁합", "좋은 궁합", "아주 좋은 궁합" }, MTop = { "", "천생연분!", "둘도 없는 가족!", "평생 갈 친구!", "환상의 짝꿍!" };
	private static readonly string[] Seat1 = { "일지(배우자궁) 관계는 무난해요", "일지가 육합 · 마음이 잘 통하고 정이 깊어요", "일지가 충 · 의견 충돌이 잦으니 대화로 풀어요", "일지가 해 · 작은 오해를 조심해요", "일지가 삼합 · 함께하면 힘이 커져요", "일지가 같아요 · 닮은 점이 많아요", "일지가 원진 · 까닭 없이 서운할 때가 있어요" };
	private static readonly string[] Seat2 = { "월지(태어난 달) 관계는 무난해요", "월지가 육합 · 지내는 박자가 잘 맞아요", "월지가 충 · 익숙한 방식이 서로 반대예요", "월지가 해 · 좋은 뜻도 간섭처럼 보일 수 있어요", "월지가 삼합 · 함께 움직이면 힘이 커져요", "월지가 같아요 · 일하고 쉬는 박자가 닮았어요", "월지가 원진 · 까닭 없이 서운할 때가 있어요" };
	private static readonly string[] DdiTx = { "무난한 띠궁합", "찰떡 띠궁합", "정반대 띠 · 다름을 인정해요", "오해가 생기기 쉬운 띠", "잘 맞는 띠궁합", "같은 띠 · 통하는 게 많아요", "원진 띠 · 말 한마디를 아껴요" };

	private Mt MatchOf(Man X, Man Y, int kin)
	{
		string key = X.Name + "/" + X.Kin + "/" + X.Raw + "/" + Y.Name + "/" + Y.Kin + "/" + Y.Raw + "/" + kin; Mt R; if (mc.TryGetValue(key, out R)) return R; if (mc.Count > 200) mc.Clear();
		R = new Mt { Kin = kin }; Saju.Pil A = X.P, B = Y.P; int a = A.D % 10, b = B.D % 10, ea = Saju.SE(a), eb = Saju.SE(b), yA = A.Y % 12, yB = B.Y % 12; bool love = kin == 1;
		// 1 일간(성향)
		int r1 = Saju.Rel(ea, eb), dd = ((a - b) % 10 + 10) % 10;
		if (Math.Abs(a - b) == 5) { R.S1 = 95; R.K1 = 0; R.N1 = love ? "일간끼리 합 · 서로 끌리는 천생연분 기운이에요" : "일간끼리 합 · 처음부터 말이 잘 통하는 기운이에요"; }
		else if (r1 == 4) { R.S1 = 85; R.K1 = 1; R.N1 = "{B가} {A를} 도와주는(생해 주는) 관계예요"; }
		else if (r1 == 1) { R.S1 = 82; R.K1 = 2; R.N1 = "{A가} {B에게} 베푸는 관계예요"; }
		else if (r1 == 0) { R.S1 = 72; R.K1 = 3; R.N1 = "비슷한 기운이라 편하지만 고집 대결도 있어요"; }
		else if (r1 == 2) { R.S1 = 58; R.K1 = 4; R.N1 = "{A가} {B를} 이끄는 관계예요 · 밀어붙이지 않기"; }
		else { R.S1 = 55; R.K1 = 5; R.N1 = "{B가} {A를} 이끄는 관계예요 · 긴장감이 있어요"; }
		if (dd == 4 || dd == 6) { R.S1 -= 10; R.K1 = 6; R.N1 = "일간이 충 · 성향 차이가 커서 서로 배려가 필요해요"; } R.N1 = Nm(R.N1, X, Y);
		// 2 중심 자리
		int sa = (love ? A.D : A.M) % 12, sb = (love ? B.D : B.M) % 12; R.Q2 = Saju.BRel(sa, sb); if ((R.Q2 == 0 || R.Q2 == 4) && Saju.Wonjin(sa, sb)) R.Q2 = 6; R.S2 = new[] { 65, 95, 35, 45, 85, 70, 48 }[R.Q2]; R.N2 = (love ? Seat1 : Seat2)[R.Q2];
		// 3 띠(연지)
		R.Q3 = Saju.BRel(yA, yB); if ((R.Q3 == 0 || R.Q3 == 4) && Saju.Wonjin(yA, yB)) R.Q3 = 6; R.S3 = new[] { 65, 90, 40, 50, 82, 72, 48 }[R.Q3]; R.N3 = Saju.AnA[yA] + "띠 × " + Saju.AnA[yB] + "띠 · " + DdiTx[R.Q3];
		// 4 필요한 기운: 상대의 사주에 내 용신이 얼마나 있는지, 나는 상대에게 얼마나 채워 주는지
		Saju.An aA = Saju.Look(A), aB = Saju.Look(B); double gA = aB.E[aA.Yong] - 20, gB = aA.E[aB.Yong] - 20, load = Math.Max(0, aB.E[aA.Gi] - 28) + Math.Max(0, aA.E[aB.Gi] - 28); R.Fe = gA >= gB ? (gA > 3 ? aA.Yong : -1) : (gB > 3 ? aB.Yong : -1);
		R.S4 = Math.Max(35, Math.Min(97, (int)Math.Round(66 + gA * 0.95 + gB * 0.95 - load * 0.55)));
		R.N4 = Nm(gA > 3 && gB > 3 ? "서로에게 필요한 기운을 나눠 줘요 ({A는} " + Saju.EN[aA.Yong] + ", {B는} " + Saju.EN[aB.Yong] + ")" : (gA > 3 ? "{B가} {A에게} 꼭 필요한 " + Saju.EN[aA.Yong] + " 기운을 채워 줘요" : (gB > 3 ? "{A가} {B에게} 필요한 " + Saju.EN[aB.Yong] + " 기운을 채워 줘요" : "서로에게 필요한 기운은 각자 채워야 해요")), X, Y);
		// 5 네 기둥끼리의 합·충 · 6 MBTI
		R.Cross = new List<string>(); R.S6 = Cross(A, B, X.Kin == 0 ? "내" : X.Name, Y.Kin == 0 ? "내" : Y.Name, R.Cross); string ma = X.Mb, mb = Y.Mb;
		if (ma != "" && mb != "") { int ns = ma[1] == mb[1] ? 1 : 0, tf = ma[2] == mb[2] ? 1 : 0, jp = ma[3] == mb[3] ? 1 : 0, ei = ma[0] != mb[0] ? 1 : 0; R.S5 = 55 + ns * 15 + tf * 10 + jp * 8 + ei * 7; R.N5 = (ns == 1 ? "생각 방식이 닮았고" : "생각 방식이 달라 신선하고") + (tf == 1 ? " 감정 코드가 같아요" : " 표현 방식은 맞춰 가요"); }
		double[] w = MW[kin]; double tot = R.S1 * w[0] + R.S2 * w[1] + R.S3 * w[2] + R.S4 * w[3] + R.S6 * w[4]; if (R.S5 >= 0) tot = love ? R.S1 * .23 + R.S2 * .23 + R.S3 * .09 + R.S4 * .2 + R.S6 * .13 + R.S5 * .12 : tot * .88 + R.S5 * .12;
		tot = 66.5 + (tot - 66.5) * 1.35;   // 항목을 더하면 점수가 가운데로 몰려서, 순서는 그대로 두고 간격만 벌려요
		R.Score = Math.Max(30, Math.Min(98, (int)Math.Round(tot))); R.Lv = R.Score >= 90 ? 5 : (R.Score >= 80 ? 4 : (R.Score >= 70 ? 3 : (R.Score >= 60 ? 2 : (R.Score >= 50 ? 1 : 0)))); mc[key] = R; return R;
	}
	private static string LvName(Mt r) { return r.Lv == 5 ? MTop[r.Kin] : MLvNm[r.Lv]; }
	// 두 사람의 여덟 글자를 서로 맞대어 합(+)과 충·형·원진(−)을 더해요. 일주끼리의 관계는 더 크게 봐요
	private static int Cross(Saju.Pil A, Saju.Pil B, string nA, string nB, List<string> L)
	{
		int[] a = { A.Y, A.M, A.D, A.H }, b = { B.Y, B.M, B.D, B.H }; string[] n = { "연", "월", "일", "시" }; double s = 0; List<KeyValuePair<double, string>> R = new List<KeyValuePair<double, string>>();
		for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++)
		{
			if (a[i] < 0 || b[j] < 0) continue; double w = (i == 2 ? 1.4 : 1) * (j == 2 ? 1.4 : 1) * 0.8; int x = a[i] % 12, y = b[j] % 12, p = a[i] % 10, q = b[j] % 10; string at = nA + " " + n[i], bt = nB + " " + n[j]; Action<double, string> add = (v, t) => { s += v * w; R.Add(new KeyValuePair<double, string>(Math.Abs(v * w), t)); };
			if (Math.Abs(p - q) == 5) add(4, "● " + at + "간 " + Saju.SK[p] + " + " + bt + "간 " + Saju.SK[q] + " 합: 생각이 자연스럽게 맞아떨어져요."); else if (Math.Abs(p - q) == 6) add(-2, "● " + at + "간 " + Saju.SK[p] + " ↔ " + bt + "간 " + Saju.SK[q] + " 충: 의견이 갈릴 때 한 걸음씩 물러나요.");
			if (Saju.Yuk(x, y)) add(4, "● " + at + "지 " + Saju.BK[x] + " + " + bt + "지 " + Saju.BK[y] + " 육합: 함께 있으면 마음이 놓여요."); else if (Saju.Chung(x, y)) add(-4, "● " + at + "지 " + Saju.BK[x] + " ↔ " + bt + "지 " + Saju.BK[y] + " 충: 생활 방식이 부딪히기 쉬워요."); else if (x % 4 == y % 4 && x != y) add(2.5, "● " + at + "지 " + Saju.BK[x] + " + " + bt + "지 " + Saju.BK[y] + " 삼합: 같은 목표를 볼 때 힘이 나요."); else if (Saju.Wonjin(x, y)) add(-2.5, "● " + at + "지 " + Saju.BK[x] + " ↔ " + bt + "지 " + Saju.BK[y] + " 원진: 서운함이 쌓이기 전에 말해요."); else if (Saju.Hyeong(x, y)) add(-2, "● " + at + "지 " + Saju.BK[x] + " ↔ " + bt + "지 " + Saju.BK[y] + " 형: 약속과 규칙을 분명히 해요.");
		}
		R.Sort((u, v) => v.Key.CompareTo(u.Key)); for (int i = 0; i < R.Count && i < 5; i++) L.Add(R[i].Value); return Math.Max(35, Math.Min(97, (int)Math.Round(66 + (s - 6.3) * 1.35)));
	}

	// ── 궁합 화면 ──
	private readonly List<RectangleF> rkR = new List<RectangleF>(); private readonly List<Man> rkM = new List<Man>(); private RectangleF emR, rkMore; private bool rkAll;
	private void DrawMatch(Graphics g, DateTime now)
	{
		rkR.Clear(); rkM.Clear(); emR = rkMore = RectangleF.Empty; if (mB == null || NeedMe) { DrawNoMatch(g); return; }
		Man X = mA, Y = mB; int kin = KinOf(X, Y); Mt R = MatchOf(X, Y, kin); int a = X.P.D % 10, b = Y.P.D % 10; string hs = kin <= 2 ? " ♥ " : " & ";
		FUi.Text(g, X.Name + hs + Y.Name + " 궁합", FUi.F(11f, 1), PInk, new RectangleF(26, 146, 230, 22), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, KinNm[kin] + " 기준", FUi.F(8.5f, 1), PTx, new RectangleF(256, 146, 140, 22), StringAlignment.Far, StringAlignment.Center, false);
		FUi.Text(g, SeatWhy[kin], FUi.F(8.5f, 0), PMut, new RectangleF(26, 168, 372, 18), StringAlignment.Near, StringAlignment.Center, false);
		MiniPil(g, 24, 190, X.P, X.Name + " · " + Saju.SK[a] + "(" + Saju.EN[Saju.SE(a)] + ") 일간", true); MiniPil(g, 214, 190, Y.P, Y.Name + " · " + Saju.SK[b] + "(" + Saju.EN[Saju.SE(b)] + ") 일간", false);
		// 종합 점수 링
		int li = R.Lv, score = R.Score; float cy = 296f; using (Pen pb = new Pen(PLine, 10f)) g.DrawEllipse(pb, 24 + 14, cy + 4, 72, 72);
		using (Pen pa = new Pen(li >= 3 ? Theme.Green : (li <= 1 ? Theme.Amber : PRed), 10f)) { pa.StartCap = LineCap.Round; pa.EndCap = LineCap.Round; g.DrawArc(pa, 24 + 14, cy + 4, 72, 72, -90, 360f * score / 100f); }
		FUi.Text(g, score + "", FUi.F(20f, 2), PInk, new RectangleF(38, cy + 18, 72, 30), StringAlignment.Center, StringAlignment.Center, false); FUi.Text(g, "점", FUi.F(9f, 1), PSub, new RectangleF(38, cy + 48, 72, 16), StringAlignment.Center, StringAlignment.Center, false);
		FUi.Text(g, LvName(R), FUi.F(13f, 1), li >= 3 ? Theme.Green : (li <= 1 ? PTx : PInk), new RectangleF(130, cy + 6, 266, 26), StringAlignment.Near, StringAlignment.Center, false);
		string sumTx = li >= 4 ? "함께하면 서로의 운이 올라가는 사이예요. 고마움을 자주 표현해요!" : (li == 3 ? "대체로 편안하고 든든한 사이예요. 작은 배려가 큰 힘이 돼요." : (li == 2 ? "무난하게 이어지는 사이예요. 서로의 리듬을 존중하면 좋아져요." : "다른 점이 많아 맞춰 가야 하는 사이예요. 대화와 양보가 열쇠예요."));
		FUi.Text(g, sumTx, FUi.F(9f, 0), PSub, new RectangleF(130, cy + 34, 266, 42), StringAlignment.Near, StringAlignment.Near, true);
		float y = 388f; MatchBar(g, y, "성향 (일간)", R.S1, ""); y += 24f; MatchBar(g, y, SeatNm[kin], R.S2, ""); y += 24f; MatchBar(g, y, "띠 궁합", R.S3, Saju.AnA[X.P.Y % 12] + "×" + Saju.AnA[Y.P.Y % 12]); y += 24f; MatchBar(g, y, "필요한 기운", R.S4, ""); y += 24f; MatchBar(g, y, "네 기둥 어울림", R.S6, "");
		if (R.S5 >= 0) { y += 24f; MatchBar(g, y, "MBTI 케미", R.S5, X.Mb + "×" + Y.Mb); } y += 30f;
		Box(g, new RectangleF(24, y, 372, 112), 10, PSoft, Color.Empty); string[] nt = { R.N1, R.N2, R.N3, R.N4, R.S5 >= 0 ? R.N5 : "MBTI를 둘 다 고르면 마음 케미도 함께 봐요" };
		for (int i = 0; i < 5; i++) FUi.Text(g, "● " + nt[i], FUi.F(8.5f, 0), PInk, new RectangleF(34, y + 6 + i * 20, 356, 18), StringAlignment.Near, StringAlignment.Center, false); y += 120f;
		FUi.Text(g, Nm("{B는} {A에게} '", X, Y) + Saju.TenGod(a, b) + "' · " + TGMean[Saju.TGIndex(a, b)], FUi.F(8.5f, 1), PSub, new RectangleF(26, y, 372, 18), StringAlignment.Near, StringAlignment.Center, false); y += 20f;
		FUi.Text(g, Nm("{A는} {B에게} '", X, Y) + Saju.TenGod(b, a) + "' · " + TGMean[Saju.TGIndex(b, a)], FUi.F(8.5f, 1), PSub, new RectangleF(26, y, 372, 18), StringAlignment.Near, StringAlignment.Center, false); y += 20f;
		if (!exporting) FUi.Text(g, "▼ 스크롤하면 자세한 궁합 풀이가 나와요", FUi.F(8f, 1), PTx, new RectangleF(26, Math.Max(y, 718f), 372, 18), StringAlignment.Near, StringAlignment.Center, false);
		contentH = MatchDetail(g, DrawRank(g, exporting ? y + 12f : 748f), R, X, Y);
	}
	private bool NeedMe { get { return noMe && mB != null && (mA.Kin == 0 || mB.Kin == 0); } }   // 내 생일을 아직 안 넣었으면 엉뚱한 점수를 보여 주지 않아요
	private void DrawNoMatch(Graphics g)
	{
		bool me = NeedMe; contentH = 740f; Box(g, new RectangleF(174, 268, 72, 72), 36, PSoft, Color.Empty); FUi.Text(g, "♥", FUi.F(26f, 1), PTx, new RectangleF(174, 268, 72, 72), StringAlignment.Center, StringAlignment.Center, false);
		FUi.Text(g, me ? "내 생일을 먼저 넣어 주세요" : "궁합을 볼 사람을 추가해 주세요", FUi.F(13f, 1), PInk, new RectangleF(26, 356, 368, 28), StringAlignment.Center, StringAlignment.Center, false); FUi.Text(g, me ? Nm("그래야 {A와} 얼마나 잘 맞는지 볼 수 있어요.", mA.Kin == 0 ? mB : mA) : "생일만 넣으면 돼요. 한 번 저장하면 다음부터는 이름만 누르세요.", FUi.F(9f, 0), PSub, new RectangleF(26, 386, 368, 20), StringAlignment.Center, StringAlignment.Center, false);
		if (exporting) return; emR = new RectangleF(140, 424, 140, 42); Box(g, emR, 21, PRed, PRed); FUi.Text(g, me ? "내 생일 넣기" : "+ 사람 추가", FUi.F(11f, 1), Color.White, emR, StringAlignment.Center, StringAlignment.Center, false);
	}
	// 저장한 사람이 둘 이상이면 잘 맞는 순서로 늘어놔요 (누르면 그 사람과의 궁합으로). 저장한 그림을 누구에게 보여 줄 때 다른 사람 이름이 나가지 않게, 내보낼 때는 빼요
	private float DrawRank(Graphics g, float y)
	{
		if (exporting) return y; List<KeyValuePair<int, Man>> L = new List<KeyValuePair<int, Man>>(); for (int i = 0; i < men.Count; i++) if (men[i] != mA) L.Add(new KeyValuePair<int, Man>(MatchOf(mA, men[i], KinOf(mA, men[i])).Score * 100 - i, men[i]));
		if (L.Count < 2) return y; L.Sort((p, q) => q.Key.CompareTo(p.Key)); y = SecHead(g, y, Nm("{A와} 잘 맞는 순서", mA), "누르면 바로 볼 수 있어요");
		int sh = rkAll || L.Count <= 10 ? L.Count : 8; for (int i = 0; i < sh; i++, y += 36f)
		{
			Man m = L[i].Value; RectangleF r = new RectangleF(24, y, 372, 32); rkR.Add(r); rkM.Add(m); if (r.Bottom < 136f + ySc - 4f || r.Y > 740f + ySc + 4f) continue;   // 화면 밖은 그리지 않아요
			int k = KinOf(mA, m); Mt R = MatchOf(mA, m, k); bool on = m == mB; Box(g, r, 9, on ? PSoft : PCard, on ? PRed : Color.Empty, 1.4f); float nw = Gfx.NeedL(m.Name, Theme.F(9.5f, 1)) + 2f, kw = Gfx.NeedL(KinDf[k], Theme.F(8f, 0)) + 2f;
			FUi.Text(g, (i + 1).ToString(), FUi.F(9.5f, 1), i == 0 ? PTx : PMut, new RectangleF(28, y, 24, 32), StringAlignment.Center, StringAlignment.Center, false); FUi.Text(g, m.Name, FUi.F(9.5f, 1), PInk, new RectangleF(56, y, nw + 2f, 32), StringAlignment.Near, StringAlignment.Center, false);
			if (56f + nw + 5f + kw < 178f) FUi.Text(g, KinDf[k], FUi.F(8f, 0), PMut, new RectangleF(56f + nw + 5f, y + 1f, kw + 2f, 32), StringAlignment.Near, StringAlignment.Center, false);
			Bar(g, 180, y + 12, 64, 8, R.Score / 100f, R.Score >= 70 ? Theme.Green : (R.Score < 60 ? Theme.Amber : PRed)); FUi.Text(g, R.Score + "점", FUi.F(9f, 1), PInk, new RectangleF(251, y, 36, 32), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, LvName(R), FUi.F(8f, 0), PSub, new RectangleF(284, y, 106, 32), StringAlignment.Far, StringAlignment.Center, false);
		}
		if (sh < L.Count) { rkMore = new RectangleF(24, y, 372, 30); Box(g, rkMore, 9, PPage, PLine); FUi.Text(g, "나머지 " + (L.Count - sh) + "명도 보기", FUi.F(9f, 1), PTx, rkMore, StringAlignment.Center, StringAlignment.Center, false); y += 34f; }
		return y + 10f;
	}
	private bool MatchDown(float x, float y)
	{
		if (tab != 8 || y < 174f || y > 778f) return false; float cy = y - 38f + ySc; if (emR.Contains(x, cy)) { Sfx.Play("tick"); EdOpen(NeedMe ? men[0] : null); return true; } if (rkMore.Contains(x, cy)) { Sfx.Play("tick"); rkAll = true; Invalidate(); return true; }
		for (int i = 0; i < rkR.Count; i++) if (rkR[i].Contains(x, cy)) { Sfx.Play("tick"); Choose(rkM[i]); return true; } return false;
	}

	// ── 자세한 풀이 글 ── [관계][단계]
	private static readonly string[][] MLvTx = { null, new[] {
		"서로 다른 점이 눈에 띄는 사이예요. 같은 상황도 다르게 받아들이니 오해가 생기기 쉽지만, 그만큼 서로에게 배울 점이 많아요. 결론을 서두르기보다 이유를 먼저 묻는 습관이 관계를 지켜 줘요.",
		"노력이 필요한 사이예요. 처음엔 어긋나는 부분이 보여도 규칙을 정해 두면 훨씬 편해져요. 연락 빈도, 돈 쓰는 방식, 쉬는 방법처럼 자주 부딪히는 주제를 미리 맞춰 보세요.",
		"무난하고 안정적인 사이예요. 큰 파도는 없지만 그래서 오래갈 수 있어요. 익숙함에 감사를 잊지 않고 가끔 새로운 경험을 함께 하면 더 단단해져요.",
		"서로를 편안하게 해 주는 좋은 사이예요. 함께 있을 때 힘이 나고 상대가 곁에 있다는 사실만으로 든든해요. 고마움을 말로 자주 표현하면 더 좋아져요.",
		"서로의 운을 끌어올리는 아주 좋은 사이예요. 같이 계획을 세우고 도전하면 혼자일 때보다 훨씬 잘 풀려요. 다만 너무 잘 맞는다고 대화를 줄이지는 마세요.",
		"기운이 찰떡처럼 맞는 천생연분이에요. 말하지 않아도 통하는 순간이 많아요. 이 좋은 흐름을 오래 지키려면 사소한 약속과 배려를 꾸준히 이어가세요." }, new[] {
		"같은 집안이라도 기질이 많이 다른 사이예요. '왜 저럴까'보다 '저렇게 쉬는구나' 하고 보면 부딪힘이 줄어요. 가까울수록 부탁은 짧게, 고마움은 길게 말해 주세요.",
		"아끼면서도 말이 엇갈리기 쉬운 사이예요. 잔소리로 들리지 않게 한 번에 한 가지만 이야기하고, 돈이나 집안일처럼 자주 부딪히는 일은 미리 나눠 두면 편해져요.",
		"크게 부딪히지 않고 제자리를 지켜 주는 무난한 가족이에요. 표현이 적으면 괜찮은 줄로만 알기 쉬우니, 한 달에 한 번쯤 함께 밥을 먹으며 안부를 물어 보세요.",
		"곁에 있으면 마음이 놓이는 사이예요. 힘든 일이 생기면 먼저 떠오르는 가족이에요. 도움을 받은 날은 꼭 말로 고마움을 전해 주세요.",
		"서로의 기운을 북돋아 주는 사이예요. 집안의 큰일을 함께 의논하면 답이 잘 나와요. 둘이 정한 일은 다른 가족에게도 미리 알려 주면 온 집안이 편해져요.",
		"말하지 않아도 마음을 알아주는 둘도 없는 가족이에요. 서로에게 든든한 뒷배가 돼요. 당연하게 여기지 말고 오늘 전화 한 통 해 보세요." }, new[] {
		"사는 세계가 서로 다른 친구예요. 취향과 속도가 달라 오래 붙어 있으면 지칠 수 있지만, 가끔 만나면 새로운 이야기가 가득해요. 횟수보다 편한 거리를 지키는 게 좋아요.",
		"친해지는 데 시간이 걸리는 사이예요. 농담의 선과 돈 문제만 분명히 하면 탈이 없어요. 긴 여행보다 짧은 만남부터 쌓아 가세요.",
		"부담 없이 오래가는 친구예요. 자주 연락하지 않아도 어색하지 않아요. 새로운 취미를 하나 같이 하면 한층 가까워져요.",
		"함께 있으면 웃을 일이 많은 사이예요. 고민을 털어놓으면 꼭 필요한 말을 들려줘요. 받은 만큼 먼저 연락하는 쪽이 되어 보세요.",
		"같이 움직이면 일이 커지는 신나는 친구예요. 여행·운동·공부처럼 목표를 함께 세우면 혼자일 때보다 오래 해내요.",
		"몇 년 만에 만나도 어제 본 것 같은 평생 친구예요. 좋은 일에도 힘든 일에도 먼저 찾게 돼요. 생일만큼은 꼭 챙겨 주세요." }, new[] {
		"일하는 방식이 많이 다른 사이예요. 말로만 정하면 서로 다르게 기억하기 쉬우니 메신저나 메모로 남겨 두세요. 맡은 일의 경계를 분명히 하면 오히려 빈틈이 줄어요.",
		"손발을 맞추는 데 시간이 필요한 사이예요. 급한 부탁보다 미리 알려 주는 습관이 믿음을 만들어요. 의견이 갈리면 사람 말고 일만 놓고 이야기하세요.",
		"무난하게 협력하는 사이예요. 서로 선을 넘지 않아 편해요. 일이 끝난 뒤 '덕분에 잘 끝났어요' 한마디면 다음 일이 더 수월해져요.",
		"같이 일하면 든든한 사이예요. 한 사람이 놓친 것을 다른 사람이 챙겨 줘요. 바쁠 때일수록 역할을 나눠 맡으면 속도가 붙어요.",
		"함께하면 성과가 커지는 사이예요. 새로운 일이나 어려운 과제를 맡을 때 한 팀이 되면 좋아요. 공은 꼭 나눠 가지세요.",
		"눈빛만 봐도 다음 할 일을 아는 환상의 짝꿍이에요. 맡겨 두면 걱정이 없어요. 너무 편해서 보고나 확인을 건너뛰는 것만 조심하세요." } };
	private static readonly string[] MStemTx = {
		"일간끼리 합이 되는 관계예요. 서로에게 자연스럽게 끌리고, 한쪽이 약해질 때 다른 쪽이 감싸 주는 인연이에요.",
		"{B가} {A를} 생해 주는 관계예요. {B의} 곁에서 {A가} 안정과 힘을 얻어요. 받는 만큼 고마움을 표현하면 균형이 맞아요.",
		"{A가} {B를} 생해 주는 관계예요. {A가} 챙기고 베푸는 역할이 되기 쉬워요. 한쪽만 지치지 않게 가끔은 {B가} {A를} 챙겨 주면 오래가요.",
		"일간이 같은 오행이라 닮은 점이 많고 편해요. 하지만 고집이 부딪히면 양보가 없을 수 있어서 한 박자 쉬어 가세요.",
		"{A가} {B를} 이끄는 관계예요. 주도권이 한쪽에 있다 보니 밀어붙이기 쉬워요. 결정하기 전에 {B의} 의견을 먼저 물어보세요.",
		"{B가} {A를} 이끄는 관계예요. 긴장감이 있지만 성장시켜 주는 사이이기도 해요. 눌린다고 느끼면 솔직하게 말해요.",
		"일간이 충을 이루어 성향이 정반대예요. 처음엔 신선하지만 갈수록 차이가 크게 느껴져요. 서로 다름을 틀림으로 보지 않는 것이 핵심이에요." };
	private const string MStemHap2 = "일간끼리 합이 되는 관계예요. 처음부터 말이 잘 통하고, 한쪽이 힘들 때 다른 쪽이 자연스럽게 거들어 줘요.";
	private static readonly string[] MSeat1 = {
		"배우자궁(일지)이 특별히 부딪히지도 끌리지도 않아요. 감정의 기복이 적은 대신 관계를 가꾸려는 노력이 필요해요.",
		"일지가 육합이에요. 마음 깊은 곳에서 통하고 정이 두터워지는 최고의 배우자궁 조합이에요.",
		"일지가 충이에요. 사소한 일로 크게 다툴 수 있으니 감정이 올라올 때는 잠시 자리를 피했다가 다시 이야기하세요.",
		"일지가 해예요. 말 못한 서운함이 쌓이기 쉬워요. 작은 불만도 그날 풀면 문제가 되지 않아요.",
		"일지가 삼합이에요. 함께 목표를 세우면 시너지가 커지는 조합이에요. 같은 일을 같이 하면 더 가까워져요.",
		"일지가 같아요. 속마음과 생활 패턴이 닮아 편안해요. 다만 단점도 닮아서 서로 지적할 때는 부드럽게 해요.",
		"일지가 원진이에요. 좋아하면서도 까닭 없이 서운해지는 순간이 있어요. 짐작하지 말고 '지금 어떤 마음이야?' 하고 물어보면 금세 풀려요." };
	private static readonly string[] MSeat2 = {
		"태어난 달의 자리(월지)가 특별히 부딪히지도 끌리지도 않아요. 서로의 생활 방식에 간섭하지 않아 편한 사이예요.",
		"월지가 육합이에요. 자라 온 환경과 생활 박자가 잘 맞아 함께 움직이기 편해요.",
		"월지가 충이에요. 익숙한 방식이 서로 반대라 사소한 순서나 규칙에서 부딪히기 쉬워요. 방법보다 목표를 먼저 맞추세요.",
		"월지가 해예요. 좋은 뜻으로 한 일이 간섭처럼 비칠 수 있어요. 돕기 전에 한 번 물어보면 오해가 없어요.",
		"월지가 삼합이에요. 같은 목표가 생기면 손발이 척척 맞아요. 함께할 일을 하나 정해 보세요.",
		"월지가 같아요. 태어난 계절이 같아 일하고 쉬는 박자가 닮았어요. 둘 다 지칠 때는 번갈아 쉬어 주세요.",
		"월지가 원진이에요. 까닭 없이 서운해질 때가 있어요. 쌓아 두지 말고 가볍게 웃으며 이야기하세요." };
	private static readonly string[] MAnimalTx = {
		"띠 궁합은 평범해요. 특별한 도움도 방해도 없으니 서로의 노력이 결과를 결정해요.",
		"띠가 육합이에요. 가족·친구 모임에서도 잘 어울리는 찰떡 띠예요.",
		"띠가 충이에요. 정반대 성향이 끌림이 되기도 하고 갈등이 되기도 해요. 취향 차이를 즐기는 쪽으로 풀어 보세요.",
		"띠가 해예요. 오해가 쌓이기 쉬우니 확인 질문을 아끼지 마세요.",
		"띠가 삼합이에요. 주변 사람들과 함께할 때 더 빛나는 사이예요.",
		"같은 띠예요. 통하는 부분이 많고 서로의 마음을 쉽게 알아요.",
		"띠가 원진이에요. 가까울수록 작은 말에 마음이 상하기 쉬워요. 가끔은 각자의 시간을 가지면 오히려 더 가까워져요." };
	// 한 사람이 다른 사람에게 어떤 십성인지 → 어떤 존재인지
	private static readonly string[] RelTx = {
		"어깨를 나란히 하는 사람이에요. 생각과 속도가 비슷해 설명이 짧아도 통해요. 같은 것을 두고 겨루게 되면 먼저 몫을 정해 두세요.",
		"좋은 자극이 되는 맞수예요. 함께 있으면 의욕이 솟지만 돈이나 공을 나눌 때는 계산을 분명히 하는 게 좋아요.",
		"자꾸 챙겨 주고 싶은 사람이에요. 곁에 있으면 마음이 느긋해지고 좋은 생각이 잘 떠올라요. 챙기느라 할 일을 미루지만 마세요.",
		"속마음과 재치를 끌어내는 사람이에요. 대화가 재미있지만 말이 앞설 수 있으니 농담의 선을 지켜 주세요.",
		"새로운 기회와 활기를 가져다주는 사람이에요. 함께 움직이면 일이 커져요. 들뜬 김에 약속을 늘리지 않도록 조심해요.",
		"생활을 단단하게 잡아 주는 사람이에요. 현실적인 도움을 주고받기 좋아요. 잔소리로 들릴 때도 이유를 먼저 들어 보세요.",
		"긴장하게 만드는 사람이에요. 부담스러운 만큼 빠르게 자라게 해 줘요. 힘들면 참지 말고 할 수 있는 만큼을 말하세요.",
		"바른 길을 보여 주는 사람이에요. 약속과 예의를 지키면 큰 믿음이 생겨요. 잘 보이려고 너무 애쓰지는 않아도 돼요.",
		"다른 눈으로 세상을 보게 해 주는 사람이에요. 조언이 독특하고 날카로워요. 속을 알기 어려울 때는 직접 물어보세요.",
		"기대어 쉴 수 있는 사람이에요. 배울 점이 많고 어려울 때 힘이 돼요. 받기만 하지 말고 고마움을 자주 표현하세요." };
	private static readonly string[] WorkTx = {
		"역할이 겹치기 쉬워요. 담당을 또렷하게 나누면 든든한 짝이 돼요.", "성과를 견주게 될 수 있어요. 함께한 일은 이름과 몫을 먼저 적어 두세요.",
		"가르치고 이끌어 줄 때 호흡이 좋아요. 맡긴 일을 기다려 주면 결과가 좋아져요.", "회의에서 아이디어가 쏟아져요. 결정할 사람을 정해 두면 마무리도 빨라요.",
		"행사·출장·협업처럼 움직이는 일에 잘 맞아요. 일정표는 한 사람이 맡아 관리하세요.", "예산·정산·자료 정리처럼 꼼꼼한 일을 같이 하면 실수가 줄어요.",
		"요청이 세게 느껴질 수 있어요. 마감과 우선순위를 숫자로 확인하면 부담이 줄어요.", "절차와 규정을 함께 챙기기 좋아요. 보고를 제때 하면 믿음이 빨리 쌓여요.",
		"기획과 문제 풀이에 강해요. 생각이 길어지면 중간 점검 날짜를 잡으세요.", "모르는 것을 물어보기 좋아요. 인수인계나 교육을 함께 하면 효과가 커요." };
	private static readonly string[] DoNm = { "", "데이트·함께할 일", "함께하면 좋은 일", "같이 놀기 좋은 것", "같이 하면 잘되는 일" }, DoEnd = { "", " 둘이 같이 새로운 취미 하나를 정해 꾸준히 해 보세요.", " 한 달에 한 번은 날을 정해 두면 빠뜨리지 않아요.", " 이번에는 먼저 날짜를 잡아 보세요.", " 시작할 때 역할부터 나누면 더 빨라져요." };
	private static readonly string[][] DoTx = { null,
		new[] { "산책·자연 속 데이트가 잘 맞아요 (목).", "밝고 활기찬 곳, 공연·맛집 데이트가 좋아요 (화).", "집이나 카페에서 편안하게 시간을 보내는 데이트가 좋아요 (토).", "전시·영화처럼 정돈된 분위기의 데이트가 좋아요 (금).", "바다·호수 같은 물가나 조용한 분위기가 잘 어울려요 (수)." },
		new[] { "공원 산책이나 화분 가꾸기처럼 초록이 있는 시간이 잘 맞아요 (목).", "밝은 식당에서 외식하거나 공연을 함께 보면 이야기가 살아나요 (화).", "집에서 같이 밥을 지어 먹는 시간이 가장 편해요 (토).", "사진 정리나 전시 구경처럼 차분한 일을 함께해 보세요 (금).", "바닷가·호숫가 나들이나 온천이 마음을 풀어 줘요 (수)." },
		new[] { "등산·캠핑처럼 몸을 움직이는 만남이 좋아요 (목).", "공연·맛집·노래방처럼 신나는 만남이 좋아요 (화).", "단골 카페에서 느긋하게 수다 떠는 만남이 좋아요 (토).", "보드게임·전시처럼 머리 쓰는 만남이 좋아요 (금).", "바다 여행이나 밤 산책처럼 조용한 만남이 좋아요 (수)." },
		new[] { "새로 시작하는 기획이나 아이디어 회의에 잘 맞아요 (목).", "발표·행사·홍보처럼 사람 앞에 서는 일에 잘 맞아요 (화).", "의견 조율이나 일정 관리처럼 가운데를 잡는 일에 잘 맞아요 (토).", "계약·정산·점검처럼 딱 떨어지는 일에 잘 맞아요 (금).", "자료 조사나 보고서 정리처럼 깊이 파고드는 일에 잘 맞아요 (수)." } };
	private static readonly string[][] LongTx = { null,
		new[] { "이미 잘 맞는 사이일수록 감사 표현이 줄어요. 기념일보다 평범한 날의 안부와 고맙다는 말을 챙기세요.", "다른 점을 고치려 하기보다 서로의 방식으로 받아들이는 연습이 가장 큰 보약이에요. 한 달에 한 번 서로의 불만을 솔직하게 나누는 시간을 가져 보세요." },
		new[] { "잘 통하는 가족일수록 말하지 않아도 알 거라고 여기기 쉬워요. 생일과 건강검진 날짜는 서로 챙겨 주세요.", "바꾸려 하기보다 그 사람의 속도를 인정해 주는 것이 첫걸음이에요. 부탁은 '해 줘'보다 '해 줄 수 있어?'로 시작해 보세요." },
		new[] { "편한 사이일수록 약속 시간과 돈 문제는 깔끔하게 해 두세요. 좋은 소식은 가장 먼저 알려 주세요.", "취향이 달라도 괜찮아요. 서로 좋아하는 것을 한 번씩 번갈아 따라가 보면 뜻밖의 재미가 생겨요." },
		new[] { "손발이 잘 맞을수록 기록을 남겨 두세요. 한 사람이 자리를 비워도 일이 멈추지 않아요.", "일하는 방식이 다르면 시작할 때 10분만 들여 순서와 마감을 맞춰 보세요. 뒤에 드는 시간이 크게 줄어요." } };

	private float MatchDetail(Graphics g, float y, Mt R, Man X, Man Y)
	{
		int kin = R.Kin, a = X.P.D % 10, b = Y.P.D % 10, ta = Saju.TGIndex(a, b), tb = Saju.TGIndex(b, a); bool love = kin == 1; Saju.An aA = Saju.Look(X.P), aB = Saju.Look(Y.P);
		y = SecHead(g, y, "궁합 자세한 풀이", R.Score + "점");
		y = Para(g, y, "한 줄 총평", MLvTx[kin][R.Lv], true, null);
		y = Para(g, y, "성향 궁합 (일간) · " + R.S1 + "점", R.K1 == 0 && !love ? MStemHap2 : Nm(MStemTx[R.K1], X, Y), false, null);
		y = Para(g, y, (love ? "배우자궁 (일지)" : SeatNm[kin] + " (월지)") + " · " + R.S2 + "점", (love ? MSeat1 : MSeat2)[R.Q2], false, null);
		y = Para(g, y, "띠 궁합 · " + R.S3 + "점", MAnimalTx[R.Q3], false, null);
		y = Para(g, y, "필요한 기운 · " + R.S4 + "점", R.N4 + Nm("\n▶ {A의} 용신은 " + Saju.EN[aA.Yong] + ", {B의} " + Saju.EN[aA.Yong] + " 기운은 " + Math.Round(aB.E[aA.Yong]) + "%예요.\n▶ {B의} 용신은 " + Saju.EN[aB.Yong] + ", {A의} " + Saju.EN[aB.Yong] + " 기운은 " + Math.Round(aA.E[aB.Yong]) + "%예요.", X, Y), false, null);
		y = Para(g, y, "네 기둥의 어울림 · " + R.S6 + "점", R.Cross.Count == 0 ? "두 사람의 여덟 글자 사이에 크게 끌리거나 부딪히는 자리가 없어요. 관계의 색깔은 함께 보낸 시간이 만들어 가요." : string.Join("\n", R.Cross.ToArray()), false, null);
		y = SecHead(g, y + 4, "서로에게 어떤 사람일까", null);
		y = Para(g, y, (ta == tb ? "서로에게 · " : Nm("{B는} {A에게} · ", X, Y)) + Saju.TenGod(a, b), RelTx[ta] + (kin == 4 ? "\n▶ 같이 일할 때: " + WorkTx[ta] : ""), false, null);
		if (ta != tb) y = Para(g, y, Nm("{A는} {B에게} · ", X, Y) + Saju.TenGod(b, a), RelTx[tb] + (kin == 4 ? "\n▶ 같이 일할 때: " + WorkTx[tb] : ""), false, null);
		if (R.S5 >= 0)
		{
			string ma = X.Mb, mb = Y.Mb; y = SecHead(g, y + 4, "MBTI 케미 · " + R.S5 + "점", ma + " × " + mb);
			string mt = (ma[1] == mb[1] ? "정보를 받아들이는 방식이 같아서 이야기가 잘 통해요. " : "한쪽은 현실, 다른 쪽은 가능성을 보는 편이라 서로 시야를 넓혀 줘요. ") + (ma[2] == mb[2] ? "판단 기준이 닮아 의견이 잘 모여요. " : "한쪽은 논리, 다른 쪽은 감정을 먼저 보니 대화할 때 결론 전에 마음부터 확인하세요. ") + (ma[3] == mb[3] ? "생활 방식이 닮아 약속과 계획 잡기가 쉬워요." : "계획형과 즉흥형이 만나 서로의 빈틈을 채워요. 일정은 미리 합의하세요.");
			y = Para(g, y, "마음 케미", mt, false, null);
		}
		y = SecHead(g, y + 4, "함께 잘 지내는 법", null); int he = R.Fe >= 0 ? R.Fe : Saju.SE(a), q2 = R.Q2;
		y = Para(g, y, "갈등이 생기면", q2 == 2 || q2 == 3 || q2 == 6 ? "감정이 올라오면 바로 결론 내지 말고 하루 뒤에 다시 이야기하세요. 비난보다 '나는 ~해서 속상했어'로 시작하면 풀려요." : "서로를 탓하기보다 상황을 같이 보세요. 먼저 사과하는 쪽이 지는 게 아니라 관계를 지키는 쪽이에요.", false, null);
		y = Para(g, y, DoNm[kin], DoTx[kin][he] + DoEnd[kin], false, null); y = Para(g, y, love || kin == 2 ? "오래 가는 비결" : (kin == 3 ? "오래 친구로 지내는 비결" : "오래 손발을 맞추는 비결"), LongTx[kin][R.Score >= (love ? 80 : 75) ? 0 : 1], false, null);
		y = Para(g, y, "알아두세요", "사주 궁합은 두 사람의 기운을 재미로 견주어 보는 풀이예요. 실제 관계는 서로의 마음과 노력이 가장 중요해요." + (kin == 4 ? " 사람을 평가하거나 일을 맡기는 기준으로 쓰지는 마세요." : ""), false, null);
		return y + 8f;
	}
}
