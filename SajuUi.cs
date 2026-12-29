using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;

// ── 사주 화면: 오늘·주·달·올해 풀이 · 일진 달력 · 시간대별 운 · 사주팔자 표와 심화 풀이 ─────────────────
internal sealed partial class FortuneForm
{
	private int dOff, mOff;   // 오늘 탭은 며칠 뒤, 달 탭은 몇 달 뒤를 볼지 (화살표로 바꿔요)
	private DateTime ViewDay(DateTime now) { return tab == 0 ? now.Date.AddDays(dOff).AddHours(12) : (tab == 2 && mOff != 0 ? new DateTime(now.Year, now.Month, 15, 12, 0, 0).AddMonths(mOff) : now); }
	private sealed class Rd { public int Rel, RefIdx; public Saju.LuckR L; public string Pname, Seed; public DateTime Day; }
	private static int Age(DateTime birth, DateTime now) { return now.Year - birth.Year + 1; }
	private static int DaeNow(Saju.Pil p, DateTime birth, DateTime now) { int a = Age(birth, now); return a < p.StartAge ? p.M : p.Dae[Math.Min(7, (a - p.StartAge) / 10)]; }
	private static DateTime Monday(DateTime d) { return d.Date.AddDays(-(((int)d.DayOfWeek + 6) % 7)); }
	// 오늘·주·달·올해 점수: 그날의 일진·달·해의 기운을 내 사주(용신·합충·신살)에 겹쳐서 계산해요. 창과 마룡이 보고가 같은 값을 써요
	private static Rd ReadCalc(int period, DateTime day, string id, int bg, Saju.Pil pil, DateTime birth)
	{
		Rd R = new Rd { Day = day }; int di = Saju.DayIdx(day), mi = Saju.MonthIdx(day), yi = Saju.YearIdx(day);
		if (period == 0) { R.RefIdx = di; R.L = Saju.Blend(pil, bg, new[] { di, mi, yi }, new[] { .68, .19, .13 }); R.Pname = day.ToString("M월 d일") + "(" + "일월화수목금토"[(int)day.DayOfWeek] + ") · " + Saju.Name(di) + "(" + Saju.Hanja(di) + ")일"; }
		else if (period == 1) { DateTime m = Monday(day); int[] t = new int[9]; double[] w = new double[9]; for (int k = 0; k < 7; k++) { t[k] = Saju.DayIdx(m.AddDays(k)); w[k] = .11; } t[7] = mi; w[7] = .15; t[8] = yi; w[8] = .08; R.RefIdx = t[3]; R.L = Saju.Blend(pil, bg, t, w); R.Pname = "이번 주 · " + m.ToString("M.d") + "(월) ~ " + m.AddDays(6).ToString("M.d") + "(일)"; }
		else if (period == 2) { R.RefIdx = mi; R.L = Saju.Blend(pil, bg, new[] { mi, yi }, new[] { .72, .28 }); R.Pname = day.ToString("yyyy년 M월") + " · " + Saju.Name(mi) + "(" + Saju.Hanja(mi) + ")월"; }
		else { R.RefIdx = yi; R.L = Saju.Blend(pil, bg, new[] { yi, DaeNow(pil, birth, day) }, new[] { .74, .26 }); R.Pname = day.Year + "년 · " + Saju.Name(yi) + "(" + Saju.Hanja(yi) + ")년 · " + Saju.Animal(yi) + "의 해"; }
		R.Rel = Saju.Rel(Saju.SE(pil.D % 10), Saju.SE(R.RefIdx % 10)); R.Seed = id + "-" + period + "-" + (period == 0 ? day.ToString("yyyyMMdd") : (period == 1 ? Monday(day).ToString("yyyyMMdd") : (period == 2 ? day.ToString("yyyyMM") : day.ToString("yyyy")))); return R;
	}
	private string ProfileId { get { return cal + "-" + by + "-" + bm + "-" + bd + "-" + bh + "-" + bmin + "-" + bg + "-" + mbti; } }
	// 마룡이 보고용: 저장된 내 정보로 오늘의 운세 한 줄 (정보가 없으면 null)
	public static string TodayLine()
	{
		try
		{
			string path = SavePath0; if (!File.Exists(path)) return null;
			string[] p = File.ReadAllText(path).Trim().Split('|'); int cal = int.Parse(p[0]), by = int.Parse(p[1]), bm = int.Parse(p[2]), bd = int.Parse(p[3]), bh = int.Parse(p[4]), bmin = int.Parse(p[5]), bg = int.Parse(p[6]), rg = int.Parse(p[8]); bool leap = p[7] == "1"; string mb = p.Length > 9 ? p[9] : "";
			DateTime so = SolarOf(cal, by, bm, bd, leap); DateTime t = so.AddHours(bh >= 0 ? bh : 12).AddMinutes(bh >= 0 ? bmin : 0); Saju.Pil pl = Saju.Calc(t, bh >= 0, rg, bg);
			Rd R = ReadCalc(0, DateTime.Now, cal + "-" + by + "-" + bm + "-" + bd + "-" + bh + "-" + bmin + "-" + bg + "-" + mb, bg, pl, so); int[] S = R.L.S;
			int lo = 0, hi = 0; for (int i = 1; i < 4; i++) { if (R.L.Raw[i] < R.L.Raw[lo]) lo = i; if (R.L.Raw[i] > R.L.Raw[hi]) hi = i; }
			string[] good = { "설레는 일", "재물 기회", "성과 기대", "활력 충만" }, bad = { "말조심", "지갑 단속", "실수 점검", "컨디션 관리" };
			string s = "오늘의 운세 " + Stars(R.L.Total); if (S[hi] >= 4) s += " · 좋음: " + good[hi]; if (S[lo] <= 2) s += " · 조심: " + bad[lo]; if (S[3] <= 2 && lo != 3) s += " · 건강 챙기세요"; return s + " · 행운색 " + ELuckColor[Saju.Look(pl).Yong];
		}
		catch { return null; }
	}
	private static readonly string[] CatNm = { "애정운", "재물운", "일·학업운", "건강운" };
	private static readonly string[][] CatTg = { new[] { "혼자가 편해요", "차분하게", "무난해요", "설레는 기운", "사랑이 넘쳐요" }, new[] { "조심, 지갑 닫기", "아껴 쓰기", "무난해요", "작은 행운", "대박 기운!" }, new[] { "천천히 가요", "꾸준히", "무난해요", "성과가 보여요", "인정받아요" }, new[] { "푹 쉬어요", "무리 금지", "보통이에요", "활기차요", "컨디션 최고" } };
	private static readonly string[] TotNm = { "", "조심조심", "차분하게", "무난한", "좋아요", "아주 좋아요!" };
	private static Color Lv(int total) { return total >= 4 ? Theme.Green : (total <= 2 ? Theme.Amber : PRed); }
	private void Box(Graphics g, RectangleF r, float rad, Color fill, Color line, float lw = 1f) { using (GraphicsPath gp = Gfx.Round(r, rad)) { using (SolidBrush b = new SolidBrush(fill)) g.FillPath(b, gp); if (line.A > 0) using (Pen p = new Pen(line, lw)) g.DrawPath(p, gp); } }
	private void Bar(Graphics g, float x, float y, float w, float h, float k, Color c) { Box(g, new RectangleF(x, y, w, h), h / 2f, PLine, Color.Empty); if (k > 0.01f) Box(g, new RectangleF(x, y, Math.Max(h, w * Math.Min(1f, k)), h), h / 2f, c, Color.Empty); }

	private void DrawReading(Graphics g, int period, int me, string who, DateTime now)
	{
		DateTime day = ViewDay(now); Rd R = ReadCalc(period, day, ProfileId, bg, pil, solar); Saju.LuckR L = R.L; int rel = R.Rel, dm = pil.D % 10; Saju.An an = Saju.Look(pil);
		float y = 148f; FUi.Text(g, R.Pname, FUi.F(10.5f, 1), PInk, new RectangleF(26, y, period == 0 || period == 2 ? 270 : 370, 22), StringAlignment.Near, StringAlignment.Center, false); y += 24f;
		FUi.Text(g, who + " · 천간 " + Saju.TenGod(dm, R.RefIdx % 10) + " · 지지 " + Saju.TenGod(dm, Saju.BMain[R.RefIdx % 12]) + " · 12운성 " + Saju.Stage(dm, R.RefIdx % 12), FUi.F(8.5f, 0), PMut, new RectangleF(26, y, 370, 18), StringAlignment.Near, StringAlignment.Center, false); y += 25f;
		FUi.Text(g, "총운", FUi.F(11f, 1), PInk, new RectangleF(26, y, 60, 24), StringAlignment.Near, StringAlignment.Center, false); Star(g, 76, y + 1, L.Total);
		FUi.Text(g, TotNm[L.Total] + " · " + L.P100 + "점", FUi.F(10f, 1), Lv(L.Total), new RectangleF(200, y, 190, 24), StringAlignment.Far, StringAlignment.Center, false); y += 34f;
		Box(g, new RectangleF(24, y, 372, 78), 12, PSoft, Color.Empty);
		FUi.Text(g, Head[period][rel], FUi.F(9.5f, 1), PInk, new RectangleF(34, y + 6, 352, 42), StringAlignment.Near, StringAlignment.Near, true); FUi.Text(g, "▶ " + Advice[rel], FUi.F(9f, 0), PSub, new RectangleF(34, y + 52, 352, 20), StringAlignment.Near, StringAlignment.Center, false); y += 88f;
		for (int i = 0; i < 4; i++)
		{
			FUi.Text(g, CatNm[i], FUi.F(9.5f, 1), PInk, new RectangleF(26, y, 80, 22), StringAlignment.Near, StringAlignment.Center, false);
			Bar(g, 108, y + 6, 170, 10, (float)Math.Max(0.06, Math.Min(1, 0.55 + L.Raw[i] * 0.27)), L.S[i] >= 4 ? Theme.Green : (L.S[i] <= 2 ? Theme.Amber : PRed));
			FUi.Text(g, CatTg[i][L.S[i] - 1], FUi.F(8.5f, 0), PSub, new RectangleF(284, y, 112, 22), StringAlignment.Far, StringAlignment.Center, false); y += 26f;
		}
		y += 6f; int lucky = an.Yong; FUi.Text(g, "행운 포인트", FUi.F(10f, 1), PInk, new RectangleF(26, y, 200, 20), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, "내 용신 " + Saju.EN[lucky] + " 기운 기준", FUi.F(8f, 0), PMut, new RectangleF(200, y, 196, 20), StringAlignment.Far, StringAlignment.Center, false); y += 24f;
		int li = LuckItem(lucky, R.Seed); RectangleF ib = new RectangleF(26, y - 2, 76, 76); Box(g, ib, 14, PCard, PLine); LuckIcon(g, li, new RectangleF(ib.X + 6, ib.Y + 6, 64, 64), EC[lucky]);
		FUi.Text(g, "행운템 · " + LuckName[li], FUi.F(10f, 1), PInk, new RectangleF(112, y - 2, 284, 20), StringAlignment.Near, StringAlignment.Center, false);
		FUi.Text(g, LuckTip[li], FUi.F(8.5f, 0), PSub, new RectangleF(112, y + 18, 284, 18), StringAlignment.Near, StringAlignment.Center, false);
		FUi.Text(g, "색 " + ELuckColor[lucky] + " · 숫자 " + ENum2[lucky], FUi.F(8.5f, 0), PSub, new RectangleF(112, y + 38, 284, 18), StringAlignment.Near, StringAlignment.Center, false);
		FUi.Text(g, "방향 " + EDir2[lucky] + " · 음식 " + EFood[lucky], FUi.F(8.5f, 0), PSub, new RectangleF(112, y + 56, 284, 18), StringAlignment.Near, StringAlignment.Center, false); y += 86f;
		y = SecHead(g, y, period == 0 ? "왜 이런 하루일까요" : (period == 1 ? "왜 이런 한 주일까요" : (period == 2 ? "왜 이런 한 달일까요" : "왜 이런 한 해일까요")), null);
		double f = Saju.FavOf(pil, R.RefIdx); string why = Saju.FavText(rel, f); if (period != 1) foreach (string n in L.Notes) why += "\n● " + n;
		y = Para(g, y, (period == 1 ? "가운데 날 " : "") + Saju.Name(R.RefIdx) + "의 기운 × 내 사주", why, true, f >= 0.25 ? "힘이 돼요" : (f > -0.35 ? "무난해요" : "조심해요"));
		string ct = ""; for (int i = 0; i < 4; i++) ct += (i > 0 ? "\n" : "") + "● " + CatNm[i].Replace("·학업", "") + " " + StarS(L.S[i]) + "\n" + Saju.CatDo[i][L.S[i] - 1]; y = Para(g, y, "분야별 한마디", ct, false, null);
		if (period == 0) y = HourFlow(g, y + 4, day); else if (period == 1) y = WeekFlow(g, y + 4, day, now); else if (period == 2) y = MonthCal(g, y + 4, day, now); else y = YearFlow(g, y + 4, day);
		FUi.Text(g, "※ 재미로 보는 풀이예요 · 중요한 결정은 상황을 살펴 스스로 정하세요", FUi.F(8f, 0), PMut, new RectangleF(26, y, 372, 18), StringAlignment.Near, StringAlignment.Center, false); contentH = Math.Max(740f, y + 26f);
	}
	// 시진(두 시간)별 운: 지역시 보정을 켜면 시계로는 30분쯤 늦게 바뀌어요
	private string HourSpan(int hb) { int m = (hb * 2 + 23) % 24 * 60 - (reg > 0 ? (int)Math.Round(Saju.RegMin(reg) / 10.0) * 10 : 0), e = (m + 120) % 1440; m %= 1440; return (m / 60) + ":" + (m % 60).ToString("00") + "~" + (e / 60) + ":" + (e % 60).ToString("00"); }
	private float HourFlow(Graphics g, float y, DateTime day)
	{
		y = SecHead(g, y, "시간대별 흐름", "열두 시진 기준"); int di = Saju.DayIdx(day); int[] P = new int[12]; int best = 3, worst = 3; string[] nt = new string[12];
		for (int b = 0; b < 12; b++) { Saju.LuckR q = Saju.Luck(pil, bg, Saju.HourIdx(di, b)); P[b] = q.P100; nt[b] = q.Notes.Count > 0 ? q.Notes[0] : ""; }
		for (int b = 3; b <= 10; b++) { if (P[b] > P[best]) best = b; if (P[b] < P[worst]) worst = b; }   // 깨어 있는 시간(묘시~술시) 안에서 골라요
		Box(g, new RectangleF(24, y, 372, 118), 10, PCard, Color.Empty);
		for (int b = 0; b < 12; b++)
		{
			float x = 34f + b * 29.6f, h = 10f + P[b] * 0.52f; Color c = b == best ? Theme.Green : (b == worst ? Theme.Amber : Color.FromArgb(120, PRed)); Box(g, new RectangleF(x, y + 76f - h, 20, h), 4, c, Color.Empty);
			FUi.Text(g, Saju.BK[b] + "시", FUi.F(8f, b == best || b == worst ? 1 : 0), b == best ? Theme.Green : (b == worst ? Theme.Amber : PMut), new RectangleF(x - 6, y + 79, 32, 14), StringAlignment.Center, StringAlignment.Center, false);
		}
		FUi.Text(g, "가장 좋은 때 " + HourSpan(best) + " · 조심할 때 " + HourSpan(worst), FUi.F(9f, 1), PInk, new RectangleF(34, y + 96, 352, 18), StringAlignment.Near, StringAlignment.Center, false); y += 124f;
		string t = "▶ " + Saju.BK[best] + "시(" + HourSpan(best) + "): " + (nt[best] != "" ? nt[best] : "기운이 내 편이에요. 중요한 연락과 결정을 이때 해 보세요.") + "\n▶ " + Saju.BK[worst] + "시(" + HourSpan(worst) + "): " + (nt[worst] != "" ? nt[worst] : "힘이 빠지기 쉬워요. 단순한 일이나 휴식으로 채워요."); return Para(g, y, "시간 활용", t, false, null);
	}
	private float WeekFlow(Graphics g, float y, DateTime day, DateTime now)
	{
		y = SecHead(g, y, "요일별 흐름", null); DateTime m = Monday(day); int best = 0, worst = 0; Saju.LuckR[] q = new Saju.LuckR[7]; for (int k = 0; k < 7; k++) { q[k] = Saju.Luck(pil, bg, Saju.DayIdx(m.AddDays(k))); if (q[k].P100 > q[best].P100) best = k; if (q[k].P100 < q[worst].P100) worst = k; }
		for (int k = 0; k < 7; k++)
		{
			DateTime d = m.AddDays(k); bool td = d == now.Date; int di = Saju.DayIdx(d); Box(g, new RectangleF(24, y, 372, 30), 8, td ? PSoft : PCard, td ? PRed : Color.Empty, 1.4f);
			FUi.Text(g, "월화수목금토일"[k] + " " + d.Day, FUi.F(9f, 1), k >= 5 ? PRed : PInk, new RectangleF(32, y, 44, 30), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, Saju.Name(di), FUi.F(9f, 1), EC[Saju.SE(di % 10)], new RectangleF(74, y, 36, 30), StringAlignment.Center, StringAlignment.Center, false);
			Bar(g, 116, y + 11, 74, 8, q[k].P100 / 100f, Lv(q[k].Total)); string n = q[k].Notes.Count > 0 ? q[k].Notes[0] : Dsc[Saju.Rel(Saju.SE(pil.D % 10), Saju.SE(di % 10))].Replace("시기", "날"); FUi.Text(g, (k == best ? "★ " : (k == worst ? "주의 · " : "")) + n, FUi.F(8f, k == best || k == worst ? 1 : 0), k == best ? Theme.Green : PSub, new RectangleF(198, y, 192, 30), StringAlignment.Near, StringAlignment.Center, false); y += 33f;
		}
		return Para(g, y + 3f, "이번 주 쓰는 법", "중요한 약속은 " + "월화수목금토일"[best] + "요일(" + m.AddDays(best).Day + "일)에 잡고, " + "월화수목금토일"[worst] + "요일(" + m.AddDays(worst).Day + "일)은 일정을 비워 두면 한 주가 편해요.", false, null);
	}
	private string mcKey; private Saju.LuckR[] mcL; private bool[] mcSon;
	private float MonthCal(Graphics g, float y, DateTime day, DateTime now)
	{
		DateTime f = new DateTime(day.Year, day.Month, 1); int dn = DateTime.DaysInMonth(f.Year, f.Month), off = ((int)f.DayOfWeek); string key = ProfileId + reg + f.ToString("yyyyMM");
		if (key != mcKey) { mcL = new Saju.LuckR[dn]; mcSon = new bool[dn]; System.Globalization.KoreanLunisolarCalendar kc = new System.Globalization.KoreanLunisolarCalendar(); for (int d = 0; d < dn; d++) { mcL[d] = Saju.Luck(pil, bg, Saju.DayIdx(f.AddDays(d))); try { int l = kc.GetDayOfMonth(f.AddDays(d)) % 10; mcSon[d] = l == 9 || l == 0; } catch { } } mcKey = key; }
		y = SecHead(g, y, "일진 달력", "초록 좋은 날 · 노랑 조심할 날"); for (int c = 0; c < 7; c++) FUi.Text(g, "일월화수목금토"[c].ToString(), FUi.F(8.5f, 1), c == 0 ? PRed : PMut, new RectangleF(24 + c * 53.2f, y, 52, 16), StringAlignment.Center, StringAlignment.Center, false); y += 18f;
		for (int d = 0; d < dn; d++)
		{
			int k = off + d, di = Saju.DayIdx(f.AddDays(d)); RectangleF r = new RectangleF(24 + k % 7 * 53.2f, y + k / 7 * 42f, 51, 39); int t = mcL[d].Total; bool td = f.AddDays(d) == now.Date; Box(g, r, 7, t >= 5 ? Theme.Mix(PCard, Theme.Green, 0.42) : (t == 4 ? Theme.Mix(PCard, Theme.Green, 0.2) : (t == 2 ? Theme.Mix(PCard, Theme.Amber, 0.2) : (t == 1 ? Theme.Mix(PCard, Theme.Amber, 0.42) : PCard))), td ? PRed : Color.Empty, 1.8f);
			FUi.Text(g, (d + 1).ToString(), FUi.F(9f, 1), k % 7 == 0 ? PRed : PInk, new RectangleF(r.X + 4, r.Y + 2, 24, 16), StringAlignment.Near, StringAlignment.Center, false); if (mcSon[d]) FUi.Text(g, "손", FUi.F(7.5f, 1), PMut, new RectangleF(r.X + 28, r.Y + 2, 20, 16), StringAlignment.Far, StringAlignment.Center, false);
			FUi.Text(g, Saju.Name(di), FUi.F(8.5f, 0), PSub, new RectangleF(r.X, r.Y + 19, r.Width, 16), StringAlignment.Center, StringAlignment.Center, false);
		}
		y += ((off + dn + 6) / 7) * 42f + 4f; List<int> o = new List<int>(); for (int d = 0; d < dn; d++) o.Add(d); o.Sort((a, b) => mcL[b].P100 != mcL[a].P100 ? mcL[b].P100.CompareTo(mcL[a].P100) : a.CompareTo(b)); string gd = "", bdn = "";
		for (int i = 0; i < 3; i++) { gd += "\n● " + f.Month + "월 " + (o[i] + 1) + "일 " + Saju.Name(Saju.DayIdx(f.AddDays(o[i]))) + (mcL[o[i]].Notes.Count > 0 ? " · " + mcL[o[i]].Notes[0].Split('·')[0].Trim() : ""); int w = o[dn - 1 - i]; bdn += "\n● " + f.Month + "월 " + (w + 1) + "일 " + Saju.Name(Saju.DayIdx(f.AddDays(w))) + (mcL[w].Notes.Count > 0 ? " · " + mcL[w].Notes[0].Split('·')[0].Trim() : ""); }
		y = Para(g, y, "이런 일은 이날에", "약속·계약·고백처럼 중요한 일을 잡기 좋은 날" + gd, false, null); y = Para(g, y, "이날은 여유 있게", "무리한 일정과 큰 지출을 피하면 좋은 날" + bdn, false, null); return Para(g, y, "손 없는 날", "달력에 '손'이라고 적힌 날은 음력 끝자리가 9·0인 날이에요. 예부터 이사와 개업에 좋다고 여겼어요.", false, null);
	}
	private float YearFlow(Graphics g, float y, DateTime day)
	{
		y = SecHead(g, y, "달마다의 흐름", "절기 기준"); int[] P = new int[13]; int best = 1, worst = 1; for (int m = 1; m <= 12; m++) { P[m] = Saju.Luck(pil, bg, Saju.MonthIdx(new DateTime(day.Year, m, 15))).P100; if (P[m] > P[best]) best = m; if (P[m] < P[worst]) worst = m; }
		Box(g, new RectangleF(24, y, 372, 118), 10, PCard, Color.Empty);
		for (int m = 1; m <= 12; m++) { float x = 34f + (m - 1) * 29.6f, h = 10f + P[m] * 0.52f; Box(g, new RectangleF(x, y + 76f - h, 20, h), 4, m == best ? Theme.Green : (m == worst ? Theme.Amber : Color.FromArgb(120, PRed)), Color.Empty); FUi.Text(g, m + "월", FUi.F(8f, m == best || m == worst ? 1 : 0), m == best ? Theme.Green : (m == worst ? Theme.Amber : PMut), new RectangleF(x - 6, y + 79, 32, 14), StringAlignment.Center, StringAlignment.Center, false); }
		FUi.Text(g, "힘이 실리는 달 " + best + "월 · 쉬어 가는 달 " + worst + "월", FUi.F(9f, 1), PInk, new RectangleF(34, y + 96, 352, 18), StringAlignment.Near, StringAlignment.Center, false); y += 124f;
		int dn = DaeNow(pil, solar, day), ag = Age(solar, day); Saju.LuckR q = Saju.Luck(pil, bg, dn); double f = Saju.FavOf(pil, dn);
		y = Para(g, y, "지금 지나는 대운 · " + Saju.Name(dn), "10년을 이끄는 큰 기운이에요. 올해 " + ag + "세는 " + Dsc[Saju.Rel(Saju.SE(pil.D % 10), Saju.SE(dn % 10))] + "예요.\n" + Saju.FavText(Saju.Rel(Saju.SE(pil.D % 10), Saju.SE(dn % 10)), f), false, StarS(q.Total)); return Para(g, y, "더 자세히", "분야별·분기별 풀이는 '연도' 탭, 10년마다의 흐름은 '평생' 탭에서 볼 수 있어요.", false, null);
	}

	// ───── 사주팔자 표 ─────
	private static readonly string[] StageN = { "장생", "목욕", "관대", "건록", "제왕", "쇠", "병", "사", "묘", "절", "태", "양" };
	private void DrawSaju(Graphics g, int me)
	{
		int[] idx = { pil.H, pil.D, pil.M, pil.Y }; string[] lab = { "시주", "일주", "월주", "연주" }; int dm = pil.D % 10; Saju.An an = Saju.Look(pil);
		FUi.Text(g, "나의 사주팔자", FUi.F(11f, 1), PInk, new RectangleF(26, 146, 200, 22), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, Saju.Animal(pil.D) + "의 날 · " + Saju.AnA[pil.Y % 12] + "띠", FUi.F(8.5f, 1), PSub, new RectangleF(200, 146, 196, 22), StringAlignment.Far, StringAlignment.Center, false);
		string lunar = LunarText(solar), sd = "양력 " + solar.ToString("yyyy.MM.dd"); FUi.Text(g, (cal == 0 ? sd + (lunar != "" ? " (" + lunar + ")" : "") : (leap ? "음력(윤달) " : "음력 ") + by + "." + bm.ToString("00") + "." + Math.Min(bd, 30).ToString("00") + " (" + sd + ")") + (bh >= 0 ? " " + bh.ToString("00") + ":" + bmin.ToString("00") : " · 시간 모름") + " · " + (bg == 0 ? "남" : "여"), FUi.F(8.5f, 0), PMut, new RectangleF(26, 168, 372, 18), StringAlignment.Near, StringAlignment.Center, false);
		for (int i = 0; i < 4; i++)
		{
			float x = 24f + i * 94f; bool dayc = i == 1; Box(g, new RectangleF(x, 190, 86, 224), 12, PCard, dayc ? PRed : PLine, dayc ? 2f : 1f); FUi.Text(g, lab[i], FUi.F(9f, 1), dayc ? PRed : PSub, new RectangleF(x, 192, 86, 18), StringAlignment.Center, StringAlignment.Center, false);
			if (idx[i] < 0) { FUi.Text(g, "시간 모름", FUi.F(9f, 0), PMut, new RectangleF(x, 270, 86, 40), StringAlignment.Center, StringAlignment.Center, false); continue; }
			int s = idx[i] % 10, b = idx[i] % 12, se = Saju.SE(s), be = Saju.BE(b); bool vd = !dayc && (b == an.V1 || b == an.V2);
			FUi.Text(g, dayc ? "일간(나)" : Saju.TenGod(dm, s), FUi.F(8.5f, 1), dayc ? PRed : PSub, new RectangleF(x, 210, 86, 16), StringAlignment.Center, StringAlignment.Center, false);
			Box(g, new RectangleF(x + 23, 228, 40, 36), 8, Color.FromArgb(Theme.Dark ? 46 : 30, EC[se]), Color.Empty); FUi.Text(g, Saju.SH[s], FUi.F(19f, 1), EC[se], new RectangleF(x, 227, 86, 36), StringAlignment.Center, StringAlignment.Center, false); FUi.Text(g, Saju.SK[s] + " · " + Saju.EN[se], FUi.F(8.5f, 0), PSub, new RectangleF(x, 265, 86, 16), StringAlignment.Center, StringAlignment.Center, false);
			Box(g, new RectangleF(x + 23, 284, 40, 36), 8, Color.FromArgb(Theme.Dark ? 46 : 30, EC[be]), Color.Empty); FUi.Text(g, Saju.BH[b], FUi.F(19f, 1), EC[be], new RectangleF(x, 283, 86, 36), StringAlignment.Center, StringAlignment.Center, false); FUi.Text(g, Saju.BK[b] + " · " + Saju.EN[be], FUi.F(8.5f, 0), PSub, new RectangleF(x, 321, 86, 16), StringAlignment.Center, StringAlignment.Center, false);
			if (vd) FUi.Text(g, "공망", FUi.F(7.5f, 1), PMut, new RectangleF(x + 60, 284, 26, 12), StringAlignment.Center, StringAlignment.Center, false);
			FUi.Text(g, Saju.TenGod(dm, Saju.BMain[b]) + " · " + Saju.Stage(dm, b), FUi.F(8.5f, 1), PSub, new RectangleF(x, 338, 86, 16), StringAlignment.Center, StringAlignment.Center, false);
			using (Pen p = new Pen(PLine, 1f)) g.DrawLine(p, x + 12, 358, x + 74, 358); FUi.Text(g, "지장간 " + Saju.HidName(b), FUi.F(8f, 0), PSub, new RectangleF(x, 361, 86, 15), StringAlignment.Center, StringAlignment.Center, false);
			string ps = Saju.PilSin(pil, 3 - i); FUi.Text(g, ps == "" ? "—" : ps.Replace("·", "\n"), FUi.F(8f, 1), ps == "" ? PMut : PRed, new RectangleF(x + 2, 376, 82, 36), StringAlignment.Center, StringAlignment.Center, true);
		}
		float y = 422f; FUi.Text(g, "오행의 힘", FUi.F(10.5f, 1), PInk, new RectangleF(26, y, 200, 20), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, "지장간·계절·뿌리까지 계산", FUi.F(8f, 0), PMut, new RectangleF(100, y + 1, 140, 20), StringAlignment.Near, StringAlignment.Center, false); y += 24f; int[] cnt = Saju.Count(pil);
		for (int i = 0; i < 5; i++) { float yy = y + i * 22f; FUi.Text(g, Saju.EH[i] + " " + Saju.EN[i], FUi.F(9f, 1), EC[i], new RectangleF(26, yy, 44, 20), StringAlignment.Near, StringAlignment.Center, false); Bar(g, 70, yy + 5, 116, 10, (float)an.E[i] / 50f, EC[i]); FUi.Text(g, Math.Round(an.E[i]) + "% · " + cnt[i] + "자", FUi.F(8f, 0), PSub, new RectangleF(190, yy, 52, 20), StringAlignment.Near, StringAlignment.Center, false); }
		Box(g, new RectangleF(246, y - 2, 150, 114), 10, PSoft, Color.Empty); FUi.Text(g, "일간의 힘 · " + StrName[an.Grade], FUi.F(9.5f, 1), PInk, new RectangleF(254, y + 1, 138, 18), StringAlignment.Near, StringAlignment.Center, false);
		{ float gx = 254f, gy = y + 24f, gw = 134f; for (int i = 0; i < 5; i++) Box(g, new RectangleF(gx + i * gw / 5f, gy, gw / 5f - 2, 7), 3, i == an.Grade ? PRed : PLine, Color.Empty); }
		FUi.Text(g, "득령 " + (an.Ryeong ? "○" : "×") + " · 득지 " + (an.Ji ? "○" : "×") + " · 득세 " + (an.Se ? "○" : "×"), FUi.F(8.5f, 0), PSub, new RectangleF(254, y + 36, 138, 18), StringAlignment.Near, StringAlignment.Center, false);
		FUi.Text(g, "용신 " + Saju.EN[an.Yong] + " · 희신 " + Saju.EN[an.Hui], FUi.F(9f, 1), EC[an.Yong], new RectangleF(254, y + 55, 138, 18), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, "부담 되는 기운 " + Saju.EN[an.Gi], FUi.F(8.5f, 0), PSub, new RectangleF(254, y + 74, 138, 18), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, "공망 " + Saju.BK[an.V1] + "·" + Saju.BK[an.V2], FUi.F(8.5f, 0), PSub, new RectangleF(254, y + 92, 138, 18), StringAlignment.Near, StringAlignment.Center, false);
		y += 120f; FUi.Text(g, "대운 · " + (pil.StartY > 0 ? pil.StartY + "년 " : "") + (pil.StartM > 0 ? pil.StartM + "개월 " : "") + "무렵부터 10년씩 (" + (pil.Fwd ? "순행" : "역행") + ")", FUi.F(9.5f, 1), PInk, new RectangleF(26, y, 370, 18), StringAlignment.Near, StringAlignment.Center, false); y += 21f; int age = Age(solar, DateTime.Now);
		for (int k = 0; k < 8; k++) { float x = 24f + k * 46.7f; int di = pil.Dae[k], a0 = pil.StartAge + k * 10; bool cur = age >= a0 && age < a0 + 10; Box(g, new RectangleF(x, y, 44, 48), 8, cur ? PSoft : PCard, cur ? PRed : PLine, cur ? 1.8f : 1f); FUi.Text(g, a0 + "세", FUi.F(8f, cur ? 1 : 0), cur ? PRed : PMut, new RectangleF(x, y + 2, 44, 14), StringAlignment.Center, StringAlignment.Center, false); FUi.Text(g, Saju.Name(di), FUi.F(10.5f, 1), EC[Saju.SE(di % 10)], new RectangleF(x, y + 16, 44, 18), StringAlignment.Center, StringAlignment.Center, false); Bar(g, x + 7, y + 38, 30, 5, Saju.Luck(pil, bg, di).P100 / 100f, Lv(Saju.Luck(pil, bg, di).Total)); }
		y += 56f; string mt = mbti == "" ? "MBTI를 고르면 사주와 함께 풀어 드려요 (위쪽 MBTI 칸)" : mbti + " (" + MBT[Array.IndexOf(MB, mbti)] + ") × " + Saju.EN[me] + " 일간 → " + ELine[me] + "이 돋보이는 조합이에요."; Box(g, new RectangleF(24, y, 372, 34), 10, PSoft, Color.Empty); FUi.Text(g, mt, FUi.F(8.5f, 0), PInk, new RectangleF(32, y + 2, 358, 30), StringAlignment.Near, StringAlignment.Center, true); y += 40f;
		string tn = "※ 절기는 태양의 위치로 계산했어요 (오차 1분 안팎)."; foreach (string s in Saju.TimeNotes(pil)) tn += "\n※ " + s; float th = Est(tn, 8f, 366f); FUi.Text(g, tn, FUi.F(8f, 0), PMut, new RectangleF(26, y, 372, th + 4), StringAlignment.Near, StringAlignment.Near, true); y += th + 8f;
		contentH = SajuDetail(g, y, me, an);
	}
	private float SajuDetail(Graphics g, float y, int me, Saju.An an)
	{
		int dm = pil.D % 10, db = pil.D % 12, mb = pil.M % 12, tgi = Saju.TGIndex(dm, Saju.BMain[mb]); double[] G = an.G; string b;
		y = SecHead(g, y, "일주로 보는 나", "태어난 날의 기둥");
		y = Para(g, y, Saju.Name(pil.D) + "(" + Saju.Hanja(pil.D) + ")일주 · " + Saju.Animal(pil.D), Saju.Ilju[pil.D] + "\n▶ 일주 납음 " + Saju.Nap[pil.D / 2] + ": " + Saju.NapTx[pil.D / 2] + "\n▶ 태어난 해 납음 " + Saju.Nap[pil.Y / 2] + ": " + Saju.NapTx[pil.Y / 2], true, null);
		y = Para(g, y, "나의 중심 · " + Saju.SK[dm] + " 일간 (" + Saju.EN[me] + ")", DMText[dm] + "\n▶ 연애 스타일: " + DMLove[dm], false, null);
		y = Para(g, y, "배우자궁 · 일지 " + Saju.BK[db], SpPalace[Saju.TGIndex(dm, Saju.BMain[db])] + "\n▶ 12운성 " + StageTx[Array.IndexOf(StageN, Saju.Stage(dm, db))], false, null);

		y = SecHead(g, y + 4, "일간의 힘과 용신", "용신 = 내게 가장 필요한 기운");
		y = Para(g, y, StrName[an.Grade] + " 사주", StrTx[an.Grade] + "\n▶ 득령 " + (an.Ryeong ? "○ 태어난 달이 나를 도와요" : "× 태어난 달이 나를 돕지 않아요") + "\n▶ 득지 " + (an.Ji ? "○ 앉은 자리(일지)가 든든해요" : "× 앉은 자리(일지)가 힘을 빼요") + "\n▶ 득세 " + (an.Se ? "○ " : "× ") + "둘레의 여러 자리 가운데 내 편이 " + an.SeN + "곳이에요", false, "내 편 " + Math.Round(an.Str * 100) + "%");
		y = Para(g, y, "용신 · " + Saju.EN[an.Yong] + "(" + Saju.EH[an.Yong] + ")", an.Why + "\n▶ 행운색 " + ELuckColor[an.Yong] + " · 방향 " + EDir2[an.Yong] + " · 숫자 " + ENum2[an.Yong] + "\n▶ 음식 " + EFood[an.Yong] + "\n▶ 곁에서 돕는 희신은 " + Saju.EN[an.Hui] + ", 많아지면 부담이 되는 기운은 " + Saju.EN[an.Gi] + "이에요.", true, an.How + " 기준");
		y = Para(g, y, "격국 · 월지가 만든 성격", GkTx[tgi], false, Saju.TenGod(dm, Saju.BMain[mb]) + " 월지");
		y = Para(g, y, "태어난 달의 기운", SeaTx[((mb + 10) % 12) / 3] + "\n▶ 절기가 든 지 " + ((int)pil.DayIn + 1) + "일째라 " + Saju.BK[mb] + "월 가운데서도 " + Saju.SK[pil.Cmd] + "(" + Saju.EN[Saju.SE(pil.Cmd)] + ") 기운이 달을 다스리던 때예요. 나에게는 " + Saju.TenGod(dm, pil.Cmd) + "이에요.", false, null);

		string gd = "", bdn = ""; foreach (string[] r in an.Rel) { string s = "● " + r[1] + "\n" + r[2] + "\n"; if (r[0] == "+") gd += s; else bdn += s; }
		y = SecHead(g, y + 4, "합 · 충 · 형 · 해", "글자끼리의 관계");
		if (gd == "" && bdn == "") y = Para(g, y, "조용한 사주예요", "네 기둥 사이에 크게 끌리거나 부딪히는 글자가 없어요. 변화는 스스로 정한 때에 천천히 오는 편이에요.", false, null);
		if (gd != "") y = Para(g, y, "힘이 모이는 자리", gd.TrimEnd('\n'), false, null); if (bdn != "") y = Para(g, y, "움직임이 많은 자리", bdn.TrimEnd('\n'), false, null);
		y = SecHead(g, y + 4, "신살과 공망", "타고난 별"); b = ""; string vb = ""; foreach (string[] s in an.Sal) { if (s[0] == "공망") vb = s[1] + "에 공망이 있어요. " + s[2]; else b += "● " + s[0] + " (" + s[1] + ")\n" + s[2] + "\n"; }
		y = Para(g, y, b == "" ? "눈에 띄는 신살이 없어요" : "내 사주의 별", b == "" ? "좋고 나쁜 별이 한쪽으로 쏠리지 않은 담백한 사주예요. 노력한 만큼 정직하게 돌아와요." : b.TrimEnd('\n'), false, null);
		y = Para(g, y, "공망 · " + Saju.BK[an.V1] + "·" + Saju.BK[an.V2], (vb == "" ? "원국에는 공망에 걸린 자리가 없어요." : vb) + "\n▶ " + Saju.BK[an.V1] + "·" + Saju.BK[an.V2] + "일(년·월)에는 결과를 서두르기보다 정리하고 비우는 일이 잘 맞아요.", false, null);

		y = SecHead(g, y + 4, "십성 구조", "사회 속 나의 모습"); b = ""; for (int i = 0; i < 5; i++) b += (i > 0 ? " · " : "") + GrName[i] + " " + Math.Round(G[i]) + "%"; int mx = 0, mn = 0; for (int i = 1; i < 5; i++) { if (G[i] > G[mx]) mx = i; if (G[i] < G[mn]) mn = i; }
		y = Para(g, y, "가장 큰 힘 · " + GrName[mx], b + (G[mx] >= 33 ? "\n" + GrMany[mx] : "\n힘이 고르게 나뉘어 있어 어느 자리에서도 제 몫을 해요.") + (G[mn] < 6 ? "\n▶ " + GrNone[mn].Replace("이 없어서", "이 옅어서") : ""), false, null);
		int sg = 0, jg = 0; foreach (int q in new[] { pil.Y, pil.M, pil.H }) if (q >= 0) { if (Saju.TGIndex(dm, q % 10) == 3) sg++; if (Saju.TGIndex(dm, q % 10) == 7) jg++; } foreach (int q in new[] { pil.Y, pil.M, pil.D, pil.H }) if (q >= 0) { int k = Saju.TGIndex(dm, Saju.BMain[q % 12]); if (k == 3) sg++; if (k == 7) jg++; }
		b = ""; if (G[1] >= 12 && G[2] >= 12) b += "● 식상생재: 재능과 결과물이 수입으로 이어지는 구조예요. 내 손으로 만든 것이 돈이 되는 일이 잘 맞아요.\n"; if (G[3] >= 12 && G[4] >= 12) b += "● 관인상생: 책임이 배움과 명예로 이어지는 구조예요. 공직·교육·전문직처럼 체계 안에서 인정받아요.\n"; if (G[2] >= 12 && G[3] >= 12) b += "● 재생관: 쌓은 성과가 자리와 직책으로 이어지는 구조예요. 숫자로 증명할수록 빨리 올라가요.\n";
		if (sg >= 1 && jg >= 1) b += "● 상관견관: 바른말이 규칙과 부딪히기 쉬운 구조예요. '제안과 근거'로 전하면 오히려 믿음을 얻어요.\n"; if (G[2] >= 34 && an.Grade <= 1) b += "● 재다신약: 기회는 많이 보이는데 힘이 모자란 구조예요. 한두 가지만 단단히 잡으세요.\n"; if (G[0] >= 36 && G[2] >= 6) b += "● 군겁쟁재: 사람과 돈이 엮이면 손해가 나기 쉬워요. 돈거래는 기록하고 보증은 피하세요.\n"; if (G[4] >= 34 && G[1] >= 6 && G[1] < 16) b += "● 도식: 생각이 많아 재주가 밖으로 덜 나와요. 완벽하지 않아도 먼저 내놓는 연습이 약이에요.\n";
		if (b != "") y = Para(g, y, "사주의 구조 읽기", b.TrimEnd('\n'), false, null);

		string[] pn = { "연주 (초년·가문)", "월주 (사회·직업)", "시주 (말년·자녀)" }; int[] pi = { pil.Y, pil.M, pil.H }; string[] pl = { "어린 시절과 집안 분위기를 보여줘요.", "사회생활과 직업, 타고난 환경을 보여줘요. 사주에서 가장 힘이 큰 자리예요.", "말년과 자녀, 내가 꿈꾸는 미래를 보여줘요." };
		y = SecHead(g, y + 4, "기둥별 의미", null);
		for (int k = 0; k < 3; k++) { if (pi[k] < 0) { y = Para(g, y, pn[k], "태어난 시각을 모르면 풀 수 없어요. 위쪽에서 시간을 골라 주세요.", false, null); continue; } int t1 = Saju.TGIndex(dm, pi[k] % 10), t2 = Saju.TGIndex(dm, Saju.BMain[pi[k] % 12]); y = Para(g, y, pn[k] + " · " + Saju.Name(pi[k]), pl[k] + "\n▶ 겉으로 드러나는 힘(천간) " + TG10[t1] + "\n▶ 속에 담긴 힘(지지) " + TG10[t2], false, null); }
		int e1 = 0, e0 = 0; for (int i = 1; i < 5; i++) { if (an.E[i] > an.E[e1]) e1 = i; if (an.E[i] < an.E[e0]) e0 = i; }
		y = SecHead(g, y + 4, "오행 균형과 건강", null); y = Para(g, y, "가장 옅은 기운 · " + Saju.EN[e0], ELack[e0] + "\n▶ 몸에서는 " + HeWk[e0], false, Math.Round(an.E[e0]) + "%"); y = Para(g, y, "가장 짙은 기운 · " + Saju.EN[e1], EOver[e1] + (an.E[e1] >= 33 ? "\n▶ 몸에서는 " + HeSt[e1] : ""), false, Math.Round(an.E[e1]) + "%");
		y = SecHead(g, y + 4, "직업과 재물", null); y = Para(g, y, "어울리는 일", TGJob[tgi] + "\n" + TG10[tgi], false, null);
		{ int yr = DateTime.Now.Year, yi = Saju.YearIdx(new DateTime(yr, 6, 1)); Saju.LuckR q = Saju.Luck(pil, bg, yi); b = YrTx[Saju.TGIndex(dm, yi % 10)]; foreach (string n in q.Notes) b += "\n● " + n; y = SecHead(g, y + 4, "올해와 앞으로", null); y = Para(g, y, yr + "년 세운 · " + Saju.Name(yi), b, false, StarS(q.Total)); y = TenYears(g, y, yr); }
		foreach (string[] it in MbExtra(me, an)) { if (it[0] == "#") y = SecHead(g, y + 4, it[1], null); else y = Para(g, y, it[0], it[1], it.Length > 2, null); }
		return y + 8f;
	}
	// 앞으로 10년: 해마다의 기운을 한눈에
	private float TenYears(Graphics g, float y, int yr)
	{
		Box(g, new RectangleF(24, y, 372, 28 + 10 * 24), 10, PCard, Color.Empty); FUi.Text(g, "앞으로 10년", FUi.F(9.5f, 1), PInk, new RectangleF(34, y + 4, 200, 20), StringAlignment.Near, StringAlignment.Center, false); int[] P = new int[10]; Saju.LuckR[] q = new Saju.LuckR[10]; int best = 0; for (int i = 0; i < 10; i++) { q[i] = Saju.Luck(pil, bg, Saju.YearIdx(new DateTime(yr + i, 6, 1))); P[i] = q[i].P100; if (P[i] > P[best]) best = i; }
		for (int i = 0; i < 10; i++)
		{
			float yy = y + 26 + i * 24; int yi = Saju.YearIdx(new DateTime(yr + i, 6, 1)), sj = Saju.Samjae(pil.Y % 12, yi % 12); FUi.Text(g, (yr + i) + "", FUi.F(9f, i == best ? 1 : 0), i == best ? Theme.Green : PInk, new RectangleF(34, yy, 36, 22), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, Age(solar, new DateTime(yr + i, 6, 1)) + "세", FUi.F(8f, 0), PMut, new RectangleF(70, yy, 34, 22), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, Saju.Name(yi), FUi.F(9f, 1), EC[Saju.SE(yi % 10)], new RectangleF(100, yy, 34, 22), StringAlignment.Center, StringAlignment.Center, false);
			Bar(g, 140, yy + 7, 70, 8, P[i] / 100f, Lv(q[i].Total)); string n = q[i].Notes.Count > 0 ? q[i].Notes[0].Split('·')[0].Trim() : q[i].G1 + "운"; FUi.Text(g, (sj > 0 ? SamName[sj] + " · " : "") + n, FUi.F(8f, 0), PSub, new RectangleF(218, yy, 172, 22), StringAlignment.Near, StringAlignment.Center, false);
		}
		return y + 28 + 10 * 24 + 6f;
	}
}
