using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

// ── 시청 철거 대작전 : 1) 낡은 구청사를 미사일·운석·연속포·폭격기로 철거 2) 그 자리 뒤편에 신청사를 층층이 올려요 (블록 약식 모형, 실제 설계도 아님) ──
internal sealed class CityHallGame : MiniGame
{
	private const int N = 28, HH = 14, KS = 2, NF = 56, HF = 28; private const float S = 12f, OX = 200f, OY = 352f, EL = 0.6f, U = 0.5f;
	private sealed class Blk { public int X, Y, Z; public Color C; public float Hp, Max; public byte K; public bool Win, Roof; public float Dp, Fire; }
	private sealed class Fall { public Blk B; public float Y, Vy; }
	private sealed class Deb { public float X, Y, Z, Vx, Vy, Vz, Life, Sz; public Color C; }
	private sealed class Puff { public float X, Y, Z, Age, Life, R; }
	private sealed class Rub { public float X, Z, Sz; public Color C; }
	private sealed class Crk { public float X, Z; public float[] A = new float[7], L = new float[7]; public float Age; }
	private readonly List<Rub> rubs = new List<Rub>(); private readonly List<Crk> cracks = new List<Crk>(); private int glassSnd;
	private sealed class Ball { public float X, Y, Z, R, Age; }
	private sealed class Shot { public int Kind; public float T, Dur; public PointF From; public float Tx, Ty, Tz, R, Pow; public List<PointF> Tr = new List<PointF>(); public PointF Cur; }
	private sealed class Plane { public float X, Y, Vx, Dir; public float Tx, Tz, Ty; public float[] Ks; public bool[] Done; }
	private Blk[,,] grid = new Blk[NF, HF, NF]; private readonly List<Blk> all = new List<Blk>(), vis = new List<Blk>();
	private readonly List<Fall> falls = new List<Fall>(); private readonly List<Deb> debs = new List<Deb>(); private readonly List<Puff> puffs = new List<Puff>(); private readonly List<Ball> balls = new List<Ball>(); private readonly List<Shot> shots = new List<Shot>(); private readonly List<Plane> planes = new List<Plane>();
	private float yaw, yawT, cs = 1f, sn = 0f, builtYaw = 99f, msgT, wonT, ringT; private string msg = ""; private bool dirty = true, sceneDirty = true, won; private int hallTotal, hallAlive, weapon, kills, combo, phase, buildStep, buildClicks; private float phaseT, popT; private float comboT;
	private readonly float[] cd = new float[8]; private static readonly float[] CdMax = { 0.55f, 6f, 2.2f, 8f, 14f, 32f, 10f, 24f }; private static readonly string[] WName = { "미사일", "운석", "연속포", "폭격기", "허리케인", "핵폭탄", "철퇴", "지진" }; private static readonly float[] WR = { 2.6f, 4.4f, 1.6f, 2.2f, 3.6f, 9f, 3.4f, 0f };
	private sealed class Wreck { public float X, Y, Z, T; public int Hit; public float Sx, Sz; }
	private readonly List<Wreck> wrecks = new List<Wreck>(); private float quakeT, qkT;
	private sealed class Storm { public float X, Z, Dx, Dz, Age, Life, Tick; }
	private readonly List<float[]> bq = new List<float[]>(); private readonly List<Blk> burn = new List<Blk>(); private float bqT, brT;
	private readonly List<Storm> storms = new List<Storm>(); private float nukeT, nx, ny, nz;
	private bool aimOk; private float ax, ay, az; private static MemBuf scene, skyBuf; private readonly float sinE = (float)Math.Sin(EL), cosE = (float)Math.Cos(EL);
	public override bool Crosshair { get { return true; } }
	public override string Costume { get { return "군복_공군"; } }
	public override string Name { get { return "시청 철거 대작전"; } }
	public override string Key { get { return "hall"; } }
	public override string Desc { get { return "구청사를 부수고 새로 지어요"; } }
	public override string Help { get { return "① 철거: 클릭으로 발사 · 1~8(아래 버튼)로 무기 바꾸기 · A/D 또는 ◀▶로 화면 돌리기\n건물 아래를 부수면 위쪽이 통째로 무너져요 · 88% 이상 부수면 ② 건설!\n② 건설: 마구 클릭하면 신청사가 한 층씩 올라가요 (10층) · 60초 안에 준공하면 보너스\n※ 회색 기둥은 단단해요 · 빨간 통은 폭발해서 주변까지 불타요"; } }
	public override string RightText { get { return phase == 0 ? Pct() + "%" : buildStep + "/10층"; } }
	private int Pct() { return hallTotal <= 0 ? 0 : (int)Math.Round(100.0 * (hallTotal - hallAlive) / hallTotal); }
	public override void Icon(Graphics g, float cx, float cy)
	{
		using (SolidBrush b = new SolidBrush(Color.FromArgb(220, 222, 230))) { g.FillRectangle(b, cx - 13, cy - 6, 26, 22); g.FillRectangle(b, cx - 6, cy - 16, 12, 10); }
		using (SolidBrush b = new SolidBrush(Color.FromArgb(120, 150, 190))) for (int i = 0; i < 3; i++) g.FillRectangle(b, cx - 10 + i * 8, cy, 5, 5);
		using (SolidBrush b = new SolidBrush(Color.FromArgb(255, 150, 40))) g.FillEllipse(b, cx + 2, cy - 18, 16, 16); using (SolidBrush b = new SolidBrush(Color.FromArgb(255, 230, 90))) g.FillEllipse(b, cx + 6, cy - 14, 8, 8);
	}
	// ── 모형 만들기 ──────────────────────────────────────────────
	private void Put(int x, int y, int z, Color c, byte k, float hp, bool win, bool roof)
	{
		for (int sy = 0; sy < KS; sy++) for (int sx = 0; sx < KS; sx++) for (int sz = 0; sz < KS; sz++) PutF(x * KS + sx, y * KS + sy, z * KS + sz, c, k, hp, win && sy == 0, roof);
	}
	private void PutF(int x, int y, int z, Color c, byte k, float hp, bool win, bool roof)
	{
		if (x < 0 || z < 0 || y < 0 || x >= NF || z >= NF || y >= HF || grid[x, y, z] != null) return;
		int h = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791); int v = ((h & 7) - 3); Color cc = Color.FromArgb(Math.Max(0, Math.Min(255, c.R + v)), Math.Max(0, Math.Min(255, c.G + v)), Math.Max(0, Math.Min(255, c.B + v)));
		Blk b = new Blk { X = x, Y = y, Z = z, C = cc, Hp = hp, Max = hp, K = k, Win = win, Roof = roof }; grid[x, y, z] = b; all.Add(b); if (k == 0) hallTotal++;
	}
	private void Shell(int x0, int z0, int w, int d, int y0, int h, Color wall, Color roof, byte k, float hp, int winMode)
	{
		for (int y = y0; y < y0 + h; y++) for (int x = x0; x < x0 + w; x++) for (int z = z0; z < z0 + d; z++)
		{
			bool per = x == x0 || z == z0 || x == x0 + w - 1 || z == z0 + d - 1, top = y == y0 + h - 1; if (!per && !top) continue;
			bool win = !top && per && y > y0 - (winMode == 2 ? 0 : 0) && ((winMode == 1 && y >= y0 + 1 && (x + z) % 2 == 0) || (winMode == 2 && y >= y0 + 1 && (x + z) % 2 == 0));
			Put(x, y, z, top ? roof : wall, k, hp, win, top);
		}
	}
	private void Tree(int x, int z) { Put(x, 0, z, Color.FromArgb(120, 84, 52), 2, 0.5f, false, false); Put(x, 1, z, Color.FromArgb(120, 84, 52), 2, 0.5f, false, false); Color gc = Color.FromArgb(70, 160, 78); for (int dx = -1; dx <= 1; dx++) for (int dz = -1; dz <= 1; dz++) Put(x + dx, 2, z + dz, gc, 2, 0.5f, false, false); Put(x, 3, z, Color.FromArgb(86, 176, 92), 2, 0.5f, false, false); }
	private void Car(int x, int z, bool alongX, Color c) { Put(x, 0, z, c, 3, 0.6f, false, false); Put(alongX ? x + 1 : x, 0, alongX ? z : z + 1, c, 3, 0.6f, false, false); Put(x, 1, z, Color.FromArgb(150, 190, 220), 3, 0.6f, false, false); }
	private void Build()
	{
		grid = new Blk[NF, HF, NF]; all.Clear(); hallTotal = 0; bq.Clear(); burn.Clear(); bqT = brT = 0f;
		// 항공사진의 구청사 단지: 길쭉한 4층 본관(옥상은 연둣빛 · 설비 상자) + 뒤쪽 높은 흰 건물 + 오른쪽 별관 + 앞쪽 오른편 초록 지붕 건물 + 앞마당 주차장과 원형 화단
		Color cream = Color.FromArgb(222, 216, 196), gr = Color.FromArgb(150, 196, 140), white = Color.FromArgb(238, 240, 242), dk = Color.FromArgb(82, 88, 104);
		Shell(4, 12, 20, 8, 0, 4, cream, gr, 0, 0.5f, 1);                                      // 본관
		foreach (int bx in new[] { 8, 9, 15, 16, 20 }) Put(bx, 4, 15, Color.FromArgb(120, 170, 190), 0, 0.5f, false, true);   // 옥상 설비
		Put(18, 4, 14, Color.FromArgb(120, 170, 190), 0, 0.5f, false, true); Put(18, 5, 14, Color.FromArgb(120, 120, 126), 0, 0.5f, false, false);
		for (int x = 11; x < 17; x++) for (int z = 20; z < 22; z++) Put(x, 2, z, Color.FromArgb(176, 170, 158), 0, 0.6f, false, true);   // 현관 지붕
		for (int x = 11; x < 17; x++) Put(x, 3, 21, Color.FromArgb(60, 110, 200), 0, 0.6f, false, false);   // 파란 현관 간판
		foreach (int px in new[] { 11, 16 }) for (int y = 0; y < 2; y++) Put(px, y, 21, Color.FromArgb(226, 222, 212), 0, 0.6f, false, false);
		Shell(8, 3, 12, 7, 0, 10, white, dk, 0, 0.6f, 1);                                      // 뒤쪽 높은 건물 (옥상 태양광 패널)
		Shell(21, 5, 7, 6, 0, 5, white, dk, 0, 0.6f, 1); for (int x = 23; x < 26; x++) Put(x, 3, 10, Color.FromArgb(214, 168, 50), 0, 0.6f, false, false);   // 별관과 금색 간판
		Shell(22, 19, 6, 6, 0, 4, Color.FromArgb(236, 236, 230), Color.FromArgb(92, 172, 112), 0, 0.6f, 1);   // 앞쪽 오른편 건물
		Shell(0, 4, 5, 6, 0, 5, Color.FromArgb(232, 190, 170), Color.FromArgb(150, 120, 110), 1, 0.7f, 1);   // 주변 건물
		Shell(0, 20, 5, 6, 0, 3, Color.FromArgb(196, 220, 196), Color.FromArgb(120, 150, 120), 1, 0.7f, 1);
		for (int a = 0; a < 16; a++) { double an = a * Math.PI / 8; Put(13 + (int)Math.Round(Math.Cos(an) * 2.6), 0, 24 + (int)Math.Round(Math.Sin(an) * 2.0), Color.FromArgb(96, 176, 96), 2, 0.5f, false, false); }   // 원형 화단
		Put(13, 0, 24, Color.FromArgb(226, 190, 80), 2, 0.5f, false, false);
		for (int i = 0; i < 5; i++) Put(26, i, 17, Color.FromArgb(200, 200, 205), 2, 0.5f, false, false); Put(25, 4, 17, Color.FromArgb(220, 70, 70), 2, 0.5f, false, false);   // 깃대
		int[,] ts = { { 6, 22 }, { 9, 23 }, { 19, 23 }, { 5, 11 }, { 22, 12 }, { 3, 18 }, { 20, 26 }, { 8, 26 }, { 26, 14 }, { 1, 12 } };
		for (int i = 0; i < ts.GetLength(0); i++) Tree(ts[i, 0], ts[i, 1]);
		Color[] cc = { Color.FromArgb(220, 70, 70), Color.FromArgb(70, 120, 220), Color.FromArgb(240, 200, 60), Color.FromArgb(240, 240, 240), Color.FromArgb(60, 60, 70) };
		for (int i = 0; i < 4; i++) Car(5 + i * 3, 23 + (i % 2) * 2, true, cc[(i + 2) % 5]);          // 앞마당 주차장
		for (int i = 0; i < 3; i++) Car(17 + i * 3, 23 + (i % 2) * 2, true, cc[(i + 1) % 5]);
		for (int i = 0; i < 4; i++) Car(5 + i * 4, 10, true, cc[i % 5]);
		foreach (int[] bp in new[] { new[] { 9, 0, 21 }, new[] { 18, 0, 21 }, new[] { 19, 0, 21 }, new[] { 18, 1, 21 }, new[] { 7, 0, 5 }, new[] { 7, 1, 5 }, new[] { 2, 0, 16 }, new[] { 24, 0, 17 }, new[] { 6, 0, 8 }, new[] { 21, 0, 15 } }) Put(bp[0], bp[1], bp[2], Color.FromArgb(206, 50, 44), 4, 0.3f, false, false);   // 폭발 드럼통
		foreach (Blk pb in all) if (pb.K == 0 && pb.Y < 2 * KS && !pb.Roof && ((pb.X / KS + pb.Z / KS) % 4 == 0)) { pb.C = Color.FromArgb(150, 152, 160); pb.Hp = pb.Max = 1.7f; pb.Win = false; }   // 철근콘크리트 기둥 (잘 안 부서져요)
		hallAlive = hallTotal;
	}
	private static readonly Color NewWall = Color.FromArgb(236, 238, 242), NewGlass = Color.FromArgb(206, 220, 234), NewRoof = Color.FromArgb(150, 160, 176);
	private void NewLayer(int y)
	{
		// 신청사: 2층까지 노란빛 넓은 기단 위에 회색 10층 건물, 가운데에 미륵사지 석탑처럼 층층이 좁아지는 홈, 옆에 4층 의회 건물, 앞쪽엔 정원과 벚나무
		bool pod = y <= 1, slab = y == 1 || y == 9; int x0 = pod ? 4 : 8, z0 = 3, w = pod ? 18 : 12, d = pod ? 11 : 7;
		int nw = y <= 3 ? 6 : (y <= 5 ? 4 : 2), nd = y <= 3 ? 2 : (y <= 6 ? 3 : 4), ncx = 14;   // 홈의 너비·깊이 (위로 갈수록 좁고 깊어져요)
		Func<int, int, bool> inF = delegate(int x, int z) { if (x < x0 || x >= x0 + w || z < z0 || z >= z0 + d) return false; if (!pod && y < 9 && z >= z0 + d - nd && x >= ncx - nw / 2 && x < ncx + nw / 2) return false; return true; };
		Color pw = Color.FromArgb(228, 206, 140), tw = Color.FromArgb(172, 176, 184), tg = Color.FromArgb(146, 168, 196);
		for (int x = x0; x < x0 + w; x++) for (int z = z0; z < z0 + d; z++)
		{
			if (!inF(x, z)) continue; bool per = !inF(x - 1, z) || !inF(x + 1, z) || !inF(x, z - 1) || !inF(x, z + 1); if (!per && !slab) continue;
			Color c = slab ? (y == 9 ? Color.FromArgb(96, 102, 116) : Color.FromArgb(214, 196, 150)) : (pod ? pw : ((x % 2 == 0) ? tw : tg));
			Put(x, y, z, c, 4, 99f, !slab && per && y >= 1 && (x + z) % 2 == 0, slab);
		}
		if (y <= 3) { for (int x = 22; x < 28; x++) for (int z = 6; z < 11; z++) { bool per = x == 22 || z == 6 || x == 27 || z == 10; if (!per && y < 3) continue; Put(x, y, z, y == 3 ? Color.FromArgb(110, 116, 128) : Color.FromArgb(206, 210, 216), 4, 99f, per && y >= 1 && (x + z) % 2 == 0, y == 3); } if (y == 2) for (int x = 24; x < 27; x++) Put(x, 2, 11, Color.FromArgb(214, 168, 50), 4, 99f, false, false); }
		if (y == 0)
		{
			for (int x = 6; x < 20; x++) for (int z = 14; z < 19; z++) if ((x + z) % 3 != 0 || z == 14) Put(x, 0, z, Color.FromArgb(120, 184, 104), 4, 99f, false, true);   // 앞 정원 잔디
			foreach (int[] t in new[] { new[] { 8, 16 }, new[] { 11, 17 }, new[] { 15, 16 }, new[] { 18, 18 }, new[] { 23, 14 }, new[] { 25, 16 } }) { Put(t[0], 1, t[1], Color.FromArgb(120, 84, 52), 4, 99f, false, false); for (int dx = -1; dx <= 1; dx++) for (int dz = -1; dz <= 1; dz++) Put(t[0] + dx, 2, t[1] + dz, Color.FromArgb(250, 232, 238), 4, 99f, false, false); }   // 벚나무
		}
		if (y == 9) { for (int k = 10; k < 13; k++) Put(16, k, 4, Color.FromArgb(200, 70, 70), 4, 99f, false, false); Put(11, 10, 5, Color.FromArgb(96, 140, 190), 4, 99f, false, true); Put(12, 10, 5, Color.FromArgb(96, 140, 190), 4, 99f, false, true); }
	}
	public override void Reset()
	{
		Build(); rubs.Clear(); cracks.Clear(); glassSnd = 0; falls.Clear(); debs.Clear(); puffs.Clear(); balls.Clear(); shots.Clear(); planes.Clear(); storms.Clear(); nukeT = 0f; Fx.Clear(); yaw = yawT = 0.55f; builtYaw = 99f; dirty = true; sceneDirty = true; Score = 0; Over = false; won = false; wonT = 0f; weapon = 0; combo = 0; comboT = 0f; kills = 0; msg = ""; msgT = 0f; phase = 0; buildStep = 0; buildClicks = 0; phaseT = 0f; popT = 0f;
		for (int i = 0; i < 8; i++) cd[i] = 0f; wrecks.Clear(); quakeT = 0f; qkT = 0f;
	}
	// ── 투영 ──────────────────────────────────────────────────
	private PointF Pr(float x, float y, float z) { float dx = x - N / 2f, dz = z - N / 2f, rx = dx * cs - dz * sn, rz = dx * sn + dz * cs; return new PointF(OX + rx * S, OY + rz * sinE * S - y * cosE * S); }
	private float Depth(float x, float y, float z) { float dx = x - N / 2f, dz = z - N / 2f; float rz = dx * sn + dz * cs; return y * sinE + rz * cosE; }
	private bool Ground(float sx, float sy, out float gx, out float gz) { float rx = (sx - OX) / S, rz = (sy - OY) / (sinE * S); gx = rx * cs + rz * sn + N / 2f; gz = -rx * sn + rz * cs + N / 2f; return gx > -1 && gz > -1 && gx < N + 1 && gz < N + 1; }
	private static readonly float[] Shade = { 0.84f, 0.66f, 0.76f, 0.58f };   // +x, -x, +z, -z
	private static readonly int[] Nx = { 1, -1, 0, 0 }, Nz = { 0, 0, 1, -1 };
	private readonly PointF[][] fp = { new PointF[4], new PointF[4], new PointF[4], new PointF[4], new PointF[4] }; private readonly float[] fs = new float[5]; private readonly int[] fk = new int[5];   // 면: 0~3 옆, 4 윗면
	private PointF Pf(float x, float y, float z) { return Pr(x * U, y * U, z * U); }
	private int Faces(float x, float y, float z, bool[] open)
	{
		int n = 0;
		if (open[4]) { fp[n][0] = Pf(x, y + 1, z); fp[n][1] = Pf(x + 1, y + 1, z); fp[n][2] = Pf(x + 1, y + 1, z + 1); fp[n][3] = Pf(x, y + 1, z + 1); fs[n] = 1f; fk[n] = 4; n++; }
		for (int s = 0; s < 4; s++)
		{
			if (!open[s]) continue; float nrz = Nx[s] * sn + Nz[s] * cs; if (nrz <= 0.001f) continue;
			if (s == 0) { fp[n][0] = Pf(x + 1, y, z); fp[n][1] = Pf(x + 1, y, z + 1); fp[n][2] = Pf(x + 1, y + 1, z + 1); fp[n][3] = Pf(x + 1, y + 1, z); }
			else if (s == 1) { fp[n][0] = Pf(x, y, z); fp[n][1] = Pf(x, y, z + 1); fp[n][2] = Pf(x, y + 1, z + 1); fp[n][3] = Pf(x, y + 1, z); }
			else if (s == 2) { fp[n][0] = Pf(x, y, z + 1); fp[n][1] = Pf(x + 1, y, z + 1); fp[n][2] = Pf(x + 1, y + 1, z + 1); fp[n][3] = Pf(x, y + 1, z + 1); }
			else { fp[n][0] = Pf(x, y, z); fp[n][1] = Pf(x + 1, y, z); fp[n][2] = Pf(x + 1, y + 1, z); fp[n][3] = Pf(x, y + 1, z); }
			fs[n] = Shade[s]; fk[n] = s; n++;
		}
		return n;
	}
	private readonly SolidBrush shb = new SolidBrush(Color.White); private bool pickStale = true; private float pmx = -1f, pmy = -1f;
	private readonly bool[] op = new bool[5], opAll = { true, true, true, true, true };
	private bool Empty(int x, int y, int z) { return x < 0 || z < 0 || y < 0 || x >= NF || z >= NF || y >= HF || grid[x, y, z] == null; }
	private void Rebuild()
	{
		cs = (float)Math.Cos(yaw); sn = (float)Math.Sin(yaw); builtYaw = yaw; vis.Clear();
		foreach (Blk b in all) { bool ex = Empty(b.X, b.Y + 1, b.Z); for (int s = 0; s < 4 && !ex; s++) ex = Empty(b.X + Nx[s], b.Y, b.Z + Nz[s]); if (!ex) continue; b.Dp = Depth((b.X + 0.5f) * U, (b.Y + 0.5f) * U, (b.Z + 0.5f) * U); vis.Add(b); }
		vis.Sort((a, c) => a.Dp.CompareTo(c.Dp)); dirty = false; sceneDirty = true; pickStale = true;
	}
	private static Color Mul(Color c, float f, int a = 255) { return Color.FromArgb(a, Math.Min(255, (int)(c.R * f)), Math.Min(255, (int)(c.G * f)), Math.Min(255, (int)(c.B * f))); }
	// 처음 열 때 끊기지 않게, 앱이 한가할 때 장면 만들기를 한 번 미리 돌려 둬요 (임시 인스턴스라 실제 게임과 겹치지 않아요)
	public void Warm() { try { Reset(); using (Bitmap bm = new Bitmap((int)W, (int)H)) using (Graphics g = Graphics.FromImage(bm)) Draw(g, 0.0); ClearCache(); } catch { } }
	public static void ClearCache() { if (scene != null) scene.Dispose(); scene = null; if (skyBuf != null) skyBuf.Dispose(); skyBuf = null; }
	private unsafe void RenderScene(float sc)
	{
		int pw = (int)Math.Round(W * sc), ph = (int)Math.Round(H * sc);
		if (scene == null || scene.W != pw || scene.H != ph)
		{
			// 하늘·구름·먼 산은 돌려도 그대로라 한 번만 그려 둬요
			ClearCache(); scene = new MemBuf(pw, ph); skyBuf = new MemBuf(pw, ph);
			using (Graphics g = Graphics.FromImage(skyBuf.Bmp))
			{
			g.ScaleTransform(sc, sc); g.SmoothingMode = SmoothingMode.None;
			using (LinearGradientBrush sky = new LinearGradientBrush(new RectangleF(0, 0, W, 300), Color.FromArgb(130, 190, 246), Color.FromArgb(220, 238, 248), 90f)) g.FillRectangle(sky, 0, 0, W, 300);
			using (SolidBrush b = new SolidBrush(Color.FromArgb(214, 232, 214))) g.FillRectangle(b, 0, 300, W, H - 300);
			g.SmoothingMode = SmoothingMode.AntiAlias;
			using (SolidBrush b = new SolidBrush(Color.FromArgb(150, 255, 255, 255))) { g.FillEllipse(b, 40, 80, 90, 24); g.FillEllipse(b, 70, 70, 60, 26); g.FillEllipse(b, 270, 110, 100, 24); g.FillEllipse(b, 300, 100, 56, 24); }
			using (SolidBrush b = new SolidBrush(Color.FromArgb(150, 130, 168, 150))) g.FillPolygon(b, new[] { new PointF(0, 250), new PointF(60, 218), new PointF(110, 190), new PointF(150, 176), new PointF(196, 196), new PointF(250, 220), new PointF(320, 200), new PointF(400, 236), new PointF(400, 280), new PointF(0, 280) });   // 미륵산 느낌의 먼 산
			using (SolidBrush b = new SolidBrush(Color.White)) { for (int k = 4; k >= 0; k--) { b.Color = Color.FromArgb(k == 0 ? 235 : 26, 255, 244, 190); float rr = k == 0 ? 17f : 17f + k * 12f; g.FillEllipse(b, 330 - rr, 62 - rr, rr * 2, rr * 2); } b.Color = Color.FromArgb(120, 150, 170, 196); int[] sh = { 8, 22, 14, 30, 18, 12, 26, 16, 10, 24 }; for (int k = 0; k < 10; k++) g.FillRectangle(b, 6 + k * 41, 280 - sh[k], 20 + (k % 3) * 6, sh[k] + 2); }
			}
		}
		Buffer.MemoryCopy((void*)skyBuf.Bits, (void*)scene.Bits, (long)pw * ph * 4, (long)pw * ph * 4);
		using (Graphics g = Graphics.FromImage(scene.Bmp))
		{
			g.ScaleTransform(sc, sc); g.SmoothingMode = SmoothingMode.None;
			PointF[] outer = { Pr(-8, 0, -8), Pr(N + 8, 0, -8), Pr(N + 8, 0, N + 8), Pr(-8, 0, N + 8) }; using (SolidBrush b = new SolidBrush(Color.FromArgb(150, 196, 120))) g.FillPolygon(b, outer);
			PointF[] inner = { Pr(0, 0, 0), Pr(N, 0, 0), Pr(N, 0, N), Pr(0, 0, N) }; using (SolidBrush b = new SolidBrush(Color.FromArgb(172, 208, 132))) g.FillPolygon(b, inner);
			FillRect(g, 3, 12, 24, 24, Color.FromArgb(222, 214, 196)); FillRect(g, 0, 24, N, N, Color.FromArgb(120, 124, 132)); FillRect(g, 5.5f, 1f, 21.5f, 11.5f, Color.FromArgb(176, 170, 158)); FillRect(g, 6.5f, 1.8f, 20.5f, 10.8f, Color.FromArgb(198, 194, 184));
			{ Random gr = new Random(7); using (SolidBrush b = new SolidBrush(Color.FromArgb(90, 116, 170, 96))) for (int k = 0; k < 90; k++) { float gx = (float)gr.NextDouble() * (N + 12) - 6, gz = (float)gr.NextDouble() * (N + 12) - 6; if (gx > 1 && gx < N - 1 && gz > 1 && gz < N - 1) continue; PointF gp = Pr(gx, 0, gz); g.FillRectangle(b, gp.X, gp.Y, 3, 2); g.FillRectangle(b, gp.X + 4, gp.Y - 2, 2, 3); } }
			for (int i = 0; i < 9; i++) FillRect(g, 1 + i * 3f, 25.9f, 2.2f + i * 3f, 26.1f, Color.FromArgb(240, 240, 232));
			g.Flush(System.Drawing.Drawing2D.FlushIntention.Sync);
			for (int i = 0; i < vis.Count; i++)
			{
				Blk b = vis[i]; op[4] = Empty(b.X, b.Y + 1, b.Z); for (int s = 0; s < 4; s++) op[s] = Empty(b.X + Nx[s], b.Y, b.Z + Nz[s]);
				int n = Faces(b.X, b.Y, b.Z, op); float dm = b.Hp < b.Max * 0.99f ? 0.78f + 0.22f * Math.Max(0f, b.Hp / b.Max) : 1f;
				for (int f = 0; f < n; f++)
				{
					Px.Quad(scene.Bits, pw, ph, sc, fp[f], Mul(b.C, fs[f] * dm));
					if (b.Win && fk[f] < 4) { PointF[] q = fp[f]; PointF a0 = Lerp(q[0], q[1], 0.2f), a1 = Lerp(q[0], q[1], 0.8f), b0 = Lerp(q[3], q[2], 0.2f), b1 = Lerp(q[3], q[2], 0.8f); winQ[0] = Lerp(a0, b0, 0.25f); winQ[1] = Lerp(a1, b1, 0.25f); winQ[2] = Lerp(a1, b1, 0.75f); winQ[3] = Lerp(a0, b0, 0.75f); Px.Quad(scene.Bits, pw, ph, sc, winQ, Mul(Color.FromArgb(96, 130, 176), fs[f])); }
				}
			}
		}
		sceneDirty = false;
	}
	private readonly PointF[] winQ = new PointF[4];
	private static PointF Lerp(PointF a, PointF b, float t) { return new PointF(a.X + (b.X - a.X) * t, a.Y + (b.Y - a.Y) * t); }
	private void FillRect(Graphics g, float x0, float z0, float x1, float z1, Color c) { PointF[] p = { Pr(x0, 0, z0), Pr(x1, 0, z0), Pr(x1, 0, z1), Pr(x0, 0, z1) }; using (SolidBrush b = new SolidBrush(c)) g.FillPolygon(b, p); }
	// ── 조준·발사 ─────────────────────────────────────────────
	private void Pick(float mx, float my)
	{
		aimOk = false; if (my < 50 || my > 520) return;
		for (int i = vis.Count - 1; i >= 0; i--)
		{
			Blk b = vis[i]; op[4] = Empty(b.X, b.Y + 1, b.Z); for (int s = 0; s < 4; s++) op[s] = Empty(b.X + Nx[s], b.Y, b.Z + Nz[s]); int n = Faces(b.X, b.Y, b.Z, op);
			for (int f = 0; f < n; f++) if (Inside(fp[f], mx, my)) { aimOk = true; ax = (b.X + 0.5f) * U; ay = (b.Y + 0.5f) * U; az = (b.Z + 0.5f) * U; return; }
		}
		float gx, gz; if (Ground(mx, my, out gx, out gz)) { aimOk = true; ax = gx; ay = 0f; az = gz; }
	}
	private static bool Inside(PointF[] p, float x, float y) { bool c = false; for (int i = 0, j = p.Length - 1; i < p.Length; j = i++) if (((p[i].Y > y) != (p[j].Y > y)) && (x < (p[j].X - p[i].X) * (y - p[i].Y) / (p[j].Y - p[i].Y) + p[i].X)) c = !c; return c; }
	public override void Click(float x, float y)
	{
		if (Over || won) return;
		if (phase == 1) { if (y < 526f) Build1(); else { if (y > 470f && (x < 50f || x > 350f)) yawT += x < 50f ? -0.5f : 0.5f; } return; }
		if (y >= 526f) { int i = (int)((x - 6f) / 49f); if (i >= 0 && i < 8) { weapon = i; Sfx.Play("tick"); } return; }
		if (y > 470f && (x < 50f || x > 350f)) { yawT += x < 50f ? -0.5f : 0.5f; Sfx.Play("tick"); return; }
		Pick(x, y); if (aimOk) Fire(ax, ay, az);
	}
	public override void Press(Keys k)
	{
		if (phase == 1 && !Over && !won && k == Keys.Space) { Build1(); return; }
		if (k >= Keys.D1 && k <= Keys.D8) weapon = k - Keys.D1; else if (k >= Keys.NumPad1 && k <= Keys.NumPad8) weapon = k - Keys.NumPad1;
		else if (k == Keys.Left || k == Keys.A) yawT -= 0.4f; else if (k == Keys.Right || k == Keys.D) yawT += 0.4f;
	}
	private void Build1()
	{
		if (buildStep >= 10) return; buildClicks++; popT = 0.12f; Sfx.Play("tick"); Score += 1;
		if (buildClicks >= 4) { buildClicks = 0; NewLayer(buildStep); buildStep++; Score += 8; Shake = Math.Max(Shake, 0.12f); Sfx.Play("ok"); dirty = true; PointF c = Pr(14f, buildStep, 6f); Fx.Burst(c.X, c.Y, Color.FromArgb(255, 236, 160), 8); for (int i = 0; i < 3 && puffs.Count < 70; i++) puffs.Add(new Puff { X = 8f + (float)Rnd.NextDouble() * 12f, Y = buildStep - 0.5f, Z = 2f + (float)Rnd.NextDouble() * 8f, Life = 1.0f, R = 1.1f }); msg = buildStep + "층 완성!"; msgT = 0.6f; }
	}
	private void Fire(float tx, float ty, float tz)
	{
		if (cd[weapon] > 0f) { msg = WName[weapon] + " 재장전 중…"; msgT = 0.6f; return; }
		cd[weapon] = CdMax[weapon]; PointF t = Pr(tx, ty, tz);
		if (weapon == 0) { shots.Add(new Shot { Kind = 0, Dur = 0.55f, From = new PointF(60f + (float)Rnd.NextDouble() * 280f, H - 80f), Tx = tx, Ty = ty, Tz = tz, R = 2.6f, Pow = 2.1f }); Sfx.Play("whoosh"); }
		else if (weapon == 1) { shots.Add(new Shot { Kind = 1, Dur = 1.0f, From = new PointF(t.X + 150f, -60f), Tx = tx, Ty = ty, Tz = tz, R = 4.4f, Pow = 3.6f }); Sfx.Play("fall"); }
		else if (weapon == 2) { for (int i = 0; i < 7; i++) shots.Add(new Shot { Kind = 2, T = -i * 0.08f, Dur = 0.3f, From = new PointF(200f + (i - 3) * 40f, H - 80f), Tx = tx + ((float)Rnd.NextDouble() - 0.5f) * 3f, Ty = ty, Tz = tz + ((float)Rnd.NextDouble() - 0.5f) * 3f, R = 1.6f, Pow = 1.7f }); Sfx.Play("whoosh"); }
		else if (weapon == 4) { float a = (float)Rnd.NextDouble() * 6.28f; storms.Add(new Storm { X = tx, Z = tz, Dx = (float)Math.Cos(a) * 1.6f, Dz = (float)Math.Sin(a) * 1.6f, Life = 7f }); Sfx.Play("whoosh"); msg = "허리케인 상륙!"; msgT = 1f; }
		else if (weapon == 5) { shots.Add(new Shot { Kind = 4, Dur = 1.7f, From = new PointF(t.X, -90f), Tx = tx, Ty = ty, Tz = tz, R = 9f, Pow = 14f }); Sfx.Play("fall"); msg = "핵폭탄 투하!"; msgT = 1.2f; }
		else if (weapon == 6) { wrecks.Add(new Wreck { X = tx, Y = Math.Max(0.6f, ty), Z = tz, Sx = cs, Sz = -sn }); Sfx.Play("whoosh"); msg = "철퇴 투입!"; msgT = 1f; }
		else if (weapon == 7) { quakeT = 4.2f; qkT = 0f; Shake = Math.Max(Shake, 0.6f); Sfx.Play("boom"); msg = "지진 발생!"; msgT = 1.4f; }
		else { Plane p = new Plane { X = -50f, Y = Math.Max(70f, t.Y - 170f), Vx = 330f, Dir = 1f, Tx = tx, Ty = ty, Tz = tz, Ks = new float[11], Done = new bool[11] }; planes.Add(p); Sfx.Play("whoosh"); }
	}
	private void Explode(float x, float y, float z, float r, float pow)
	{
		balls.Add(new Ball { X = x, Y = y, Z = z, R = r }); if (puffs.Count < 70) for (int i = 0; i < 3; i++) puffs.Add(new Puff { X = x + ((float)Rnd.NextDouble() - 0.5f) * r, Y = y + (float)Rnd.NextDouble() * r * 0.6f, Z = z + ((float)Rnd.NextDouble() - 0.5f) * r, Life = 1.2f + (float)Rnd.NextDouble(), R = r * 0.5f });
		int x0 = Math.Max(0, (int)((x - r) * KS)), x1 = Math.Min(NF - 1, (int)((x + r) * KS)), y0 = Math.Max(0, (int)((y - r) * KS)), y1 = Math.Min(HF - 1, (int)((y + r) * KS)), z0 = Math.Max(0, (int)((z - r) * KS)), z1 = Math.Min(NF - 1, (int)((z + r) * KS)); int broke = 0;
		for (int a = x0; a <= x1; a++) for (int b = y0; b <= y1; b++) for (int c = z0; c <= z1; c++)
		{
			Blk bl = grid[a, b, c]; if (bl == null) continue; float dx = (a + 0.5f) * U - x, dy = (b + 0.5f) * U - y, dz = (c + 0.5f) * U - z, d = (float)Math.Sqrt(dx * dx + dy * dy + dz * dz); if (d >= r) continue;
			bl.Hp -= pow * (1f - d / r); if (bl.Hp <= 0f) { Kill(bl, 5, 1f); broke++; } else if (bl.K == 0 && bl.Fire <= 0f && r > 1.8f && burn.Count < 60 && Rnd.Next(4) == 0) { bl.Fire = 3f; burn.Add(bl); }
		}
		if (r >= 3.4f && cracks.Count < 24) { Crk ck = new Crk { X = x, Z = z }; for (int i = 0; i < 7; i++) { ck.A[i] = i * 0.9f + (float)Rnd.NextDouble() * 0.6f; ck.L[i] = r * (0.6f + (float)Rnd.NextDouble() * 0.8f); } cracks.Add(ck); }
		Shake = Math.Max(Shake, 0.12f + r * 0.07f); Sfx.Play(r > 3f ? "bad_big" : "thud"); Collapse(); dirty = true;
		if (broke > 0) { combo++; comboT = 2.2f; if (combo >= 3) { msg = combo + "연속 타격!"; msgT = 0.8f; Score += combo; } }
	}
	private void StormHit(Storm w)
	{
		float r = 3.6f; int x0 = Math.Max(0, (int)((w.X - r) * KS)), x1 = Math.Min(NF - 1, (int)((w.X + r) * KS)), z0 = Math.Max(0, (int)((w.Z - r) * KS)), z1 = Math.Min(NF - 1, (int)((w.Z + r) * KS)); int broke = 0;
		for (int a = x0; a <= x1; a++) for (int c = z0; c <= z1; c++) for (int b = 0; b < HF; b++)
		{
			Blk bl = grid[a, b, c]; if (bl == null) continue; float dx = (a + 0.5f) * U - w.X, dz = (c + 0.5f) * U - w.Z, d = (float)Math.Sqrt(dx * dx + dz * dz); if (d >= r) continue;
			bl.Hp -= 1.1f * (1f - d / r) + 0.25f; if (bl.Hp <= 0f) { Kill(bl, 2, 1.6f); broke++; }
		}
		if (broke > 0) { Shake = Math.Max(Shake, 0.18f); Collapse(); dirty = true; combo += broke > 3 ? 1 : 0; comboT = 2f; }
	}
	private void Kill(Blk b, int pieces, float spd)
	{
		grid[b.X, b.Y, b.Z] = null; all.Remove(b); int pts = b.K == 0 ? 1 : 0; if (b.K == 0) hallAlive--; Score += pts; kills++; pieces = Math.Max(1, pieces / 2);
		for (int i = 0; i < pieces && debs.Count < 260; i++) debs.Add(new Deb { X = (b.X + 0.5f) * U, Y = (b.Y + 0.5f) * U, Z = (b.Z + 0.5f) * U, Vx = ((float)Rnd.NextDouble() - 0.5f) * 7f * spd, Vy = 3f + (float)Rnd.NextDouble() * 6f * spd, Vz = ((float)Rnd.NextDouble() - 0.5f) * 7f * spd, Life = 1.1f + (float)Rnd.NextDouble() * 0.8f, Sz = 0.12f + (float)Rnd.NextDouble() * 0.12f, C = b.C });
		if (b.Y < KS && rubs.Count < 360 && Rnd.Next(3) == 0) rubs.Add(new Rub { X = (b.X + 0.5f) * U + ((float)Rnd.NextDouble() - 0.5f) * 1.0f, Z = (b.Z + 0.5f) * U + ((float)Rnd.NextDouble() - 0.5f) * 1.0f, Sz = 0.14f + (float)Rnd.NextDouble() * 0.2f, C = b.C });
		if (b.Win) { for (int i = 0; i < 2 && debs.Count < 260; i++) debs.Add(new Deb { X = (b.X + 0.5f) * U, Y = (b.Y + 0.5f) * U, Z = (b.Z + 0.5f) * U, Vx = ((float)Rnd.NextDouble() - 0.5f) * 6f * spd, Vy = 2f + (float)Rnd.NextDouble() * 5f * spd, Vz = ((float)Rnd.NextDouble() - 0.5f) * 6f * spd, Life = 1.3f, Sz = 0.12f, C = Color.FromArgb(190, 225, 245) }); if (glassSnd <= 0) { Sfx.Play("glass_big"); glassSnd = 6; } }
		b.Fire = 0f; if (b.K == 4 || (b.K == 3 && Rnd.Next(7) == 0)) bq.Add(new[] { (b.X + 0.5f) * U, (b.Y + 0.5f) * U, (b.Z + 0.5f) * U, b.K == 4 ? 2.7f : 1.5f });
		if (b.K == 3 && puffs.Count < 70) puffs.Add(new Puff { X = (b.X + 0.5f) * U, Y = (b.Y + 1f) * U, Z = (b.Z + 0.5f) * U, Life = 2.2f, R = 1.2f });
	}
	private readonly bool[,,] seen = new bool[NF, HF, NF]; private readonly Stack<int> stk = new Stack<int>();
	private void Collapse()
	{
		Array.Clear(seen, 0, seen.Length); stk.Clear();
		foreach (Blk b in all) if (b.Y == 0) { seen[b.X, b.Y, b.Z] = true; stk.Push((b.X * HF + b.Y) * NF + b.Z); }
		while (stk.Count > 0) { int v = stk.Pop(); int z = v % NF, y = (v / NF) % HF, x = v / NF / HF; for (int s = 0; s < 6; s++) { int a = x + (s == 0 ? 1 : s == 1 ? -1 : 0), b = y + (s == 2 ? 1 : s == 3 ? -1 : 0), c = z + (s == 4 ? 1 : s == 5 ? -1 : 0); if (a < 0 || b < 0 || c < 0 || a >= NF || b >= HF || c >= NF || seen[a, b, c] || grid[a, b, c] == null) continue; seen[a, b, c] = true; stk.Push((a * HF + b) * NF + c); } }
		List<Blk> drop = null; foreach (Blk b in all) if (!seen[b.X, b.Y, b.Z]) { if (drop == null) drop = new List<Blk>(); drop.Add(b); }
		if (drop == null) return;
		foreach (Blk b in drop) { grid[b.X, b.Y, b.Z] = null; all.Remove(b); falls.Add(new Fall { B = b, Y = b.Y, Vy = 0f }); }
		if (drop.Count > 60) { msg = "와르르 무너져요!"; msgT = 1.0f; Shake = Math.Max(Shake, 0.35f); Sfx.Play("glass_big"); }
	}
	private void QuakeStep()
	{
		List<Blk> dead = null;
		foreach (Blk b in all) { if (Rnd.Next(6) != 0) continue; b.Hp -= 0.035f + b.Y * U * 0.025f; if (b.Hp <= 0f) { if (dead == null) dead = new List<Blk>(); dead.Add(b); } }
		if (Rnd.Next(7) == 0 && cracks.Count < 24) { Crk ck = new Crk { X = 3f + (float)Rnd.NextDouble() * 22f, Z = 3f + (float)Rnd.NextDouble() * 22f }; for (int i = 0; i < 7; i++) { ck.A[i] = i * 0.9f + (float)Rnd.NextDouble() * 0.6f; ck.L[i] = 1.2f + (float)Rnd.NextDouble() * 2.2f; } cracks.Add(ck); }
		if (dead != null) { foreach (Blk b in dead) Kill(b, 2, 0.5f); Collapse(); dirty = true; }
	}
	// ── 갱신 ──────────────────────────────────────────────────
	public override void Update(float dt, GameInput inp, double t)
	{
		if (dt > 0.05f) dt = 0.05f; if (msgT > 0f) msgT -= dt; if (glassSnd > 0 && Rnd.Next(3) == 0) glassSnd--; ringT += dt;
		for (int i = 0; i < 8; i++) if (cd[i] > 0f) cd[i] -= dt; if (comboT > 0f) { comboT -= dt; if (comboT <= 0f) combo = 0; }
		if (inp.Down != null) { if (inp.Down.Contains(Keys.Q) || inp.Down.Contains(Keys.Z)) yawT -= dt * 1.6f; if (inp.Down.Contains(Keys.E) || inp.Down.Contains(Keys.C)) yawT += dt * 1.6f; }
		yaw += (yawT - yaw) * Math.Min(1f, dt * 8f);
		if (dirty || Math.Abs(yaw - builtYaw) > 0.002f) Rebuild();
		if (!Over && !won && phase == 0) { if (pickStale || inp.Mx != pmx || inp.My != pmy) { Pick(inp.Mx, inp.My); pmx = inp.Mx; pmy = inp.My; pickStale = false; } } else aimOk = false; if (popT > 0f) popT -= dt;
		for (int i = shots.Count - 1; i >= 0; i--)
		{
			Shot s = shots[i]; s.T += dt; if (s.T < 0f) continue; float u = Math.Min(1f, s.T / s.Dur); PointF e = Pr(s.Tx, s.Ty, s.Tz);
			float e2 = (s.Kind == 1 || s.Kind == 4) ? u * u : (s.Kind == 2 ? u : 1f - (1f - u) * (1f - u));
			s.Cur = new PointF(s.From.X + (e.X - s.From.X) * e2, s.From.Y + (e.Y - s.From.Y) * e2 - (s.Kind == 0 ? 90f * (float)Math.Sin(u * Math.PI) : 0f)); s.Tr.Add(s.Cur); if (s.Tr.Count > 12) s.Tr.RemoveAt(0);
			if (u >= 1f) { Explode(s.Tx, s.Ty, s.Tz, s.R, s.Pow); if (s.Kind == 4) { nukeT = 0.01f; nx = s.Tx; ny = s.Ty; nz = s.Tz; Shake = 1.2f; Sfx.Play("boom"); for (int k = 0; k < 40; k++) puffs.Add(new Puff { X = s.Tx + ((float)Rnd.NextDouble() - 0.5f) * 8f, Y = s.Ty + (float)Rnd.NextDouble() * 9f, Z = s.Tz + ((float)Rnd.NextDouble() - 0.5f) * 8f, Life = 2.5f + (float)Rnd.NextDouble(), R = 2.2f }); } shots.RemoveAt(i); }
		}
		for (int i = planes.Count - 1; i >= 0; i--)
		{
			Plane p = planes[i]; p.X += p.Vx * dt; PointF dir = new PointF(cs, -sn);
			for (int k = 0; k < 11; k++)
			{
				if (p.Done[k]) continue; float off = (k - 5) * 1.5f; PointF tp = Pr(p.Tx + dir.X * off, p.Ty, p.Tz + dir.Y * off);
				if (p.X >= tp.X) { p.Done[k] = true; shots.Add(new Shot { Kind = 3, Dur = 0.42f, From = new PointF(p.X, p.Y + 6f), Tx = p.Tx + dir.X * off, Ty = p.Ty, Tz = p.Tz + dir.Y * off, R = 2.2f, Pow = 2.1f }); }
			}
			if (p.X > W + 60f) planes.RemoveAt(i);
		}
		for (int i = wrecks.Count - 1; i >= 0; i--)
		{
			Wreck w = wrecks[i]; w.T += dt; float need = 0.3f + 0.55f * w.Hit;
			if (w.Hit < 4 && w.T >= need) { float sd = (w.Hit % 2 == 0) ? 1f : -1f; Explode(w.X + w.Sx * 2.3f * sd, w.Y + 0.4f, w.Z + w.Sz * 2.3f * sd, 2.3f, 3.6f); Shake = Math.Max(Shake, 0.45f); w.Hit++; }
			if (w.T > 2.8f) wrecks.RemoveAt(i);
		}
		if (quakeT > 0f) { quakeT -= dt; Shake = Math.Max(Shake, 0.5f); qkT += dt; if (qkT >= 0.1f) { qkT = 0f; QuakeStep(); } }
		if (nukeT > 0f) { nukeT += dt; if (nukeT > 3.2f) nukeT = 0f; }
		bqT -= dt; if (bq.Count > 0 && bqT <= 0f) { float[] q = bq[0]; bq.RemoveAt(0); bqT = 0.13f; Explode(q[0], q[1], q[2], q[3], 1.7f); if (q[3] > 2f) { msg = "연쇄 폭발!"; msgT = 0.9f; } }
		brT += dt; if (brT >= 0.25f)
		{
			brT = 0f; bool any = false;
			for (int i = burn.Count - 1; i >= 0; i--)
			{
				Blk bb = burn[i]; if (grid[bb.X, bb.Y, bb.Z] != bb || (bb.Fire -= 0.25f) <= 0f) { bb.Fire = 0f; burn.RemoveAt(i); continue; }
				bb.Hp -= 0.05f; if (puffs.Count < 70 && Rnd.Next(4) == 0) puffs.Add(new Puff { X = (bb.X + 0.5f) * U, Y = (bb.Y + 1f) * U, Z = (bb.Z + 0.5f) * U, Life = 1.1f, R = 0.5f });
				if (bb.Hp <= 0f) { burn.RemoveAt(i); Kill(bb, 3, 0.7f); any = true; }
			}
			if (any) { Collapse(); dirty = true; }
		}
		for (int i = storms.Count - 1; i >= 0; i--)
		{
			Storm w = storms[i]; w.Age += dt; w.X = Math.Max(2f, Math.Min(N - 2f, w.X + w.Dx * dt)); w.Z = Math.Max(2f, Math.Min(N - 2f, w.Z + w.Dz * dt)); if (w.X <= 2f || w.X >= N - 2f) w.Dx = -w.Dx; if (w.Z <= 2f || w.Z >= N - 2f) w.Dz = -w.Dz; w.Tick += dt;
			if (w.Tick >= 0.12f) { w.Tick = 0f; StormHit(w); }
			foreach (Fall sf in falls) { float sx = (sf.B.X + 0.5f) * U - w.X, sz = (sf.B.Z + 0.5f) * U - w.Z; if (sx * sx + sz * sz < 20f) sf.Vy += 56f * dt; }
			foreach (Deb sd in debs) { float sx = sd.X - w.X, sz = sd.Z - w.Z; if (sx * sx + sz * sz < 30f) { sd.Vx += (-sz * 6f - sx * 3f) * dt; sd.Vz += (sx * 6f - sz * 3f) * dt; sd.Vy += 34f * dt; if (sd.Life < 0.5f) sd.Life = 0.5f; } }
			if (w.Age >= w.Life) storms.RemoveAt(i);
		}
		for (int i = falls.Count - 1; i >= 0; i--)
		{
			Fall f = falls[i]; f.Vy -= 48f * dt; f.Y += f.Vy * dt; int top = 0; for (int y = HF - 1; y >= 0; y--) if (y < f.Y - 0.01f + 0.5f && grid[f.B.X, y, f.B.Z] != null) { top = y + 1; break; }
			if (f.Y <= top) { for (int k = 0; k < 2 && debs.Count < 260; k++) debs.Add(new Deb { X = (f.B.X + 0.5f) * U, Y = top * U + 0.2f, Z = (f.B.Z + 0.5f) * U, Vx = ((float)Rnd.NextDouble() - 0.5f) * 5f, Vy = 2f + (float)Rnd.NextDouble() * 4f, Vz = ((float)Rnd.NextDouble() - 0.5f) * 5f, Life = 0.9f, Sz = 0.13f, C = f.B.C }); if (f.B.K == 0) hallAlive--; Score += f.B.K == 0 ? 1 : 0; kills++; if (puffs.Count < 70 && Rnd.Next(10) == 0) puffs.Add(new Puff { X = (f.B.X + 0.5f) * U, Y = top * U + 0.2f, Z = (f.B.Z + 0.5f) * U, Life = 1.9f, R = 1.4f }); if (top == 0 && rubs.Count < 360 && Rnd.Next(2) == 0) rubs.Add(new Rub { X = (f.B.X + 0.5f) * U + ((float)Rnd.NextDouble() - 0.5f) * 1.2f, Z = (f.B.Z + 0.5f) * U + ((float)Rnd.NextDouble() - 0.5f) * 1.2f, Sz = 0.14f + (float)Rnd.NextDouble() * 0.22f, C = f.B.C }); falls.RemoveAt(i); Sfx.Play("thud_soft"); }
		}
		for (int i = debs.Count - 1; i >= 0; i--) { Deb d = debs[i]; d.Life -= dt; d.Vy -= 18f * dt; d.X += d.Vx * dt; d.Y += d.Vy * dt; d.Z += d.Vz * dt; if (d.Y < 0.05f) { d.Y = 0.05f; d.Vy = -d.Vy * 0.3f; d.Vx *= 0.6f; d.Vz *= 0.6f; } if (d.Life <= 0f) debs.RemoveAt(i); }
		for (int i = puffs.Count - 1; i >= 0; i--) { Puff p = puffs[i]; p.Age += dt; p.Y += dt * 0.8f; if (p.Age >= p.Life) puffs.RemoveAt(i); }
		for (int i = balls.Count - 1; i >= 0; i--) { balls[i].Age += dt; if (balls[i].Age > 0.55f) balls.RemoveAt(i); }
		if (phase == 0 && hallTotal > 0 && hallAlive <= hallTotal * 0.12f)
		{
			foreach (Blk b in new List<Blk>(all)) if (b.K == 0) Kill(b, 3, 1.3f); Collapse(); dirty = true; shots.Clear(); planes.Clear(); phase = 1; phaseT = 0f; int bonus = (int)(Math.Max(0f, 60f - PlayT) * 3f); Score += 150 + bonus; msg = "구청사 철거 완료! 이제 신청사를 지어요 (+" + (150 + bonus) + ")"; msgT = 3f; Sfx.Play("fanfare"); Shake = 0.5f; for (int i = 0; i < 3; i++) Fx.Burst(70f + i * 130f, 220f, Color.FromArgb(255, 226, 110), 12);
		}
		if (phase == 1) { phaseT += dt; if (!won && buildStep >= 10) { won = true; wonT = 0f; int bonus = (int)(Math.Max(0f, 60f - PlayT) * 6f); Score += 400 + bonus; msg = "신청사 준공! 보너스 +" + (400 + bonus); msgT = 3.5f; Sfx.Play("homerun"); for (int i = 0; i < 5; i++) Fx.Burst(50f + i * 75f, 190f + (i % 2) * 40f, Color.FromArgb(255, 226, 110), 14); } }
		if (won) { wonT += dt; if (wonT > 3f) Over = true; }
	}
	// ── 그리기 ────────────────────────────────────────────────
	public override void Draw(Graphics g, double t)
	{
		float sc = Math.Max(0.3f, Math.Min(2f, ImgCache.Scale(g))); if (dirty) Rebuild(); if (scene == null || sceneDirty || scene.W != (int)Math.Round(W * sc)) RenderScene(sc);   // 화면과 똑같은 크기로 만들어 두면 늘리거나 줄이지 않고 그대로 복사해요
		GraphicsState st0 = g.Save(); if (quakeT > 0f) g.TranslateTransform((float)Math.Sin(t * 70) * 3.2f * Math.Min(1f, quakeT), (float)Math.Cos(t * 63) * 2f * Math.Min(1f, quakeT)); if (!Px.CopyBg(g, scene.Bmp, 0f, 0f)) Px.Part(g, scene.Bmp, new RectangleF(0, 0, W, H), new RectangleF(0, 0, scene.W, scene.H), 1f); g.Restore(st0);
		g.SmoothingMode = SmoothingMode.AntiAlias;
		// 폭발 범위 표시
		if (aimOk && !Over && !won && weapon != 7) { PointF a = Pr(ax, ay, az); float r = WR[weapon] * S; using (SolidBrush b = new SolidBrush(Color.FromArgb(34, 255, 70, 50))) g.FillEllipse(b, a.X - r, a.Y - r * sinE, r * 2, r * 2 * sinE); using (Pen p = new Pen(Color.FromArgb(150 + (int)(60 * Math.Sin(ringT * 8)), 255, 90, 60), 1.6f)) g.DrawEllipse(p, a.X - r, a.Y - r * sinE, r * 2, r * 2 * sinE); }
		// 갈라진 땅과 잔해 더미
		if (cracks.Count > 0) using (Pen cp = new Pen(Color.FromArgb(150, 50, 40, 36), 2f)) foreach (Crk ck in cracks) for (int i = 0; i < 7; i++) { PointF c0 = Pr(ck.X, 0f, ck.Z), c1 = Pr(ck.X + (float)Math.Cos(ck.A[i]) * ck.L[i] * 0.5f + (float)Math.Sin(ck.A[i] * 3f) * 0.4f, 0f, ck.Z + (float)Math.Sin(ck.A[i]) * ck.L[i] * 0.5f), c2 = Pr(ck.X + (float)Math.Cos(ck.A[i]) * ck.L[i], 0f, ck.Z + (float)Math.Sin(ck.A[i]) * ck.L[i]); g.DrawLines(cp, new[] { c0, c1, c2 }); }
	if (rubs.Count > 0) foreach (Rub ru in rubs) { PointF a = Pr(ru.X, 0f, ru.Z); float z = ru.Sz * S; using (SolidBrush b = new SolidBrush(Mul(ru.C, 0.8f))) g.FillRectangle(b, a.X - z / 2, a.Y - z / 3, z, z * 0.7f); }
		// 무너지는 블록
		bool[] all5 = opAll; foreach (Fall f in falls) { int n = Faces(f.B.X, f.Y, f.B.Z, all5); for (int k = 0; k < n; k++) using (SolidBrush b = new SolidBrush(Mul(f.B.C, fs[k]))) g.FillPolygon(b, fp[k]); }
		foreach (Puff p in puffs) { float u = p.Age / p.Life; PointF a = Pr(p.X, p.Y, p.Z); float r = (p.R + u * 1.4f) * S * 0.7f; using (SolidBrush b = new SolidBrush(Color.FromArgb((int)(120 * (1f - u)), 90, 90, 96))) g.FillEllipse(b, a.X - r, a.Y - r, r * 2, r * 2); }
		foreach (Deb d in debs) { PointF a = Pr(d.X, d.Y, d.Z); float z = d.Sz * S; using (SolidBrush b = new SolidBrush(Color.FromArgb((int)(255 * Math.Min(1f, d.Life * 2f)), d.C))) g.FillRectangle(b, a.X - z / 2, a.Y - z / 2, z, z); }
		if (burn.Count > 0) using (SolidBrush fb = new SolidBrush(Color.White)) foreach (Blk bk in burn)
		{
			if (grid[bk.X, bk.Y, bk.Z] != bk) continue; PointF fa = Pr((bk.X + 0.5f) * U, (bk.Y + 1f) * U, (bk.Z + 0.5f) * U); float fl = 4f + 3f * (float)Math.Abs(Math.Sin(t * 14 + bk.X * 1.7 + bk.Z));
			fb.Color = Color.FromArgb(220, 255, 110, 30); g.FillEllipse(fb, fa.X - fl * 0.6f, fa.Y - fl * 1.6f, fl * 1.2f, fl * 2f); fb.Color = Color.FromArgb(230, 255, 220, 90); g.FillEllipse(fb, fa.X - fl * 0.3f, fa.Y - fl * 1.1f, fl * 0.6f, fl * 1.1f);
		}
		foreach (Ball sw in balls) if (sw.R >= 2.2f) { float su = sw.Age / 0.55f; PointF sa = Pr(sw.X, 0f, sw.Z); float sr = sw.R * S * (0.6f + 2.2f * su); using (Pen sp = new Pen(Color.FromArgb((int)(150 * (1f - su)), 255, 235, 190), 2.5f)) g.DrawEllipse(sp, sa.X - sr, sa.Y - sr * sinE, sr * 2, sr * 2 * sinE); }
		foreach (Ball bl in balls) { float u = bl.Age / 0.55f; PointF a = Pr(bl.X, bl.Y, bl.Z); float r = bl.R * S * (0.5f + 0.9f * (float)Math.Sqrt(u)); int al = (int)(235 * (1f - u)); using (SolidBrush b = new SolidBrush(Color.FromArgb(al, 255, 120, 30))) g.FillEllipse(b, a.X - r, a.Y - r, r * 2, r * 2); r *= 0.62f; using (SolidBrush b = new SolidBrush(Color.FromArgb(al, 255, 214, 90))) g.FillEllipse(b, a.X - r, a.Y - r, r * 2, r * 2); r *= 0.5f; using (SolidBrush b = new SolidBrush(Color.FromArgb(al, 255, 252, 220))) g.FillEllipse(b, a.X - r, a.Y - r, r * 2, r * 2); using (Pen p = new Pen(Color.FromArgb((int)(al * 0.6f), 255, 255, 255), 2f)) { float rr = bl.R * S * 1.6f * u; g.DrawEllipse(p, a.X - rr, a.Y - rr * sinE, rr * 2, rr * 2 * sinE); } }
		using (Pen spk = new Pen(Color.White, 2f)) foreach (Ball sb in balls) if (sb.R >= 1.5f)
		{
			float su = sb.Age / 0.55f; PointF sa = Pr(sb.X, sb.Y, sb.Z); float sr = sb.R * S; spk.Color = Color.FromArgb((int)(230 * (1f - su)), 255, 226, 120); spk.Width = 2.4f * (1f - su) + 0.6f;
			for (int k = 0; k < 12; k++) { float an = k * 0.5236f + sb.X * 1.7f, r0 = sr * (0.55f + 0.5f * su), r1 = sr * (0.95f + 1.4f * su + (k % 3) * 0.18f); g.DrawLine(spk, sa.X + (float)Math.Cos(an) * r0, sa.Y + (float)Math.Sin(an) * r0 * 0.8f, sa.X + (float)Math.Cos(an) * r1, sa.Y + (float)Math.Sin(an) * r1 * 0.8f); }
		}
		foreach (Shot s in shots) { if (s.T < 0f) continue; DrawShot(g, s); }
		foreach (Plane p in planes) DrawPlane(g, p);
		foreach (Wreck wr in wrecks) DrawWreck(g, wr);
		foreach (Storm w in storms) DrawStorm(g, w, t);
		if (nukeT > 0f) DrawNuke(g);
		Fx.Draw(g);
		// HUD
		float pc = phase == 1 ? buildStep / 10f : (hallTotal <= 0 ? 0f : (hallTotal - hallAlive) / (float)hallTotal);
		using (GraphicsPath gp = Gfx.Round(new RectangleF(70, 44, 260, 16), 8)) { using (SolidBrush b = new SolidBrush(Color.FromArgb(140, 12, 20, 46))) g.FillPath(b, gp); }
		if (pc > 0.01f) using (GraphicsPath gp = Gfx.Round(new RectangleF(70, 44, Math.Max(10f, 260f * Math.Min(1f, pc)), 16), 8)) using (SolidBrush b = new SolidBrush(phase == 1 ? Color.FromArgb(90, 190, 130) : (pc > 0.88f ? Color.FromArgb(255, 210, 70) : Color.FromArgb(255, 110, 70)))) g.FillPath(b, gp);
		Txt(g, phase == 1 ? "신청사 건설 " + buildStep + " / 10층" : "구청사 철거율 " + Pct() + "%", 9f, 2, Color.White, 70, 44, 260, 16, StringAlignment.Center);
		DrawMascot(g, 34f, 112f, 56f, 0f);
		if (msgT > 0f) Txt(g, msg, 15f, 2, Color.FromArgb((int)(255 * Math.Min(1f, msgT * 2f)), 255, 236, 130), 0, 150, W, 28, StringAlignment.Center);
		// 화면 돌리기 버튼
		for (int s2 = 0; s2 < 2; s2++) { float cx = s2 == 0 ? 26f : W - 26f; using (SolidBrush b = new SolidBrush(Color.FromArgb(130, 12, 20, 46))) g.FillEllipse(b, cx - 18, 478, 36, 36); PointF[] tri = s2 == 0 ? new[] { new PointF(cx + 5, 488), new PointF(cx + 5, 504), new PointF(cx - 7, 496) } : new[] { new PointF(cx - 5, 488), new PointF(cx - 5, 504), new PointF(cx + 7, 496) }; using (SolidBrush b = new SolidBrush(Color.White)) g.FillPolygon(b, tri); }
		DrawCrane(g);
		// 무기 막대
		if (phase == 1) { DrawBuildBar(g); return; }
		for (int i = 0; i < 8; i++)
		{
			RectangleF r = new RectangleF(6 + i * 49, 528, 46, 64); bool sel = i == weapon;
			using (GraphicsPath gp = Gfx.Round(r, 12)) { using (SolidBrush b = new SolidBrush(Color.FromArgb(sel ? 215 : 160, sel ? 40 : 14, sel ? 52 : 22, sel ? 90 : 46))) g.FillPath(b, gp); using (Pen p = new Pen(sel ? Color.FromArgb(255, 214, 90) : Color.FromArgb(90, 190, 215, 255), sel ? 2.2f : 1f)) g.DrawPath(p, gp); }
			if (cd[i] > 0f) { float h = 64f * Math.Min(1f, cd[i] / CdMax[i]); using (SolidBrush b = new SolidBrush(Color.FromArgb(120, 0, 0, 0))) g.FillRectangle(b, r.X + 2, r.Bottom - h, r.Width - 4, h - 2); }
			WIcon(g, i, r.X + 23, r.Y + 24); Txt(g, (i + 1) + " " + WName[i], 7.4f, 2, cd[i] > 0f ? Color.FromArgb(200, 200, 210) : Color.White, r.X, r.Y + 42, r.Width, 18, StringAlignment.Center);
		}
		if (Pct() == 0 && PlayT < 6f && !Over) Hint(g, "구청사를 클릭해서 부숴요! 밑을 노리면 와르르", 132, 12.5f, false, 1f);
	}
	private void DrawCrane(Graphics g)
	{
		float h = Math.Max(12f, buildStep + 4f); PointF b = Pr(6.2f, 0f, 1.6f), t = Pr(6.2f, h, 1.6f), jb = Pr(15.5f, h, 1.6f), jf = Pr(4.5f, h, 1.6f), hk = Pr(13f, h - 2f - (popT > 0f ? 0.6f : 0f), 1.6f);
		using (Pen p = new Pen(Color.FromArgb(230, 232, 176, 36), 3.2f)) { g.DrawLine(p, b, t); g.DrawLine(p, jf, jb); }
		using (Pen p = new Pen(Color.FromArgb(200, 60, 60, 66), 1f)) { g.DrawLine(p, jb.X, jb.Y, hk.X, hk.Y); g.DrawLine(p, t.X, t.Y - 12f, jb.X, jb.Y); g.DrawLine(p, t.X, t.Y - 12f, jf.X, jf.Y); }
		using (Pen p = new Pen(Color.FromArgb(230, 232, 176, 36), 2.2f)) g.DrawLine(p, t.X, t.Y, t.X, t.Y - 12f);
		using (SolidBrush br = new SolidBrush(Color.FromArgb(220, 60, 60, 66))) g.FillRectangle(br, hk.X - 4, hk.Y, 8, 6); using (SolidBrush br = new SolidBrush(Color.FromArgb(230, 232, 176, 36))) g.FillRectangle(br, t.X - 5, t.Y + 1, 10, 7);
	}
	private void DrawBuildBar(Graphics g)
	{
		RectangleF r = new RectangleF(10, 530, 380, 60); float u = buildStep >= 10 ? 1f : buildClicks / 4f;
		using (GraphicsPath gp = Gfx.Round(r, 14)) { using (SolidBrush b = new SolidBrush(Color.FromArgb(popT > 0f ? 235 : 195, 40, 90, 70))) g.FillPath(b, gp); using (Pen p = new Pen(Color.FromArgb(255, 214, 90), 2f)) g.DrawPath(p, gp); }
		using (GraphicsPath gp = Gfx.Round(new RectangleF(24, 566, 352, 8), 4)) using (SolidBrush b = new SolidBrush(Color.FromArgb(70, 0, 0, 0))) g.FillPath(b, gp);
		if (u > 0.02f) using (GraphicsPath gp = Gfx.Round(new RectangleF(24, 566, 352f * u, 8), 4)) using (SolidBrush b = new SolidBrush(Color.FromArgb(255, 226, 120))) g.FillPath(b, gp);
		Txt(g, buildStep >= 10 ? "준공!" : "클릭! 클릭! 한 층씩 올려요", 13f, 2, Color.White, 10, 536, 380, 26, StringAlignment.Center);
	}
	private void WIcon(Graphics g, int i, float cx, float cy)
	{
		if (i == 0) { using (SolidBrush b = new SolidBrush(Color.FromArgb(220, 224, 232))) g.FillRectangle(b, cx - 3, cy - 14, 6, 26); using (SolidBrush b = new SolidBrush(Color.FromArgb(230, 70, 60))) g.FillPolygon(b, new[] { new PointF(cx - 3, cy - 14), new PointF(cx + 3, cy - 14), new PointF(cx, cy - 22) }); using (SolidBrush b = new SolidBrush(Color.FromArgb(120, 130, 150))) { g.FillPolygon(b, new[] { new PointF(cx - 3, cy + 6), new PointF(cx - 9, cy + 14), new PointF(cx - 3, cy + 12) }); g.FillPolygon(b, new[] { new PointF(cx + 3, cy + 6), new PointF(cx + 9, cy + 14), new PointF(cx + 3, cy + 12) }); } }
		else if (i == 1) { using (SolidBrush b = new SolidBrush(Color.FromArgb(255, 150, 40))) g.FillPolygon(b, new[] { new PointF(cx - 6, cy - 6), new PointF(cx + 16, cy - 18), new PointF(cx + 2, cy + 2) }); using (SolidBrush b = new SolidBrush(Color.FromArgb(140, 110, 90))) g.FillEllipse(b, cx - 12, cy - 8, 20, 20); using (SolidBrush b = new SolidBrush(Color.FromArgb(100, 76, 60))) g.FillEllipse(b, cx - 6, cy - 2, 5, 5); }
		else if (i == 2) { using (SolidBrush b = new SolidBrush(Color.FromArgb(255, 214, 90))) for (int k = 0; k < 3; k++) g.FillEllipse(b, cx - 14 + k * 12, cy - 6 + (k % 2) * 8, 7, 7); }
		else if (i == 4) { using (Pen p = new Pen(Color.FromArgb(200, 220, 235), 2.4f)) for (int k = 0; k < 4; k++) { float w2 = 8f + k * 5f; g.DrawArc(p, cx - w2, cy - 14 + k * 7, w2 * 2, 8, 0, 180); } }
		else if (i == 5) { using (SolidBrush b = new SolidBrush(Color.FromArgb(255, 170, 50))) { g.FillEllipse(b, cx - 12, cy - 16, 24, 16); g.FillRectangle(b, cx - 3, cy - 4, 6, 14); g.FillEllipse(b, cx - 10, cy + 6, 20, 6); } using (SolidBrush b = new SolidBrush(Color.FromArgb(255, 245, 200))) g.FillEllipse(b, cx - 6, cy - 13, 12, 8); }
		else if (i == 6) { using (Pen p = new Pen(Color.FromArgb(200, 200, 210), 2f)) g.DrawLine(p, cx - 12, cy - 18, cx - 2, cy - 2); using (SolidBrush b = new SolidBrush(Color.FromArgb(70, 74, 86))) g.FillEllipse(b, cx - 8, cy - 4, 20, 20); using (SolidBrush b = new SolidBrush(Color.FromArgb(150, 156, 170))) g.FillEllipse(b, cx - 3, cy + 1, 7, 6); }
		else if (i == 7) { using (Pen p = new Pen(Color.FromArgb(220, 200, 150), 2.2f)) { g.DrawLines(p, new[] { new PointF(cx - 16, cy + 4), new PointF(cx - 7, cy - 2), new PointF(cx, cy + 8), new PointF(cx + 7, cy - 4), new PointF(cx + 16, cy + 6) }); g.DrawLine(p, cx - 14, cy + 14, cx + 14, cy + 14); } }
		else { using (SolidBrush b = new SolidBrush(Color.FromArgb(210, 216, 228))) { g.FillEllipse(b, cx - 16, cy - 4, 32, 9); g.FillPolygon(b, new[] { new PointF(cx - 2, cy), new PointF(cx + 8, cy - 10), new PointF(cx + 12, cy - 10), new PointF(cx + 6, cy) }); } using (SolidBrush b = new SolidBrush(Color.FromArgb(70, 76, 96))) { g.FillEllipse(b, cx - 3, cy + 8, 5, 7); g.FillEllipse(b, cx + 6, cy + 8, 5, 7); } }
	}
	private void DrawWreck(Graphics g, Wreck w)
	{
		float om = 2f * (float)Math.PI / 1.1f, ox = 2.3f * (float)Math.Sin(om * w.T + 0.0f), L = 9f, hy = L - (float)Math.Sqrt(Math.Max(0.1f, L * L - ox * ox));
		float bx = w.X + w.Sx * ox, by = w.Y + 0.4f + hy, bz = w.Z + w.Sz * ox; PointF pv = Pr(w.X, w.Y + 9.4f, w.Z), bp = Pr(bx, by, bz); float fade = Math.Min(1f, Math.Min(w.T * 4f, (2.8f - w.T) * 3f));
		using (Pen p = new Pen(Color.FromArgb((int)(220 * Math.Max(0f, fade)), 70, 70, 76), 2.4f)) g.DrawLine(p, pv, new PointF(bp.X, bp.Y - 14f));
		float rr = 15f; int al = (int)(255 * Math.Max(0f, fade));
		using (SolidBrush b = new SolidBrush(Color.FromArgb(al / 3, 0, 0, 0))) g.FillEllipse(b, bp.X - rr, Pr(bx, 0f, bz).Y - 4f, rr * 2, 8f);
		using (SolidBrush b = new SolidBrush(Color.FromArgb(al, 52, 56, 66))) g.FillEllipse(b, bp.X - rr, bp.Y - rr, rr * 2, rr * 2);
		using (SolidBrush b = new SolidBrush(Color.FromArgb(al, 96, 102, 116))) g.FillEllipse(b, bp.X - rr * 0.7f, bp.Y - rr * 0.8f, rr * 0.9f, rr * 0.8f);
		using (SolidBrush b = new SolidBrush(Color.FromArgb(al, 40, 42, 50))) for (int k = 0; k < 8; k++) { float an = k * 0.785f + w.T * 3f; g.FillPolygon(b, new[] { new PointF(bp.X + (float)Math.Cos(an - 0.18f) * rr, bp.Y + (float)Math.Sin(an - 0.18f) * rr), new PointF(bp.X + (float)Math.Cos(an) * (rr + 7f), bp.Y + (float)Math.Sin(an) * (rr + 7f)), new PointF(bp.X + (float)Math.Cos(an + 0.18f) * rr, bp.Y + (float)Math.Sin(an + 0.18f) * rr) }); }
	}
	private void DrawPlane(Graphics g, Plane p)
	{
		GraphicsState st = g.Save(); g.TranslateTransform(p.X, p.Y);
		using (SolidBrush b = new SolidBrush(Color.FromArgb(60, 0, 0, 0))) g.FillEllipse(b, -26, 14, 52, 8);
		using (SolidBrush b = new SolidBrush(Color.FromArgb(214, 220, 232))) { g.FillEllipse(b, -26, -6, 52, 12); g.FillPolygon(b, new[] { new PointF(-4, 0), new PointF(8, -16), new PointF(14, -16), new PointF(8, 0) }); g.FillPolygon(b, new[] { new PointF(-4, 0), new PointF(8, 14), new PointF(14, 14), new PointF(8, 0) }); g.FillPolygon(b, new[] { new PointF(-24, -2), new PointF(-30, -12), new PointF(-22, -2) }); }
		using (SolidBrush b = new SolidBrush(Color.FromArgb(90, 150, 220))) g.FillEllipse(b, 12, -4, 10, 6);
		g.Restore(st);
	}
	private void DrawStorm(Graphics g, Storm w, double t)
	{
		float fade = Math.Min(1f, Math.Min(w.Age * 2f, (w.Life - w.Age) * 1.5f)); float ht = 11f; float tt = (float)t; PointF g0 = Pr(w.X, 0f, w.Z);
		using (Pen p = new Pen(Color.White, 3f))
		{
			for (int i = 0; i < 3; i++) { float rr = (2.2f + i * 1.1f + (float)Math.Sin(tt * 6f + i) * 0.25f) * S; p.Color = Color.FromArgb((int)((100 - i * 25) * fade), 176, 154, 120); g.DrawEllipse(p, g0.X - rr, g0.Y - rr * sinE, rr * 2, rr * 2 * sinE); }
			using (SolidBrush b = new SolidBrush(Color.White))
			{
				for (int k = 0; k < 16; k++)
				{
					float u = k / 15f, y = u * ht, rad = 0.8f + u * u * 3.2f + u * 0.8f, sway = (float)Math.Sin(tt * 2.2f + u * 3f) * 0.5f * u; PointF c = Pr(w.X + sway, y, w.Z); float rr = rad * S; float ph = tt * 7f + k * 0.9f;
					float ox = (float)Math.Sin(ph) * rr * 0.28f; int tone = 205 - (k & 1) * 40;
					b.Color = Color.FromArgb((int)((72 + 56 * (1 - u)) * fade), tone, tone + 8, tone + 18); g.FillEllipse(b, c.X - rr + ox, c.Y - rr * sinE * 0.5f, rr * 2, rr * sinE);
					p.Width = 1.6f; p.Color = Color.FromArgb((int)(150 * fade), 96, 110, 126); g.DrawArc(p, c.X - rr + ox, c.Y - rr * sinE * 0.5f, rr * 2, rr * sinE, ph * 40f, 200f);
				}
				for (int k = 0; k < 14; k++)
				{
					float ang = tt * (5f + (k % 3)) + k * 0.9f, u = (k % 7) / 6f, rad = (0.9f + u * u * 3.2f + u * 0.8f) * 1.15f, yy = u * ht * 0.92f + (k * 37 % 10) / 14f; PointF c = Pr(w.X + (float)Math.Cos(ang) * rad + (float)Math.Sin(tt * 2.2f + u * 3f) * 0.5f * u, yy, w.Z + (float)Math.Sin(ang) * rad);
					b.Color = Color.FromArgb((int)(230 * fade), k % 2 == 0 ? 92 : 170, k % 2 == 0 ? 84 : 150, k % 2 == 0 ? 80 : 120); g.FillRectangle(b, c.X - 2.5f, c.Y - 2.5f, 5f, 5f);
				}
			}
			if ((int)(tt * 9f + w.Z) % 13 == 0) { p.Width = 2f; p.Color = Color.FromArgb((int)(230 * fade), 255, 244, 150); PointF a0 = Pr(w.X, ht + 1f, w.Z), a1 = Pr(w.X + 0.8f, ht * 0.6f, w.Z), a2 = Pr(w.X - 0.5f, ht * 0.3f, w.Z), a3 = Pr(w.X + 0.3f, 0f, w.Z); g.DrawLines(p, new[] { a0, a1, a2, a3 }); }
		}
	}
	private void DrawNuke(Graphics g)
	{
		float u = nukeT / 3.2f; PointF a = Pr(nx, ny, nz);
		if (nukeT < 0.5f) { int al = (int)(255 * (1f - nukeT / 0.5f)); using (SolidBrush b = new SolidBrush(Color.FromArgb(al, 255, 255, 240))) g.FillRectangle(b, 0, 0, W, H); }
		float rise = (float)Math.Sqrt(u) * 150f, fa = (int)(210 * (1f - u * u)); int al2 = Math.Max(0, (int)fa);
		using (SolidBrush b = new SolidBrush(Color.FromArgb(al2, 120, 100, 90))) g.FillRectangle(b, a.X - 14 - u * 8, a.Y - rise, 28 + u * 16, rise);
		float cr = 40f + u * 70f; using (SolidBrush b = new SolidBrush(Color.FromArgb(al2, 255, 140, 40))) g.FillEllipse(b, a.X - cr, a.Y - rise - cr * 0.6f, cr * 2, cr * 1.2f);
		using (SolidBrush b = new SolidBrush(Color.FromArgb(al2, 255, 210, 110))) g.FillEllipse(b, a.X - cr * 0.65f, a.Y - rise - cr * 0.45f, cr * 1.3f, cr * 0.8f);
		float rr = 20f + u * 260f; using (Pen p = new Pen(Color.FromArgb((int)(200 * (1f - u)), 255, 255, 255), 3f)) g.DrawEllipse(p, a.X - rr, a.Y - rr * sinE, rr * 2, rr * 2 * sinE);
	}
	private void DrawShot(Graphics g, Shot s)
	{
		int n = s.Tr.Count; for (int i = 0; i < n; i++) { float u = (i + 1f) / n; float r = (s.Kind == 1 ? 9f : 3.5f) * u; Color c = s.Kind == 1 ? Color.FromArgb((int)(150 * u), 255, 150, 50) : Color.FromArgb((int)(130 * u), 220, 220, 230); using (SolidBrush b = new SolidBrush(c)) g.FillEllipse(b, s.Tr[i].X - r, s.Tr[i].Y - r, r * 2, r * 2); }
		if (s.Kind == 1) { using (SolidBrush b = new SolidBrush(Color.FromArgb(255, 150, 50))) g.FillEllipse(b, s.Cur.X - 17, s.Cur.Y - 17, 34, 34); using (SolidBrush b = new SolidBrush(Color.FromArgb(120, 92, 74))) g.FillEllipse(b, s.Cur.X - 12, s.Cur.Y - 12, 24, 24); using (SolidBrush b = new SolidBrush(Color.FromArgb(86, 66, 54))) { g.FillEllipse(b, s.Cur.X - 6, s.Cur.Y - 4, 7, 7); g.FillEllipse(b, s.Cur.X + 2, s.Cur.Y + 3, 5, 5); } }
		else if (s.Kind == 0) { float ang = 0f; if (n >= 2) ang = (float)(Math.Atan2(s.Tr[n - 1].Y - s.Tr[n - 2].Y, s.Tr[n - 1].X - s.Tr[n - 2].X) * 180 / Math.PI); GraphicsState st = g.Save(); g.TranslateTransform(s.Cur.X, s.Cur.Y); g.RotateTransform(ang); using (SolidBrush b = new SolidBrush(Color.FromArgb(230, 232, 238))) g.FillRectangle(b, -10, -3, 20, 6); using (SolidBrush b = new SolidBrush(Color.FromArgb(230, 70, 60))) g.FillPolygon(b, new[] { new PointF(10, -3), new PointF(10, 3), new PointF(17, 0) }); using (SolidBrush b = new SolidBrush(Color.FromArgb(120, 130, 150))) g.FillPolygon(b, new[] { new PointF(-10, -3), new PointF(-14, -8), new PointF(-6, -3) }); g.Restore(st); }
		else if (s.Kind == 4) { using (SolidBrush b = new SolidBrush(Color.FromArgb(70, 76, 90))) g.FillEllipse(b, s.Cur.X - 9, s.Cur.Y - 22, 18, 40); using (SolidBrush b = new SolidBrush(Color.FromArgb(230, 60, 50))) g.FillRectangle(b, s.Cur.X - 9, s.Cur.Y - 6, 18, 5); using (SolidBrush b = new SolidBrush(Color.FromArgb(90, 96, 112))) g.FillPolygon(b, new[] { new PointF(s.Cur.X - 9, s.Cur.Y - 22), new PointF(s.Cur.X + 9, s.Cur.Y - 22), new PointF(s.Cur.X, s.Cur.Y - 34) }); }
		else if (s.Kind == 3) { using (SolidBrush b = new SolidBrush(Color.FromArgb(50, 54, 66))) g.FillEllipse(b, s.Cur.X - 4, s.Cur.Y - 6, 8, 12); }
		else { using (SolidBrush b = new SolidBrush(Color.FromArgb(255, 226, 110))) g.FillEllipse(b, s.Cur.X - 3, s.Cur.Y - 3, 6, 6); }
	}
}
