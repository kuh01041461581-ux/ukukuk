using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;

// ── 코드로 그리는 게임 물건들 ─ 돌·나무·얼음·쇠 블록, 과녁, 구멍, 구슬, 종이 … ─────────────────────
// 질감과 명암까지 정성껏 그리되 화면 크기로 한 번만 그려 두고(Put) 프레임마다 그대로 찍어서, 예전에 도형을 매번 그리던 것보다 오히려 가벼워요
internal static class Art
{
	private sealed class Ent { public Bitmap B; public int Use; }
	private static readonly Dictionary<string, Ent> cache = new Dictionary<string, Ent>(); private static int tick; private static long bytes; private const long Max0 = 6L * 1024 * 1024;
	public static void Clear() { foreach (Ent a in cache.Values) a.B.Dispose(); cache.Clear(); bytes = 0; }
	// key 그림을 (x,y,w,h) 자리에. 처음 한 번만 paint 로 그려요 (paint 의 좌표는 0,0 ~ w,h). nw·nh 를 주면 그 크기로 그려 둔 그림 하나를 늘였다 줄였다 해요
	public static void Put(Graphics g, string key, float x, float y, float w, float h, Action<Graphics, float, float> paint, float rot = 0f, float al = 1f, bool flip = false, float nw = 0f, float nh = 0f)
	{
		if (w < 0.6f || h < 0.6f || al <= 0.004f) return; bool same = nw <= 0f || Math.Abs(nw - w) < 0.02f && Math.Abs(nh - h) < 0.02f; Bitmap b = Get(g, key, nw > 0f ? nw : w, nw > 0f ? nh : h, paint);
		if (rot == 0f && !flip && same && (Still || w * h > 7000f) && Px.Fix(g, b, x, y, al)) return;   // 크기가 그대로인 큰 그림·붙박이 그림은 픽셀에 맞춰 그대로 찍어요 (더 빠르고 또렷해요)
		if (rot == 0f && !flip) Px.Part(g, b, new RectangleF(x, y, w, h), new RectangleF(0, 0, b.Width, b.Height), al); else Px.Spin(g, b, x + w / 2f, y + h / 2f, w, h, rot, flip, al);
	}
	public static bool Still;   // 켜 두면 작은 그림도 픽셀에 맞춰 찍어요. 움직이지 않는 것(판·단추·게이지)을 그릴 때만 잠깐 켜요
	public static void Pin(Graphics g, string key, float x, float y, float w, float h, Action<Graphics, float, float> paint, float al = 1f, float nw = 0f, float nh = 0f) { bool o = Still; Still = true; try { Put(g, key, x, y, w, h, paint, 0f, al, false, nw, nh); } finally { Still = o; } }
	// 그림의 일부(0~1)만 제자리에 — 차오르는 게이지처럼
	public static void Cut(Graphics g, string key, float x, float y, float w, float h, Action<Graphics, float, float> paint, float u0, float v0, float u1, float v1)
	{
		if (u1 - u0 < 0.002f || v1 - v0 < 0.002f) return; Bitmap b = Get(g, key, w, h, paint); { int a0 = (int)Math.Round(b.Width * u0), a1 = (int)Math.Round(b.Width * u1), b0 = (int)Math.Round(b.Height * v0), b1 = (int)Math.Round(b.Height * v1); if (a1 <= a0 || b1 <= b0 || Px.Fix(g, b, x + w * a0 / b.Width, y + h * b0 / b.Height, 1f, a0, b0, a1 - a0, b1 - b0)) return; } Px.Part(g, b, new RectangleF(x + w * u0, y + h * v0, w * (u1 - u0), h * (v1 - v0)), new RectangleF(b.Width * u0, b.Height * v0, b.Width * (u1 - u0), b.Height * (v1 - v0)), 1f);
	}
	private static Bitmap Get(Graphics g, string key, float nw, float nh, Action<Graphics, float, float> paint)
	{
		float s = Math.Max(0.4f, Math.Min(3f, ImgCache.Scale(g))); int W = Math.Max(1, (int)Math.Round(nw * s)), H = Math.Max(1, (int)Math.Round(nh * s)); string k = key + "/" + W + "x" + H; Ent a;
		if (!cache.TryGetValue(k, out a))
		{
			long Max = s <= 1.6f ? Max0 : (long)(Max0 * s * s / 2.56f); if (bytes > Max) { List<KeyValuePair<string, Ent>> all = new List<KeyValuePair<string, Ent>>(cache); all.Sort((p, q) => p.Value.Use.CompareTo(q.Value.Use)); foreach (KeyValuePair<string, Ent> p in all) { if (bytes <= Max * 7 / 10) break; bytes -= p.Value.B.Width * (long)p.Value.B.Height * 4; p.Value.B.Dispose(); cache.Remove(p.Key); } }
			Bitmap b = new Bitmap(W, H, PixelFormat.Format32bppPArgb); using (Graphics q = Graphics.FromImage(b)) { q.SmoothingMode = SmoothingMode.AntiAlias; q.PixelOffsetMode = PixelOffsetMode.HighQuality; q.InterpolationMode = InterpolationMode.HighQualityBicubic; q.ScaleTransform(W / nw, H / nh); paint(q, nw, nh); } a = new Ent { B = b }; cache[k] = a; bytes += W * (long)H * 4;
		}
		a.Use = ++tick; return a.B;
	}
	// ───── 어디서나 쓰는 것: 부드러운 그림자·빛·점선 길·게이지 ─────
	// 바닥 그림자: 딱딱한 타원 대신 가장자리가 번지는 그늘 (a = 짙기, x·y·w·h = 예전 타원 자리)
	public static void Shade(Graphics g, int a, float x, float y, float w, float h) { Shade(g, Color.FromArgb(Math.Max(0, Math.Min(255, a)), 0, 0, 0), x, y, w, h); }
	public static void Shade(Graphics g, Color c, float x, float y, float w, float h)
	{
		if (c.A < 3 || w <= 0f || h <= 0f) return; float ex = w * 0.17f, ey = h * 0.17f; Color k = Color.FromArgb(255, c.R, c.G, c.B);
		Put(g, "shade" + k.ToArgb(), x - ex, y - ey, w + ex * 2f, h + ey * 2f, (q, W, H) => Soft(q, W, H, k, 0.34f), 0f, Math.Min(1f, c.A / 255f * 1.22f), false, 48f, 24f);
	}
	// 둥근 빛 (가운데가 가장 밝고 밖으로 사라져요)
	public static void Glow(Graphics g, Color c, float cx, float cy, float rx, float ry) { if (c.A < 3) return; Color k = Color.FromArgb(255, c.R, c.G, c.B); Put(g, "glow" + k.ToArgb(), cx - rx, cy - ry, rx * 2f, ry * 2f, (q, W, H) => Soft(q, W, H, k, 0f), 0f, c.A / 255f, false, 64f, 64f); }
	private static void Soft(Graphics q, float w, float h, Color c, float flat)
	{
		using (GraphicsPath p = new GraphicsPath()) { p.AddEllipse(0, 0, w, h); using (PathGradientBrush b = new PathGradientBrush(p)) { ColorBlend cb = new ColorBlend(); if (flat > 0f) { cb.Positions = new[] { 0f, 0.22f, 0.5f, 1f - flat * 0.5f, 1f }; cb.Colors = new[] { Color.FromArgb(0, c), Color.FromArgb(70, c), Color.FromArgb(190, c), c, c }; } else { cb.Positions = new[] { 0f, 0.3f, 0.62f, 1f }; cb.Colors = new[] { Color.FromArgb(0, c), Color.FromArgb(46, c), Color.FromArgb(140, c), c }; } b.InterpolationColors = cb; q.FillPath(b, p); } }
	}
	// 길을 따라 흘러가는 점들. r0→r1 크기, a0→a1 짙기
	public static void Trail(Graphics g, IList<PointF> p, float gap, float phase, Color c, float r0, float r1, int a0 = 255, int a1 = 255)
	{
		if (p == null || p.Count < 2) return; float tot = 0f; for (int i = 1; i < p.Count; i++) tot += Len(p[i - 1], p[i]); if (tot < 2f) return; float d = gap * (phase - (float)Math.Floor(phase)), acc = 0f; int k = 1; float sg = Len(p[0], p[1]); Color c1 = Color.FromArgb(255, c.R, c.G, c.B);
		while (d < tot) { while (k < p.Count - 1 && acc + sg < d) { acc += sg; k++; sg = Len(p[k - 1], p[k]); } float u = sg < 0.001f ? 0f : (d - acc) / sg, v = d / tot, r = r0 + (r1 - r0) * v, x = p[k - 1].X + (p[k].X - p[k - 1].X) * u, y = p[k - 1].Y + (p[k].Y - p[k - 1].Y) * u; Put(g, "dot" + c1.ToArgb(), x - r * 1.5f, y - r * 1.5f, r * 3f, r * 3f, (q, w, h) => { Rad(q, w / 2, h / 2, w / 2, h / 2, Color.FromArgb(190, 0, 0, 20), Color.FromArgb(0, 0, 0, 20)); Rad(q, w / 2, h / 2, w / 3, h / 3, Mix(c1, Color.White, 0.55f), c1, -0.3f, -0.3f); }, 0f, (a0 + (a1 - a0) * v) / 255f, false, 15f, 15f); d += gap; }
	}
	private static float Len(PointF a, PointF b) { float x = b.X - a.X, y = b.Y - a.Y; return (float)Math.Sqrt(x * x + y * y); }
	// 게이지: 파인 홈 + 색 띠(v 만큼) + 알맞은 구간(z0~z1) + 손잡이. up = 아래에서 위로
	public static void Gauge(Graphics g, float x, float y, float w, float h, float v, Color a, Color b, bool up = false, float z0 = 0f, float z1 = 0f, bool fill = true, bool knob = true, float al = 1f)
	{
		if (float.IsNaN(v)) v = 0f; v = Math.Max(0f, Math.Min(1f, v)); string id = (up ? "gu" : "gh") + (int)(w * 10) + "x" + (int)(h * 10); Pin(g, id, x - 5f, y - 5f, w + 10f, h + 10f, (q, W, H) => Trough(q, W, H, up), al);
		if (fill) { if (up) Cut(g, id + a.ToArgb() + b.ToArgb(), x, y, w, h, (q, W, H) => Band(q, W, H, a, b, true), 0f, 1f - v, 1f, 1f); else Cut(g, id + a.ToArgb() + b.ToArgb(), x, y, w, h, (q, W, H) => Band(q, W, H, a, b, false), 0f, 0f, v, 1f); }
		if (z1 > z0) { RectangleF r = up ? new RectangleF(x - 2.5f, y + h * (1f - z1), w + 5f, h * (z1 - z0)) : new RectangleF(x + w * z0, y - 2.5f, w * (z1 - z0), h + 5f); Pin(g, "gz" + (int)(r.Width * 2) + "x" + (int)(r.Height * 2), r.X, r.Y, r.Width, r.Height, Zone, al); }
		if (knob) { if (up) Put(g, "gku" + (int)w, x - 5f, y + h * (1f - v) - 6f, w + 10f, 12f, Knob, 0f, al); else Put(g, "gkh" + (int)h, x + w * v - 6f, y - 5f, 12f, h + 10f, Knob, 0f, al); }
	}
	private static void Trough(Graphics q, float w, float h, bool up)
	{
		RectangleF o = new RectangleF(0.8f, 0.8f, w - 1.6f, h - 1.6f), b = new RectangleF(4.4f, 4.4f, w - 8.8f, h - 8.8f); float ro = Math.Min(o.Width, o.Height) / 2f - 0.2f, rb = Math.Min(b.Width, b.Height) / 2f - 0.1f; using (GraphicsPath gp = Gfx.Round(o, ro)) { FillG(q, gp, o, Color.FromArgb(226, 74, 86, 122), Color.FromArgb(226, 26, 32, 58), 90f); using (Pen p = new Pen(Color.FromArgb(150, 196, 214, 255), 1.1f)) q.DrawPath(p, gp); }
		using (GraphicsPath gp = Gfx.Round(b, rb)) { FillG(q, gp, b, C(8, 10, 26), C(34, 42, 74), up ? 0f : 90f); GraphicsState st = q.Save(); q.SetClip(gp); using (Pen p = new Pen(Color.FromArgb(60, 210, 224, 255), 1f)) for (int k = 1; k < 10; k++) { if (up) { float y = b.Y + b.Height * k / 10f; q.DrawLine(p, b.X + b.Width * (k == 5 ? 0.2f : 0.5f), y, b.Right, y); } else { float x = b.X + b.Width * k / 10f; q.DrawLine(p, x, b.Y + b.Height * (k == 5 ? 0.2f : 0.5f), x, b.Bottom); } } q.Restore(st); }
	}
	private static void Band(Graphics q, float w, float h, Color a, Color b, bool up)
	{
		RectangleF r = new RectangleF(0.4f, 0.4f, w - 0.8f, h - 0.8f); using (GraphicsPath gp = Gfx.Round(r, Math.Min(r.Width, r.Height) / 2f - 0.1f)) { FillG(q, gp, r, a, b, up ? 270f : 0f); if (up) FillG(q, gp, r, Color.FromArgb(120, 255, 255, 255), Color.FromArgb(70, 0, 0, 0), 0f); else FillG(q, gp, r, Color.FromArgb(130, 255, 255, 255), Color.FromArgb(70, 0, 0, 0), 90f); }
	}
	private static void Zone(Graphics q, float w, float h) { RectangleF r = new RectangleF(1f, 1f, w - 2f, h - 2f); using (GraphicsPath gp = Gfx.Round(r, Math.Min(5f, Math.Min(r.Width, r.Height) / 2f))) { FillG(q, gp, r, Color.FromArgb(170, 150, 255, 180), Color.FromArgb(150, 40, 190, 100), 90f); using (Pen p = new Pen(Color.FromArgb(240, 214, 255, 222), 1.5f)) q.DrawPath(p, gp); } }
	private static void Knob(Graphics q, float w, float h)
	{
		RectangleF r = new RectangleF(1.6f, 1.6f, w - 3.2f, h - 3.2f); float rd = Math.Min(r.Width, r.Height) / 2f; using (GraphicsPath gp = Gfx.Round(new RectangleF(r.X - 1.2f, r.Y - 0.4f, r.Width + 2.4f, r.Height + 1.8f), rd + 0.6f)) using (SolidBrush s = new SolidBrush(Color.FromArgb(120, 0, 0, 0))) q.FillPath(s, gp); using (GraphicsPath gp = Gfx.Round(r, rd)) { FillG(q, gp, r, Color.White, C(206, 214, 232), 90f); using (Pen p = new Pen(C(70, 82, 116), 1f)) q.DrawPath(p, gp); }
	}
	// 동그란 버튼·표시판 (유리 단추)
	public static void Disc(Graphics q, float w, float h, Color c)
	{
		float m = w / 2f, r = w / 2f - 1.6f; El(q, Color.FromArgb(c.A * 120 / 255, 0, 0, 0), m, m + 1.4f, r, r); Rad(q, m, m, r, r, Color.FromArgb(c.A, Mix(c, Color.White, 0.26f)), Color.FromArgb(c.A, Mix(c, Color.Black, 0.24f)), -0.1f, -0.55f); using (Pen p = new Pen(Color.FromArgb(c.A, Mix(c, Color.White, 0.58f)), 1.5f)) q.DrawEllipse(p, m - r, m - r, r * 2, r * 2); using (Pen p = new Pen(Color.FromArgb(110, 255, 255, 255), 1.3f) { StartCap = LineCap.Round, EndCap = LineCap.Round }) q.DrawArc(p, m - r + 3, m - r + 3, r * 2 - 6, r * 2 - 6, 205, 130);
	}
	// 반투명 안내판: 어두운 유리 + 가는 빛 테두리
	public static void Glass(Graphics q, float w, float h, float rad, Color c)
	{
		RectangleF b = new RectangleF(1f, 1f, w - 2f, h - 2f); using (GraphicsPath gp = Gfx.Round(b, rad)) { FillG(q, gp, b, Color.FromArgb(c.A, Mix(c, Color.White, 0.14f)), Color.FromArgb(c.A, Mix(c, Color.Black, 0.22f)), 90f); GraphicsState st = q.Save(); q.SetClip(gp); using (LinearGradientBrush s = new LinearGradientBrush(new RectangleF(0, 0, w, h * 0.5f + 1f), Color.FromArgb(46, 255, 255, 255), Color.FromArgb(0, 255, 255, 255), 90f)) q.FillRectangle(s, 0, 0, w, h * 0.5f); q.Restore(st); using (Pen p = new Pen(Color.FromArgb(120, 200, 220, 255), 1.2f)) q.DrawPath(p, gp); }
	}
	// 길이가 자주 바뀌는 판·알약: 양 끝만 그려 두고 가운데는 늘려요 (길이마다 새로 그리지 않아요)
	public static void Slice(Graphics g, string key, float x, float y, float w, float h, float cap, Action<Graphics, float, float> paint, float al = 1f)
	{
		if (w < 1f || h < 1f || al <= 0.004f) return; if (w < cap * 2f + 1f) { Put(g, key + "s", x, y, w, h, paint, 0f, al); return; } Px.Slice(g, Get(g, key, cap * 2f + 4f, h, paint), x, y, w, h, cap, al);
	}
	public static void Panel(Graphics g, float x, float y, float w, float h, float rad, Color c, float al = 1f) { Slice(g, "gl" + (int)(rad * 2) + c.ToArgb(), x, y, w, h, rad + 2f, (q, W, H) => Glass(q, W, H, rad, c), al); }
	public static void Panel(Graphics g, RectangleF r, float rad, Color c, float al = 1f) { Panel(g, r.X, r.Y, r.Width, r.Height, rad, c, al); }
	public static void Button(Graphics g, RectangleF r, float rad, Color c, bool hot, bool on = true) { Color k = hot ? Mix(c, Color.White, 0.16f) : c; Slice(g, "bt" + (int)(rad * 2) + k.ToArgb(), r.X, r.Y - (hot ? 1f : 0f), r.Width, r.Height, rad + 4f, (q, W, H) => Gel(q, W, H, rad, k), on ? 1f : 0.45f); }
	// 리듬 레인: 위로 사라지는 유리 길
	public static void Lane(Graphics q, float w, float h, Color c)
	{
		RectangleF b = new RectangleF(1f, 1f, w - 2f, h - 2f); using (GraphicsPath gp = Gfx.Round(b, 16f)) { FillG(q, gp, b, Color.FromArgb(40, 10, 8, 40), Color.FromArgb(170, Mix(c, C(10, 8, 40), 0.72f)), 90f); GraphicsState st = q.Save(); q.SetClip(gp); using (Pen p = new Pen(Color.FromArgb(26, 255, 255, 255), 1f)) for (float y = 24f; y < h; y += 42f) q.DrawLine(p, 8f, y, w - 8f, y); foreach (float x in new[] { 1.6f, w - 1.6f }) using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(0, -1f, w, h + 2f), Color.FromArgb(0, c), Color.FromArgb(235, Mix(c, Color.White, 0.2f)), 90f)) using (Pen p = new Pen(lb, 2.4f)) q.DrawLine(p, x, 0, x, h); using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(0, h * 0.62f, w, h * 0.38f + 1f), Color.FromArgb(0, c), Color.FromArgb(80, c), 90f)) q.FillRectangle(lb, 0, h * 0.62f + 1f, w, h * 0.38f); q.Restore(st); }
	}
	public static Color C(int r, int g, int b) { return Color.FromArgb(r, g, b); }
	public static Color A(int a, Color c) { return Color.FromArgb(Math.Max(0, Math.Min(255, a)), c); }
	public static Color Mix(Color a, Color b, float t) { return Color.FromArgb((int)(a.R + (b.R - a.R) * t), (int)(a.G + (b.G - a.G) * t), (int)(a.B + (b.B - a.B) * t)); }
	private static void FillG(Graphics q, GraphicsPath p, RectangleF r, Color a, Color b, float ang) { using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(r.X - 1, r.Y - 1, r.Width + 2, r.Height + 2), a, b, ang)) q.FillPath(lb, p); }
	private static void Rad(Graphics q, float cx, float cy, float rx, float ry, Color mid, Color edge, float fx = 0f, float fy = 0f) { using (GraphicsPath p = new GraphicsPath()) { p.AddEllipse(cx - rx, cy - ry, rx * 2, ry * 2); using (PathGradientBrush b = new PathGradientBrush(p)) { b.CenterPoint = new PointF(cx + fx * rx, cy + fy * ry); b.CenterColor = mid; b.SurroundColors = new[] { edge }; q.FillPath(b, p); } } }
	private static void El(Graphics q, Color c, float cx, float cy, float rx, float ry) { using (SolidBrush b = new SolidBrush(c)) q.FillEllipse(b, cx - rx, cy - ry, rx * 2, ry * 2); }

	// ───── 블록: 0 돌 · 1 나무 · 2 얼음 · 3 두꺼운 유리 · 4 쇠 · 5 금 간 나무 ─────
	public static void Block(Graphics q, float w, float h, int m, int seed)
	{
		Random r = new Random(seed * 131 + m); RectangleF b = new RectangleF(0.8f, 0.8f, w - 1.6f, h - 1.6f); float rad = Math.Min(6f, Math.Min(w, h) / 3f);
		using (GraphicsPath gp = Gfx.Round(b, rad))
		{
			GraphicsState st = q.Save(); q.SetClip(gp);
			if (m == 0)
			{
				FillG(q, gp, b, C(176, 168, 160), C(128, 120, 114), 72f); float rh = h > 40f ? 21f : Math.Max(9f, h / Math.Max(1f, (float)Math.Round(h / 20f))); int row = 0;
				for (float y = 0; y < h; y += rh, row++) { float bw = Math.Max(20f, w * 0.56f); for (float x = -(row % 2) * bw * 0.5f; x < w; x += bw) { RectangleF t = new RectangleF(x + 1f, y + 1f, bw - 2f, rh - 2f); int v = r.Next(-16, 17); using (GraphicsPath tp = Gfx.Round(t, 2.6f)) { FillG(q, tp, t, C(184 + v, 175 + v, 166 + v), C(142 + v, 134 + v, 127 + v), 80f); using (Pen p = new Pen(Color.FromArgb(120, 226, 220, 212), 1f)) q.DrawLine(p, t.X + 2, t.Y + 0.8f, t.Right - 2, t.Y + 0.8f); using (Pen p = new Pen(Color.FromArgb(96, 66, 58, 54), 1.2f)) q.DrawLine(p, t.X + 2, t.Bottom - 0.5f, t.Right - 2, t.Bottom - 0.5f); } } }
				for (int i = 0; i < (int)(w * h / 26f); i++) El(q, r.Next(2) == 0 ? Color.FromArgb(34, 60, 52, 48) : Color.FromArgb(40, 235, 230, 224), (float)r.NextDouble() * w, (float)r.NextDouble() * h, 0.5f + (float)r.NextDouble() * 1.1f, 0.5f + (float)r.NextDouble() * 0.8f);
				if (r.Next(2) == 0) for (int i = 0; i < 9; i++) El(q, Color.FromArgb(90, 98 + r.Next(40), 146 + r.Next(30), 74), (float)r.NextDouble() * w * 0.5f, h - 2f - (float)r.NextDouble() * 9f, 2.4f + r.Next(3), 1.8f);   // 이끼
			}
			else if (m == 1 || m == 5)
			{
				bool up = h >= w; Color a = m == 1 ? C(214, 160, 100) : C(188, 136, 86), d = m == 1 ? C(166, 112, 62) : C(140, 94, 56); FillG(q, gp, b, a, d, up ? 0f : 90f); float len = up ? h : w, th = up ? w : h; int n = Math.Max(1, (int)Math.Round(th / 20f));
				for (int k = 0; k < n; k++)
				{
					float o = th * k / n, pw = th / n; if (k > 0) using (Pen p = new Pen(Color.FromArgb(150, 92, 56, 26), 1.6f)) { if (up) q.DrawLine(p, o, 0, o, h); else q.DrawLine(p, 0, o, w, o); }
					for (int i = 0; i < 5; i++) { float c0 = o + pw * (0.14f + 0.18f * i + (float)r.NextDouble() * 0.05f), wv = (float)(r.NextDouble() - 0.5) * 3.2f; using (Pen p = new Pen(Color.FromArgb(46 + r.Next(40), 104, 62, 28), 0.7f + (float)r.NextDouble() * 0.6f)) { if (up) q.DrawBezier(p, c0, 0, c0 + wv, len * 0.33f, c0 - wv, len * 0.66f, c0, len); else q.DrawBezier(p, 0, c0, len * 0.33f, c0 + wv, len * 0.66f, c0 - wv, len, c0); } }
					if (len > 34f) { float kp = len * (0.3f + 0.4f * (float)r.NextDouble()), kc = o + pw * 0.5f; for (int i = 3; i >= 1; i--) El(q, Color.FromArgb(60, 96, 56, 24), up ? kc : kp, up ? kp : kc, (up ? 1.1f : 2f) * i, (up ? 2f : 1.1f) * i); }
					foreach (float e in new[] { 5f, len - 5f }) { float nx = up ? o + pw * 0.5f : e, ny = up ? e : o + pw * 0.5f; El(q, Color.FromArgb(220, 74, 66, 64), nx, ny, 1.7f, 1.7f); El(q, Color.FromArgb(200, 214, 210, 206), nx - 0.5f, ny - 0.5f, 0.6f, 0.6f); }
				}
				if (m == 5) using (Pen p = new Pen(Color.FromArgb(230, 52, 28, 12), 1.8f) { LineJoin = LineJoin.Round }) { float x = w * 0.5f, y = h * 0.5f, k = Math.Min(w, h) * 0.42f; PointF[] z = { new PointF(x - k * 0.5f, y - k), new PointF(x + k * 0.14f, y - k * 0.28f), new PointF(x - k * 0.3f, y + k * 0.3f), new PointF(x + k * 0.5f, y + k) }; q.DrawLines(p, z); p.Width = 1f; q.DrawLine(p, z[1], new PointF(x + k * 0.8f, y - k * 0.4f)); q.DrawLine(p, z[2], new PointF(x - k * 0.9f, y + k * 0.1f)); }
			}
			else if (m == 2 || m == 3)
			{
				using (SolidBrush s = new SolidBrush(Color.FromArgb(m == 2 ? 226 : 176, m == 2 ? 176 : 148, m == 2 ? 224 : 208, 246))) q.FillPath(s, gp); FillG(q, gp, b, Color.FromArgb(150, 244, 252, 255), Color.FromArgb(110, 74, 150, 214), 62f);
				for (int i = 0; i < 3; i++) { float x = w * (0.1f + 0.32f * i), t = Math.Min(w, h) * (0.10f + 0.07f * (i % 2)); using (SolidBrush s = new SolidBrush(Color.FromArgb(78 - i * 16, 255, 255, 255))) q.FillPolygon(s, new[] { new PointF(x + h * 0.32f, 0), new PointF(x + h * 0.32f + t, 0), new PointF(x + t - h * 0.1f, h), new PointF(x - h * 0.1f, h) }); }
				if (m == 2) using (Pen p = new Pen(Color.FromArgb(150, 255, 255, 255), 1f)) for (int i = 0; i < 4; i++) { float x = (float)r.NextDouble() * w, y = (float)r.NextDouble() * h; q.DrawLines(p, new[] { new PointF(x, y), new PointF(x + r.Next(-9, 10), y + r.Next(4, 12)), new PointF(x + r.Next(-12, 13), y + r.Next(12, 22)) }); El(q, Color.FromArgb(150, 255, 255, 255), (float)r.NextDouble() * w, (float)r.NextDouble() * h, 1.1f, 1.1f); }
				using (Pen p = new Pen(Color.FromArgb(200, 255, 255, 255), 2f)) q.DrawPath(p, gp);
			}
			else
			{
				FillG(q, gp, b, C(178, 188, 206), C(92, 102, 124), 78f); for (float y = 1f; y < h; y += 1.6f) using (Pen p = new Pen(Color.FromArgb(10 + r.Next(26), r.Next(2) == 0 ? 255 : 30, r.Next(2) == 0 ? 255 : 36, r.Next(2) == 0 ? 255 : 54), 0.8f)) q.DrawLine(p, 0, y, w, y);
				using (Pen p = new Pen(Color.FromArgb(120, 44, 52, 72), 1.4f)) q.DrawRectangle(p, 6f, 6f, w - 12f, h - 12f); using (Pen p = new Pen(Color.FromArgb(120, 240, 246, 255), 1f)) q.DrawRectangle(p, 7.2f, 7.2f, w - 12f, h - 12f);
				for (float y = 5f; y < h; y += Math.Max(14f, (h - 10f) / Math.Max(1f, (float)Math.Round((h - 10f) / 22f)))) foreach (float x in new[] { 3.8f, w - 3.8f }) { El(q, Color.FromArgb(210, 58, 66, 84), x, y, 2.3f, 2.3f); El(q, Color.FromArgb(230, 226, 234, 246), x - 0.6f, y - 0.7f, 0.9f, 0.9f); }
			}
			// 모서리 빛과 그늘
			using (Pen p = new Pen(Color.FromArgb(m == 2 || m == 3 ? 170 : 96, 255, 255, 255), 2.2f)) { q.DrawLine(p, rad, 1.6f, w - rad, 1.6f); q.DrawLine(p, 1.6f, rad, 1.6f, h - rad); } using (Pen p = new Pen(Color.FromArgb(70, 20, 14, 10), 3f)) { q.DrawLine(p, rad, h - 1.4f, w - 2, h - 1.4f); q.DrawLine(p, w - 1.4f, rad, w - 1.4f, h - 2); }
			q.Restore(st); using (Pen p = new Pen(m == 2 || m == 3 ? C(78, 146, 196) : (m == 4 ? C(52, 60, 80) : (m == 0 ? C(84, 76, 72) : C(98, 60, 30))), 1.6f)) q.DrawPath(p, gp);
		}
	}
	// 화난 스트레스 공 (boss 는 왕관)
	public static void Angry(Graphics q, float w, float h, bool boss)
	{
		float cy = boss ? h * 0.58f : h * 0.5f, r = boss ? h * 0.40f : h * 0.47f, cx = w / 2f; Rad(q, cx, cy, r, r, boss ? C(250, 126, 130) : C(255, 150, 140), boss ? C(126, 20, 44) : C(186, 34, 54), -0.34f, -0.4f);
		using (Pen p = new Pen(boss ? C(92, 12, 34) : C(136, 20, 42), r * 0.075f)) q.DrawEllipse(p, cx - r, cy - r, r * 2, r * 2); El(q, Color.FromArgb(120, 255, 236, 230), cx - r * 0.42f, cy - r * 0.62f, r * 0.24f, r * 0.13f);
		foreach (int s in new[] { -1, 1 }) { float ex = cx + s * r * 0.36f, ey = cy - r * 0.08f; El(q, Color.White, ex, ey, r * 0.27f, r * 0.29f); El(q, C(44, 18, 34), ex - s * r * 0.07f, ey + r * 0.06f, r * 0.125f, r * 0.15f); El(q, Color.White, ex - s * r * 0.07f - r * 0.04f, ey + r * 0.01f, r * 0.045f, r * 0.05f); using (GraphicsPath bp = new GraphicsPath()) { bp.AddPolygon(new[] { new PointF(cx + s * r * 0.72f, cy - r * 0.60f), new PointF(cx + s * r * 0.10f, cy - r * 0.27f), new PointF(cx + s * r * 0.12f, cy - r * 0.10f), new PointF(cx + s * r * 0.74f, cy - r * 0.42f) }); using (SolidBrush b = new SolidBrush(C(70, 12, 30))) q.FillPath(b, bp); } El(q, Color.FromArgb(80, 255, 120, 110), cx + s * r * 0.62f, cy + r * 0.30f, r * 0.17f, r * 0.1f); }
		RectangleF mo = new RectangleF(cx - r * 0.36f, cy + r * 0.32f, r * 0.72f, r * 0.30f); using (GraphicsPath gp = Gfx.Round(mo, r * 0.12f)) { using (SolidBrush b = new SolidBrush(C(255, 250, 244))) q.FillPath(b, gp); using (Pen p = new Pen(C(80, 14, 32), r * 0.055f)) { q.DrawPath(p, gp); q.DrawLine(p, mo.X, mo.Y + mo.Height / 2, mo.Right, mo.Y + mo.Height / 2); for (int k = 1; k < 4; k++) q.DrawLine(p, mo.X + mo.Width * k / 4f, mo.Y, mo.X + mo.Width * k / 4f, mo.Bottom); } }   // 이를 악문 입
		if (!boss) return; float by = cy - r * 0.82f, bw = r * 0.72f; PointF[] cr = { new PointF(cx - bw, by), new PointF(cx - bw * 1.08f, by - r * 0.52f), new PointF(cx - bw * 0.5f, by - r * 0.22f), new PointF(cx, by - r * 0.66f), new PointF(cx + bw * 0.5f, by - r * 0.22f), new PointF(cx + bw * 1.08f, by - r * 0.52f), new PointF(cx + bw, by) };
		using (GraphicsPath gp = new GraphicsPath()) { gp.AddPolygon(cr); FillG(q, gp, new RectangleF(cx - bw, by - r * 0.7f, bw * 2, r * 0.7f), C(255, 236, 140), C(224, 152, 32), 90f); using (Pen p = new Pen(C(140, 84, 14), r * 0.05f) { LineJoin = LineJoin.Round }) q.DrawPath(p, gp); } El(q, C(236, 60, 90), cx, by - r * 0.2f, r * 0.09f, r * 0.1f); El(q, C(80, 170, 240), cx - bw * 0.6f, by - r * 0.13f, r * 0.07f, r * 0.08f); El(q, C(80, 170, 240), cx + bw * 0.6f, by - r * 0.13f, r * 0.07f, r * 0.08f);
	}
	// 통나무 단면
	public static void Log(Graphics q, float w, float h)
	{
		float c = w / 2f, r = w * 0.47f; Rad(q, c, c, r, r, C(236, 190, 128), C(178, 120, 66), -0.2f, -0.2f); Random n = new Random(4); for (int k = 1; k <= 4; k++) using (Pen p = new Pen(Color.FromArgb(150, 134, 82, 40), 1.1f)) { float t = r * 0.19f * k; q.DrawEllipse(p, c - t + (float)n.NextDouble(), c - t * 0.96f, t * 2, t * 1.92f); }
		using (Pen p = new Pen(Color.FromArgb(170, 110, 62, 28), 1.4f)) { q.DrawLine(p, c, c, c + r * 0.72f, c - r * 0.3f); q.DrawLine(p, c, c, c - r * 0.3f, c + r * 0.66f); } using (Pen p = new Pen(C(104, 66, 38), r * 0.2f)) q.DrawEllipse(p, c - r * 0.9f, c - r * 0.9f, r * 1.8f, r * 1.8f); using (Pen p = new Pen(Color.FromArgb(120, 178, 130, 84), r * 0.06f)) q.DrawArc(p, c - r * 0.94f, c - r * 0.94f, r * 1.88f, r * 1.88f, 190, 110);
	}
	// 폭약 통 (앞에서 본 모습 · 글자는 따로)
	public static void Bomb(Graphics q, float w, float h)
	{
		float c = w / 2f, r = w * 0.44f, cy = h * 0.54f; using (Pen p = new Pen(C(120, 96, 70), w * 0.05f) { StartCap = LineCap.Round, EndCap = LineCap.Round }) q.DrawBezier(p, c, cy - r * 0.9f, c + 1, cy - r * 1.2f, c + r * 0.3f, cy - r * 1.1f, c + r * 0.36f, cy - r * 1.24f); El(q, Color.FromArgb(150, 255, 200, 80), c + r * 0.38f, cy - r * 1.24f, r * 0.2f, r * 0.2f); El(q, Color.White, c + r * 0.38f, cy - r * 1.24f, r * 0.09f, r * 0.09f);
		Rad(q, c, cy, r, r, C(248, 112, 92), C(150, 24, 24), -0.34f, -0.36f); using (Pen p = new Pen(C(96, 14, 18), w * 0.05f)) q.DrawEllipse(p, c - r, cy - r, r * 2, r * 2); using (GraphicsPath gp = Gfx.Round(new RectangleF(c - r * 0.92f, cy - r * 0.36f, r * 1.84f, r * 0.72f), r * 0.1f)) FillG(q, gp, new RectangleF(c - r, cy - r * 0.36f, r * 2, r * 0.72f), C(74, 22, 24), C(40, 10, 14), 90f); El(q, Color.FromArgb(130, 255, 236, 226), c - r * 0.36f, cy - r * 0.66f, r * 0.24f, r * 0.12f);
	}
	// 새총 나무 몸통 (w×h 안에 Y 자)
	public static void Fork(Graphics q, float w, float h)
	{
		float cx = w / 2f, jy = h * 0.27f; using (GraphicsPath gp = new GraphicsPath())
		{
			gp.AddCurve(new[] { new PointF(cx - 6.5f, h), new PointF(cx - 4.6f, h * 0.62f), new PointF(cx - 5f, jy + 8), new PointF(cx - 13f, jy - 4), new PointF(4.5f, 9f) }, 0.4f); gp.AddLine(4.5f, 9f, 10.5f, 5f); gp.AddCurve(new[] { new PointF(10.5f, 5f), new PointF(cx - 6.5f, jy - 12), new PointF(cx, jy - 4), new PointF(cx + 6.5f, jy - 12), new PointF(w - 10.5f, 5f) }, 0.4f); gp.AddLine(w - 10.5f, 5f, w - 4.5f, 9f); gp.AddCurve(new[] { new PointF(w - 4.5f, 9f), new PointF(cx + 13f, jy - 4), new PointF(cx + 5f, jy + 8), new PointF(cx + 4.6f, h * 0.62f), new PointF(cx + 6.5f, h) }, 0.4f); gp.CloseFigure();
			FillG(q, gp, new RectangleF(0, 0, w, h), C(196, 134, 78), C(110, 64, 32), 0f); GraphicsState st = q.Save(); q.SetClip(gp); using (Pen p = new Pen(Color.FromArgb(90, 74, 40, 18), 1f)) for (int k = 0; k < 4; k++) { float x = cx - 4f + k * 2.6f; q.DrawBezier(p, x, h, x + 1.4f, h * 0.7f, x - 1.2f, h * 0.5f, x, jy); } using (Pen p = new Pen(Color.FromArgb(120, 246, 200, 146), 1.6f)) q.DrawBezier(p, cx - 4.4f, h, cx - 3f, h * 0.7f, cx - 3.4f, h * 0.5f, cx - 4f, jy + 6); q.Restore(st); using (Pen p = new Pen(C(78, 44, 20), 1.5f) { LineJoin = LineJoin.Round }) q.DrawPath(p, gp);
		}
		for (int k = 0; k < 4; k++) { RectangleF b = new RectangleF(cx - 7f, jy + 9f + k * 4f, 14f, 3.4f); using (GraphicsPath gp = Gfx.Round(b, 1.6f)) FillG(q, gp, b, C(214, 76, 70), C(140, 32, 36), 0f); } foreach (float x in new[] { 8f, w - 8f }) { El(q, C(150, 34, 38), x, 9.5f, 5.4f, 3.6f); El(q, C(228, 92, 84), x - 1, 8.7f, 3.4f, 1.8f); }
	}

	// ───── 과녁 · 하우스 ─────
	// 양궁 과녁: 짚을 엮은 바탕 위에 종이 과녁, 가장자리 두께와 그늘까지
	public static void Target(Graphics q, float w, float h)
	{
		float c = w / 2f, R = w / 2f - 1f; Rad(q, c, c, R, R, C(226, 188, 118), C(150, 106, 52)); Random n = new Random(8); using (Pen p = new Pen(Color.FromArgb(90, 118, 80, 34), 1f)) for (int k = 0; k < 120; k++) { double a = k * Math.PI / 60; float r0 = R * 0.93f, r1 = R * (0.97f + 0.03f * (float)n.NextDouble()); q.DrawLine(p, c + (float)Math.Cos(a) * r0, c + (float)Math.Sin(a) * r0, c + (float)Math.Cos(a + 0.03) * r1, c + (float)Math.Sin(a + 0.03) * r1); }
		float P = R * 0.955f; Color[] cs = { C(248, 248, 244), C(248, 248, 244), C(44, 46, 58), C(44, 46, 58), C(64, 140, 224), C(64, 140, 224), C(230, 66, 66), C(230, 66, 66), C(255, 214, 66), C(255, 214, 66) };
		for (int k = 0; k < 10; k++) { float r = P * (10 - k) / 10f; Color a = cs[k]; Rad(q, c, c, r, r, Mix(a, Color.White, 0.14f), Mix(a, Color.Black, 0.07f), -0.3f, -0.34f); using (Pen p = new Pen(k == 2 || k == 3 ? Color.FromArgb(120, 226, 228, 236) : Color.FromArgb(110, 24, 26, 36), Math.Max(0.7f, w / 260f))) q.DrawEllipse(p, c - r, c - r, r * 2, r * 2); }
		using (Pen p = new Pen(Color.FromArgb(150, 90, 62, 12), 1.1f)) { q.DrawEllipse(p, c - P * 0.05f, c - P * 0.05f, P * 0.1f, P * 0.1f); q.DrawLine(p, c - P * 0.026f, c, c + P * 0.026f, c); q.DrawLine(p, c, c - P * 0.026f, c, c + P * 0.026f); }
		using (GraphicsPath gp = new GraphicsPath()) { gp.AddEllipse(c - P, c - P, P * 2, P * 2); using (LinearGradientBrush b = new LinearGradientBrush(new RectangleF(0, 0, w, h), Color.FromArgb(46, 255, 255, 255), Color.FromArgb(52, 10, 14, 40), 52f)) q.FillPath(b, gp); } using (Pen p = new Pen(C(108, 74, 34), 2f)) q.DrawEllipse(p, c - R + 1, c - R + 1, R * 2 - 2, R * 2 - 2);
	}
	// 컬링 하우스: 얼음 아래에 칠해진 색이라 가장자리가 부드럽고 얼음 빛이 비쳐요
	public static void House(Graphics q, float w, float h, float a, float b, float c0, float d)
	{
		float c = w / 2f, R = w / 2f; float[] rs = { a, b, c0, d }; Color[] cs = { C(44, 108, 206), C(246, 251, 255), C(220, 60, 66), C(250, 253, 255) }; for (int k = 0; k < 4; k++) { Rad(q, c, c, rs[k], rs[k], Mix(cs[k], Color.White, 0.16f), cs[k], -0.2f, -0.3f); using (Pen p = new Pen(Color.FromArgb(70, 255, 255, 255), 1.6f)) q.DrawEllipse(p, c - rs[k], c - rs[k], rs[k] * 2, rs[k] * 2); }
		El(q, Color.FromArgb(120, 60, 80, 120), c, c, 2f, 2f); GraphicsState st = q.Save(); using (GraphicsPath gp = new GraphicsPath()) { gp.AddEllipse(c - a, c - a, a * 2, a * 2); q.SetClip(gp); } Random n = new Random(5); for (int k = 0; k < 170; k++) El(q, Color.FromArgb(30 + n.Next(40), 255, 255, 255), (float)n.NextDouble() * w, (float)n.NextDouble() * h, 0.7f, 0.7f); using (SolidBrush s = new SolidBrush(Color.FromArgb(38, 255, 255, 255))) { q.FillPolygon(s, new[] { new PointF(w * 0.18f, 0), new PointF(w * 0.42f, 0), new PointF(w * 0.12f, h), new PointF(-w * 0.12f, h) }); q.FillPolygon(s, new[] { new PointF(w * 0.62f, 0), new PointF(w * 0.7f, 0), new PointF(w * 0.4f, h), new PointF(w * 0.32f, h) }); } q.Restore(st);
	}
	// 두더지 구멍 뒤쪽(둔덕 + 깊은 속)과 앞쪽(앞 둔덕 — 두더지 아랫도리를 가려 줘요). 가운데 (56,14) 가 구멍 자리
	public static void HoleBack(Graphics q, float w, float h)
	{
		float cx = 56f, cy = 16f; Rad(q, cx, cy + 8f, 55f, 22f, Color.FromArgb(120, 0, 0, 0), Color.FromArgb(0, 0, 0, 0)); Rad(q, cx, cy + 1f, 52f, 16.5f, C(170, 118, 70), C(92, 58, 32), 0f, -0.6f); Random n = new Random(11); for (int k = 0; k < 30; k++) { double a = Math.PI + n.NextDouble() * Math.PI; float rr = 0.90f + 0.12f * (float)n.NextDouble(); El(q, C(140 + n.Next(50), 96 + n.Next(34), 56 + n.Next(20)), cx + (float)Math.Cos(a) * 49f * rr, cy + 1f + (float)Math.Sin(a) * 14f * rr, 1.2f + (float)n.NextDouble() * 2f, 1f + (float)n.NextDouble()); }
		using (GraphicsPath gp = new GraphicsPath()) { gp.AddEllipse(cx - 44f, cy - 11.5f, 88f, 25f); using (LinearGradientBrush b = new LinearGradientBrush(new RectangleF(0, cy - 12.5f, w, 27f), C(20, 11, 7), C(66, 40, 24), 90f)) q.FillPath(b, gp); using (Pen p = new Pen(Color.FromArgb(170, 34, 18, 10), 1.8f)) q.DrawPath(p, gp); }
	}
	public static void HoleFront(Graphics q, float w, float h, int seed)
	{
		Random n = new Random(seed * 17 + 3); float cx = 58f, cy = 8f; using (GraphicsPath gp = new GraphicsPath()) { gp.AddArc(cx - 53f, cy - 15f, 106f, 40f, 4, 172); gp.AddArc(cx - 44f, cy - 11.5f, 88f, 25f, 176, -172); gp.CloseFigure(); FillG(q, gp, new RectangleF(cx - 54, cy, 108, 26), C(182, 128, 78), C(98, 62, 34), 90f); GraphicsState st = q.Save(); q.SetClip(gp); for (int k = 0; k < 54; k++) { float x = cx - 52f + (float)n.NextDouble() * 104f, y = cy + 2f + (float)n.NextDouble() * 22f, s = 1f + (float)n.NextDouble() * 2.2f; El(q, Color.FromArgb(150, 70, 42, 22), x + 0.4f, y + 0.8f, s, s * 0.7f); El(q, C(158 + n.Next(44), 110 + n.Next(32), 66 + n.Next(22)), x, y, s, s * 0.66f); } q.Restore(st); }
		using (Pen p = new Pen(Color.FromArgb(150, 232, 184, 128), 1.5f)) q.DrawArc(p, cx - 45f, cy - 10.5f, 90f, 25f, 14, 152);
		for (int k = 0; k < 9; k++) { float a = 0.35f + 2.45f * (k + 0.5f * (float)n.NextDouble()) / 9f, x = cx + (float)Math.Cos(a) * 52f, y = cy + 5f + (float)Math.Sin(a) * 19f, l = 5f + (float)n.NextDouble() * 5f; using (Pen p = new Pen(C(62 + n.Next(44), 142 + n.Next(44), 62), 1.8f) { StartCap = LineCap.Round, EndCap = LineCap.Round }) { q.DrawLine(p, x, y, x - 3f, y - l * 0.9f); q.DrawLine(p, x, y, x + 0.6f, y - l * 1.25f); q.DrawLine(p, x, y, x + 3.6f, y - l * 0.8f); } }
	}
	// 유리구슬 껍데기: 안에 든 그림 위에 덮는 반사와 테두리 색
	public static void Orb(Graphics q, float w, float h, Color c)
	{
		float m = w / 2f, r = w / 2f - 1.2f; using (GraphicsPath gp = new GraphicsPath()) { gp.AddEllipse(m - r, m - r, r * 2, r * 2); using (PathGradientBrush b = new PathGradientBrush(gp)) { ColorBlend cb = new ColorBlend(); cb.Positions = new[] { 0f, 0.10f, 0.34f, 1f }; cb.Colors = new[] { Color.FromArgb(236, Mix(c, Color.Black, 0.12f)), Color.FromArgb(190, c), Color.FromArgb(46, Mix(c, Color.White, 0.3f)), Color.FromArgb(0, c) }; b.InterpolationColors = cb; q.FillPath(b, gp); } }
		using (Pen p = new Pen(Color.FromArgb(230, Mix(c, Color.Black, 0.3f)), Math.Max(1f, w * 0.022f))) q.DrawEllipse(p, m - r, m - r, r * 2, r * 2); GraphicsState st = q.Save(); q.TranslateTransform(m - r * 0.40f, m - r * 0.56f); q.RotateTransform(-32f); Rad(q, 0, 0, r * 0.40f, r * 0.20f, Color.FromArgb(235, 255, 255, 255), Color.FromArgb(0, 255, 255, 255)); El(q, Color.FromArgb(200, 255, 255, 255), 0, 0, r * 0.19f, r * 0.085f); q.Restore(st);
		using (Pen p = new Pen(Color.FromArgb(120, 255, 255, 255), Math.Max(1f, w * 0.028f)) { StartCap = LineCap.Round, EndCap = LineCap.Round }) q.DrawArc(p, m - r * 0.84f, m - r * 0.84f, r * 1.68f, r * 1.68f, 22, 56);
	}
	// 구슬 속 바탕
	public static void OrbBack(Graphics q, float w, float h, Color c) { float m = w / 2f, r = w / 2f - 1.2f; Rad(q, m, m, r, r, Mix(c, Color.White, 0.86f), Mix(c, Color.White, 0.44f), -0.2f, -0.3f); }

	// ───── 눌러 볼 수 있는 것들 ─────
	// 젤리처럼 도톰한 판: 아래 두께 + 위쪽 윤기
	public static void Gel(Graphics q, float w, float h, float rad, Color c, bool line = true)
	{
		RectangleF b = new RectangleF(1f, 1f, w - 2f, h - 4.5f), u = new RectangleF(1f, 4f, w - 2f, h - 5f); using (GraphicsPath gp = Gfx.Round(u, rad)) using (SolidBrush s = new SolidBrush(Color.FromArgb(c.A, Mix(c, Color.Black, 0.38f)))) q.FillPath(s, gp);
		using (GraphicsPath gp = Gfx.Round(b, rad)) { FillG(q, gp, b, Color.FromArgb(c.A, Mix(c, Color.White, 0.20f)), Color.FromArgb(c.A, Mix(c, Color.Black, 0.10f)), 90f); GraphicsState st = q.Save(); q.SetClip(gp); using (GraphicsPath hp = Gfx.Round(new RectangleF(b.X + 3, b.Y + 2, b.Width - 6, b.Height * 0.42f), rad * 0.8f)) FillG(q, hp, new RectangleF(b.X, b.Y + 2, b.Width, b.Height * 0.42f), Color.FromArgb(96, 255, 255, 255), Color.FromArgb(14, 255, 255, 255), 90f); q.Restore(st); if (line) using (Pen p = new Pen(Color.FromArgb(120, 255, 255, 255), 1.3f)) q.DrawPath(p, gp); }
	}
	// 리듬 받침: 가라앉은 원판 + 색 고리
	public static void Pad(Graphics q, float w, float h, Color c)
	{
		float m = w / 2f, r = w * 0.40f; Rad(q, m, m, w / 2f, w / 2f, Color.FromArgb(130, c), Color.FromArgb(0, c)); El(q, Color.FromArgb(150, 8, 6, 24), m, m + 2.5f, r * 1.06f, r * 1.06f); Rad(q, m, m, r, r, Color.FromArgb(235, Mix(c, Color.Black, 0.72f)), Color.FromArgb(235, Mix(c, Color.Black, 0.45f)), 0f, 0.3f);
		using (Pen p = new Pen(Mix(c, Color.White, 0.15f), w * 0.052f)) q.DrawEllipse(p, m - r, m - r, r * 2, r * 2); using (Pen p = new Pen(Color.FromArgb(200, 255, 255, 255), w * 0.018f)) q.DrawArc(p, m - r, m - r, r * 2, r * 2, 200, 130); using (Pen p = new Pen(Color.FromArgb(110, c), w * 0.022f)) q.DrawEllipse(p, m - r * 0.62f, m - r * 0.62f, r * 1.24f, r * 1.24f); El(q, Color.FromArgb(90, Mix(c, Color.White, 0.4f)), m, m, r * 0.2f, r * 0.2f);
	}
	// 나무 기둥·철제 기둥 (세로)
	public static void Post(Graphics q, float w, float h, Color c, bool wood)
	{
		RectangleF b = new RectangleF(0, 0, w, h); using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(-0.5f, 0, w + 1, h), c, c, 0f)) { ColorBlend cb = new ColorBlend(); cb.Positions = new[] { 0f, 0.22f, 0.5f, 0.82f, 1f }; cb.Colors = new[] { Mix(c, Color.Black, 0.36f), Mix(c, Color.White, 0.34f), c, Mix(c, Color.Black, 0.28f), Mix(c, Color.Black, 0.5f) }; lb.InterpolationColors = cb; q.FillRectangle(lb, b); }
		if (wood) { Random n = new Random(3); using (Pen p = new Pen(Color.FromArgb(80, 60, 34, 16), 0.9f)) for (int k = 0; k < 5; k++) { float x = w * (0.12f + 0.19f * k); q.DrawBezier(p, x, 0, x + 1.2f, h * 0.3f, x - 1.2f, h * 0.7f, x, h); } }
	}
	// 민원 서류 한 장 (집게·머리글 줄·칸)
	public static void Paper(Graphics q, float w, float h)
	{
		for (int k = 2; k >= 0; k--) { RectangleF b = new RectangleF(3 + k * 2.4f, 10 + k * 2.6f, w - 12, h - 20); using (GraphicsPath gp = Gfx.Round(new RectangleF(b.X + 2, b.Y + 4, b.Width, b.Height), 9)) using (SolidBrush s = new SolidBrush(Color.FromArgb(34, 20, 10, 0))) q.FillPath(s, gp); using (GraphicsPath gp = Gfx.Round(b, 8)) { FillG(q, gp, b, k == 0 ? C(255, 254, 250) : C(238, 236, 228), k == 0 ? C(246, 242, 232) : C(224, 220, 210), 80f); using (Pen p = new Pen(Color.FromArgb(120, 170, 160, 140), 1f)) q.DrawPath(p, gp); } }
		using (Pen p = new Pen(Color.FromArgb(56, 90, 130, 190), 1f)) for (float y = 62; y < h - 26; y += 22) q.DrawLine(p, 20, y, w - 26, y); using (Pen p = new Pen(Color.FromArgb(90, 226, 110, 110), 1.2f)) q.DrawLine(p, 38, 20, 38, h - 18);
		RectangleF c = new RectangleF(w / 2 - 34, 1, 62, 17); using (GraphicsPath gp = Gfx.Round(c, 5)) { FillG(q, gp, c, C(206, 214, 226), C(112, 122, 142), 90f); using (Pen p = new Pen(C(84, 92, 110), 1.2f)) q.DrawPath(p, gp); } El(q, C(70, 78, 96), w / 2 - 3, 7.5f, 5f, 3.4f); El(q, C(232, 238, 246), w / 2 - 3, 6.6f, 3.2f, 1.6f);
	}
	// 화강암 디딤판 (탑 쌓기)
	public static void Slab(Graphics q, float w, float h, Color c, int seed)
	{
		Random n = new Random(seed * 7 + 1); RectangleF top = new RectangleF(0.6f, 0.6f, w - 1.2f, Math.Min(7f, h * 0.2f)), body = new RectangleF(w * 0.03f, top.Bottom - 1f, w * 0.94f, h - top.Bottom); using (GraphicsPath gp = Gfx.Round(body, 2.4f)) FillG(q, gp, body, Mix(c, Color.White, 0.12f), Mix(c, Color.Black, 0.22f), 90f); int k2 = Math.Max(2, (int)Math.Round(w / 42f)); for (int k = 1; k < k2; k++) { float x = body.X + body.Width * k / k2; using (Pen p = new Pen(Color.FromArgb(120, 60, 54, 50), 1.4f)) q.DrawLine(p, x, body.Y + 2, x, body.Bottom - 2); using (Pen p = new Pen(Color.FromArgb(90, 255, 255, 255), 1f)) q.DrawLine(p, x + 1.3f, body.Y + 2, x + 1.3f, body.Bottom - 2); }
		for (int k = 0; k < (int)(w * h / 18f); k++) El(q, n.Next(2) == 0 ? Color.FromArgb(48, 50, 46, 48) : Color.FromArgb(64, 255, 255, 255), body.X + (float)n.NextDouble() * body.Width, body.Y + (float)n.NextDouble() * body.Height, 0.7f, 0.6f); using (LinearGradientBrush s = new LinearGradientBrush(new RectangleF(body.X, body.Y, body.Width, 6f), Color.FromArgb(90, 0, 0, 0), Color.FromArgb(0, 0, 0, 0), 90f)) q.FillRectangle(s, body.X, body.Y, body.Width, 5.4f); using (SolidBrush s = new SolidBrush(Color.FromArgb(70, 30, 26, 30))) q.FillRectangle(s, body.X, body.Bottom - 2.6f, body.Width, 2.6f);
		using (GraphicsPath gp = Gfx.Round(top, 2.2f)) { FillG(q, gp, top, Mix(c, Color.White, 0.5f), Mix(c, Color.White, 0.18f), 90f); using (Pen p = new Pen(Color.FromArgb(130, 90, 82, 76), 0.9f)) q.DrawPath(p, gp); }
	}
	// 컬링 시트: 옆 벽 + 자갈처럼 오돌토돌한 얼음 + 하우스 + 선 (w×h, 하우스 가운데 bx·by, 힘 부족선 hog)
	public static void Sheet(Graphics q, float w, float h, float bx, float by, float R, float hog)
	{
		RectangleF o = new RectangleF(1, 1, w - 2, h - 2), b = new RectangleF(9, 9, w - 18, h - 18); using (GraphicsPath gp = Gfx.Round(o, 20)) { FillG(q, gp, o, C(64, 104, 170), C(26, 52, 108), 60f); using (Pen p = new Pen(Color.FromArgb(150, 190, 220, 255), 1.6f)) q.DrawPath(p, gp); }
		using (GraphicsPath gp = Gfx.Round(b, 14))
		{
			FillG(q, gp, b, C(240, 250, 255), C(196, 224, 244), 90f); GraphicsState st = q.Save(); q.SetClip(gp); Random n = new Random(9); q.TranslateTransform(bx - R, by - R); House(q, R * 2, R * 2, R, R * 68f / 90f, R * 46f / 90f, R * 24f / 90f); q.TranslateTransform(R - bx, R - by);
			for (int k = 0; k < 900; k++) El(q, Color.FromArgb(20 + n.Next(46), n.Next(3) == 0 ? 140 : 255, n.Next(3) == 0 ? 180 : 255, 255), (float)n.NextDouble() * w, (float)n.NextDouble() * h, 0.6f + 0.5f * (float)n.NextDouble(), 0.6f);
			using (SolidBrush s = new SolidBrush(Color.FromArgb(36, 255, 255, 255))) for (int k = 0; k < 3; k++) { float x = w * (0.2f + 0.34f * k); q.FillPolygon(s, new[] { new PointF(x, 0), new PointF(x + 26 + k * 8, 0), new PointF(x - 74 + k * 8, h), new PointF(x - 110, h) }); } using (Pen p = new Pen(Color.FromArgb(40, 120, 160, 210), 0.9f)) for (int k = 0; k < 14; k++) { float x = (float)n.NextDouble() * w, y = (float)n.NextDouble() * h; q.DrawLine(p, x, y, x + n.Next(-30, 31), y + n.Next(20, 70)); }
			using (Pen p = new Pen(Color.FromArgb(120, 44, 70, 120), 1.4f)) { q.DrawLine(p, 0, by, w, by); q.DrawLine(p, bx, 0, bx, h); } using (Pen p = new Pen(Color.FromArgb(70, 200, 60, 60), 7f)) q.DrawLine(p, 0, hog, w, hog); using (Pen p = new Pen(Color.FromArgb(230, 222, 64, 64), 2.6f)) q.DrawLine(p, 0, hog, w, hog);
			using (Pen p = new Pen(Color.FromArgb(70, 10, 30, 70), 7f)) { q.DrawLine(p, b.X, b.Y, b.Right, b.Y); q.DrawLine(p, b.X, b.Y, b.X, b.Bottom); } q.Restore(st); using (Pen p = new Pen(Color.FromArgb(160, 16, 36, 80), 1.4f)) q.DrawPath(p, gp);
		}
	}
	// 무대 커튼 (주름)
	public static void Curtain(Graphics q, float w, float h, Color c)
	{
		int k2 = 4; for (int k = 0; k < k2; k++) { float x = w * k / k2, pw = w / k2; using (LinearGradientBrush b = new LinearGradientBrush(new RectangleF(x - 0.5f, 0, pw + 1f, h), c, c, 0f)) { ColorBlend cb = new ColorBlend(); cb.Positions = new[] { 0f, 0.35f, 0.7f, 1f }; cb.Colors = new[] { Mix(c, Color.Black, 0.45f), Mix(c, Color.White, 0.16f), c, Mix(c, Color.Black, 0.5f) }; b.InterpolationColors = cb; q.FillRectangle(b, x, 0, pw + 0.5f, h); } }
		using (LinearGradientBrush b = new LinearGradientBrush(new RectangleF(0, 0, w, 40f), Color.FromArgb(120, 0, 0, 0), Color.FromArgb(0, 0, 0, 0), 90f)) q.FillRectangle(b, 0, 0, w, 39f); using (SolidBrush b = new SolidBrush(C(236, 190, 84))) q.FillRectangle(b, 0, h - 9f, w, 4f); using (Pen p = new Pen(C(200, 150, 50), 1.6f)) for (float x = 1.5f; x < w; x += 3.2f) q.DrawLine(p, x, h - 5f, x, h);
	}
	// 구슬 담는 유리 상자: 위가 트인 나무 틀 + 유리 반사
	public static void Jar(Graphics q, float w, float h)
	{
		RectangleF b = new RectangleF(8, 14, w - 16, h - 22); using (GraphicsPath gp = new GraphicsPath()) { gp.AddLine(b.X, b.Y, b.Right, b.Y); gp.AddArc(b.Right - 20, b.Bottom - 20, 20, 20, 0, 90); gp.AddArc(b.X, b.Bottom - 20, 20, 20, 90, 90); gp.CloseFigure(); FillG(q, gp, b, Color.FromArgb(120, 255, 255, 255), Color.FromArgb(150, 255, 238, 210), 90f); }
		using (Pen p = new Pen(Color.FromArgb(170, 255, 255, 255), 2f)) q.DrawLine(p, b.X, b.Y, b.Right, b.Y); using (Pen p = new Pen(Color.FromArgb(70, 160, 110, 60), 1f)) q.DrawLine(p, b.X, b.Y + 1.6f, b.Right, b.Y + 1.6f);
		using (GraphicsPath gp = new GraphicsPath())
		{
			gp.AddArc(1, 4, 8, 8, 180, 180); gp.AddLine(9, 8, 9, h - 25); gp.AddArc(9, h - 29, 20, 20, 180, -90); gp.AddArc(w - 29, h - 29, 20, 20, 90, -90); gp.AddLine(w - 9, h - 25, w - 9, 8); gp.AddArc(w - 9, 4, 8, 8, 180, 180); gp.AddArc(w - 33, h - 33, 32, 32, 0, 90); gp.AddArc(1, h - 33, 32, 32, 90, 90); gp.CloseFigure();
			FillG(q, gp, new RectangleF(0, 0, w, h), C(222, 166, 106), C(142, 92, 50), 75f); GraphicsState st = q.Save(); q.SetClip(gp); using (Pen p = new Pen(Color.FromArgb(76, 92, 52, 24), 0.9f)) for (int k = 0; k < 5; k++) { float y = 1.8f + k * 1.6f; q.DrawBezier(p, 0, h - y, w * 0.3f, h - y + 1.5f, w * 0.7f, h - y - 1.5f, w, h - y); q.DrawBezier(p, y, 0, y + 1.5f, h * 0.3f, y - 1.5f, h * 0.7f, y, h); q.DrawBezier(p, w - y, 0, w - y + 1.5f, h * 0.3f, w - y - 1.5f, h * 0.7f, w - y, h); }
			using (Pen p = new Pen(Color.FromArgb(110, 255, 238, 206), 1.4f)) { q.DrawLine(p, 2.6f, 8, 2.6f, h - 20); q.DrawLine(p, w - 7.4f, 8, w - 7.4f, h - 26); q.DrawLine(p, 22, h - 7.6f, w - 22, h - 7.6f); } q.Restore(st); using (Pen p = new Pen(Color.FromArgb(180, 104, 62, 30), 1.4f)) q.DrawPath(p, gp);
		}
		foreach (PointF c in new[] { new PointF(5, 22), new PointF(w - 5, 22), new PointF(11, h - 11), new PointF(w - 11, h - 11) }) { El(q, C(112, 78, 46), c.X, c.Y, 2.9f, 2.9f); El(q, C(240, 212, 150), c.X - 0.5f, c.Y - 0.6f, 1.8f, 1.8f); }
		using (SolidBrush s = new SolidBrush(Color.FromArgb(60, 255, 255, 255))) { q.FillPolygon(s, new[] { new PointF(24, 18), new PointF(52, 18), new PointF(22, h * 0.52f), new PointF(12, h * 0.52f), new PointF(12, h * 0.2f) }); q.FillPolygon(s, new[] { new PointF(62, 18), new PointF(70, 18), new PointF(26, h * 0.66f), new PointF(20, h * 0.66f) }); }
	}
	// 전광판: 쇠 테두리 + 작은 전구가 박힌 검은 판 + 다리
	public static void Board(Graphics q, float w, float h)
	{
		foreach (float x in new[] { w * 0.18f, w * 0.82f }) { RectangleF l = new RectangleF(x - 4f, h * 0.7f, 8f, h * 0.3f); using (GraphicsPath gp = Gfx.Round(l, 1f)) FillG(q, gp, l, C(142, 152, 178), C(66, 72, 94), 0f); }
		RectangleF o = new RectangleF(2, 2, w - 4, h * 0.84f), b = new RectangleF(8, 8, w - 16, h * 0.84f - 12f); using (GraphicsPath gp = Gfx.Round(o, 9)) { FillG(q, gp, o, C(150, 162, 190), C(62, 70, 96), 90f); using (Pen p = new Pen(C(36, 42, 62), 1.4f)) q.DrawPath(p, gp); }
		using (GraphicsPath gp = Gfx.Round(b, 5)) { FillG(q, gp, b, C(14, 20, 34), C(24, 34, 52), 90f); GraphicsState st = q.Save(); q.SetClip(gp); using (SolidBrush s = new SolidBrush(Color.FromArgb(26, 170, 210, 255))) for (float y = b.Y + 2f; y < b.Bottom; y += 3.2f) for (float x = b.X + 2f; x < b.Right; x += 3.2f) q.FillEllipse(s, x, y, 1.5f, 1.5f); using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(0, b.Y, w, b.Height * 0.5f), Color.FromArgb(40, 255, 255, 255), Color.FromArgb(0, 255, 255, 255), 90f)) q.FillPolygon(lb, new[] { new PointF(b.X, b.Y), new PointF(b.Right, b.Y), new PointF(b.Right, b.Y + b.Height * 0.2f), new PointF(b.X, b.Y + b.Height * 0.46f) }); q.Restore(st); using (Pen p = new Pen(C(8, 10, 18), 1.4f)) q.DrawPath(p, gp); }
		foreach (PointF c in new[] { new PointF(5.4f, 5.4f), new PointF(w - 5.4f, 5.4f), new PointF(5.4f, h * 0.84f - 1.4f), new PointF(w - 5.4f, h * 0.84f - 1.4f) }) { El(q, C(40, 46, 66), c.X, c.Y, 1.7f, 1.7f); El(q, C(210, 220, 240), c.X - 0.4f, c.Y - 0.4f, 0.8f, 0.8f); }
	}
	// 과녁 모양 조준표 (얇은 고리 + 십자)
	public static void Sight(Graphics q, float w, float h, Color c)
	{
		float m = w / 2f, r = w * 0.34f; for (int k = 0; k < 2; k++) using (Pen p = new Pen(k == 0 ? Color.FromArgb(150, 0, 0, 20) : c, k == 0 ? w * 0.075f : w * 0.036f) { StartCap = LineCap.Round, EndCap = LineCap.Round }) { q.DrawEllipse(p, m - r, m - r, r * 2, r * 2); foreach (float a in new[] { 0f, 90f, 180f, 270f }) { float cx = (float)Math.Cos(a * Math.PI / 180), cy = (float)Math.Sin(a * Math.PI / 180); q.DrawLine(p, m + cx * r * 0.62f, m + cy * r * 0.62f, m + cx * r * 1.34f, m + cy * r * 1.34f); } } El(q, c, m, m, w * 0.03f, w * 0.03f);
	}
	// 특수 블록 표시: 1 가로 · 2 세로 · 5 십자 · 6 엑스 (양쪽 화살표)
	public static void Arrows(Graphics q, float w, float h, int kind)
	{
		float m = w / 2f; float[] an = kind == 1 ? new[] { 0f } : (kind == 2 ? new[] { 90f } : (kind == 5 ? new[] { 0f, 90f } : new[] { 45f, 135f })); float L = w * (kind == 6 ? 0.36f : 0.40f), b = w * (kind <= 2 ? 0.17f : 0.135f), hd = w * (kind <= 2 ? 0.20f : 0.16f);
		for (int k = 0; k < 2; k++) foreach (float a in an) { GraphicsState st = q.Save(); q.TranslateTransform(m, m); q.RotateTransform(a); PointF[] p = { new PointF(-L, 0), new PointF(-L + hd, -hd), new PointF(-L + hd, -b / 2), new PointF(L - hd, -b / 2), new PointF(L - hd, -hd), new PointF(L, 0), new PointF(L - hd, hd), new PointF(L - hd, b / 2), new PointF(-L + hd, b / 2), new PointF(-L + hd, hd) }; if (k == 0) using (Pen pn = new Pen(Color.FromArgb(200, 20, 24, 50), w * 0.10f) { LineJoin = LineJoin.Round }) q.DrawPolygon(pn, p); else { using (SolidBrush s = new SolidBrush(Color.White)) q.FillPolygon(s, p); using (Pen pn = new Pen(C(255, 246, 200), w * 0.03f) { LineJoin = LineJoin.Round }) q.DrawPolygon(pn, p); } q.Restore(st); }
	}
	// 판 맞추기 판: 바둑판 칸마다 살짝 파인 자리 (n×n)
	public static void Board8(Graphics q, float w, float h, int n, Color c)
	{
		RectangleF o = new RectangleF(1, 1, w - 2, h - 2); using (GraphicsPath gp = Gfx.Round(o, 14)) { FillG(q, gp, o, Mix(c, Color.White, 0.10f), Mix(c, Color.Black, 0.25f), 90f); using (Pen p = new Pen(Color.FromArgb(210, 170, 190, 250), 2f)) q.DrawPath(p, gp); }
		float s = (w - 12f) / n; for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) { RectangleF b = new RectangleF(6f + x * s + 1.2f, 6f + y * s + 1.2f, s - 2.4f, s - 2.4f); using (GraphicsPath gp = Gfx.Round(b, 8)) { FillG(q, gp, b, Mix(c, Color.Black, ((x + y) & 1) == 0 ? 0.42f : 0.30f), Mix(c, Color.White, ((x + y) & 1) == 0 ? 0.02f : 0.08f), 90f); using (Pen p = new Pen(Color.FromArgb(34, 255, 255, 255), 1f)) q.DrawPath(p, gp); } }
	}
	// 얼음 동굴 바닥 (n×n 칸, 칸 크기 s, 테두리 6)
	public static void Rink(Graphics q, float w, float h, int n, float s)
	{
		RectangleF o = new RectangleF(1, 1, w - 2, h - 2); using (GraphicsPath gp = Gfx.Round(o, 16)) { FillG(q, gp, o, C(236, 248, 255), C(120, 186, 226), 90f); using (Pen p = new Pen(Color.FromArgb(200, 70, 130, 186), 1.6f)) q.DrawPath(p, gp); } Random r = new Random(4);
		for (int j = 0; j < n; j++) for (int i = 0; i < n; i++)
		{
			RectangleF b = new RectangleF(6f + i * s + 0.6f, 6f + j * s + 0.6f, s - 1.2f, s - 1.2f); bool a = ((i + j) & 1) == 0; using (GraphicsPath gp = Gfx.Round(b, 5)) { FillG(q, gp, b, a ? C(204, 238, 252) : C(186, 228, 248), a ? C(156, 212, 240) : C(142, 200, 234), 62f); GraphicsState st = q.Save(); q.SetClip(gp); using (SolidBrush f = new SolidBrush(Color.FromArgb(44, 255, 255, 255))) { float x = b.X + s * (0.1f + 0.4f * (float)r.NextDouble()); q.FillPolygon(f, new[] { new PointF(x, b.Y), new PointF(x + s * 0.2f, b.Y), new PointF(x - s * 0.2f, b.Bottom), new PointF(x - s * 0.4f, b.Bottom) }); } using (Pen p = new Pen(Color.FromArgb(90, 255, 255, 255), 0.9f)) for (int k = 0; k < 3; k++) { float x = b.X + (float)r.NextDouble() * s, y = b.Y + (float)r.NextDouble() * s; q.DrawLine(p, x, y, x + r.Next(5, 15), y - r.Next(1, 7)); } q.Restore(st); using (Pen p = new Pen(Color.FromArgb(150, 255, 255, 255), 1f)) { q.DrawLine(p, b.X + 4, b.Y + 0.8f, b.Right - 4, b.Y + 0.8f); q.DrawLine(p, b.X + 0.8f, b.Y + 4, b.X + 0.8f, b.Bottom - 4); } using (Pen p = new Pen(Color.FromArgb(70, 50, 110, 170), 1f)) { q.DrawLine(p, b.X + 4, b.Bottom - 0.6f, b.Right - 4, b.Bottom - 0.6f); q.DrawLine(p, b.Right - 0.6f, b.Y + 4, b.Right - 0.6f, b.Bottom - 4); } }
		}
		using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(0, 5, w, 13), Color.FromArgb(70, 30, 80, 140), Color.FromArgb(0, 30, 80, 140), 90f)) q.FillRectangle(lb, 6, 6, w - 12, 11);
	}
	// 얼음 동굴 출구: 빛이 새어 나오는 굴
	public static void Cave(Graphics q, float w, float h)
	{
		RectangleF o = new RectangleF(1, 1, w - 2, h - 2), b = new RectangleF(5, 5, w - 10, h - 7); using (GraphicsPath gp = Gfx.Round(o, 13)) FillG(q, gp, o, C(250, 254, 255), C(136, 196, 232), 90f); using (GraphicsPath gp = new GraphicsPath()) { gp.AddArc(b.X, b.Y, b.Width, b.Width, 180, 180); gp.AddLine(b.Right, b.Bottom, b.X, b.Bottom); gp.CloseFigure(); FillG(q, gp, b, C(24, 34, 84), C(74, 116, 190), 90f); GraphicsState st = q.Save(); q.SetClip(gp); Rad(q, w / 2, h * 0.78f, w * 0.42f, h * 0.42f, Color.FromArgb(220, 255, 226, 140), Color.FromArgb(0, 255, 226, 140)); q.Restore(st); using (Pen p = new Pen(C(66, 122, 184), 1.4f)) q.DrawPath(p, gp); }
	}
	// 철거 무기 그림 (40×40)
	public static void Weapon(Graphics q, float w, float h, int k)
	{
		q.TranslateTransform(w / 2f, h / 2f); q.ScaleTransform(w / 40f, h / 40f); RectangleF r;
		if (k == 0 || k == 2)
		{
			int n = k == 0 ? 1 : 3; for (int i = 0; i < n; i++) { GraphicsState st = q.Save(); if (n == 3) { q.TranslateTransform(-9f + i * 9f, i == 1 ? -3f : 3f); q.ScaleTransform(0.68f, 0.68f); } else q.RotateTransform(28f);
				using (GraphicsPath gp = new GraphicsPath()) { gp.AddPolygon(new[] { new PointF(-4, 7), new PointF(-10, 15), new PointF(-4, 13) }); gp.AddPolygon(new[] { new PointF(4, 7), new PointF(10, 15), new PointF(4, 13) }); FillG(q, gp, new RectangleF(-10, 6, 20, 10), C(236, 92, 78), C(150, 36, 40), 90f); } Rad(q, 0, 17.5f, 3.4f, 5.5f, C(255, 246, 180), Color.FromArgb(0, 255, 120, 30), 0, -0.5f);
				using (GraphicsPath gp = new GraphicsPath()) { gp.AddCurve(new[] { new PointF(-4.6f, -6), new PointF(-3.2f, -13), new PointF(0, -18), new PointF(3.2f, -13), new PointF(4.6f, -6) }); gp.AddLine(4.6f, 13, -4.6f, 13); gp.CloseFigure(); r = new RectangleF(-4.8f, -18, 9.6f, 31); FillG(q, gp, r, C(250, 252, 255), C(126, 138, 166), 0f); GraphicsState s2 = q.Save(); q.SetClip(gp); using (SolidBrush b = new SolidBrush(C(230, 74, 66))) { q.FillRectangle(b, -6, -20, 12, 10); q.FillRectangle(b, -6, 6, 12, 3); } using (SolidBrush b = new SolidBrush(Color.FromArgb(110, 255, 255, 255))) q.FillRectangle(b, -3.2f, -18, 1.8f, 31); q.Restore(s2); using (Pen p = new Pen(C(56, 64, 88), 1.1f)) q.DrawPath(p, gp); } El(q, C(60, 120, 200), 0, -4, 2.2f, 2.2f); El(q, C(200, 232, 255), -0.6f, -4.6f, 0.9f, 0.9f); q.Restore(st); }
		}
		else if (k == 1)
		{
			using (GraphicsPath gp = new GraphicsPath()) { gp.AddCurve(new[] { new PointF(-9, -3), new PointF(2, -12), new PointF(18, -19), new PointF(11, -9), new PointF(17, -6), new PointF(9, -1), new PointF(6, 7) }, 0.3f); gp.CloseFigure(); FillG(q, gp, new RectangleF(-9, -19, 28, 28), C(255, 236, 120), C(255, 92, 30), 135f); } Rad(q, -4, 5, 11.5f, 11.5f, C(196, 156, 122), C(84, 58, 44), -0.3f, -0.4f); foreach (float[] c in new[] { new[] { -8f, 2f, 2.8f }, new[] { 0f, 8f, 3.4f }, new[] { -1f, -1f, 2f }, new[] { -9f, 9f, 1.8f } }) { El(q, C(96, 66, 50), c[0], c[1], c[2], c[2] * 0.9f); El(q, C(150, 112, 86), c[0] + 0.7f, c[1] + 0.8f, c[2] * 0.7f, c[2] * 0.6f); }
		}
		else if (k == 3)
		{
			using (GraphicsPath gp = new GraphicsPath()) { gp.AddPolygon(new[] { new PointF(-3, -1), new PointF(7, -15), new PointF(12, -15), new PointF(7, 0) }); gp.AddPolygon(new[] { new PointF(-15, -4), new PointF(-19, -11), new PointF(-14, -11), new PointF(-9, -4) }); FillG(q, gp, new RectangleF(-19, -15, 32, 16), C(188, 200, 222), C(116, 128, 158), 90f); } r = new RectangleF(-18, -6, 37, 11); using (GraphicsPath gp = new GraphicsPath()) { gp.AddEllipse(r); FillG(q, gp, r, C(248, 250, 255), C(134, 146, 176), 90f); using (Pen p = new Pen(C(64, 74, 100), 1f)) q.DrawPath(p, gp); } using (GraphicsPath gp = new GraphicsPath()) { gp.AddArc(8, -5, 9, 7, 180, 180); gp.CloseFigure(); using (SolidBrush b = new SolidBrush(C(86, 156, 226))) q.FillPath(b, gp); } using (GraphicsPath gp = new GraphicsPath()) { gp.AddPolygon(new[] { new PointF(-4, 1), new PointF(4, 11), new PointF(10, 11), new PointF(6, 1) }); FillG(q, gp, new RectangleF(-4, 1, 14, 10), C(226, 232, 244), C(140, 152, 180), 90f); } foreach (float x in new[] { -7f, 0f }) { Rad(q, x, 14, 2.6f, 4f, C(110, 116, 138), C(34, 38, 54), -0.3f, -0.4f); }
		}
		else if (k == 4)
		{
			for (int i = 0; i < 6; i++) { float y = -13f + i * 5.2f, rx = 16f - i * 2.5f, ox = (float)Math.Sin(i * 1.1f) * 2.2f; Rad(q, ox, y, rx, 4.2f, C(236, 244, 252), i % 2 == 0 ? C(150, 172, 206) : C(172, 192, 222), -0.4f, -0.4f); using (Pen p = new Pen(Color.FromArgb(170, 88, 110, 152), 1f)) q.DrawArc(p, ox - rx, y - 4.2f, rx * 2, 8.4f, 10, 160); }
		}
		else if (k == 5)
		{
			Rad(q, 0, 15, 14, 4.5f, C(255, 206, 120), Color.FromArgb(0, 255, 120, 40)); using (GraphicsPath gp = new GraphicsPath()) { gp.AddCurve(new[] { new PointF(-3.4f, -4), new PointF(-3.8f, 5), new PointF(-8, 14) }); gp.AddLine(-8, 14, 8, 14); gp.AddCurve(new[] { new PointF(8, 14), new PointF(3.8f, 5), new PointF(3.4f, -4) }); gp.CloseFigure(); FillG(q, gp, new RectangleF(-8, -4, 16, 18), C(255, 226, 130), C(214, 84, 34), 90f); } foreach (float[] c in new[] { new[] { -8f, -7f, 7f }, new[] { 8f, -7f, 7f }, new[] { 0f, -11f, 8.5f }, new[] { 0f, -5f, 7f } }) Rad(q, c[0], c[1], c[2], c[2] * 0.86f, C(255, 238, 160), C(236, 104, 36), -0.2f, -0.5f); using (Pen p = new Pen(Color.FromArgb(200, 255, 250, 220), 1.4f)) q.DrawArc(p, -11, -2, 22, 6, 200, 140);
		}
		else if (k == 6)
		{
			using (Pen p = new Pen(C(66, 72, 92), 3.4f)) q.DrawLine(p, -13, -18, 0, -4); using (Pen p = new Pen(C(186, 196, 216), 1.6f) { DashPattern = new[] { 1.4f, 1f } }) q.DrawLine(p, -13, -18, 0, -4); for (int i = 0; i < 8; i++) { double a = i * Math.PI / 4 + 0.3; float cx = (float)Math.Cos(a), cy = (float)Math.Sin(a); using (SolidBrush b = new SolidBrush(C(118, 126, 150))) q.FillPolygon(b, new[] { new PointF(2 + cx * 15.5f, 5 + cy * 15.5f), new PointF(2 + cx * 10 - cy * 3, 5 + cy * 10 + cx * 3), new PointF(2 + cx * 10 + cy * 3, 5 + cy * 10 - cx * 3) }); } Rad(q, 2, 5, 11.5f, 11.5f, C(176, 184, 206), C(34, 38, 54), -0.35f, -0.4f); El(q, Color.FromArgb(180, 255, 255, 255), -2.5f, 0, 2.6f, 1.8f);
		}
		else
		{
			using (GraphicsPath gp = new GraphicsPath()) { gp.AddPolygon(new[] { new PointF(-18, -3), new PointF(-3, -7), new PointF(-6, 1), new PointF(-1, 6), new PointF(-5, 15), new PointF(-18, 15) }); FillG(q, gp, new RectangleF(-18, -7, 18, 22), C(186, 140, 96), C(110, 74, 46), 90f); } using (GraphicsPath gp = new GraphicsPath()) { gp.AddPolygon(new[] { new PointF(18, -9), new PointF(2, -4), new PointF(0, 3), new PointF(5, 8), new PointF(1, 15), new PointF(18, 15) }); FillG(q, gp, new RectangleF(0, -9, 18, 24), C(204, 158, 112), C(122, 84, 54), 90f); } using (Pen p = new Pen(C(116, 178, 84), 3f) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round }) { q.DrawLine(p, -17, -4, -4, -7); q.DrawLine(p, 3, -5, 17, -9.6f); } using (Pen p = new Pen(C(255, 214, 96), 1.8f) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round }) { q.DrawLines(p, new[] { new PointF(-15, -13), new PointF(-11, -17), new PointF(-7, -12), new PointF(-3, -17) }); q.DrawLines(p, new[] { new PointF(5, -13), new PointF(9, -17), new PointF(13, -13) }); }
		}
	}
	// 탑 쌓기 기중기 수레
	public static void Trolley(Graphics q, float w, float h)
	{
		foreach (float x in new[] { w * 0.24f, w * 0.76f }) { El(q, C(48, 52, 70), x, 5, 4.4f, 4.4f); El(q, C(188, 196, 216), x, 5, 1.8f, 1.8f); } RectangleF b = new RectangleF(1.5f, 6f, w - 3f, h - 8f); using (GraphicsPath gp = Gfx.Round(b, 4)) { FillG(q, gp, b, C(255, 214, 92), C(214, 134, 36), 90f); GraphicsState st = q.Save(); q.SetClip(gp); using (SolidBrush s = new SolidBrush(C(58, 52, 62))) for (float x = -h; x < w; x += 12f) q.FillPolygon(s, new[] { new PointF(x, h - 2f), new PointF(x + 5f, h - 2f), new PointF(x + 11f, h - 8f), new PointF(x + 6f, h - 8f) }); q.Restore(st); using (Pen p = new Pen(C(96, 62, 24), 1.2f)) q.DrawPath(p, gp); }
	}
	// 골프 티잉 구역: 멀리 그린과 깃발, 줄무늬로 깎은 티 박스, 티 마커 (400×300, 화면 y 300부터)
	public static void Tee(Graphics q, float w, float h)
	{
		Rad(q, 318, 52, 74, 13, C(176, 232, 122), Color.FromArgb(0, 176, 232, 122)); Rad(q, 318, 51, 52, 8.5f, C(196, 246, 142), C(150, 216, 104)); El(q, C(60, 90, 50), 318, 51, 2.6f, 1.1f); using (Pen p = new Pen(C(250, 250, 250), 1.6f)) q.DrawLine(p, 318, 51, 318, 12); using (GraphicsPath gp = new GraphicsPath()) { gp.AddPolygon(new[] { new PointF(318.6f, 12), new PointF(336, 17), new PointF(318.6f, 23) }); FillG(q, gp, new RectangleF(318, 12, 18, 11), C(255, 96, 84), C(206, 40, 44), 0f); } foreach (float[] b in new[] { new[] { 262f, 58f, 22f, 5f }, new[] { 372f, 60f, 18f, 4.4f } }) { Rad(q, b[0], b[1], b[2], b[3], C(252, 236, 190), C(224, 200, 146), 0f, 0.3f); using (Pen p = new Pen(Color.FromArgb(120, 150, 130, 80), 0.8f)) q.DrawArc(p, b[0] - b[2], b[1] - b[3], b[2] * 2, b[3] * 2, 180, 180); }
		PointF[] t = { new PointF(66, 96), new PointF(334, 96), new PointF(420, 236), new PointF(-20, 236) }; using (GraphicsPath gp = new GraphicsPath()) { gp.AddPolygon(t); using (Pen p = new Pen(Color.FromArgb(70, 30, 90, 30), 10f) { LineJoin = LineJoin.Round }) q.DrawPath(p, gp); FillG(q, gp, new RectangleF(-20, 96, 440, 140), C(150, 216, 96), C(110, 186, 70), 90f); GraphicsState st = q.Save(); q.SetClip(gp); using (SolidBrush s = new SolidBrush(Color.FromArgb(46, 236, 255, 170))) for (int k = -6; k < 6; k += 2) q.FillPolygon(s, new[] { new PointF(200 + k * 26f, 90), new PointF(200 + (k + 1) * 26f, 90), new PointF(200 + (k + 1) * 44f, 240), new PointF(200 + k * 44f, 240) }); Random n = new Random(12); using (Pen p = new Pen(Color.FromArgb(70, 40, 110, 40), 1f)) for (int k = 0; k < 260; k++) { float y = 98f + 136f * (float)Math.Sqrt(n.NextDouble()), x = (float)n.NextDouble() * w, l = 2f + (y - 96f) * 0.028f; q.DrawLine(p, x, y, x + n.Next(-1, 2), y - l); } q.Restore(st); using (Pen p = new Pen(Color.FromArgb(120, 214, 250, 160), 1.6f)) q.DrawLine(p, t[0], t[1]); }
		foreach (float x in new[] { 92f, 312f }) { Rad(q, x, 137, 13, 4.4f, Color.FromArgb(110, 0, 30, 0), Color.FromArgb(0, 0, 30, 0)); Rad(q, x, 128, 8.6f, 8.6f, C(96, 176, 255), C(24, 72, 176), -0.35f, -0.4f); El(q, Color.FromArgb(220, 255, 255, 255), x - 3f, 124.4f, 2.2f, 1.6f); }
	}
	// 청사 부수기 하늘 (400×600)
	public static void Skyline(Graphics q, float w, float h)
	{
		FillR(q, 0, 0, w, 300, C(96, 172, 244), C(214, 238, 252)); FillR(q, 0, 298, w, h - 298, C(206, 230, 206), C(176, 214, 176)); foreach (float r in new[] { 86f, 56f }) Rad(q, 344, 106, r, r, Color.FromArgb(110, 255, 246, 200), Color.FromArgb(0, 255, 246, 200)); Rad(q, 344, 106, 19, 19, C(255, 252, 224), C(255, 226, 132), -0.2f, -0.3f);
		foreach (float[] c in new[] { new[] { 70f, 74f, 108f, 50f, 1f }, new[] { 236f, 124f, 96f, 40f, 0.9f }, new[] { 206f, 72f, 66f, 28f, 0.7f }, new[] { 18f, 150f, 78f, 32f, 0.55f } }) { GraphicsState st = q.Save(); q.TranslateTransform(c[0], c[1]); Cloud(q, c[2], c[3]); q.Restore(st); }
		PointF[] a = { new PointF(-10, 262), new PointF(40, 232), new PointF(84, 204), new PointF(118, 182), new PointF(150, 172), new PointF(182, 188), new PointF(214, 206), new PointF(256, 214), new PointF(304, 198), new PointF(346, 206), new PointF(410, 236) }; foreach (int k in new[] { 0, 1 }) using (GraphicsPath gp = new GraphicsPath()) { PointF[] p = new PointF[a.Length]; for (int i = 0; i < a.Length; i++) p[i] = new PointF(k == 0 ? a[i].X : w - a[i].X * 0.9f, a[i].Y + k * 34f); if (k == 1) Array.Reverse(p); gp.AddCurve(p, 0.45f); gp.AddLine(p[p.Length - 1].X, 306, p[0].X, 306); gp.CloseFigure(); FillG(q, gp, new RectangleF(-20, 170, 440, 136), k == 0 ? C(142, 180, 206) : C(126, 178, 160), k == 0 ? C(196, 220, 226) : C(178, 214, 186), 90f); }
		Random n = new Random(5); for (float x = -4f; x < w; ) { float bw = 12f + n.Next(16), bh = 10f + n.Next(26); FillR(q, x, 290 - bh, bw, bh + 10, C(160 + n.Next(26), 182 + n.Next(20), 206), C(196, 212, 222)); using (SolidBrush b = new SolidBrush(Color.FromArgb(110, 255, 255, 255))) for (float yy = 294 - bh; yy < 286; yy += 6f) for (float xx = x + 3f; xx < x + bw - 3f; xx += 5f) q.FillRectangle(b, xx, yy, 2f, 2.6f); x += bw + n.Next(6); } FillR(q, 0, 284, w, 22, Color.FromArgb(0, 214, 232, 214), Color.FromArgb(230, 206, 230, 206));
	}
	private static void FillR(Graphics q, float x, float y, float w, float h, Color a, Color b) { using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(x, y - 0.5f, w, h + 1f), a, b, 90f)) q.FillRectangle(lb, x, y, w, h); }
	// 서류철 섞기 무대 막 (벨벳 주름 + 위 장식 천)
	public static void Velvet(Graphics q, float w, float h)
	{
		FillR(q, 0, 0, w, h, C(74, 20, 62), C(38, 12, 44)); int n = Math.Max(9, (int)(w / 30f)); for (int k = 0; k < n; k++) { float x = w * k / n, pw = w / n; using (LinearGradientBrush b = new LinearGradientBrush(new RectangleF(x - 0.5f, 0, pw + 1f, h), Color.Black, Color.Black, 0f)) { ColorBlend cb = new ColorBlend(); cb.Positions = new[] { 0f, 0.3f, 0.62f, 1f }; cb.Colors = new[] { Color.FromArgb(120, 16, 2, 20), Color.FromArgb(56, 255, 130, 190), Color.FromArgb(18, 90, 20, 70), Color.FromArgb(120, 16, 2, 20) }; b.InterpolationColors = cb; q.FillRectangle(b, x, 0, pw + 0.5f, h); } }
		Rad(q, w / 2f, h * 0.60f, w * 0.52f, h * 0.44f, Color.FromArgb(120, 255, 206, 150), Color.FromArgb(0, 255, 206, 150)); int m = Math.Max(4, (int)(w / 92f)); float sw = w / m; for (int k = 0; k < m; k++) { RectangleF r = new RectangleF(k * sw - 5f, -44f, sw + 10f, 100f); using (GraphicsPath gp = new GraphicsPath()) { gp.AddEllipse(r); FillG(q, gp, r, C(196, 44, 76), C(120, 18, 50), 90f); using (Pen p = new Pen(Color.FromArgb(70, 60, 0, 20), 1.6f)) for (int i = 1; i < 4; i++) q.DrawArc(p, r.X + 10 * i, r.Y, r.Width - 20 * i, r.Height - 14f * i, 20, 140); using (Pen p = new Pen(C(236, 186, 88), 4f)) q.DrawArc(p, r.X, r.Y, r.Width, r.Height, 8, 164); using (Pen p = new Pen(C(255, 230, 156), 1.3f)) q.DrawArc(p, r.X, r.Y - 1f, r.Width, r.Height, 8, 164); } } FillR(q, 0, 0, w, 40, Color.FromArgb(120, 0, 0, 0), Color.FromArgb(0, 0, 0, 0));
	}
	// 맞추기 퍼즐 배경: 보랏빛 하늘에 큰 동그라미 빛과 별가루
	public static void Candy(Graphics q, float w)
	{
		float h = MiniGame.H; FillR(q, 0, 0, w, h, C(52, 62, 146), C(150, 104, 186)); Random n = new Random(21); for (int k = 0; k < 16; k++) { float r = 26f + 60f * (float)n.NextDouble(), x = (float)n.NextDouble() * w, y = (float)n.NextDouble() * h; Rad(q, x, y, r, r, Color.FromArgb(10, 255, 255, 255), Color.FromArgb(34, 255, 230, 255)); using (Pen p = new Pen(Color.FromArgb(26, 255, 255, 255), 1.2f)) q.DrawEllipse(p, x - r, y - r, r * 2, r * 2); }
		for (int k = 0; k < 90; k++) { float s = 0.6f + 1.2f * (float)n.NextDouble(); El(q, Color.FromArgb(60 + n.Next(120), 255, 250, 230), (float)n.NextDouble() * w, (float)n.NextDouble() * h, s, s); } Rad(q, w / 2f, h, w * 0.8f, 150f, Color.FromArgb(90, 255, 190, 220), Color.FromArgb(0, 255, 190, 220)); Rad(q, w / 2f, -30f, w * 0.7f, 150f, Color.FromArgb(80, 150, 200, 255), Color.FromArgb(0, 150, 200, 255));
	}
	// 하늘에 옅게 깔리는 안개구름 (비행 게임의 앞뒤 거리감용)
	public static void Mist(Graphics q, float w, float h) { foreach (float[] k in new[] { new[] { .24f, .64f, .24f, .32f }, new[] { .42f, .46f, .28f, .42f }, new[] { .62f, .50f, .26f, .40f }, new[] { .80f, .66f, .20f, .28f }, new[] { .5f, .74f, .46f, .24f } }) Rad(q, k[0] * w, k[1] * h, k[2] * w, k[3] * h, Color.FromArgb(150, 255, 255, 255), Color.FromArgb(0, 255, 255, 255)); }
	// 숫자 합치기 판: 나무 쟁반 + 4×4 파인 칸
	public static void Tray(Graphics q, float w, float h)
	{
		RectangleF o = new RectangleF(1, 1, w - 2, h - 2); using (GraphicsPath gp = Gfx.Round(o, 15)) { FillG(q, gp, o, C(206, 188, 170), C(164, 146, 130), 90f); GraphicsState st = q.Save(); q.SetClip(gp); Random n = new Random(6); using (Pen p = new Pen(Color.FromArgb(34, 104, 78, 56), 1f)) for (float y = 3f; y < h; y += 7f) { float a = (float)n.NextDouble() * 3f; q.DrawBezier(p, 0, y, w * 0.3f, y + a, w * 0.7f, y - a, w, y); } q.Restore(st); using (Pen p = new Pen(Color.FromArgb(190, 236, 222, 206), 1.6f)) q.DrawPath(p, gp); }
		for (int r = 0; r < 4; r++) for (int c = 0; c < 4; c++) { RectangleF b = new RectangleF(8 + c * 92, 8 + r * 92, 84, 84); using (GraphicsPath gp = Gfx.Round(b, 9)) { FillG(q, gp, b, C(178, 162, 146), C(216, 203, 188), 90f); GraphicsState st = q.Save(); q.SetClip(gp); FillR(q, b.X, b.Y, b.Width, 12f, Color.FromArgb(80, 74, 54, 36), Color.FromArgb(0, 74, 54, 36)); q.Restore(st); using (Pen p = new Pen(Color.FromArgb(120, 236, 224, 210), 1f)) q.DrawPath(p, gp); } }
	}
	// 카드 탁자: 초록 천 + 가장자리 어두움
	public static void Felt(Graphics q, float w)
	{
		float h = MiniGame.H; FillR(q, 0, 0, w, h, C(26, 112, 84), C(12, 66, 54)); Random n = new Random(8); for (int k = 0; k < 5200; k++) { float x = (float)n.NextDouble() * w, y = (float)n.NextDouble() * h; using (SolidBrush b = new SolidBrush(n.Next(2) == 0 ? Color.FromArgb(16, 255, 255, 255) : Color.FromArgb(20, 0, 0, 0))) q.FillRectangle(b, x, y, 1.6f, 0.8f); }
		Rad(q, w / 2f, h * 0.42f, w * 0.75f, h * 0.44f, Color.FromArgb(70, 150, 240, 190), Color.FromArgb(0, 150, 240, 190)); using (GraphicsPath gp = new GraphicsPath()) { gp.AddRectangle(new RectangleF(-1, -1, w + 2, h + 2)); using (PathGradientBrush b = new PathGradientBrush(new[] { new PointF(-w * 0.3f, -h * 0.2f), new PointF(w * 1.3f, -h * 0.2f), new PointF(w * 1.3f, h * 1.2f), new PointF(-w * 0.3f, h * 1.2f) })) { b.CenterPoint = new PointF(w / 2f, h / 2f); ColorBlend cb = new ColorBlend(); cb.Positions = new[] { 0f, 0.3f, 0.62f, 1f }; cb.Colors = new[] { Color.FromArgb(170, 0, 20, 18), Color.FromArgb(110, 0, 20, 18), Color.FromArgb(0, 0, 20, 18), Color.FromArgb(0, 0, 20, 18) }; b.InterpolationColors = cb; q.FillPath(b, gp); } }
	}
	// 엄폐 벽: 두툼한 윗돌 + 콘크리트 벽돌 (맨 위가 0)
	public static void Bricks(Graphics q, float w, float h)
	{
		Random n = new Random(14); FillR(q, 0, 0, w, h, C(92, 86, 94), C(60, 56, 66)); const float bh = 38f, bw = 74f; int row = 0; for (float y = 17f; y < h; y += bh, row++) for (float x = -(row % 2) * bw / 2f; x < w; x += bw) { int v = n.Next(-11, 12); RectangleF b = new RectangleF(x + 1.4f, y + 1.4f, bw - 2.8f, bh - 2.8f); using (GraphicsPath gp = Gfx.Round(b, 3.4f)) { FillG(q, gp, b, C(166 + v, 158 + v, 164 + v), C(122 + v, 114 + v, 124 + v), 82f); GraphicsState st = q.Save(); q.SetClip(gp); for (int k = 0; k < 26; k++) El(q, n.Next(2) == 0 ? Color.FromArgb(40, 50, 44, 54) : Color.FromArgb(46, 236, 230, 236), b.X + (float)n.NextDouble() * b.Width, b.Y + (float)n.NextDouble() * b.Height, 0.6f + (float)n.NextDouble() * 1.2f, 0.6f + (float)n.NextDouble() * 0.8f); if (n.Next(5) == 0) using (Pen p = new Pen(Color.FromArgb(120, 60, 52, 62), 1f)) { float cx = b.X + 12f + (float)n.NextDouble() * 44f; q.DrawLines(p, new[] { new PointF(cx, b.Y), new PointF(cx + 5f, b.Y + 9f), new PointF(cx + 1f, b.Y + 17f), new PointF(cx + 8f, b.Y + 26f) }); } q.Restore(st); using (Pen p = new Pen(Color.FromArgb(110, 226, 220, 228), 1f)) { q.DrawLine(p, b.X + 3f, b.Y + 0.7f, b.Right - 3f, b.Y + 0.7f); q.DrawLine(p, b.X + 0.7f, b.Y + 3f, b.X + 0.7f, b.Bottom - 3f); } } }
		FillR(q, 0, 15f, w, 13f, Color.FromArgb(120, 20, 14, 26), Color.FromArgb(0, 20, 14, 26)); for (float x = -20f; x < w; x += 118f) { RectangleF b = new RectangleF(x + 0.8f, 1f, 116.4f, 15f); using (GraphicsPath gp = Gfx.Round(b, 3f)) { FillG(q, gp, b, C(214, 206, 210), C(148, 140, 150), 90f); using (Pen p = new Pen(Color.FromArgb(150, 70, 62, 74), 1f)) q.DrawPath(p, gp); } using (Pen p = new Pen(Color.FromArgb(150, 255, 250, 252), 1.2f)) q.DrawLine(p, b.X + 3f, 2.2f, b.Right - 3f, 2.2f); }
	}
	// 뭉게구름
	public static void Cloud(Graphics q, float w, float h)
	{
		float[][] c = { new[] { .19f, .66f, .17f, .23f }, new[] { .35f, .47f, .19f, .34f }, new[] { .56f, .40f, .21f, .37f }, new[] { .75f, .55f, .17f, .29f }, new[] { .87f, .71f, .12f, .18f }, new[] { .5f, .74f, .43f, .17f } };
		using (GraphicsPath gp = new GraphicsPath(FillMode.Winding))
		{
			foreach (float[] k in c) gp.AddEllipse((k[0] - k[2]) * w, (k[1] - k[3]) * h, k[2] * 2f * w, k[3] * 2f * h); FillG(q, gp, new RectangleF(0, 0, w, h), C(255, 255, 255), C(188, 214, 240), 90f); GraphicsState st = q.Save(); q.SetClip(gp);
			foreach (float[] k in c) Rad(q, (k[0] - k[2] * 0.12f) * w, (k[1] - k[3] * 0.12f) * h, k[2] * w * 0.96f, k[3] * h * 0.96f, Color.FromArgb(230, 255, 255, 255), Color.FromArgb(0, 255, 255, 255), -0.1f, -0.25f); FillR(q, 0, h * 0.62f, w, h * 0.38f, Color.FromArgb(0, 150, 186, 224), Color.FromArgb(120, 150, 186, 224)); q.Restore(st);
		}
	}
	// 무대 마루 (멀어지는 널빤지)
	public static void Boards(Graphics q, float w, float h)
	{
		Random n = new Random(3); float cx = w / 2f; for (int k = -14; k < 14; k++) { int v = n.Next(-12, 13); PointF a = new PointF(cx + k * 19f, 0), b = new PointF(cx + (k + 1) * 19f, 0), c = new PointF(cx + (k + 1) * 46f, h), d = new PointF(cx + k * 46f, h); using (GraphicsPath gp = new GraphicsPath()) { gp.AddPolygon(new[] { a, b, c, d }); FillG(q, gp, new RectangleF(0, 0, w, h), C(150 + v, 96 + v, 58 + v), C(204 + v, 142 + v, 90 + v), 90f); GraphicsState st = q.Save(); q.SetClip(gp); using (Pen p = new Pen(Color.FromArgb(46, 96, 52, 22), 1f)) for (int i = 1; i < 4; i++) q.DrawLine(p, a.X + 19f * i / 4f, 0, d.X + 46f * i / 4f, h); using (Pen p = new Pen(Color.FromArgb(130, 74, 40, 18), 1.3f)) for (float u = 0.1f + 0.5f * (float)n.NextDouble(); u < 1f; u += 0.45f + 0.3f * (float)n.NextDouble()) q.DrawLine(p, -9999, h * u * u, 9999, h * u * u); q.Restore(st); using (Pen p = new Pen(Color.FromArgb(120, 74, 40, 18), 1.2f)) q.DrawLine(p, a, d); } }
		FillR(q, 0, 0, w, 26, Color.FromArgb(170, 30, 8, 20), Color.FromArgb(0, 30, 8, 20)); Rad(q, cx, 40, w * 0.46f, 60, Color.FromArgb(90, 255, 236, 190), Color.FromArgb(0, 255, 236, 190)); FillR(q, 0, h * 0.55f, w, h * 0.45f, Color.FromArgb(0, 30, 10, 10), Color.FromArgb(120, 30, 10, 10));
	}
	// 떠오르는 등불
	public static void Lantern(Graphics q, float w, float h)
	{
		Rad(q, w / 2f, h / 2f, w / 2f, h / 2f, Color.FromArgb(150, 255, 190, 96), Color.FromArgb(0, 255, 170, 80)); float bw = w * 0.30f, bh = h * 0.36f; RectangleF b = new RectangleF((w - bw) / 2f, (h - bh) / 2f, bw, bh); using (GraphicsPath gp = new GraphicsPath()) { gp.AddCurve(new[] { new PointF(b.X + bw * 0.16f, b.Y), new PointF(b.X, b.Y + bh * 0.42f), new PointF(b.X + bw * 0.22f, b.Bottom) }); gp.AddLine(b.X + bw * 0.22f, b.Bottom, b.Right - bw * 0.22f, b.Bottom); gp.AddCurve(new[] { new PointF(b.Right - bw * 0.22f, b.Bottom), new PointF(b.Right, b.Y + bh * 0.42f), new PointF(b.Right - bw * 0.16f, b.Y) }); gp.CloseFigure(); FillG(q, gp, b, C(255, 176, 92), C(255, 244, 178), 90f); using (Pen p = new Pen(Color.FromArgb(200, 176, 84, 34), 0.9f)) q.DrawPath(p, gp); }
	}
}

// ── 구르는 공 무늬 ─ 농구공·볼링공·축구공·야구공·비치볼 (Px.Sphere 로 그려요) ─────────────────────
internal static class Balls
{
	private static readonly Dictionary<string, Px.Skin> skins = new Dictionary<string, Px.Skin>(); public static void Clear() { skins.Clear(); }
	private static readonly float[] R = new float[9];
	private static Px.Skin Get(string k) { Px.Skin s; if (skins.TryGetValue(k, out s)) return s; s = Make(k); skins[k] = s; return s; }
	// 공을 그려요. R = 방향. 직접 그릴 수 없으면 false (부르는 쪽에서 예전 그림을 써요)
	public static bool Draw(Graphics g, string kind, float x, float y, float r, float[] R, float al = 1f) { return Px.Sphere(g, x, y, r, Color.White, Get(kind), null, 0, R, Color.Empty, 0f, al); }
	// 옆에서 본 공이 화면 안에서 rot 도 돌 때 (빛은 그대로 있고 무늬만 돌아요)
	public static bool Side(Graphics g, string kind, float x, float y, float r, float rotDeg, float al = 1f) { float[] q = Px.Ident(); Px.Turn(q, 0.7f, 0.5f, 0f, 0.6f); Px.Turn(q, 0f, 0f, 1f, rotDeg * 0.0174533f); return Draw(g, kind, x, y, r, q, al); }
	private static float[][] ico; private static float[][] Ico()
	{
		if (ico != null) return ico; float p = 1.618034f, l = (float)Math.Sqrt(1 + p * p); List<float[]> v = new List<float[]>(); foreach (float s in new[] { -1f, 1f }) foreach (float t in new[] { -p, p }) { v.Add(new[] { 0, s / l, t / l }); v.Add(new[] { s / l, t / l, 0 }); v.Add(new[] { t / l, 0, s / l }); }
		List<float[]> f = new List<float[]>(); for (int a = 0; a < 12; a++) for (int b = a + 1; b < 12; b++) for (int c = b + 1; c < 12; c++) if (Dt(v[a], v[b]) > 0.4f && Dt(v[b], v[c]) > 0.4f && Dt(v[a], v[c]) > 0.4f) { float x = v[a][0] + v[b][0] + v[c][0], y = v[a][1] + v[b][1] + v[c][1], z = v[a][2] + v[b][2] + v[c][2], n = (float)Math.Sqrt(x * x + y * y + z * z); f.Add(new[] { x / n, y / n, z / n }); } v.AddRange(f); ico = v.ToArray(); return ico;
	}
	private static float Dt(float[] a, float[] b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
	private static Color Cl(double r, double g, double b) { return Color.FromArgb(Math.Max(0, Math.Min(255, (int)r)), Math.Max(0, Math.Min(255, (int)g)), Math.Max(0, Math.Min(255, (int)b))); }
	private static float Ln(float d, float w) { return Math.Max(0f, Math.Min(1f, (w - d) / (w * 0.4f))); }
	private static Px.Skin Make(string k)
	{
		if (k == "basket") return Px.MakeSkin(128, (x, y, z) => { double n = Math.Sin(x * 71) * Math.Sin(y * 67 + 1) * Math.Sin(z * 73 + 2) * 10; float d = Math.Min(Math.Min(Math.Abs(y), Math.Abs(z)), Math.Abs(Math.Abs(x) - 0.64f) * 1.25f), q = Ln(d, 0.042f); return Cl(232 + n - q * 196, 122 + n - q * 92, 52 + n - q * 24); });
		if (k == "bowl") return Px.MakeSkin(128, (x, y, z) => { double v = Math.Sin(5.2 * x + 2.6 * Math.Sin(3.7 * y + 2.1 * z) + 1.4 * Math.Sin(6.1 * z)), t = 0.5 + 0.5 * v, s = Math.Pow(Math.Max(0, Math.Sin(9 * y + 3 * v + 4 * x)), 10); double r = 58 + 96 * t + 90 * s, g = 34 + 30 * t + 110 * s, b = 132 + 84 * t + 40 * s; foreach (float[] h in new[] { new[] { -0.19f, -0.16f }, new[] { 0.17f, -0.2f }, new[] { -0.02f, 0.2f } }) if (z > 0) { double dd = Math.Sqrt((x - h[0]) * (x - h[0]) + (y - h[1]) * (y - h[1])); if (dd < 0.098) { double q = Math.Min(1, (0.098 - dd) / 0.03); r += (14 - r) * q; g += (8 - g) * q; b += (26 - b) * q; } else if (dd < 0.125) { r += 40; g += 36; b += 40; } } return Cl(r, g, b); });
		if (k == "soccer") { float[][] v = Ico(); return Px.MakeSkin(128, (x, y, z) => { float a = -9, b = -9; int ia = 0; for (int i = 0; i < v.Length; i++) { float d = (x * v[i][0] + y * v[i][1] + z * v[i][2]) / (i < 12 ? 2.32744f : 2.26728f); if (d > a) { b = a; a = d; ia = i; } else if (d > b) b = d; } float q = Ln((a - b) * 2.3f, 0.022f); return ia < 12 ? Cl(34 + q * 40, 36 + q * 40, 48 + q * 40) : Cl(250 - q * 120, 251 - q * 116, 253 - q * 106); }); }
		if (k == "base") { float[][] c = new float[150][]; for (int i = 0; i < c.Length; i++) { double t = i * Math.PI * 2 / c.Length, A = 0.72, B = 0.28, D = 2 * Math.Sqrt(A * B); c[i] = new[] { (float)(A * Math.Cos(t) + B * Math.Cos(3 * t)), (float)(A * Math.Sin(t) - B * Math.Sin(3 * t)), (float)(D * Math.Sin(2 * t)) }; } return Px.MakeSkin(64, (x, y, z) => { float m = -9; int ix = 0; for (int i = 0; i < c.Length; i++) { float d = x * c[i][0] + y * c[i][1] + z * c[i][2]; if (d > m) { m = d; ix = i; } } float ds = (float)Math.Sqrt(Math.Max(0, 2 - 2 * m)), q = Ln(ds, 0.05f), s = ix % 4 < 2 ? Ln(Math.Abs(ds - 0.11f), 0.05f) : 0f; q = Math.Max(q * 0.5f, s); return Cl(250 - q * 40, 248 - q * 190, 240 - q * 180); }); }
		Color[] w = { Color.FromArgb(244, 92, 110), Color.FromArgb(252, 252, 255), Color.FromArgb(255, 205, 74), Color.FromArgb(252, 252, 255), Color.FromArgb(74, 164, 240), Color.FromArgb(252, 252, 255) };   // 비치볼
		return Px.MakeSkin(128, (x, y, z) => { if (y > 0.93f || y < -0.93f) return Color.FromArgb(70, 150, 230); double a = Math.Atan2(z, x) / (Math.PI * 2) * 6 + 6; int i = (int)a % 6; float e = (float)Math.Min(a - Math.Floor(a), Math.Ceiling(a) - a) * (float)Math.Sqrt(1 - y * y), q = Ln(e, 0.03f) * 0.18f; Color c = w[i]; return Cl(c.R * (1 - q), c.G * (1 - q), c.B * (1 - q)); });
	}
}
