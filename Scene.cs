using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;

// ── 코드로 그리는 배경 ─────────────────────────────────────────────────────────────
// 창 크기가 바뀔 때만 한 번 그려 두고 매 프레임에는 그대로 복사만 해요. 그래서 아무리 꾸며도 게임이 느려지지 않아요.
internal static class Scene
{
	private const float H = MiniGame.H;
	public static bool Draw(Graphics g, string name, float lw, float ox, Action<Graphics, float> paint)
	{
		return Px.BgMake(g, "scene/" + name + "/" + (int)lw, delegate
		{
			float s = MiniGame.PS > 0f ? MiniGame.PS : Dpi.Scale; Bitmap b = new Bitmap(Math.Max(1, (int)Math.Round(lw * s)), Math.Max(1, (int)Math.Round(H * s)), PixelFormat.Format32bppPArgb);
			using (Graphics q = Graphics.FromImage(b)) { Gfx.HQ(q); q.ScaleTransform(b.Width / lw, b.Height / H); paint(q, lw); }
			return b;
		}, new RectangleF(-ox, 0f, lw, H));
	}

	// ── 옆으로 흐르는 띠 ── period 폭만큼 그려 두고 이어 붙여요 (바닥·건물·나무처럼 끝과 끝이 맞는 그림)
	private sealed class St { public Bitmap B; public float S; }
	private static readonly Dictionary<string, St> strips = new Dictionary<string, St>();
	public static void ClearStrips() { foreach (St s in strips.Values) if (s.B != null) s.B.Dispose(); strips.Clear(); }
	public static void Strip(Graphics g, string name, float period, float y, float h, float off, float lw, float ox, Action<Graphics> paint)
	{
		float s = ImgCache.Scale(g); St st;
		if (!strips.TryGetValue(name, out st) || Math.Abs(st.S - s) > 0.002f)
		{
			if (st != null) st.B.Dispose(); st = new St { S = s, B = new Bitmap(Math.Max(1, (int)Math.Round(period * s)), Math.Max(1, (int)Math.Round(h * s)), PixelFormat.Format32bppPArgb) };
			using (Graphics q = Graphics.FromImage(st.B)) { Gfx.HQ(q); q.ScaleTransform(st.B.Width / period, st.B.Height / h); paint(q); }
			strips[name] = st;
		}
		float w = st.B.Width / s, x = -ox - ((off % w) + w) % w; RectangleF src = new RectangleF(0, 0, st.B.Width, st.B.Height);
		for (; x < lw - ox; x += w) Px.Part(g, st.B, new RectangleF(x, y, w, st.B.Height / s), src, 1f);
	}

	// ── 그리기 도구 ──
	private static Color A(int a, Color c) { return Color.FromArgb(Math.Max(0, Math.Min(255, a)), c.R, c.G, c.B); }
	private static Color Rgb(int r, int g, int b) { return Color.FromArgb(r, g, b); }
	private static void Grad(Graphics g, RectangleF r, Color[] c, float[] p)
	{
		using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(r.X, r.Y - 1f, r.Width, r.Height + 2f), c[0], c[c.Length - 1], 90f)) { ColorBlend cb = new ColorBlend(c.Length); cb.Colors = c; cb.Positions = p; lb.InterpolationColors = cb; g.FillRectangle(lb, r); }
	}
	private static void Glow(Graphics g, float cx, float cy, float rx, float ry, Color c, int a)
	{
		using (GraphicsPath p = new GraphicsPath())
		{
			p.AddEllipse(cx - rx, cy - ry, rx * 2f, ry * 2f);
			using (PathGradientBrush b = new PathGradientBrush(p)) { b.CenterPoint = new PointF(cx, cy); ColorBlend cb = new ColorBlend(4); cb.Colors = new Color[] { A(0, c), A(a / 5, c), A(a * 55 / 100, c), A(a, c) }; cb.Positions = new float[] { 0f, 0.35f, 0.72f, 1f }; b.InterpolationColors = cb; g.FillPath(b, p); }
		}
	}
	public static void Vignette(Graphics g, float lw, int a)
	{
		using (GraphicsPath p = new GraphicsPath())
		{
			p.AddEllipse(-lw * 0.32f, -H * 0.26f, lw * 1.64f, H * 1.52f);
			using (PathGradientBrush b = new PathGradientBrush(p)) { Color d = Rgb(4, 6, 22); ColorBlend cb = new ColorBlend(4); cb.Colors = new Color[] { A(a, d), A(a / 3, d), A(0, d), A(0, d) }; cb.Positions = new float[] { 0f, 0.28f, 0.62f, 1f }; b.InterpolationColors = cb; g.FillRectangle(b, 0, 0, lw, H); }
		}
	}
	// 별: 자리·크기·밝기를 고르게 흩뿌려요 (예전엔 사선으로 줄지어 보였고, 가로 화면에서는 왼쪽에만 있었어요)
	private static void Stars(Graphics g, float lw, float y1, int n, int seed)
	{
		Random r = new Random(seed); n = (int)(n * lw / 400f); Color[] tint = { Color.White, Rgb(200, 220, 255), Rgb(255, 236, 200), Rgb(210, 200, 255) };
		for (int i = 0; i < n; i++)
		{
			float x = (float)r.NextDouble() * lw, y = (float)Math.Pow(r.NextDouble(), 1.25) * y1, k = (float)r.NextDouble(), sz = 0.7f + k * k * 1.9f; int a = (int)((70 + 170 * k * k) * (1f - 0.55f * y / y1)); Color c = tint[r.Next(tint.Length)];
			using (SolidBrush b = new SolidBrush(A(a, c))) g.FillEllipse(b, x - sz / 2f, y - sz / 2f, sz, sz);
			if (k > 0.965f) { Glow(g, x, y, 7f, 7f, c, 90); using (Pen p = new Pen(A(120, c), 0.8f)) { g.DrawLine(p, x - 5f, y, x + 5f, y); g.DrawLine(p, x, y - 5f, x, y + 5f); } }
		}
	}
	private static void Moon(Graphics g, float cx, float cy, float r)
	{
		Glow(g, cx, cy, r * 4.4f, r * 4.4f, Rgb(255, 236, 200), 86); Glow(g, cx, cy, r * 1.9f, r * 1.9f, Rgb(255, 246, 224), 120);
		RectangleF d = new RectangleF(cx - r, cy - r, r * 2f, r * 2f); using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(d.X - 1, d.Y - 1, d.Width + 2, d.Height + 2), Rgb(255, 252, 236), Rgb(232, 216, 188), 60f)) g.FillEllipse(lb, d);
		using (SolidBrush b = new SolidBrush(Color.FromArgb(34, 150, 128, 104))) { g.FillEllipse(b, cx - r * 0.55f, cy - r * 0.35f, r * 0.5f, r * 0.44f); g.FillEllipse(b, cx + r * 0.12f, cy + r * 0.12f, r * 0.62f, r * 0.54f); g.FillEllipse(b, cx + r * 0.2f, cy - r * 0.62f, r * 0.28f, r * 0.24f); g.FillEllipse(b, cx - r * 0.42f, cy + r * 0.34f, r * 0.26f, r * 0.24f); }
	}
	private static float Hill(float x, float amp, int seed) { double s = seed * 1.7; return amp * (float)(0.5 + 0.27 * Math.Sin(x * 0.0093 + s) + 0.15 * Math.Sin(x * 0.0231 + s * 2.3) + 0.08 * Math.Sin(x * 0.061 + s * 3.1)); }
	// 끝이 뾰족한 산줄기 (멀수록 옅게) · 부드러운 언덕
	private static void Ridge(Graphics g, float lw, float baseY, float amp, float bottom, int seed, Color top, Color bot, bool sharp)
	{
		Random r = new Random(seed * 31 + 7); List<PointF> pts = new List<PointF>(); pts.Add(new PointF(-20f, bottom));
		if (sharp) { float x = -30f; bool up = true; while (x < lw + 40f) { float h = up ? amp * (0.62f + 0.38f * (float)r.NextDouble()) : amp * (0.12f + 0.3f * (float)r.NextDouble()); pts.Add(new PointF(x, baseY - h)); float step = 24f + 46f * (float)r.NextDouble(); if (r.NextDouble() < 0.55) { float mx = x + step * 0.45f, mh = h * (up ? 0.62f : 1.5f); pts.Add(new PointF(mx, baseY - Math.Min(amp, mh))); } x += step; up = !up; } }
		else for (float x = -20f; x <= lw + 20f; x += 5f) pts.Add(new PointF(x, baseY - Hill(x, amp, seed)));
		pts.Add(new PointF(lw + 20f, bottom)); float y0 = baseY - amp;
		using (LinearGradientBrush b = new LinearGradientBrush(new RectangleF(-20f, y0 - 1f, lw + 40f, bottom - y0 + 2f), top, bot, 90f)) g.FillPolygon(b, pts.ToArray());
	}
	private static void Pine(Graphics g, float x, float y, float h, Color c)
	{
		float w = h * 0.46f; using (SolidBrush b = new SolidBrush(c)) { g.FillRectangle(b, x - h * 0.03f, y - h * 0.14f, h * 0.06f, h * 0.16f); for (int k = 0; k < 4; k++) { float t = k / 4f, yy = y - h * 0.1f - h * 0.68f * t, ww = w * (1f - t * 0.72f), hh = h * 0.36f * (1f - t * 0.25f); g.FillPolygon(b, new PointF[] { new PointF(x - ww / 2f, yy), new PointF(x + ww / 2f, yy), new PointF(x, yy - hh) }); } }
	}
	// 익산의 석탑 실루엣
	private static void Pagoda(Graphics g, float cx, float y, float h, int tiers, Color c)
	{
		using (SolidBrush b = new SolidBrush(c))
		{
			g.FillRectangle(b, cx - h * 0.36f, y - h * 0.07f, h * 0.72f, h * 0.08f); g.FillRectangle(b, cx - h * 0.29f, y - h * 0.13f, h * 0.58f, h * 0.07f); float yy = y - h * 0.13f, th = h * 0.74f / tiers;
			for (int i = 0; i < tiers; i++) { float k = 1f - i / (tiers + 1.6f), bw = h * 0.36f * k, rw = h * 0.6f * k, bh = th * 0.62f, rh = th * 0.38f; g.FillRectangle(b, cx - bw / 2f, yy - bh, bw, bh + 0.5f); g.FillPolygon(b, new PointF[] { new PointF(cx - rw / 2f - h * 0.012f, yy - bh - rh * 0.5f), new PointF(cx - rw / 2f + h * 0.02f, yy - bh + 0.4f), new PointF(cx + rw / 2f - h * 0.02f, yy - bh + 0.4f), new PointF(cx + rw / 2f + h * 0.012f, yy - bh - rh * 0.5f), new PointF(cx + bw * 0.42f, yy - bh - rh), new PointF(cx - bw * 0.42f, yy - bh - rh) }); yy -= th; }
			g.FillRectangle(b, cx - h * 0.012f, yy - h * 0.11f, h * 0.024f, h * 0.12f); g.FillEllipse(b, cx - h * 0.026f, yy - h * 0.075f, h * 0.052f, h * 0.05f);
		}
	}
	// 불 켜진 건물들. wrap 이면 폭(w)의 오른쪽 끝과 왼쪽 끝이 이어져요
	private static void City(Graphics g, float w, float baseY, float hMin, float hMax, int seed, Color top, Color bot, Color win, double lit, float ws)
	{
		Random r = new Random(seed); float x = 0f;
		while (x < w)
		{
			float bw = Math.Min(w - x, 26f + 36f * (float)r.NextDouble()); if (w - x - bw < 22f) bw = w - x; float h = hMin + (hMax - hMin) * (float)Math.Pow(r.NextDouble(), 1.3), y = baseY - h; int roof = r.Next(5);
			using (LinearGradientBrush b = new LinearGradientBrush(new RectangleF(x, y - 1f, bw, h + 2f), top, bot, 90f)) g.FillRectangle(b, x, y, bw + 0.6f, h);
			using (SolidBrush b = new SolidBrush(top)) { if (roof == 1) g.FillRectangle(b, x + bw * 0.3f, y - 7f, bw * 0.34f, 8f); else if (roof == 2) { g.FillRectangle(b, x + bw * 0.5f - 0.7f, y - 16f, 1.4f, 17f); using (SolidBrush rb = new SolidBrush(Color.FromArgb(220, 255, 110, 100))) g.FillEllipse(rb, x + bw * 0.5f - 1.6f, y - 18f, 3.2f, 3.2f); } else if (roof == 3) g.FillPolygon(b, new PointF[] { new PointF(x, y + 0.5f), new PointF(x + bw, y + 0.5f), new PointF(x + bw, y - 9f) }); }
			float gx = ws * 1.95f, gy = ws * 2.2f; int nx = Math.Max(1, (int)((bw - ws) / gx)); float x0 = x + (bw - (nx - 1) * gx - ws) / 2f;
			for (float yy = y + 6f; yy < baseY - ws * 1.6f; yy += gy) for (int k = 0; k < nx; k++) { double q = r.NextDouble(); if (q > lit) continue; using (SolidBrush b = new SolidBrush(A(110 + r.Next(130), q < lit * 0.12 ? Rgb(170, 220, 255) : win))) g.FillRectangle(b, x0 + k * gx, yy, ws, ws * 1.25f); }
			x += bw + (r.NextDouble() < 0.25 ? 3f : 0f);
		}
	}

	// ── 별 받기: 달밤의 산사 ──
	public static void Night(Graphics g, float lw)
	{
		Grad(g, new RectangleF(0, 0, lw, H), new Color[] { Rgb(9, 11, 38), Rgb(20, 24, 72), Rgb(44, 48, 116), Rgb(92, 78, 146) }, new float[] { 0f, 0.42f, 0.74f, 1f });
		Random r = new Random(5); for (int i = 0; i < (int)(46 * lw / 400f); i++) { float u = (float)r.NextDouble(), x = u * lw * 1.1f - lw * 0.05f, y = 330f - u * 250f + ((float)r.NextDouble() - 0.5f) * 90f; Glow(g, x, y, 60f + 50f * (float)r.NextDouble(), 26f + 22f * (float)r.NextDouble(), r.Next(3) == 0 ? Rgb(190, 150, 255) : Rgb(140, 180, 255), 13); }
		Stars(g, lw, 430f, 150, 11); for (int i = 0; i < (int)(120 * lw / 400f); i++) { float u = (float)r.NextDouble(), x = u * lw, y = 330f - u * 250f + ((float)(r.NextDouble() + r.NextDouble()) - 1f) * 70f; using (SolidBrush b = new SolidBrush(Color.FromArgb(50 + r.Next(90), 220, 230, 255))) g.FillEllipse(b, x, y, 1.1f, 1.1f); }
		Moon(g, lw - 84f, 104f, 29f);
		Ridge(g, lw, 500f, 104f, 540f, 3, Rgb(66, 62, 130), Rgb(104, 92, 160), true); Ridge(g, lw, 526f, 74f, 566f, 8, Rgb(44, 44, 104), Rgb(70, 66, 134), true);
		Glow(g, lw * 0.3f, 520f, lw * 0.5f, 34f, Rgb(170, 160, 230), 40);
		Ridge(g, lw, 562f, 52f, H, 4, Rgb(28, 30, 78), Rgb(18, 20, 56), false); Color nc = Rgb(22, 24, 66);
		for (float x = 8f; x < lw; x += 13f + 15f * (float)r.NextDouble()) { float gy = 562f - Hill(x, 52f, 4) + 4f; if (Math.Abs(x - lw * 0.24f) < 34f) continue; Pine(g, x, gy, 20f + 24f * (float)r.NextDouble(), nc); }
		{ float px = lw * 0.24f; Pagoda(g, px, 562f - Hill(px, 52f, 4) + 5f, 62f, 5, Rgb(20, 22, 62)); Glow(g, px + 34f, 562f - Hill(px, 52f, 4) - 4f, 16f, 14f, Rgb(255, 200, 110), 130); }
		Grad(g, new RectangleF(0, 566f, lw, H - 566f), new Color[] { Rgb(24, 26, 70), Rgb(14, 16, 48) }, new float[] { 0f, 1f });
		using (Pen p = new Pen(Color.FromArgb(70, 130, 140, 220), 1.4f)) g.DrawLine(p, 0, 566f, lw, 566f); using (Pen p = new Pen(Rgb(20, 22, 60), 1.4f)) for (float x = 2f; x < lw; x += 6f + 9f * (float)r.NextDouble()) g.DrawLine(p, x, 567f, x + 2.5f * ((float)r.NextDouble() - 0.5f), 560f - 4f * (float)r.NextDouble());
		Vignette(g, lw, 120);
	}

	// ── 장애물 점프: 해 질 녘 퇴근길 ──
	public static void Dusk(Graphics g, float lw)
	{
		const float gy = H - 120f; Grad(g, new RectangleF(0, 0, lw, gy + 4f), new Color[] { Rgb(24, 20, 66), Rgb(62, 44, 116), Rgb(150, 82, 138), Rgb(246, 150, 124), Rgb(255, 204, 150) }, new float[] { 0f, 0.36f, 0.66f, 0.9f, 1f });
		Stars(g, lw, 200f, 60, 23); Moon(g, lw - 92f, 112f, 25f);
		Random r = new Random(9); for (int i = 0; i < (int)(9 * lw / 400f) + 3; i++) { float x = (float)r.NextDouble() * lw, y = 170f + 190f * (float)r.NextDouble(), w = 70f + 110f * (float)r.NextDouble(); Glow(g, x, y, w, 5f + 6f * (float)r.NextDouble(), y > 270f ? Rgb(255, 190, 170) : Rgb(200, 150, 220), 60); }
		Glow(g, lw * 0.36f, gy, lw * 0.42f, 130f, Rgb(255, 220, 170), 110);
		Ridge(g, lw, gy - 14f, 92f, gy + 4f, 6, Rgb(128, 76, 140), Rgb(206, 124, 142), true);
		Grad(g, new RectangleF(0, gy, lw, H - gy), new Color[] { Rgb(74, 64, 104), Rgb(48, 42, 78), Rgb(30, 26, 56) }, new float[] { 0f, 0.4f, 1f });
		Vignette(g, lw, 96);
	}
	public static void DuskCity(Graphics g) { City(g, 760f, 190f, 46f, 150f, 14, Rgb(74, 50, 112), Rgb(112, 68, 128), Rgb(255, 214, 130), 0.42, 4.4f); }
	public static void DuskTrees(Graphics g)
	{
		Random r = new Random(4); Color c = Rgb(46, 32, 82), d = Rgb(38, 26, 72); using (SolidBrush b = new SolidBrush(c)) g.FillRectangle(b, 0, 84f, 640f, 6f);
		for (float x = 26f; x < 620f; x += 38f + 50f * (float)r.NextDouble()) { float h = 26f + 22f * (float)r.NextDouble(); using (SolidBrush b = new SolidBrush(r.Next(2) == 0 ? c : d)) { g.FillRectangle(b, x - 1.6f, 90f - h * 0.6f, 3.2f, h * 0.6f); g.FillEllipse(b, x - h * 0.42f, 90f - h * 1.35f, h * 0.84f, h * 0.9f); g.FillEllipse(b, x - h * 0.62f, 90f - h * 1.05f, h * 0.7f, h * 0.6f); g.FillEllipse(b, x - h * 0.05f, 90f - h * 1.08f, h * 0.68f, h * 0.6f); } }
		foreach (float x in new float[] { 110f, 324f, 538f }) { using (Pen p = new Pen(Rgb(34, 24, 62), 2.6f) { StartCap = LineCap.Round, EndCap = LineCap.Round }) { g.DrawLine(p, x, 90f, x, 16f); g.DrawArc(p, x, 8f, 22f, 16f, 180f, 100f); } Glow(g, x + 16f, 13f, 24f, 24f, Rgb(255, 220, 140), 150); using (SolidBrush b = new SolidBrush(Rgb(255, 240, 196))) g.FillEllipse(b, x + 12f, 8.5f, 8f, 6f); }
	}

	// ── 카드 짝맞추기: 벨벳 카드 테이블 ──
	public static void Table(Graphics g, float lw)
	{
		Grad(g, new RectangleF(0, 0, lw, H), new Color[] { Rgb(24, 58, 96), Rgb(20, 74, 104), Rgb(14, 48, 84) }, new float[] { 0f, 0.5f, 1f }); Glow(g, lw / 2f, H * 0.48f, lw * 0.75f, H * 0.52f, Rgb(70, 170, 190), 92);
		using (Pen p = new Pen(Color.FromArgb(13, 255, 255, 255), 1f)) for (float k = -H; k < lw + H; k += 26f) { g.DrawLine(p, k, 0, k + H, H); g.DrawLine(p, k, H, k + H, 0); }
		Random r = new Random(2); for (int i = 0; i < 1500; i++) using (SolidBrush b = new SolidBrush(Color.FromArgb(7 + r.Next(10), r.Next(2) == 0 ? Color.White : Color.Black))) g.FillRectangle(b, (float)r.NextDouble() * lw, (float)r.NextDouble() * H, 1.1f, 1.1f);
		using (GraphicsPath q = Gfx.Round(new RectangleF(13f, 100f, lw - 26f, 440f), 26f)) { using (SolidBrush b = new SolidBrush(Color.FromArgb(44, 4, 16, 36))) g.FillPath(b, q); using (Pen p = new Pen(Color.FromArgb(150, 226, 190, 110), 1.6f)) g.DrawPath(p, q); }
		using (GraphicsPath q = Gfx.Round(new RectangleF(18f, 105f, lw - 36f, 430f), 22f)) using (Pen p = new Pen(Color.FromArgb(60, 226, 190, 110), 1f)) g.DrawPath(p, q);
		Vignette(g, lw, 130);
	}

	// ── 5초 챌린지: 퍼지는 햇살 ──
	public static void Rays(Graphics g, float lw)   // 색은 게임마다 달라서 밑바탕에 따로 칠하고, 이건 그 위에 얹는 흰 햇살만이에요
	{
		float cx = lw / 2f, cy = 270f, R = 640f;
		using (GraphicsPath c = new GraphicsPath()) { c.AddEllipse(cx - R, cy - R, R * 2f, R * 2f); using (PathGradientBrush pb = new PathGradientBrush(c)) { pb.CenterPoint = new PointF(cx, cy); pb.CenterColor = Color.FromArgb(64, 255, 255, 255); pb.SurroundColors = new Color[] { Color.FromArgb(14, 255, 255, 255) }; for (int i = 0; i < 14; i++) { double t0 = (i * 2) * Math.PI / 14 + 0.11, t1 = t0 + Math.PI / 14; g.FillPolygon(pb, new PointF[] { new PointF(cx, cy), new PointF(cx + R * (float)Math.Cos(t0), cy + R * (float)Math.Sin(t0)), new PointF(cx + R * (float)Math.Cos(t1), cy + R * (float)Math.Sin(t1)) }); } } }
		using (SolidBrush d = new SolidBrush(Color.FromArgb(20, 255, 255, 255))) for (int y = 0; y < 9; y++) for (int x = 0; x < 13; x++) { float sz = 2.2f + y * 0.62f, px = x * lw / 12f + (y % 2) * lw / 24f, py = 470f + y * 16f; g.FillEllipse(d, px - sz, py - sz, sz * 2f, sz * 2f); }
		Vignette(g, lw, 70);
	}

	// ── 시간 맞추기: 시계 방 ──
	public static void Clock(Graphics g, float lw)
	{
		Grad(g, new RectangleF(0, 0, lw, H), new Color[] { Rgb(14, 17, 52), Rgb(34, 30, 92), Rgb(66, 42, 116) }, new float[] { 0f, 0.55f, 1f }); Stars(g, lw, 560f, 90, 31); float cx = lw / 2f, cy = 330f; Glow(g, cx, cy, 250f, 250f, Rgb(130, 120, 255), 74);
		for (int k = 0; k < 4; k++) { float R = 142f + k * 40f; using (Pen p = new Pen(Color.FromArgb(30 - k * 6, 200, 200, 255), 1.4f)) g.DrawEllipse(p, cx - R, cy - R, R * 2f, R * 2f); }
		using (Pen p = new Pen(Color.FromArgb(24, 210, 205, 255), 1.2f)) for (int k = 0; k < 72; k++) { double an = k * Math.PI / 36; float r0 = 182f, r1 = k % 6 == 0 ? 202f : 190f; g.DrawLine(p, cx + r0 * (float)Math.Cos(an), cy + r0 * (float)Math.Sin(an), cx + r1 * (float)Math.Cos(an), cy + r1 * (float)Math.Sin(an)); }
		Vignette(g, lw, 120);
	}

	// ── 리듬 도장: 무대 ──
	public static void Stage(Graphics g, float lw)
	{
		Grad(g, new RectangleF(0, 0, lw, H), new Color[] { Rgb(22, 12, 50), Rgb(62, 26, 92), Rgb(124, 42, 118) }, new float[] { 0f, 0.6f, 1f });
		Color[] bc = { Rgb(120, 200, 255), Rgb(255, 130, 210), Rgb(255, 220, 130) };
		for (int i = 0; i < 6; i++) { bool left = i < 3; float x0 = left ? 20f + i * 34f : lw - 20f - (i - 3) * 34f, x1 = left ? lw * (0.42f + i * 0.24f) : lw * (0.58f - (i - 3) * 0.24f); using (GraphicsPath p = new GraphicsPath()) { p.AddPolygon(new PointF[] { new PointF(x0 - 5f, -4f), new PointF(x0 + 5f, -4f), new PointF(x1 + 58f, H * 0.86f), new PointF(x1 - 58f, H * 0.86f) }); using (LinearGradientBrush b = new LinearGradientBrush(new RectangleF(0, -5f, lw, H), A(58, bc[i % 3]), A(0, bc[i % 3]), 90f)) g.FillPath(b, p); } }
		Grad(g, new RectangleF(0, 486f, lw, H - 486f), new Color[] { Color.FromArgb(0, 20, 8, 40), Color.FromArgb(210, 20, 8, 40) }, new float[] { 0f, 1f });
		using (Pen p = new Pen(Color.FromArgb(46, 255, 150, 220), 1.2f)) { for (int k = -9; k <= 9; k++) g.DrawLine(p, lw / 2f + k * 22f, 500f, lw / 2f + k * 62f, H); for (int k = 0; k < 6; k++) { float y = 500f + k * k * 4.2f; g.DrawLine(p, 0, y, lw, y); } }
		Stars(g, lw, 420f, 40, 77); Vignette(g, lw, 130);
	}

	// ── 농구 슛: 실내 체육관 (관중석은 축구장 그림의 윗부분을 써요) ──
	public static void Arena(Graphics g, float lw)
	{
		Grad(g, new RectangleF(0, 0, lw, 330f), new Color[] { Rgb(10, 14, 48), Rgb(26, 38, 104) }, new float[] { 0f, 1f });
		using (Bitmap s = Spr.Load("bg_soccer")) if (s != null) using (ImageAttributes ia = new ImageAttributes()) { ia.SetWrapMode(WrapMode.TileFlipXY); g.InterpolationMode = InterpolationMode.HighQualityBicubic; float srcH = s.Height * 0.262f; g.DrawImage(s, new PointF[] { new PointF(0, 0), new PointF(lw, 0), new PointF(0, 332f) }, new RectangleF(0, 0, s.Width, srcH), GraphicsUnit.Pixel, ia); }
		Grad(g, new RectangleF(0, 0, lw, 332f), new Color[] { Color.FromArgb(90, 8, 10, 44), Color.FromArgb(36, 16, 16, 60), Color.FromArgb(130, 14, 14, 50) }, new float[] { 0f, 0.5f, 1f });
		// 전광판 띠
		Grad(g, new RectangleF(0, 326f, lw, 30f), new Color[] { Rgb(18, 26, 74), Rgb(34, 52, 130), Rgb(16, 22, 66) }, new float[] { 0f, 0.5f, 1f });
		for (float x = -8f; x < lw; x += 86f) { using (SolidBrush b = new SolidBrush(Color.FromArgb(200, 72, 206, 190))) g.FillPolygon(b, new PointF[] { new PointF(x, 351f), new PointF(x + 12f, 331f), new PointF(x + 20f, 331f), new PointF(x + 8f, 351f) }); using (SolidBrush b = new SolidBrush(Color.FromArgb(200, 255, 196, 84))) g.FillPolygon(b, new PointF[] { new PointF(x + 15f, 351f), new PointF(x + 27f, 331f), new PointF(x + 35f, 331f), new PointF(x + 23f, 351f) }); using (SolidBrush b = new SolidBrush(Color.FromArgb(70, 255, 255, 255))) g.FillEllipse(b, x + 52f, 336f, 10f, 10f); }
		// 마룻바닥
		Grad(g, new RectangleF(0, 356f, lw, H - 356f), new Color[] { Rgb(150, 94, 54), Rgb(206, 140, 84), Rgb(226, 162, 102) }, new float[] { 0f, 0.45f, 1f });
		GraphicsState st = g.Save(); g.SetClip(new RectangleF(0, 356f, lw, H - 356f)); float vx = lw / 2f, vy = 210f;
		using (Pen p = new Pen(Color.FromArgb(44, 96, 52, 22), 1.1f)) for (int k = -34; k <= 34; k++) g.DrawLine(p, vx + k * 20f, 356f, vx + k * 20f * (H - vy) / (356f - vy), H);
		Random r = new Random(6); for (int k = -34; k <= 34; k++) { float u0 = (float)r.NextDouble(); for (float u = u0 * 0.3f; u < 1f; u += 0.22f + 0.3f * (float)r.NextDouble()) { float y = 356f + (H - 356f) * u * u, x = vx + k * 20f * (y - vy) / (356f - vy), x2 = vx + (k + 1) * 20f * (y - vy) / (356f - vy); using (Pen p = new Pen(Color.FromArgb(40, 96, 52, 22), 1f)) g.DrawLine(p, x, y, x2, y); } }
		using (Pen p = new Pen(Color.FromArgb(110, 255, 250, 236), 2.4f)) { g.DrawLine(p, 0, 392f, lw, 392f); g.DrawEllipse(p, vx - 150f, 404f, 300f, 84f); }
		for (int k = 0; k < 4; k++) Glow(g, lw * (0.14f + 0.24f * k), 440f + (k % 2) * 40f, 70f, 26f, Rgb(255, 240, 210), 70);
		g.Restore(st); Vignette(g, lw, 90);
	}

	// ── 오락실 메뉴·랭킹 ──
	public static void Lobby(Graphics g, float lw)
	{
		Grad(g, new RectangleF(0, 0, lw, H), new Color[] { Rgb(12, 14, 44), Rgb(24, 28, 84), Rgb(46, 34, 100) }, new float[] { 0f, 0.62f, 1f });
		Glow(g, lw * 0.08f, 30f, lw * 0.62f, 210f, Rgb(40, 190, 190), 74); Glow(g, lw * 0.98f, H * 0.9f, lw * 0.66f, 260f, Rgb(214, 80, 190), 66); Glow(g, lw * 0.72f, 250f, lw * 0.5f, 200f, Rgb(80, 110, 255), 40);
		using (Pen p = new Pen(Color.FromArgb(17, 170, 200, 255), 1f)) { for (int k = -16; k <= 16; k++) g.DrawLine(p, lw / 2f + k * 26f, 430f, lw / 2f + k * 92f, H); for (int k = 0; k < 9; k++) { float y = 430f + k * k * 2.7f; g.DrawLine(p, 0, y, lw, y); } }
		Stars(g, lw, 560f, 46, 3); Vignette(g, lw, 90);
	}
}
