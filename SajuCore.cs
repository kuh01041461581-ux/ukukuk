using System;
using System.Collections.Generic;

// ── 사주 계산 엔진 ─ 만세력(절기·옛 표준시·서머타임·지역시) · 지장간 · 일간의 힘 · 용신 · 합충형해 · 신살 · 운 점수 ─────────
internal static partial class Saju
{
	// ───── 태양 황경 (VSOP87 앞쪽 60항 + 장동·광행차 · 절기 시각 오차 1분 안팎) ─────
	private static readonly double[][] VL = {
		new[] { 175347046, 0.00000, 0.00000, 3341656, 4.66926, 6283.07585, 34894, 4.62610, 12566.15170, 3418, 2.82887, 3.52312, 3497, 2.74412, 5753.38488, 3136, 3.62767, 77713.77147, 2676, 4.41808, 7860.41939, 2343, 6.13516, 3930.20970, 1273, 2.03710, 529.69097, 1324, 0.74246, 11506.76977, 902, 2.04505, 26.29832, 1199, 1.10963, 1577.34354, 857, 3.50849, 398.14900, 780, 1.17883, 5223.69392, 990, 5.23268, 5884.92685, 753, 2.53339, 5507.55324, 505, 4.58293, 18849.22755, 492, 4.20507, 775.52261, 357, 2.91954, 0.06731, 284, 1.89869, 796.29801, 243, 0.34481, 5486.77784, 317, 5.84902, 11790.62909, 271, 0.31489, 10977.07880, 206, 4.80647, 2544.31442, 205, 1.86948, 5573.14280, 202, 2.45768, 6069.77675, 126, 1.08303, 20.77540, 156, 0.83306, 213.29910, 115, 0.64545, 0.98032, 103, 0.63600, 4694.00295, 102, 4.26680, 7.11355, 99, 6.20993, 2146.16542, 132, 3.41118, 2942.46342, 98, 0.68101, 155.42040, 85, 1.29871, 6275.96230, 75, 1.75509, 5088.62884, 102, 0.97569, 15720.83878, 85, 3.67080, 71430.69562, 74, 4.67927, 801.82093, 74, 3.50319, 3154.68708, 79, 3.03698, 12036.46073, 80, 1.80791, 17260.15465, 86, 5.98323, 161000.68574, 61, 1.81840, 7084.89678, 70, 0.83298, 9437.76293, 62, 3.97764, 8827.39027 },
		new[] { 628331966747, 0.00000, 0.00000, 206059, 2.67823, 6283.07585, 4303, 2.63513, 12566.15170, 425, 1.59047, 3.52312, 109, 2.96618, 1577.34354, 93, 2.59213, 18849.22755, 119, 5.79557, 26.29832, 72, 1.13846, 529.69097, 68, 1.87472, 398.14900, 67, 4.40918, 5507.55324 },
		new[] { 52919, 0.00000, 0.00000, 8720, 1.07210, 6283.07585, 309, 0.86729, 12566.15170 },
		new[] { 289, 5.84384, 6283.07585 } };
	private static double Jd(DateTime utc) { return utc.ToOADate() + 2415018.5; }
	private static DateTime FromJd(double jd) { return DateTime.FromOADate(jd - 2415018.5); }
	// 지구 자전이 느려지는 만큼의 시간 차(초)
	private static double DeltaT(double y)
	{
		double t; if (y < 1941) { t = y - 1920; return 21.20 + 0.84493 * t - 0.076100 * t * t + 0.0020936 * t * t * t; } if (y < 1961) { t = y - 1950; return 29.07 + 0.407 * t - t * t / 233 + t * t * t / 2547; }
		if (y < 1986) { t = y - 1975; return 45.45 + 1.067 * t - t * t / 260 - t * t * t / 718; } t = y - 2000; if (y < 2005) return 63.86 + 0.3345 * t - 0.060374 * t * t + 0.0017275 * t * t * t + 0.000651814 * t * t * t * t + 0.00002373599 * t * t * t * t * t;
		return 62.92 + 0.32217 * t + 0.005589 * t * t;
	}
	public static double SunLon(double jdUt)
	{
		const double R = Math.PI / 180; double jde = jdUt + DeltaT(2000 + (jdUt - 2451545.0) / 365.25) / 86400.0, t = (jde - 2451545.0) / 365250.0, s = 0, tp = 1, c = t * 10;
		foreach (double[] v in VL) { double q = 0; for (int i = 0; i < v.Length; i += 3) q += v[i] * Math.Cos(v[i + 1] + v[i + 2] * t); s += q * tp; tp *= t; }
		double om = (125.04452 - 1934.136261 * c) * R, ls = (280.4665 + 36000.7698 * c) * R, lm = (218.3165 + 481267.8813 * c) * R, M = (357.52911 + 35999.05029 * c) * R, rr = 1.000140 - 0.016708 * Math.Cos(M) - 0.000139 * Math.Cos(2 * M);
		double nut = -17.20 * Math.Sin(om) - 1.32 * Math.Sin(2 * ls) - 0.23 * Math.Sin(2 * lm) + 0.21 * Math.Sin(2 * om), lon = s * 1e-8 / R + 180 + (nut - 0.09033 - 20.4898 / rr) / 3600; lon %= 360; return lon < 0 ? lon + 360 : lon;
	}
	private static DateTime TermUtc(double target, DateTime near)
	{
		double jd = Jd(near); for (int i = 0; i < 14; i++) { double d = target - SunLon(jd); d = ((d + 540.0) % 360.0) - 180.0; jd += d / 0.98565; if (Math.Abs(d) < 1e-6) break; }
		return FromJd(jd);
	}
	public static DateTime TermKst(double target, DateTime nearKst) { return TermUtc(target, nearKst.AddHours(-9)).AddHours(9); }

	// ───── 우리나라 표준시·서머타임 변천 (국제 시간대 자료 기준): 이 UTC 시각부터 협정시보다 몇 분 빠른지 ─────
	private static readonly long[] TzA = { 194805311500, 600, 194809121400, 540, 194904021500, 600, 194909101400, 540, 195003311500, 600, 195009091400, 540, 195105051500, 600, 195109081400, 540, 195403201500, 510, 195505041530, 570, 195509081430, 510, 195605191530, 570, 195609291430, 510, 195705041530, 570, 195709211430, 510, 195805031530, 570, 195809201430, 510, 195905021530, 570, 195909191430, 510, 196004301530, 570, 196009171430, 510, 196108091530, 540, 198705091700, 600, 198710101700, 540, 198805071700, 600, 198810081700, 540 };
	private static int OffAt(DateTime utc) { long k = utc.Year * 100000000L + utc.Month * 1000000L + utc.Day * 10000L + utc.Hour * 100L + utc.Minute; int o = 540; for (int i = 0; i < TzA.Length && TzA[i] <= k; i += 2) o = (int)TzA[i + 1]; return o; }
	private static DateTime ToUtc(DateTime wall, out int off) { off = OffAt(wall.AddMinutes(-540)); for (int i = 0; i < 3; i++) { int o = OffAt(wall.AddMinutes(-off)); if (o == off) break; off = o; } return wall.AddMinutes(-off); }

	// 태어난 곳의 경도: 해가 실제로 머리 위에 오는 시각에 맞춰 시주를 세워요 (0 = 보정 안 함)
	public static readonly string[] Reg = { "보정 안 함", "서울·경기", "인천", "춘천·원주", "강릉·속초", "청주·충북", "대전·충남", "전주·전북", "광주·전남", "대구·경북", "부산·경남", "울산·포항", "제주" };
	private static readonly double[] RegLon = { 135, 126.98, 126.71, 127.80, 128.75, 127.55, 127.30, 127.05, 126.85, 128.60, 128.95, 129.33, 126.53 };
	public static int RegMin(int r) { return r <= 0 || r >= RegLon.Length ? 0 : (int)Math.Round((RegLon[r] - 135) * 4); }

	private static int Combine(int stem, int br) { for (int i = 0; i < 60; i++) if (i % 10 == stem && i % 12 == br) return i; return 0; }
	public sealed class Pil
	{
		public int Y, M, D, H = -1; public int Month; public double WarnMin; public bool Fwd; public int StartAge; public int[] Dae = new int[8]; public DateTime NextJie, PrevJie;
		public int Reg, Off = 540, StartY, StartM, Cmd; public bool Dst, LateZi; public double HourGap = 999, DayIn; public DateTime Eff, Birth; internal An A;
	}
	public static Pil Calc(DateTime wall, bool hourKnown, bool corr, int gender) { return Calc(wall, hourKnown, corr ? 1 : 0, gender); }
	// wall: 그때 벽시계로 본 태어난 시각 (옛 표준시·서머타임은 여기서 알아서 바로잡아요)
	public static Pil Calc(DateTime wall, bool hourKnown, int reg, int gender)
	{
		Pil p = new Pil { Birth = wall, Reg = reg }; int off; DateTime utc = ToUtc(wall, out off), kst = utc.AddHours(9); p.Off = off; p.Dst = off == 600 || off == 570; int std = p.Dst ? off - 60 : off;
		double lon = SunLon(Jd(utc)); int Y = kst.Year; if (kst < TermKst(315, new DateTime(Y, 2, 4, 12, 0, 0))) Y--; p.Y = ((Y - 4) % 60 + 60) % 60;
		int m = (int)(((lon - 315 + 360) % 360) / 30) + 1; if (m > 12) m = 12; p.Month = m; p.M = Combine((p.Y % 10 % 5 * 2 + 2 + m - 1) % 10, (m + 1) % 12);
		DateTime eff = hourKnown ? (reg <= 0 ? utc.AddMinutes(std) : utc.AddMinutes(RegLon[Math.Min(reg, RegLon.Length - 1)] * 4)) : wall; p.Eff = eff;
		DateTime dd = eff.AddHours(1).Date; p.D = (((54 + (int)(dd - new DateTime(2000, 1, 1)).TotalDays) % 60) + 60) % 60;   // 2000-01-01 = 무오일 · 자시(23시)부터 다음 날 일주로 봐요
		if (hourKnown)
		{
			int hb = ((eff.Hour + 1) / 2) % 12; p.H = Combine((p.D % 10 % 5 * 2 + hb) % 10, hb); p.LateZi = eff.Hour == 23;
			double mm = (eff.Hour * 60 + eff.Minute + 60) % 120; p.HourGap = Math.Min(mm, 120 - mm);   // 시주가 바뀌는 경계까지 남은 분
		}
		double low = (315 + 30 * (m - 1)) % 360, up = (315 + 30 * m) % 360; p.PrevJie = TermKst(low, kst); p.NextJie = TermKst(up, kst); p.DayIn = (kst - p.PrevJie).TotalDays;
		p.WarnMin = Math.Min(Math.Abs((kst - p.PrevJie).TotalMinutes), Math.Abs((p.NextJie - kst).TotalMinutes)); p.Cmd = Command(p.M % 12, p.DayIn);
		bool yang = p.Y % 2 == 0, male = gender == 0; p.Fwd = (yang && male) || (!yang && !male);
		double days = p.Fwd ? (p.NextJie - kst).TotalDays : (kst - p.PrevJie).TotalDays; p.StartAge = Math.Max(1, (int)Math.Round(days / 3.0)); int mo = (int)Math.Round(days * 4); p.StartY = mo / 12; p.StartM = mo % 12;   // 사흘이 한 해, 하루가 넉 달
		for (int k = 0; k < 8; k++) p.Dae[k] = (((p.M + (p.Fwd ? 1 : -1) * (k + 1)) % 60) + 60) % 60;
		return p;
	}
	// 계산 근거 한 줄 (옛 표준시·서머타임·경계 안내)
	public static List<string> TimeNotes(Pil p)
	{
		List<string> L = new List<string>(); if (p.H < 0) return L;
		if (p.Dst) L.Add("태어난 날은 서머타임 기간이라 시계가 1시간 빨랐어요. 1시간을 되돌려 계산했어요.");
		if (p.Off == 510 || p.Off == 570) L.Add("그때는 우리나라 표준시가 지금보다 30분 늦었어요(1954~1961년). 그 차이도 반영했어요.");
		if (p.Reg > 0) L.Add(Reg[p.Reg] + "의 실제 해 시각(지역시) " + p.Eff.Hour + "시 " + p.Eff.Minute + "분으로 보고 시주를 세웠어요.");
		if (p.HourGap <= 10) L.Add("시주가 바뀌는 경계에서 " + (int)Math.Round(p.HourGap) + "분 거리예요. 태어난 시각이 조금만 달라도 시주가 바뀔 수 있어요.");
		if (p.LateZi) L.Add("밤 11시가 지난 자시라 다음 날 일주로 봤어요. 자정을 기준으로 하는 방식이면 일주가 " + Name((p.D + 59) % 60) + "이에요.");
		if (p.WarnMin < 20) L.Add("절기가 바뀌는 시각에서 " + (int)Math.Round(p.WarnMin) + "분 거리라 월주가 달라질 수 있어요.");
		return L;
	}

	// ───── 지장간(지지 속 천간)과 다스리는 날수 ─ 여기 · 중기 · 정기 ─────
	public static readonly int[][] Hid = {
		new[] { 8, 10, 9, 20 }, new[] { 9, 9, 7, 3, 5, 18 }, new[] { 4, 7, 2, 7, 0, 16 }, new[] { 0, 10, 1, 20 }, new[] { 1, 9, 9, 3, 4, 18 }, new[] { 4, 7, 6, 7, 2, 16 },
		new[] { 2, 10, 5, 9, 3, 11 }, new[] { 3, 9, 1, 3, 5, 18 }, new[] { 4, 7, 8, 7, 6, 16 }, new[] { 6, 10, 7, 20 }, new[] { 7, 9, 3, 3, 4, 18 }, new[] { 4, 7, 0, 7, 8, 16 } };
	public static string HidName(int b) { string s = ""; for (int i = 0; i < Hid[b].Length; i += 2) s += SK[Hid[b][i]]; return s; }
	// 태어난 달에서 실제로 힘을 쥐고 있던 천간 (절기가 든 뒤 며칠째인지로 정해요)
	private static int Command(int mb, double dayIn) { double s = 0; int[] h = Hid[mb]; for (int i = 0; i < h.Length; i += 2) { s += h[i + 1]; if (dayIn < s) return h[i]; } return h[h.Length - 2]; }
	private static bool HasRoot(Pil p, int el) { foreach (int x in new[] { p.Y, p.M, p.D, p.H }) if (x >= 0) { int[] h = Hid[x % 12]; for (int i = 0; i < h.Length; i += 2) if (SE(h[i]) == el) return true; } return false; }

	// ───── 원국 분석 ─────
	internal sealed class An
	{
		public double[] E = new double[5], G = new double[5], Fav = new double[5]; public double Str; public bool Ryeong, Ji, Se; public int SeN, Grade, Yong, Hui, Gi, Gu; public string How, Why; public bool Season, Follow;
		public int V1, V2; public List<string[]> Rel, Sal;
	}
	public static readonly double[] GradeAt = { 0.18, 0.34, 0.48, 0.66 };
	public static An Look(Pil p)
	{
		if (p.A != null) return p.A; An a = new An(); int dm = p.D % 10, me = SE(dm); double[] e = new double[5];
		// ① 자리마다 무게를 다르게: 월지가 가장 크고, 천간은 뿌리(지장간의 같은 기운)가 있어야 제 힘을 내요
		int[] st = { p.Y, p.M, p.H }; double[] sw = { 9, 12, 12 }; for (int i = 0; i < 3; i++) if (st[i] >= 0) { int x = SE(st[i] % 10); e[x] += sw[i] * (HasRoot(p, x) ? 1.15 : 0.7); }
		int[] br = { p.Y, p.M, p.D, p.H }; double[] bw = { 11, 30, 16, 12 };
		for (int i = 0; i < 4; i++) if (br[i] >= 0)
		{
			int b = br[i] % 12; double w = bw[i]; bool hit = false; for (int j = 0; j < 4; j++) if (j != i && br[j] >= 0 && (br[j] % 12 - b + 12) % 12 == 6) hit = true; if (hit) w *= 0.88;
			int[] h = Hid[b]; if (i == 1) { e[BE(b)] += w * 0.62; e[SE(p.Cmd)] += w * 0.38; } else for (int k = 0; k < h.Length; k += 2) e[SE(h[k])] += w * h[k + 1] / 30.0;
		}
		// ② 지지가 모여 한 기운으로 뭉치면 그 오행이 세져요
		foreach (int[] t in Tri(p)) e[t[0]] += t[1];
		double sum = 0; foreach (double v in e) sum += v; a.Str = (e[me] + e[(me + 4) % 5]) / sum; for (int i = 0; i < 4; i++) if (a.Str >= GradeAt[i]) a.Grade = i + 1;
		e[me] += 10; sum += 10; for (int i = 0; i < 5; i++) a.E[i] = e[i] * 100 / sum; for (int r = 0; r < 5; r++) a.G[r] = a.E[(me + r) % 5];
		Func<int, bool> sup = x => x == me || x == (me + 4) % 5; a.Ryeong = sup(BE(p.M % 12)); a.Ji = sup(BE(p.D % 12)); foreach (int x in st) if (x >= 0 && sup(SE(x % 10))) a.SeN++; if (sup(BE(p.Y % 12))) a.SeN++; if (p.H >= 0 && sup(BE(p.H % 12))) a.SeN++; a.Se = a.SeN >= 3;
		PickYong(p, a, me); int x0 = p.D / 10; a.V1 = (10 - 2 * x0 + 12) % 12; a.V2 = (a.V1 + 1) % 12; p.A = a; a.Rel = Relations(p); a.Sal = Sals(p); return a;
	}
	public static double Strength(Pil p) { return Look(p).Str; }
	public static bool Strong(Pil p) { return Look(p).Str >= 0.42; }
	public static int[] Count(Pil p) { int[] c = new int[5]; int[] ix = { p.Y, p.M, p.D, p.H }; foreach (int i in ix) if (i >= 0) { c[SE(i % 10)]++; c[BE(i % 12)]++; } return c; }
	private static readonly int[] SamEl = { 4, 3, 1, 0 }, BangEl = { 0, 1, 3, 4 };   // 삼합 묶음(b%4) → 오행 · 방합(인묘진 사오미 신유술 해자축) → 오행
	// 삼합·방합·반합이 있으면 {오행, 더해지는 힘}
	private static List<int[]> Tri(Pil p)
	{
		List<int[]> L = new List<int[]>(); bool[] h = new bool[12]; foreach (int x in new[] { p.Y, p.M, p.D, p.H }) if (x >= 0) h[x % 12] = true;
		for (int g = 0; g < 4; g++) { int king = new[] { 0, 9, 6, 3 }[g], c = 0; for (int b = g; b < 12; b += 4) if (h[b]) c++; if (c == 3) L.Add(new[] { SamEl[g], 14 }); else if (c == 2 && h[king]) L.Add(new[] { SamEl[g], 4 }); }
		for (int g = 0; g < 4; g++) { int s = 2 + g * 3; if (h[s % 12] && h[(s + 1) % 12] && h[(s + 2) % 12]) L.Add(new[] { BangEl[g], 14 }); }
		return L;
	}
	// 용신 고르기: 계절(조후) → 한쪽으로 쏠린 사주(종격) → 힘의 균형(억부) → 가운데를 이어 주는 기운(통관) 순서로 따져요
	private static void PickYong(Pil p, An a, int me)
	{
		int mb = p.M % 12; bool cold = mb == 11 || mb == 0 || mb == 1, hot = mb == 5 || mb == 6 || mb == 7; double[] G = a.G; int y, h = -1; string nm = EN[me] + " 일간";
		int need = cold && a.E[1] < 13 ? 1 : (hot && a.E[4] < 13 ? 4 : -1); int nr = need < 0 ? 0 : ((need - me) % 5 + 5) % 5; bool okSeason = need >= 0 && !(a.Grade == 0 && (nr == 2 || nr == 3)) && !(a.Grade == 4 && (nr == 0 || nr == 4));
		if (a.Str < 0.10 && !HasRoot(p, me)) { int mx = 0; for (int i = 1; i < 5; i++) if (a.E[i] > a.E[mx]) mx = i; y = mx; a.Follow = true; a.How = "종격"; a.Why = "힘을 보태는 기운이 거의 없고 " + EN[mx] + " 기운이 사주를 이끌어요. 이런 사주는 억지로 버티기보다 가장 센 흐름을 따라갈 때 편안해요."; }
		else if (okSeason) { y = need; a.Season = true; a.How = "조후"; a.Why = cold ? "추운 겨울에 태어났는데 불기운이 부족해요. 얼어 있는 사주를 녹이는 " + EN[1] + " 기운이 가장 먼저예요." : "더운 여름에 태어났는데 물기운이 부족해요. 뜨거운 사주를 식히는 " + EN[4] + " 기운이 가장 먼저예요."; }
		else if (a.Grade >= 3)
		{
			a.How = "억부"; if (G[4] > G[0] * 1.25) { y = (me + 2) % 5; h = (me + 1) % 5; a.Why = "받아들이는 힘(인성)이 넘쳐서 생각이 앞서기 쉬워요. 현실에서 결과를 만드는 재성 " + EN[y] + " 기운이 균형을 잡아 줘요."; }
			else if (G[3] >= 9) { y = (me + 3) % 5; h = (me + 2) % 5; a.Why = "스스로의 힘(비겁)이 넉넉해서 방향을 잡아 줄 틀이 필요해요. 관성 " + EN[y] + " 기운이 힘을 쓸 자리로 이끌어 줘요."; }
			else { y = (me + 1) % 5; h = (me + 2) % 5; a.Why = "스스로의 힘(비겁)이 넘치는데 빠져나갈 길이 좁아요. 재능으로 풀어내는 식상 " + EN[y] + " 기운이 숨통을 틔워 줘요."; }
		}
		else if (a.Grade <= 1)
		{
			a.How = "억부"; int c = 1; for (int r = 2; r <= 3; r++) if (G[r] > G[c]) c = r;
			if (c == 2) { y = me; h = (me + 4) % 5; a.Why = "감당할 재물과 일(재성)이 스스로의 힘보다 커요. 함께 들어 줄 비겁 " + EN[y] + " 기운이 가장 필요해요."; }
			else { y = (me + 4) % 5; h = me; a.Why = c == 3 ? "책임과 압박(관성)이 스스로의 힘보다 커요. 그 압박을 배움과 도움으로 바꿔 주는 인성 " + EN[y] + " 기운이 가장 필요해요." : "쏟아내는 힘(식상)이 커서 쉽게 지쳐요. 채워 주는 인성 " + EN[y] + " 기운이 가장 필요해요."; }
		}
		else
		{
			int s1 = -1, s2 = -1; for (int i = 0; i < 5; i++) if (a.E[i] >= 29 && a.E[(i + 2) % 5] >= 29) { s1 = i; s2 = (i + 2) % 5; }
			if (s1 >= 0) { y = (s1 + 1) % 5; a.How = "통관"; a.Why = EN[s1] + " 기운과 " + EN[s2] + " 기운이 맞서고 있어요. 그 사이를 이어 주는 " + EN[y] + " 기운이 다툼을 풀어 줘요."; }
			else { int mn = 0; for (int i = 1; i < 5; i++) if (a.E[i] < a.E[mn]) mn = i; y = mn; a.How = "균형"; a.Why = "힘의 균형이 잘 잡힌 " + nm + "이에요. 가장 옅은 " + EN[y] + " 기운을 채우면 더 고르게 돌아가요."; }
		}
		a.Yong = y; a.Hui = h >= 0 ? h : (y + 4) % 5; a.Gi = (y + 3) % 5; a.Gu = (a.Gi + 4) % 5; if (a.Hui == a.Gi || a.Hui == a.Gu) a.Hui = (y + 4) % 5; a.Fav[a.Gu] = -0.5; a.Fav[a.Hui] = 0.6; a.Fav[a.Gi] = -1; a.Fav[a.Yong] = 1;
	}

	// ───── 합·충·형·파·해·원진 ─────
	public static bool Yuk(int a, int b) { return a != b && (a + b) % 12 == 1; }
	public static bool Chung(int a, int b) { return (a - b + 12) % 12 == 6; }
	public static bool Hae(int a, int b) { return a != b && (a + b) % 12 == 7; }
	public static bool Pa(int a, int b) { int x = Math.Min(a, b), y = Math.Max(a, b); return (x == 0 && y == 9) || (x == 1 && y == 4) || (x == 3 && y == 6) || (x == 7 && y == 10) || (x == 2 && y == 11) || (x == 5 && y == 8); }
	public static bool Hyeong(int a, int b) { if (a == b) return a == 4 || a == 6 || a == 9 || a == 11; int x = Math.Min(a, b), y = Math.Max(a, b); return (x == 0 && y == 3) || (x == 2 && y == 5) || (x == 5 && y == 8) || (x == 2 && y == 8) || (x == 1 && y == 10) || (x == 7 && y == 10) || (x == 1 && y == 7); }
	public static bool Wonjin(int a, int b) { int x = Math.Min(a, b), y = Math.Max(a, b); return (x == 0 && y == 7) || (x == 1 && y == 6) || (x == 2 && y == 9) || (x == 3 && y == 8) || (x == 4 && y == 11) || (x == 5 && y == 10); }
	private static readonly int[] YukEl = { 2, 2, 0, 1, 3, 4, 1, 1, 4, 3, 1, 0 }, StemEl = { 2, 3, 4, 0, 1 };   // 육합이 만드는 오행 · 천간합(갑기 을경 병신 정임 무계)이 만드는 오행
	// 지지 관계: 0 없음 · 1 육합 · 2 충 · 3 해 · 4 삼합(반합) · 5 같음
	public static int BRel(int a, int b) { if (a == b) return 5; if (Yuk(a, b)) return 1; if (Chung(a, b)) return 2; if (Hae(a, b)) return 3; if (a % 4 == b % 4) return 4; return 0; }
	private static readonly string[] PosN = { "연", "월", "일", "시" };
	private static readonly string[] PairN = { "집안과 사회생활", "집안과 본인", "집안과 자녀·말년", "일터와 가정", "일터와 앞날", "본인과 자녀·말년" };
	private static int PairIx(int i, int j) { return i == 0 ? j - 1 : (i == 1 ? j + 1 : 5); }
	private static List<string[]> Relations(Pil p)
	{
		List<string[]> L = new List<string[]>(); int[] x = { p.Y, p.M, p.D, p.H }; bool[] h = new bool[12]; for (int i = 0; i < 4; i++) if (x[i] >= 0) h[x[i] % 12] = true;
		string[] gn = { "신자진", "사유축", "인오술", "해묘미" }; string[] bn = { "인묘진", "사오미", "신유술", "해자축" };
		for (int g = 0; g < 4; g++) { int c = 0; for (int b = g; b < 12; b += 4) if (h[b]) c++; if (c == 3) L.Add(new[] { "+", gn[g] + " 삼합 · " + EN[SamEl[g]] + "국", "세 지지가 한마음으로 뭉쳐 " + EN[SamEl[g]] + " 기운이 아주 커요. 목표가 정해지면 사람과 일이 한꺼번에 모여요." }); }
		for (int g = 0; g < 4; g++) { int s = 2 + g * 3; if (h[s % 12] && h[(s + 1) % 12] && h[(s + 2) % 12]) L.Add(new[] { "+", bn[g] + " 방합 · " + EN[BangEl[g]] + "국", "한 계절이 통째로 모여 " + EN[BangEl[g]] + " 기운이 단단해요. 한 분야를 깊게 파면 따라올 사람이 드물어요." }); }
		if (h[2] && h[5] && h[8]) L.Add(new[] { "!", "인사신 삼형", "추진력이 남다른 만큼 서두르다 부딪히기 쉬워요. 법·의료·기술처럼 정밀하고 책임 큰 일에서 오히려 빛나요." });
		if (h[1] && h[10] && h[7]) L.Add(new[] { "!", "축술미 삼형", "믿는 사람과 엇갈릴 때 상처가 커요. 약속과 돈은 글로 남기면 큰 탈이 없어요." });
		for (int i = 0; i < 4; i++) for (int j = i + 1; j < 4; j++)
		{
			if (x[i] < 0 || x[j] < 0) continue; int a = x[i] % 10, b = x[j] % 10, c = x[i] % 12, d = x[j] % 12; string pr = PairN[PairIx(i, j)], ps = PosN[i] + "·" + PosN[j]; bool near = j == i + 1;
			if (Math.Abs(a - b) == 5) L.Add(new[] { "+", ps + "간 " + SK[a] + SK[b] + "합 · " + EN[StemEl[Math.Min(a, b)]], pr + " 사이에 끌리는 힘이 있어요. 도움과 정이 오가는 대신, 정에 묶여 결정을 미루지 않도록 해요." });
			else if (Math.Abs(a - b) == 6) L.Add(new[] { "!", ps + "간 " + SK[a] + SK[b] + "충", pr + " 사이에서 생각이 자주 부딪혀요. 자극이 되어 성장하지만 말은 한 박자 늦추는 게 좋아요." });
			if (Yuk(c, d)) L.Add(new[] { "+", ps + "지 " + BK[c] + BK[d] + "합 · " + EN[YukEl[c]], pr + " 사이가 부드럽게 이어져요. 가까운 사람의 도움으로 일이 풀리는 자리예요." });
			else if (Chung(c, d)) L.Add(new[] { "!", ps + "지 " + BK[c] + BK[d] + "충" + (near ? "" : " (약함)"), pr + " 사이에 움직임이 많아요. 이사·이직·관계 변화가 한 번은 오고, 준비한 만큼 기회가 돼요." });
			else if (c % 4 == d % 4 && c != d && (c % 3 == 0 || d % 3 == 0)) L.Add(new[] { "+", ps + "지 " + BK[c] + BK[d] + " 반합 · " + EN[SamEl[c % 4]], pr + " 사이가 같은 방향을 봐요. 셋째 글자가 오는 해에 힘이 크게 모여요." });
			if (Hyeong(c, d) && !Chung(c, d) && !(h[2] && h[5] && h[8] && c % 3 == 2 && d % 3 == 2) && !(h[1] && h[10] && h[7] && c % 3 == 1 && d % 3 == 1)) L.Add(new[] { "!", ps + "지 " + BK[c] + BK[d] + (c == d ? " 자형" : "형"), c == d ? "스스로를 들볶기 쉬운 자리예요. 잘하고도 부족하다고 느끼니 쉬는 시간을 먼저 정해 두세요." : pr + " 사이에서 규칙과 감정이 엇갈려요. 약속을 분명히 하면 오히려 단단해져요." });
			if (Wonjin(c, d) && (near || i == 0 && j == 2)) L.Add(new[] { "!", ps + "지 " + BK[c] + BK[d] + " 원진", pr + " 사이에서 까닭 없이 서운해지는 순간이 있어요. 속으로 삼키지 말고 작게 자주 말해요." });
			else if (Hae(c, d) && near) L.Add(new[] { "!", ps + "지 " + BK[c] + BK[d] + "해", pr + " 사이에 작은 오해가 쌓이기 쉬워요. 확인하는 한마디가 약이에요." });
			else if (Pa(c, d) && near && !Yuk(c, d) && !Hyeong(c, d)) L.Add(new[] { "!", ps + "지 " + BK[c] + BK[d] + "파", pr + " 사이에서 계획이 한 번씩 틀어져요. 대안을 하나 더 두면 흔들리지 않아요." });
		}
		return L;
	}

	// ───── 신살 ─────
	private static readonly int[] Flower = { 9, 6, 3, 0 }, Horse = { 2, 11, 8, 5 }, Canopy = { 4, 1, 10, 7 }, SamStart = { 2, 11, 8, 5 };
	private static readonly int[][] Noble = { new[] { 1, 7 }, new[] { 0, 8 }, new[] { 11, 9 }, new[] { 11, 9 }, new[] { 1, 7 }, new[] { 0, 8 }, new[] { 1, 7 }, new[] { 6, 2 }, new[] { 5, 3 }, new[] { 5, 3 } };   // 천을귀인
	private static readonly int[] Moon = { 5, 6, 8, 9, 8, 9, 11, 0, 2, 3 }, Yang = { 3, -1, 6, -1, 6, -1, 9, -1, 0, -1 }, Rok = { 2, 3, 5, 6, 5, 6, 8, 9, 11, 0 }, Gold = { 4, 5, 7, 8, 7, 8, 10, 11, 1, 2 }, Red = { 6, 8, 2, 7, 4, 4, 10, 9, 0, 8 };   // 문창 · 양인 · 건록 · 금여 · 홍염
	private static readonly int[] ChunS = { 105, 6, 3, 108, 8, 7, 111, 0, 9, 102, 2, 1 };   // 천덕귀인: 월지 자…해 → 천간(또는 100+지지)
	private static readonly int[] WolS = { 8, 6, 2, 0 };   // 월덕귀인: 월지 삼합 묶음(b%4) 신자진→임 · 사유축→경 · 인오술→병 · 해묘미→갑
	public static bool IsNoble(int stem, int br) { return Noble[stem][0] == br || Noble[stem][1] == br; }
	public static bool IsMoon(int stem, int br) { return Moon[stem] == br; }
	public static List<string> Sin(Pil p, int br)
	{
		List<string> L = new List<string>(); int[] bases = { p.Y % 12, p.D % 12 };
		foreach (int bb in bases) { int g = bb % 4; if (br == Flower[g] && !L.Contains("도화")) L.Add("도화"); if (br == Horse[g] && !L.Contains("역마")) L.Add("역마"); if (br == Canopy[g] && !L.Contains("화개")) L.Add("화개"); }
		return L;
	}
	private static List<string[]> Sals(Pil p)
	{
		List<string[]> L = new List<string[]>(); int dm = p.D % 10; int[] x = { p.Y, p.M, p.D, p.H }; Action<string, string, string> add = (n, w, t) => { foreach (string[] q in L) if (q[0] == n) { if (q[1].IndexOf(w) < 0) q[1] += "·" + w; return; } L.Add(new[] { n, w, t }); };
		for (int i = 0; i < 4; i++) if (x[i] >= 0)
		{
			int b = x[i] % 12, s = x[i] % 10; string w = PosN[i] + "지";
			if (IsNoble(dm, b)) add("천을귀인", w, "가장 좋은 귀인이에요. 어려울 때 꼭 돕는 사람이 나타나고, 큰 탈도 작게 지나가요.");
			if (Moon[dm] == b) add("문창귀인", w, "글과 말, 시험에 강한 별이에요. 정리하고 설명하는 일에서 남보다 빨라요.");
			if (Gold[dm] == b) add("금여", w, "금수레를 탄다는 별이에요. 품위가 있고 배우자와 주변의 덕을 받아요.");
			if (Rok[dm] == b) add("건록", w, "내 밥그릇을 스스로 챙기는 별이에요. 자립심이 강하고 일복이 따라요.");
			if (Yang[dm] == b) add("양인", w, "칼을 쥔 듯 결단이 빠른 별이에요. 승부에는 강하지만 말과 돈은 한 번 더 살펴요.");
			if (Red[dm] == b) add("홍염", w, "은근한 매력으로 사람을 끄는 별이에요. 표현하는 직업에 어울려요.");
			if (i != 2) { int g = p.D % 12 % 4; if (b == Flower[g]) add("도화", w, "눈길을 끄는 인기의 별이에요. 사람을 만나는 일에서 복이 되고, 선은 분명히 그어요."); if (b == Horse[g]) add("역마", w, "움직일수록 풀리는 별이에요. 출장·이동·해외·운송처럼 발로 뛰는 일이 맞아요."); if (b == Canopy[g]) add("화개", w, "예술과 학문, 신앙의 별이에요. 혼자 깊이 파고드는 시간이 재능이 돼요."); }
			if (i != 0) { int g = p.Y % 12 % 4; if (b == Flower[g]) add("도화", w, "눈길을 끄는 인기의 별이에요. 사람을 만나는 일에서 복이 되고, 선은 분명히 그어요."); if (b == Horse[g]) add("역마", w, "움직일수록 풀리는 별이에요. 출장·이동·해외·운송처럼 발로 뛰는 일이 맞아요."); if (b == Canopy[g]) add("화개", w, "예술과 학문, 신앙의 별이에요. 혼자 깊이 파고드는 시간이 재능이 돼요."); }
			int mb = p.M % 12, cd = ChunS[mb]; if (i != 1 || cd < 100) { if (cd >= 100 ? b == cd - 100 : s == cd) add("천덕귀인", PosN[i] + (cd >= 100 ? "지" : "간"), "하늘의 덕을 받는 별이에요. 위험이 비켜 가고 인심을 얻어요."); }
			if (s == WolS[mb % 4]) add("월덕귀인", PosN[i] + "간", "태어난 달의 덕을 받는 별이에요. 성품이 온화하고 뜻밖의 도움이 와요.");
			if (i != 2 && (b == Void1(p) || b == Void1(p) + 1)) add("공망", w, i == 0 ? "집안의 도움보다 스스로 일궈 가는 힘이 커요. 비어 있어서 오히려 자유로워요." : (i == 1 ? "정해진 길보다 내 방식으로 일할 때 잘 풀려요. 조직 밖에서도 길이 있어요." : "결과에 매달리지 않을 때 더 잘 풀려요. 취미와 봉사가 큰 기쁨이 돼요."));
		}
		int d = p.D; if (d == 16 || d == 46 || d == 28 || d == 58 || d == 34) add("괴강", "일주", "우두머리의 별이에요. 카리스마와 결단이 뛰어나 큰일을 맡을수록 커져요. 부드러운 말투가 날개가 돼요.");
		for (int i = 0; i < 4; i++) if (x[i] >= 0 && Array.IndexOf(new[] { 40, 31, 22, 13, 4, 58, 49 }, x[i]) >= 0) add("백호", PosN[i] + "주", "호랑이 등에 탄 듯 기세가 센 별이에요. 전문 기술에서 크게 쓰이고, 몸 다치는 일만 조심하면 돼요.");
		for (int i = 0; i < 4; i++) for (int j = i + 1; j < 4; j++) if (x[i] >= 0 && x[j] >= 0 && j == i + 1) { int a = Math.Min(x[i] % 12, x[j] % 12), b = Math.Max(x[i] % 12, x[j] % 12); if ((a == 0 && b == 9) || (a == 1 && b == 6) || (a == 2 && b == 7) || (a == 3 && b == 8) || (a == 4 && b == 11) || (a == 5 && b == 10)) add("귀문관", PosN[i] + "·" + PosN[j] + "지", "직감과 집중력이 남다른 별이에요. 창작·연구에 좋고, 생각이 꼬리를 물 때는 몸을 움직여요."); }
		return L;
	}
	private static int Void1(Pil p) { return (10 - 2 * (p.D / 10) + 12) % 12; }
	public static string NatalSin(Pil p) { List<string> all = new List<string>(); foreach (string[] s in Look(p).Sal) if (s[0] != "공망") all.Add(s[0]); return all.Count == 0 ? "특별한 신살 없음" : string.Join(" · ", all.ToArray()); }
	// 한 기둥에 붙는 짧은 이름표 (표에 한 줄로)
	public static string PilSin(Pil p, int i) { string w = PosN[i]; List<string> L = new List<string>(); foreach (string[] s in Look(p).Sal) if (("·" + s[1]).IndexOf("·" + w) >= 0) L.Add(s[0].Replace("귀인", "")); return L.Count == 0 ? "" : (L.Count > 2 ? L[0] + "·" + L[1] + "+" + (L.Count - 2) : string.Join("·", L.ToArray())); }
	// 삼재: 0 없음 · 1 들삼재 · 2 눌삼재 · 3 날삼재 (태어난 해의 띠 기준)
	public static int Samjae(int birthYearBranch, int targetBranch) { int d = ((targetBranch - SamStart[birthYearBranch % 4]) % 12 + 12) % 12; return d < 3 ? d + 1 : 0; }

	// ───── 납음오행 ─────
	public static readonly string[] Nap = { "해중금(바닷속 금)", "노중화(화로 속 불)", "대림목(큰 숲의 나무)", "노방토(길가의 흙)", "검봉금(칼끝의 쇠)", "산두화(산마루의 불)", "간하수(골짜기 물)", "성두토(성벽의 흙)", "백랍금(하얀 땜납)", "양류목(버드나무)", "천중수(샘물)", "옥상토(지붕의 흙)", "벽력화(벼락불)", "송백목(소나무·잣나무)", "장류수(길게 흐르는 물)", "사중금(모래 속 금)", "산하화(산 아래 불)", "평지목(들판의 나무)", "벽상토(벽의 흙)", "금박금(금박)", "복등화(등잔불)", "천하수(은하수)", "대역토(큰길의 흙)", "차천금(비녀와 팔찌)", "상자목(뽕나무)", "대계수(큰 시냇물)", "사중토(모래 속 흙)", "천상화(하늘의 불)", "석류목(석류나무)", "대해수(큰 바다)" };

	// ───── 운 점수: 해·달·날·시·대운을 내 사주에 겹쳐 봐요 ─────
	public static readonly string[] Organ = { "간·담·눈·근육", "심장·혈압·혈관", "위·소화기·비장", "폐·호흡기·피부", "신장·방광·허리·냉증" };
	public sealed class LuckR { public int[] S = new int[4]; public double[] Raw = new double[4]; public int Total, P100; public double F; public string G1, G2; public bool Strong; public List<string> Notes = new List<string>(); public string Organs; }
	public static double FavOf(Pil p, int target)
	{
		An a = Look(p); int tb = target % 12; double f = a.Fav[SE(target % 10)] * 0.45; int[] h = Hid[tb]; for (int i = 0; i < h.Length; i += 2) f += a.Fav[SE(h[i])] * 0.55 * h[i + 1] / 30.0;
		// 원국의 두 지지와 만나 삼합·방합이 완성되면 그 기운이 크게 들어와요
		bool[] q = new bool[12]; foreach (int x in new[] { p.Y, p.M, p.D, p.H }) if (x >= 0) q[x % 12] = true;
		if (!q[tb]) { if (q[(tb + 4) % 12] && q[(tb + 8) % 12]) f += a.Fav[SamEl[tb % 4]] * 0.4; int g = ((tb + 10) % 12) / 3, s = 2 + g * 3; bool all = true; for (int k = 0; k < 3; k++) { int b = (s + k) % 12; if (b != tb && !q[b]) all = false; } if (all) f += a.Fav[BangEl[g]] * 0.35; }
		return Math.Max(-1.3, Math.Min(1.3, f));
	}
	public static int Star(double raw) { return raw >= 1.15 ? 5 : (raw >= 0.38 ? 4 : (raw > -0.42 ? 3 : (raw > -1.15 ? 2 : 1))); }
	// target: 60갑자 번호(해·달·날·시·대운). 점수 0=애정 1=재물 2=일·출세 3=건강
	public static LuckR Luck(Pil p, int gender, int target)
	{
		LuckR r = new LuckR(); An a = Look(p); int dm = p.D % 10, me = SE(dm), ts = target % 10, tb = target % 12, bs = BMain[tb], dB = p.D % 12, mB = p.M % 12; bool st = a.Str >= 0.42; r.Strong = st; double f = FavOf(p, target); r.F = f;
		int[] g = { Rel(me, SE(ts)), Rel(me, SE(bs)) }, gi = { TGIndex(dm, ts), TGIndex(dm, bs) }; r.G1 = TenGod(dm, ts); r.G2 = TenGod(dm, bs); double w = f * 0.95, c = f * 0.9, l = f * 0.55, h = f * 0.75;
		for (int k = 0; k < 2; k++)
		{
			double q = k == 0 ? 0.9 : 1.0; if (g[k] == 2) { w += (st ? 0.75 : -0.15) * q; if (gender == 0) l += 0.75 * q; } if (g[k] == 1) { w += (st ? 0.35 : -0.2) * q; c += (st ? 0.25 : -0.15) * q; } if (g[k] == 0) { w += (st ? -0.5 : 0.3) * q; if (gender == 0) l -= (gi[k] == 1 ? 0.45 : 0.2) * q; }
			if (g[k] == 3) { c += (st ? 0.7 : 0.05) * q; if (gender == 1) l += 0.75 * q; if (!st) h -= 0.35 * q; } if (g[k] == 4) { c += (st ? 0.05 : 0.6) * q; h += (st ? 0 : 0.25) * q; } if (gender == 1 && gi[k] == 3) { l -= 0.45 * q; c -= 0.15 * q; }
		}
		if (Yuk(tb, dB)) { l += 0.9; r.Notes.Add("일지(" + BK[dB] + ")와 육합 · 사람 인연이 부드럽게 이어져요"); } else if (Chung(tb, dB)) { l -= 0.9; h -= 0.6; c -= 0.15; r.Notes.Add("일지(" + BK[dB] + ")와 충 · 이동·변동이 많으니 약속을 두 번 확인해요"); } else if (tb % 4 == dB % 4 && tb != dB) { l += 0.5; r.Notes.Add("일지(" + BK[dB] + ")와 삼합 · 함께하는 사람 덕을 봐요"); }
		if (Hyeong(tb, dB) && !Chung(tb, dB)) { l -= 0.35; h -= 0.3; r.Notes.Add("일지(" + BK[dB] + ")와 형 · 서두르다 다치거나 말이 날카로워지기 쉬워요"); } if (Wonjin(tb, dB)) { l -= 0.4; r.Notes.Add("일지(" + BK[dB] + ")와 원진 · 까닭 없이 서운해질 수 있어요"); } else if (Hae(tb, dB)) l -= 0.25;
		if (Chung(tb, mB)) { c -= 0.55; h -= 0.3; r.Notes.Add("월지(" + BK[mB] + ")와 충 · 일터에서 계획이 바뀌기 쉬워요"); } else if (Yuk(tb, mB)) { c += 0.35; r.Notes.Add("월지(" + BK[mB] + ")와 육합 · 일터에서 손발이 잘 맞아요"); }
		if (Math.Abs(dm - ts) == 5) { l += 0.55; r.Notes.Add("천간 " + SK[ts] + "이 일간과 합 · 마음을 끄는 제안이나 사람이 와요"); } else if (Math.Abs(dm - ts) == 6 && Math.Min(dm, ts) <= 3) { c -= 0.25; r.Notes.Add("천간 " + SK[ts] + "이 일간과 충 · 생각이 부딪히니 결정은 한 박자 늦춰요"); }
		if (IsNoble(dm, tb)) { c += 0.35; w += 0.25; r.Notes.Add("천을귀인 · 도와주는 사람이 가까이 있어요"); } if (IsMoon(dm, tb)) { c += 0.25; r.Notes.Add("문창귀인 · 글·시험·발표에 힘이 붙어요"); }
		List<string> sn = Sin(p, tb); if (sn.Contains("도화")) { l += 0.45; r.Notes.Add("도화 · 눈길을 끄는 때예요"); } if (sn.Contains("역마")) { c += 0.1; r.Notes.Add("역마 · 움직일수록 풀려요"); } if (sn.Contains("화개")) r.Notes.Add("화개 · 혼자 집중하는 일이 잘돼요");
		if (tb == a.V1 || tb == a.V2) { w -= 0.3; r.Notes.Add("공망 · 결과를 서두르기보다 비우고 정리하기 좋아요"); }
		string sg = Stage(dm, tb); if (sg == "장생" || sg == "건록" || sg == "제왕" || sg == "관대") h += 0.4; else if (sg == "병" || sg == "사" || sg == "절") h -= 0.35; if (a.E[BE(tb)] < 7) h += 0.25; else if (a.E[BE(tb)] > 38) h -= 0.35;
		r.Raw = new[] { l, w, c, h }; Finish(p, r, tb, ts); return r;
	}
	private static void Finish(Pil p, LuckR r, int tb, int ts)
	{
		double av = 0; for (int i = 0; i < 4; i++) { r.S[i] = Star(r.Raw[i]); av += r.Raw[i]; } av = av / 4 * 1.25 + r.F * 0.15; r.Total = Star(av); r.P100 = Math.Max(8, Math.Min(97, (int)Math.Round(55 + av * 25)));
		if (tb < 0) return; An a = Look(p); double[] e = (double[])a.E.Clone(); e[SE(ts)] += 8; e[BE(tb)] += 12; int mn = 0, mx = 0; for (int i = 0; i < 5; i++) { if (e[i] < e[mn]) mn = i; if (e[i] > e[mx]) mx = i; }
		r.Organs = "약한 " + EN[mn] + " 기운 → " + Organ[mn] + " 관리" + (e[mx] >= 38 && mx != mn ? " · 넘치는 " + EN[mx] + " 기운 → " + Organ[mx] + " 과로 주의" : "");
	}
	// 좋은 때에는 좋은 까닭을, 조심할 때에는 조심할 까닭을 골라 한 줄로 알려 줘요
	private static bool BadNote(string n) { return n.IndexOf("와 충") >= 0 || n.IndexOf("과 충") >= 0 || n.IndexOf("와 형") >= 0 || n.IndexOf("원진") >= 0 || n.IndexOf("공망") >= 0; }
	public static string Reason(Pil p, LuckR q, int target, bool good, bool full)
	{
		foreach (string n in q.Notes) if (BadNote(n) != good) return full ? n : n.Split('·')[0].Trim(); An a = Look(p); int s = SE(target % 10), b = BE(target % 12), e = good ? (a.Fav[b] >= a.Fav[s] ? b : s) : (a.Fav[b] <= a.Fav[s] ? b : s); double f = a.Fav[e];
		if (good) return f > 0 ? EN[e] + " 기운이 들어와 " + (full ? "내 편이 돼 줘요. 중요한 연락과 결정을 이때 해 보세요" : "힘이 돼요") : "무난하게 흘러가요"; return f < 0 ? EN[e] + " 기운이 많아 " + (full ? "힘이 빠지기 쉬워요. 단순한 일이나 휴식으로 채워요" : "부담이 돼요") : "힘이 평소보다 옅어요";
	}
	// 여러 기운을 비중대로 섞어요 (오늘 = 날 65 · 달 20 · 해 15 처럼)
	public static LuckR Blend(Pil p, int gender, int[] target, double[] weight)
	{
		LuckR r = new LuckR(); double sw = 0; for (int k = 0; k < target.Length; k++) { LuckR q = Luck(p, gender, target[k]); if (k == 0) { r.G1 = q.G1; r.G2 = q.G2; r.Strong = q.Strong; r.Notes = q.Notes; } for (int i = 0; i < 4; i++) r.Raw[i] += q.Raw[i] * weight[k]; r.F += q.F * weight[k]; sw += weight[k]; }
		for (int i = 0; i < 4; i++) r.Raw[i] /= sw; r.F /= sw; Finish(p, r, target[0] % 12, target[0] % 10); return r;
	}
	// 그 날짜의 일진 번호 (정오 기준)
	public static int DayIdx(DateTime d) { return (((54 + (int)(d.Date - new DateTime(2000, 1, 1)).TotalDays) % 60) + 60) % 60; }
	public static int MonthIdx(DateTime d) { return Calc(d.Date.AddHours(12), false, 0, 0).M; }
	public static int YearIdx(DateTime d) { return Calc(d.Date.AddHours(12), false, 0, 0).Y; }
	public static int HourIdx(int day, int hb) { return Combine((day % 10 % 5 * 2 + hb) % 10, hb); }

	// ───── 토정비결 작괘 (태세수 = 중천수끼리 · 월건수 = 선천수끼리 · 일진수 = 선천수 + 중천수) ─────
	private static readonly int[] SunS = { 9, 8, 7, 6, 5, 9, 8, 7, 6, 5 }, SunB = { 9, 8, 7, 6, 5, 4, 9, 8, 7, 6, 5, 4 }, MidS = { 11, 10, 9, 8, 7, 11, 10, 9, 8, 7 }, MidB = { 9, 11, 8, 8, 11, 7, 7, 11, 10, 10, 11, 9 };
	public sealed class Tj { public int Age, A, C, D, No, YearIdx, MonIdx, DayIdx, LunM, LunD; public bool Big; }
	public static Tj Tojeong(DateTime solarBirth, int year)
	{
		System.Globalization.KoreanLunisolarCalendar kc = new System.Globalization.KoreanLunisolarCalendar(); int ly = kc.GetYear(solarBirth), mi = kc.GetMonth(solarBirth), lp = kc.GetLeapMonth(ly), lm = lp > 0 && mi >= lp ? mi - 1 : mi, ld = kc.GetDayOfMonth(solarBirth);
		Tj t = new Tj { LunM = lm, LunD = ld, Age = year - ly + 1, YearIdx = ((year - 4) % 60 + 60) % 60 }; int lq = kc.GetLeapMonth(year), ix = lq > 0 && lm >= lq ? lm + 1 : lm, dn = kc.GetDaysInMonth(year, ix); t.Big = dn == 30;
		t.MonIdx = Combine((t.YearIdx % 10 % 5 * 2 + 2 + lm - 1) % 10, (lm + 1) % 12); t.DayIdx = DayIdx(kc.ToDateTime(year, ix, Math.Min(ld, dn), 12, 0, 0, 0));
		int ty = MidS[t.YearIdx % 10] + MidB[t.YearIdx % 12], tm = SunS[t.MonIdx % 10] + SunB[t.MonIdx % 12], td = SunS[t.DayIdx % 10] + MidB[t.DayIdx % 12];
		t.A = (t.Age + ty) % 8; if (t.A == 0) t.A = 8; t.C = (dn + tm) % 6; if (t.C == 0) t.C = 6; t.D = (ld + td) % 3; if (t.D == 0) t.D = 3; t.No = t.A * 100 + t.C * 10 + t.D; return t;
	}
}
