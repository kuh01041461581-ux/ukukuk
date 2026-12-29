using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;

// 게임 그림을 화면 메모리에 바로 그려요.
// 윈도우의 GDI+ 는 그림을 크기 그대로 붙일 때는 아주 빠르지만, 조금이라도 늘리거나 줄이면(Bilinear) 급격히 느려져요.
//   실측(윈도우 서버 2025): 배경 한 장 1:1 = 0.05ms, 1.01배 = 17~20ms, 1.5배 = 37~45ms · 100×100 그림 한 장 1:1 = 0.026ms, 크기 바꾸면 0.7ms
// 그래서 배경은 화면 크기에 꼭 맞춘 그림을 한 번만 만들어 그대로 붙이고(Bg), 움직이는 그림은 여기서 직접 계산해 그려요(Img·Core).
// 문제가 생기면 데이터 폴더에 px.off 파일을 만들어 예전 방식(GDI+)으로 되돌릴 수 있어요.
internal static unsafe partial class Px
{
	private static Graphics tg; private static byte* bits; private static int bw, bh, bst;
	internal static bool Off = CheckOff();
	private static bool CheckOff() { try { return File.Exists(Path.Combine(Program.DataDir, "px.off")); } catch { return false; } }
	// 지금부터 g 에 그리는 그림은 이 메모리에 바로 써요 (g 는 같은 메모리를 쓰는 Bitmap 에서 만든 것)
	public static void Begin(Graphics g, IntPtr mem, int w, int h) { if (Off) { tg = null; return; } tg = g; bits = (byte*)mem; bw = w; bh = h; bst = w * 4; }
	public static void End() { tg = null; bits = null; }
	public static bool On(Graphics g) { return tg != null && ReferenceEquals(g, tg); }
	// 화면을 그리는 도중에 다른 그림(메뉴 밑그림 등)을 잠깐 만들 때: 지금 대상을 기억해 뒀다가 되돌려요
	public struct Keep { internal Graphics G; internal byte* B; internal int W, H; }
	public static Keep Hold() { return new Keep { G = tg, B = bits, W = bw, H = bh }; }
	public static void Back(Keep k) { tg = k.G; bits = k.B; bw = k.W; bh = k.H; bst = bw * 4; }
	private static float[] T(Graphics g) { using (Matrix m = g.Transform) return m.Elements; }

	// ── 그림 붙이기 ──
	public static void Img(Graphics g, Image im, float x, float y, float w, float h) { Img(g, im, x, y, w, h, 1f); }
	public static void Img(Graphics g, Image im, RectangleF d) { Img(g, im, d.X, d.Y, d.Width, d.Height, 1f); }
	// 그림 전체를 (x,y,w,h) 자리에 (al = 투명도 0~1). 원본이 훨씬 크면 알맞게 줄여 둔 그림을 써요
	public static void Img(Graphics g, Image im, float x, float y, float w, float h, float al)
	{
		if (im == null || w == 0f || h == 0f) return; float sc = ImgCache.Scale(g); Image q = ImgCache.Get(im, Math.Abs(w) * sc, Math.Abs(h) * sc);
		Part(g, q, new RectangleF(x, y, w, h), new RectangleF(0, 0, q.Width, q.Height), al);
	}
	// 그림의 일부(s, 픽셀)를 d 자리에. 내용이 바뀌는 그림(장면 캐시 등)도 이걸로 그려요
	public static void Part(Graphics g, Image im, RectangleF d, RectangleF s, float al)
	{
		if (im == null || al <= 0.004f) return;
		if (On(g) && Core(g, im as Bitmap, s, d.X, d.Y, d.Width, 0f, 0f, d.Height, al)) return;
		Old(g, im, d, s, al);
	}
	// 가운데(cx,cy)에 w×h 로, rot 도 돌려서. flip = 좌우 반전
	public static void Spin(Graphics g, Image im, float cx, float cy, float w, float h, float rot, bool flip, float al)
	{
		if (im == null || al <= 0.004f || w == 0f || h == 0f) return; if (w < 0f) { w = -w; flip = !flip; }
		if (On(g))
		{
			float hw = w / 2f, hh = h / 2f, cs = 1f, sn = 0f; if (rot != 0f) { double r = rot * Math.PI / 180.0; cs = (float)Math.Cos(r); sn = (float)Math.Sin(r); }
			float sx = flip ? -1f : 1f, lx = -hw * sx; RectangleF s = new RectangleF(0, 0, im.Width, im.Height);
			if (Core(g, im as Bitmap, s, cx + lx * cs + hh * sn, cy + lx * sn - hh * cs, w * sx * cs, w * sx * sn, -h * sn, h * cs, al)) return;
		}
		GraphicsState st = g.Save(); g.TranslateTransform(cx, cy); if (rot != 0f) g.RotateTransform(rot); if (flip) g.ScaleTransform(-1f, 1f);
		Old(g, im, new RectangleF(-w / 2f, -h / 2f, w, h), new RectangleF(0, 0, im.Width, im.Height), al); g.Restore(st);
	}
	// 화면 크기로 그려 둔 그림(의 일부)을 논리 좌표 (x,y) 자리에 늘리지 않고 그대로. 화면 픽셀에 딱 맞춰서 또렷하고 빨라요. 돌려 그리는 중이면 false
	public static bool Fix(Graphics g, Bitmap b, float x, float y, float al, int sx = 0, int sy = 0, int sw = 0, int sh = 0)
	{
		if (!On(g)) return false; float[] e = T(g); if (Math.Abs(e[1]) > 1e-4f || Math.Abs(e[2]) > 1e-4f || e[0] <= 0f || e[3] <= 0f) return false; int A = Math.Max(0, Math.Min(256, (int)Math.Round(al * 256f))); if (A == 0) return true; if (sw <= 0) { sw = b.Width; sh = b.Height; }
		int X = (int)Math.Round(x * e[0] + e[4]), Y = (int)Math.Round(y * e[3] + e[5]), c0, c1, c2, c3; if (X >= bw || Y >= bh || X + sw <= 0 || Y + sh <= 0) return true; if (Clipped(g, e, out c0, out c1, out c2, out c3) == 2) return false;
		int x0 = Math.Max(c0, X), y0 = Math.Max(c1, Y), x1 = Math.Min(c2, X + sw), y1 = Math.Min(c3, Y + sh); if (x1 <= x0 || y1 <= y0) return true; BitmapData bd; try { bd = b.LockBits(new Rectangle(0, 0, b.Width, b.Height), ImageLockMode.ReadOnly, PixelFormat.Format32bppPArgb); } catch { return false; }
		try { Same((uint*)bd.Scan0 + (sy + y0 - Y) * (long)(bd.Stride / 4) + (sx + x0 - X), bd.Stride / 4, x0, y0, x1, y1, A); } finally { b.UnlockBits(bd); } return true;
	}
	// 가로 세 조각: 양 끝(cap, 논리 길이)은 그대로 두고 가운데는 한 칸짜리 세로줄을 옆으로 채워요. 화면 픽셀에 맞춰서 이음새가 안 보여요
	public static void Slice(Graphics g, Bitmap b, float x, float y, float w, float h, float cap, float al)
	{
		float[] e = T(g); int A = Math.Max(0, Math.Min(256, (int)Math.Round(al * 256f))), c0 = 0, c1 = 0, c2 = 0, c3 = 0; if (A == 0) return; if (!On(g) || Math.Abs(e[1]) > 1e-4f || Math.Abs(e[2]) > 1e-4f || e[0] <= 0f || b.Width < 5 || Clipped(g, e, out c0, out c1, out c2, out c3) == 2) { SliceOld(g, b, x, y, w, h, cap, al); return; }
		int xL = (int)Math.Round(x * e[0] + e[4]), yT = (int)Math.Round(y * e[3] + e[5]), xR = (int)Math.Round((x + w) * e[0] + e[4]), bwid = b.Width, half = bwid / 2, k = Math.Min(half - 1, (xR - xL) / 2), y0 = Math.Max(c1, yT), y1 = Math.Min(c3, yT + b.Height); if (y1 <= y0 || xR <= xL) return; BitmapData bd; try { bd = b.LockBits(new Rectangle(0, 0, bwid, b.Height), ImageLockMode.ReadOnly, PixelFormat.Format32bppPArgb); } catch { return; }
		try
		{
			int st = bd.Stride / 4; uint* s = (uint*)bd.Scan0 + (y0 - yT) * (long)st; int l0 = Math.Max(c0, xL), l1 = Math.Min(c2, xL + k); if (l1 > l0) Same(s + (l0 - xL), st, l0, y0, l1, y1, A); int r0 = Math.Max(c0, xR - k), r1 = Math.Min(c2, xR); if (r1 > r0) Same(s + bwid - (xR - r0), st, r0, y0, r1, y1, A);
			int m0 = Math.Max(c0, xL + k), m1 = Math.Min(c2, xR - k); if (m1 > m0) for (int r = y0; r < y1; r++) { ulong v = X(s[(r - y0) * (long)st + half]); if (A < 256) v = ((v * (ulong)A) >> 8) & M; uint a = (uint)(v >> 48); if (a == 0) continue; uint* d = (uint*)(bits + r * (long)bst) + m0, q = d + (m1 - m0); if (a >= 255) { uint c = P(v); while (d < q) *d++ = c; } else { ulong ia = 256UL - (a + (a >> 7)); while (d < q) { *d = P(v + (((X(*d) * ia) >> 8) & M)); d++; } } }
		}
		finally { b.UnlockBits(bd); }
	}
	private static void SliceOld(Graphics g, Bitmap b, float x, float y, float w, float h, float cap, float al)
	{
		float s1 = cap * b.Width / (cap * 2f + 4f), k = Math.Min(cap, w / 2f); Part(g, b, new RectangleF(x, y, k, h), new RectangleF(0, 0, s1, b.Height), al); if (w > k * 2f) Part(g, b, new RectangleF(x + k, y, w - k * 2f, h), new RectangleF(b.Width / 2 - 1, 0, 2, b.Height), al); Part(g, b, new RectangleF(x + w - k, y, k, h), new RectangleF(b.Width - s1, 0, s1, b.Height), al);
	}
	private static readonly ImageAttributes[] ias = new ImageAttributes[33];
	private static ImageAttributes IA(float a)
	{
		int i = (int)Math.Round(Math.Max(0f, Math.Min(1f, a)) * 32f); ImageAttributes x = ias[i];
		if (x == null) { x = new ImageAttributes(); ColorMatrix cm = new ColorMatrix(); cm.Matrix33 = i / 32f; x.SetColorMatrix(cm); ias[i] = x; }
		return x;
	}
	// 예전 방식(GDI+) — 직접 그릴 수 없을 때(캐시 그림을 만들 때·메뉴 등)
	private static void Old(Graphics g, Image im, RectangleF d, RectangleF s, float al)
	{
		InterpolationMode i0 = g.InterpolationMode; PixelOffsetMode p0 = g.PixelOffsetMode; g.InterpolationMode = InterpolationMode.HighQualityBilinear; g.PixelOffsetMode = PixelOffsetMode.Half;
		if (al >= 0.985f) g.DrawImage(im, d, s, GraphicsUnit.Pixel);
		else g.DrawImage(im, new PointF[] { new PointF(d.X, d.Y), new PointF(d.Right, d.Y), new PointF(d.X, d.Bottom) }, s, GraphicsUnit.Pixel, IA(al));
		g.InterpolationMode = i0; g.PixelOffsetMode = p0;
	}

	// ── 배경 ── 화면 크기에 꼭 맞춘 그림을 한 번만 만들어 두고 그대로 복사해요
	private sealed class Ex { public object K; public int W, H; public RectangleF S; public bool F; public Bitmap B; public int Use; }
	private static readonly List<Ex> exs = new List<Ex>(); private static int tick;
	public static void ClearBg() { foreach (Ex e in exs) if (e.B != null) e.B.Dispose(); exs.Clear(); }
	// 코드로 만들어 쓰는 배경: make 는 화면 크기가 바뀔 때만 불려요
	public static bool BgMake(Graphics g, string key, Func<Bitmap> make, RectangleF d) { return Bg(g, key, delegate { try { return make(); } catch (Exception ex) { Program.LogErr(ex); return null; } }, d, RectangleF.Empty, false); }
	private static Bitmap Exact(object key, Func<Image> src, RectangleF s, int w, int h, bool flip)
	{
		tick++; foreach (Ex e in exs) if (e.W == w && e.H == h && e.F == flip && e.S == s && Equals(e.K, key)) { e.Use = tick; return e.B; }
		Image im = src(); if (im == null) return null;
		RectangleF q = s.Width <= 0f ? new RectangleF(0, 0, im.Width, im.Height) : new RectangleF(s.X * im.Width, s.Y * im.Height, s.Width * im.Width, s.Height * im.Height);
		Bitmap b = new Bitmap(w, h, PixelFormat.Format32bppPArgb);
		using (Graphics g = Graphics.FromImage(b)) using (ImageAttributes ia = new ImageAttributes())
		{
			ia.SetWrapMode(WrapMode.TileFlipXY); g.CompositingMode = CompositingMode.SourceCopy; g.InterpolationMode = InterpolationMode.HighQualityBicubic; g.PixelOffsetMode = PixelOffsetMode.HighQuality;
			if (flip) { g.TranslateTransform(w, 0f); g.ScaleTransform(-1f, 1f); }
			g.DrawImage(im, new Rectangle(0, 0, w, h), q.X, q.Y, q.Width, q.Height, GraphicsUnit.Pixel, ia);
		}
		if (key is string) im.Dispose();   // 이름으로 불러온 큰 원본은 바로 치워요
		while (exs.Count >= 4) { int o = 0; for (int i = 1; i < exs.Count; i++) if (exs[i].Use < exs[o].Use) o = i; exs[o].B.Dispose(); exs.RemoveAt(o); }   // 메모리를 아끼려고 최근 4장만
		exs.Add(new Ex { K = key, W = w, H = h, S = s, F = flip, B = b, Use = tick }); return b;
	}
	// name 배경 그림을 d(논리 좌표) 자리에 꽉 채워요. part = 그림에서 쓸 부분(0~1 비율, 비우면 전체). 그림이 없으면 false
	public static bool Bg(Graphics g, string name, RectangleF d, RectangleF part, bool flip) { return Bg(g, name, delegate { return Spr.Load(name); }, d, part, flip); }
	public static bool Bg(Graphics g, Bitmap im, RectangleF d) { return Bg(g, im, delegate { return im; }, d, RectangleF.Empty, false); }
	private static bool Bg(Graphics g, object key, Func<Image> src, RectangleF d, RectangleF part, bool flip)
	{
		float[] e = T(g); if (Math.Abs(e[1]) > 1e-4f || Math.Abs(e[2]) > 1e-4f || e[0] <= 0f || e[3] <= 0f) return false;
		int w = Math.Max(1, (int)Math.Round(d.Width * e[0])), h = Math.Max(1, (int)Math.Round(d.Height * e[3])), x = (int)Math.Round(d.X * e[0] + e[4]), y = (int)Math.Round(d.Y * e[3] + e[5]);
		Bitmap b = Exact(key, src, part, w, h, flip); if (b == null) return false;
		int kx0, ky0, kx1, ky1; int clip = On(g) ? Clipped(g, e, out kx0, out ky0, out kx1, out ky1) : 2;
		if (clip == 0)
		{
			// 화면이 흔들릴 때 가장자리가 비지 않게: 원래 자리에 한 번 깔고 그 위에 옮겨 그려요
			if (x != 0 && x > -40 && x < 40 && w >= bw - 1 || y != 0 && y > -40 && y < 40 && h >= bh - 1 && w >= bw - 1) Copy(b, 0, 0);
			Copy(b, x, y); return true;
		}
		GraphicsState st = g.Save(); g.ResetTransform(); g.InterpolationMode = InterpolationMode.NearestNeighbor; g.PixelOffsetMode = PixelOffsetMode.Half; g.CompositingMode = CompositingMode.SourceCopy;
		g.DrawImage(b, new Rectangle(x, y, w, h), 0, 0, w, h, GraphicsUnit.Pixel); g.Restore(st); return true;
	}
	// 이미 화면 크기로 만들어 둔 배경(b)을 (x,y 논리 좌표) 자리에 그대로 복사. 못 하면 false
	public static bool CopyBg(Graphics g, Bitmap b, float x, float y)
	{
		if (!On(g)) return false; float[] e = T(g); if (Math.Abs(e[1]) > 1e-4f || Math.Abs(e[2]) > 1e-4f) return false; int X0 = (int)Math.Round(x * e[0] + e[4]), Y0 = (int)Math.Round(y * e[3] + e[5]);
		if ((X0 != 0 || Y0 != 0) && Math.Abs(X0) < 40 && Math.Abs(Y0) < 40) Copy(b, 0, 0); Copy(b, X0, Y0); return true;
	}
	private static void Copy(Bitmap b, int x, int y)
	{
		int w = b.Width, h = b.Height, x0 = Math.Max(0, x), y0 = Math.Max(0, y), x1 = Math.Min(bw, x + w), y1 = Math.Min(bh, y + h); if (x1 <= x0 || y1 <= y0) return;
		BitmapData bd = b.LockBits(new Rectangle(0, 0, w, h), ImageLockMode.ReadOnly, PixelFormat.Format32bppPArgb);
		try { long n = (x1 - x0) * 4L; byte* s = (byte*)bd.Scan0 + (y0 - y) * (long)bd.Stride + (x0 - x) * 4L, d = bits + y0 * (long)bst + x0 * 4L; for (int r = y0; r < y1; r++, s += bd.Stride, d += bst) Buffer.MemoryCopy(s, d, n, n); }
		finally { b.UnlockBits(bd); }
	}

	// ── 위아래 그라데이션 ── 미리 만들어 둘 필요 없이 바로 채워요 (색이 자주 바뀌는 배경용)
	public static void GradV(Graphics g, Color a, Color b, float x, float y, float w, float h)
	{
		if (On(g))
		{
			float[] e = T(g);
			if (Math.Abs(e[1]) < 1e-4f && Math.Abs(e[2]) < 1e-4f && e[0] > 0f && e[3] > 0f)
			{
				float fy0 = y * e[3] + e[5], fh = Math.Max(1f, h * e[3]); int x0 = Math.Max(0, (int)Math.Round(x * e[0] + e[4])), x1 = Math.Min(bw, (int)Math.Round((x + w) * e[0] + e[4])), y0 = Math.Max(0, (int)Math.Round(fy0)), y1 = Math.Min(bh, (int)Math.Round(fy0 + fh));
				if (a.A < 255 || b.A < 255)   // 비치는 그라데이션 (땅 그늘·이음새 가리기)
				{
					for (int r = y0; r < y1; r++)
					{
						float k = Math.Max(0f, Math.Min(1f, (r + 0.5f - fy0) / fh)), A = (a.A + (b.A - a.A) * k) / 255f; uint ia = (uint)((1f - A) * 256f + 0.5f), R = (uint)((a.R + (b.R - a.R) * k) * A + 0.5f), G = (uint)((a.G + (b.G - a.G) * k) * A + 0.5f), B = (uint)((a.B + (b.B - a.B) * k) * A + 0.5f), add = R << 16 | G << 8 | B; if (ia >= 256) continue; uint* d = (uint*)(bits + r * (long)bst) + x0, q = d + (x1 - x0);
						while (d < q) { uint v = *d; *d++ = 0xFF000000u | ((((v & 0xFF00FFu) * ia >> 8) & 0xFF00FFu) + (((v & 0x00FF00u) * ia >> 8) & 0x00FF00u) + add); }
					}
					return;
				}
				for (int r = y0; r < y1; r++)
				{
					float k = Math.Max(0f, Math.Min(1f, (r + 0.5f - fy0) / fh)); float R = a.R + (b.R - a.R) * k, G = a.G + (b.G - a.G) * k, B = a.B + (b.B - a.B) * k; uint* d = (uint*)(bits + r * (long)bst) + x0, q = d + (x1 - x0);
					uint c0 = 0xFF000000u | ((uint)(R + 0.25f) << 16) | ((uint)(G + 0.25f) << 8) | (uint)(B + 0.25f), c1 = 0xFF000000u | ((uint)Math.Min(255f, R + 0.75f) << 16) | ((uint)Math.Min(255f, G + 0.75f) << 8) | (uint)Math.Min(255f, B + 0.75f);
					if (((r ^ x0) & 1) != 0) { uint t = c0; c0 = c1; c1 = t; } while (d + 1 < q) { *d++ = c0; *d++ = c1; } if (d < q) *d = c0;   // 두 색을 바둑판처럼 섞어서 띠가 져 보이지 않게
				}
				return;
			}
		}
		using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(x, y - 1f, w, h + 2f), a, b, 90f)) g.FillRectangle(lb, x, y, w, h);
	}

	// 사다리꼴 띠: 위(y0)와 아래(y1)의 왼쪽·오른쪽 끝을 이어 한 줄씩 옅게 덧칠해요 (달리는 길 옆 잔디 무늬)
	public static void Trap(Graphics g, Color c, float y0, float y1, float l0, float r0, float l1, float r1)
	{
		if (c.A == 0 || y1 - y0 < 0.01f) return; if (!On(g)) { using (SolidBrush b = new SolidBrush(c)) g.FillPolygon(b, new[] { new PointF(l0, y0), new PointF(r0, y0), new PointF(r1, y1), new PointF(l1, y1) }); return; }
		float[] e = T(g); float a0 = y0 * e[3] + e[5], a1 = y1 * e[3] + e[5]; int ya = Math.Max(0, (int)Math.Round(a0)), yb = Math.Min(bh, (int)Math.Round(a1)); uint A = c.A, ia = 256 - (A + (A >> 7)), add = (uint)(c.R * A / 255) << 16 | (uint)(c.G * A / 255) << 8 | (uint)(c.B * A / 255);
		for (int r = ya; r < yb; r++) { float k = (r + 0.5f - a0) / (a1 - a0); int xa = Math.Max(0, (int)Math.Round((l0 + (l1 - l0) * k) * e[0] + e[4])), xb = Math.Min(bw, (int)Math.Round((r0 + (r1 - r0) * k) * e[0] + e[4])); uint* d = (uint*)(bits + r * (long)bst) + xa, q = d + Math.Max(0, xb - xa); while (d < q) { uint v = *d; *d++ = 0xFF000000u | ((((v & 0xFF00FFu) * ia >> 8) & 0xFF00FFu) + (((v & 0x00FF00u) * ia >> 8) & 0x00FF00u) + add); } }
	}

	// ── 늘리기 ── 작은 화면(src)을 큰 화면(dst)에 부드럽게 채워요. 윈도우의 '곱게 늘리기'(StretchBlt HALFTONE)보다 몇 배 빨라요
	private static int[] upI; private static uint[] upW, upR; private static int upS, upD;
	public static void Upscale(IntPtr src, int sw, int sh, IntPtr dst, int dw, int dh)
	{
		if (upI == null || upS != sw || upD != dw) { upS = sw; upD = dw; upI = new int[dw]; upW = new uint[dw]; for (int x = 0; x < dw; x++) { long f = Math.Max(0L, (2L * x + 1) * sw * 128 / dw - 128); int k = (int)(f >> 8); if (k >= sw - 1) { k = sw - 1; f = 0; } upI[x] = k; upW[x] = (uint)(f & 255); } } if (upR == null || upR.Length < sw + 1) upR = new uint[sw + 1];
		fixed (int* xi = upI) fixed (uint* xw = upW) fixed (uint* row = upR)
			for (int y = 0; y < dh; y++)
			{
				long fy = Math.Max(0L, (2L * y + 1) * sh * 128 / dh - 128); int y0 = (int)(fy >> 8); uint wy = (uint)(fy & 255), iy = 256 - wy; if (y0 >= sh - 1) { y0 = sh - 1; wy = 0; } uint* a = (uint*)src + (long)y0 * sw, b = a + sw, d = (uint*)dst + (long)y * dw;
				if (wy == 0) for (int x = 0; x < sw; x++) row[x] = a[x]; else for (int x = 0; x < sw; x++) { uint p = a[x], q = b[x]; row[x] = p == q ? p : (((p & 0xFF00FFu) * iy + (q & 0xFF00FFu) * wy) >> 8 & 0xFF00FFu) | (((p & 0xFF00u) * iy + (q & 0xFF00u) * wy) >> 8 & 0xFF00u); }
				row[sw] = row[sw - 1]; for (int x = 0; x < dw; x++) { uint* r = row + xi[x]; uint p = r[0], q = r[1], w = xw[x]; d[x] = p == q ? p | 0xFF000000u : 0xFF000000u | (((p & 0xFF00FFu) * (256 - w) + (q & 0xFF00FFu) * w) >> 8 & 0xFF00FFu) | (((p & 0xFF00u) * (256 - w) + (q & 0xFF00u) * w) >> 8 & 0xFF00u); }
			}
	}

	// ── 돋보기(저격총 조준경) ── 지금까지 그려진 화면을 (cx,cy) 중심으로 zoom 배 키워서 반지름 r 동그라미 안에 그려요. 장면을 두 번 그리지 않아서 가벼워요
	private static uint[] lensBuf;
	public static bool Lens(Graphics g, float cx, float cy, float r, float zoom)
	{
		if (!On(g)) return false; float[] e = T(g); if (Math.Abs(e[1]) > 1e-4f || Math.Abs(e[2]) > 1e-4f || e[0] <= 0f) return false;
		float X = cx * e[0] + e[4], Y = cy * e[3] + e[5], R = r * e[0], sr = R / zoom + 2f; int x0 = Math.Max(0, (int)(X - R)), y0 = Math.Max(0, (int)(Y - R)), x1 = Math.Min(bw, (int)(X + R) + 2), y1 = Math.Min(bh, (int)(Y + R) + 2);
		int sx0 = Math.Max(0, Math.Min(bw - 1, (int)(X - sr))), sy0 = Math.Max(0, Math.Min(bh - 1, (int)(Y - sr))), sx1 = Math.Max(sx0 + 1, Math.Min(bw, (int)(X + sr) + 2)), sy1 = Math.Max(sy0 + 1, Math.Min(bh, (int)(Y + sr) + 2)), sw = sx1 - sx0, sh = sy1 - sy0;
		if (x0 >= x1 || y0 >= y1) return true; if (lensBuf == null || lensBuf.Length < sw * sh) lensBuf = new uint[sw * sh]; for (int y = 0; y < sh; y++) { uint* s = (uint*)(bits + (sy0 + y) * (long)bst) + sx0; for (int x = 0; x < sw; x++) lensBuf[y * sw + x] = s[x]; }
		for (int y = y0; y < y1; y++)
		{
			uint* d = (uint*)(bits + y * (long)bst); float dy = y + 0.5f - Y, fy = Math.Max(0f, Math.Min(sh - 1.001f, Y + dy / zoom - 0.5f - sy0)); int iy = (int)fy, iy2 = Math.Min(sh - 1, iy + 1); uint wy = (uint)((fy - iy) * 256f);
			for (int x = x0; x < x1; x++)
			{
				float dx = x + 0.5f - X, q = R - (float)Math.Sqrt(dx * dx + dy * dy); if (q <= -0.5f) continue; float fx = Math.Max(0f, Math.Min(sw - 1.001f, X + dx / zoom - 0.5f - sx0)); int ix = (int)fx, ix2 = Math.Min(sw - 1, ix + 1); uint wx = (uint)((fx - ix) * 256f);
				ulong a = X2(lensBuf[iy * sw + ix], lensBuf[iy * sw + ix2], wx), b = X2(lensBuf[iy2 * sw + ix], lensBuf[iy2 * sw + ix2], wx), v = ((a * (256 - wy) + b * wy) >> 8) & M;
				if (q < 0.5f) { uint k = (uint)((q + 0.5f) * 256f); v = ((v * k + X_(d[x]) * (256 - k)) >> 8) & M; } d[x] = P(v) | 0xFF000000u;
			}
		}
		return true;
	}
	private static ulong X_(uint p) { return X(p); }
	private static ulong X2(uint p, uint q, uint w) { return ((X(p) * (256 - w) + X(q) * w) >> 8) & M; }

	// ── 작은 사각형(볼록한 네 점) ── 시청 철거처럼 한 장면에 수천 개를 칠할 때, GDI+ 를 거치지 않고 그림 메모리에 바로 칠해요
	public static void Quad(IntPtr mem, int w, int h, float sc, PointF[] p, Color col)
	{
		float ax = p[0].X * sc, ay = p[0].Y * sc, bx = p[1].X * sc, by = p[1].Y * sc, cx = p[2].X * sc, cy = p[2].Y * sc, dx = p[3].X * sc, dy = p[3].Y * sc;
		float mn = ay < by ? ay : by, mx = ay > by ? ay : by; if (cy < mn) mn = cy; if (cy > mx) mx = cy; if (dy < mn) mn = dy; if (dy > mx) mx = dy;
		int y0 = Up(mn), y1 = Up(mx); if (y0 < 0) y0 = 0; if (y1 > h) y1 = h; if (y0 >= y1) return; uint c = 0xFF000000u | ((uint)col.R << 16) | ((uint)col.G << 8) | col.B; uint* row = (uint*)mem + (long)y0 * w;
		for (int y = y0; y < y1; y++, row += w)
		{
			float l = 1e9f, r = -1e9f, x;
			if ((ay <= y) != (by <= y)) { x = ax + (y - ay) * (bx - ax) / (by - ay); if (x < l) l = x; if (x > r) r = x; }
			if ((by <= y) != (cy <= y)) { x = bx + (y - by) * (cx - bx) / (cy - by); if (x < l) l = x; if (x > r) r = x; }
			if ((cy <= y) != (dy <= y)) { x = cx + (y - cy) * (dx - cx) / (dy - cy); if (x < l) l = x; if (x > r) r = x; }
			if ((dy <= y) != (ay <= y)) { x = dx + (y - dy) * (ax - dx) / (ay - dy); if (x < l) l = x; if (x > r) r = x; }
			if (l > r) continue; int a = Up(l), e = Up(r); if (a < 0) a = 0; if (e > w) e = w; for (uint* d = row + a, q = row + e; d < q;) *d++ = c;
		}
	}
	private static int Up(float v) { int i = (int)v; return v > i ? i + 1 : i; }

	// ── 반투명 색으로 넓은 곳 덮기 ──
	public static void Fill(Graphics g, Color c, float x, float y, float w, float h)
	{
		if (c.A == 0 || w <= 0f || h <= 0f) return;
		if (On(g))
		{
			float[] e = T(g); int cx0, cy0, cx1, cy1;
			if (Math.Abs(e[1]) < 1e-4f && Math.Abs(e[2]) < 1e-4f && e[0] > 0f && e[3] > 0f && Clipped(g, e, out cx0, out cy0, out cx1, out cy1) != 2)
			{
				float fx0 = x * e[0] + e[4], fy0 = y * e[3] + e[5], fx1 = (x + w) * e[0] + e[4], fy1 = (y + h) * e[3] + e[5]; int x0 = Math.Max(cx0, (int)Math.Round(fx0)), y0 = Math.Max(cy0, (int)Math.Round(fy0)), x1 = Math.Min(cx1, (int)Math.Round(fx1)), y1 = Math.Min(cy1, (int)Math.Round(fy1));
				uint a = c.A, s = (a << 24) | (((uint)c.R * a + 127) / 255 << 16) | (((uint)c.G * a + 127) / 255 << 8) | (((uint)c.B * a + 127) / 255); uint ia = 256 - (a + (a >> 7)); ulong S = X(s);
				for (int r = y0; r < y1; r++) { uint* d = (uint*)(bits + r * (long)bst) + x0, q = d + (x1 - x0); if (a == 255) while (d < q) *d++ = s; else while (d < q) { ulong v = S + (((X(*d) * ia) >> 8) & M); *d++ = P(v); } }
				return;
			}
		}
		using (SolidBrush b = new SolidBrush(c)) g.FillRectangle(b, x, y, w, h);
	}

	// ── 계산 ──
	private const ulong M = 0x00FF00FF00FF00FFUL;
	private static ulong X(uint p) { return (p & 0xFF00FFu) | ((ulong)((p >> 8) & 0xFF00FFu) << 32); }   // ARGB 네 칸을 16비트씩 벌려서 한꺼번에 계산해요
	private static uint P(ulong v) { return (uint)v | (uint)(v >> 24); }
	// 네모난 잘라 그리기는 이걸로 걸어요: 그림을 붙일 때 잘린 모양을 다시 조사하지 않아도 돼요
	private static float hx0, hy0, hx1, hy1;
	public static void ClipRect(Graphics g, RectangleF r)
	{
		g.SetClip(r); if (!On(g)) return; float[] e = T(g); if (Math.Abs(e[1]) > 1e-5f || Math.Abs(e[2]) > 1e-5f) return;
		hx0 = Math.Max(0f, r.X * e[0] + e[4]); hx1 = Math.Min(bw, r.Right * e[0] + e[4]); hy0 = Math.Max(0f, r.Y * e[3] + e[5]); hy1 = Math.Min(bh, r.Bottom * e[3] + e[5]);
	}
	// 잘라 그리기(SetClip) 상태: 0 = 없음 · 1 = 네모 (범위는 x0~y1) · 2 = 둥근 모양 등
	private static int Clipped(Graphics g, float[] e, out int x0, out int y0, out int x1, out int y1)
	{
		x0 = 0; y0 = 0; x1 = bw; y1 = bh; RectangleF v = g.VisibleClipBounds; float a, b, c, d;
		if (Math.Abs(e[1]) < 1e-5f && Math.Abs(e[2]) < 1e-5f) { a = v.X * e[0] + e[4]; b = v.Right * e[0] + e[4]; c = v.Y * e[3] + e[5]; d = v.Bottom * e[3] + e[5]; }
		else
		{
			float[] q = { v.X, v.Y, v.Right, v.Y, v.X, v.Bottom, v.Right, v.Bottom }; a = c = 1e9f; b = d = -1e9f;
			for (int i = 0; i < 8; i += 2) { float px = q[i] * e[0] + q[i + 1] * e[2] + e[4], py = q[i] * e[1] + q[i + 1] * e[3] + e[5]; a = Math.Min(a, px); b = Math.Max(b, px); c = Math.Min(c, py); d = Math.Max(d, py); }
		}
		if (a > b) { float t = a; a = b; b = t; } if (c > d) { float t = c; c = d; d = t; }
		if (!(a > 0.75f || c > 0.75f || b < bw - 0.75f || d < bh - 0.75f)) return 0;
		if (Math.Abs(a - hx0) < 1.01f && Math.Abs(b - hx1) < 1.01f && Math.Abs(c - hy0) < 1.01f && Math.Abs(d - hy1) < 1.01f) { x0 = Math.Max(0, (int)Math.Round(a)); x1 = Math.Min(bw, (int)Math.Round(b)); y0 = Math.Max(0, (int)Math.Round(c)); y1 = Math.Min(bh, (int)Math.Round(d)); return 1; }
		return 2;
	}
	private static readonly Dictionary<Image, Bitmap> conv = new Dictionary<Image, Bitmap>();
	internal static void ClearConv() { foreach (Bitmap b in conv.Values) b.Dispose(); conv.Clear(); }
	// 바로 읽을 수 있는 형식(PArgb)이 아니면 한 번만 바꿔 둬요
	private static Bitmap Readable(Bitmap b)
	{
		if (b.PixelFormat == PixelFormat.Format32bppPArgb) return b; Bitmap o; if (conv.TryGetValue(b, out o)) return o;
		if (conv.Count > 60) ClearConv(); int w = b.Width, h = b.Height; o = new Bitmap(w, h, PixelFormat.Format32bppPArgb);
		using (Graphics g = Graphics.FromImage(o)) { g.CompositingMode = CompositingMode.SourceCopy; g.InterpolationMode = InterpolationMode.NearestNeighbor; g.PixelOffsetMode = PixelOffsetMode.Half; g.DrawImage(b, new Rectangle(0, 0, w, h), 0, 0, w, h, GraphicsUnit.Pixel); }
		conv[b] = o; return o;
	}
	// 그림의 s 부분을, 왼쪽 위 A(ax,ay) 에서 가로로 U, 세로로 V 만큼 뻗은 평행사변형에 그려요 (모두 논리 좌표). 그렸으면 true
	private static bool Core(Graphics g, Bitmap b, RectangleF s, float ax, float ay, float ux, float uy, float vx, float vy, float al)
	{
		if (b == null) return false; int A = Math.Max(0, Math.Min(256, (int)Math.Round(al * 256f))); if (A == 0) return true;
		float[] e = T(g); double Ax = ax * (double)e[0] + ay * (double)e[2] + e[4], Ay = ax * (double)e[1] + ay * (double)e[3] + e[5], Ux = ux * (double)e[0] + uy * (double)e[2], Uy = ux * (double)e[1] + uy * (double)e[3], Vx = vx * (double)e[0] + vy * (double)e[2], Vy = vx * (double)e[1] + vy * (double)e[3];
		double mnx = Ax + Math.Min(0, Ux) + Math.Min(0, Vx), mxx = Ax + Math.Max(0, Ux) + Math.Max(0, Vx), mny = Ay + Math.Min(0, Uy) + Math.Min(0, Vy), mxy = Ay + Math.Max(0, Uy) + Math.Max(0, Vy);
		if (!(mxx > 0 && mxy > 0 && mnx < bw && mny < bh)) return true;   // 화면 밖 (NaN 도 여기서 걸러요)
		int cx0, cy0, cx1, cy1; RectangleF[] many = null;
		if (Clipped(g, e, out cx0, out cy0, out cx1, out cy1) == 2) { using (Region r = g.Clip) using (Matrix m = g.Transform) many = r.GetRegionScans(m); if (many.Length == 0) return true; if (many.Length > 900) return false; }
		try { b = Readable(b); } catch { return false; }
		int w, h; BitmapData bd;
		try { w = b.Width; h = b.Height; bd = b.LockBits(new Rectangle(0, 0, w, h), ImageLockMode.ReadOnly, PixelFormat.Format32bppPArgb); } catch { return false; }
		try
		{
			uint* sp = (uint*)bd.Scan0; int st = bd.Stride / 4;
			if (many == null) Rast(sp, st, w, h, s, Ax, Ay, Ux, Uy, Vx, Vy, A, cx0, cy0, cx1, cy1);
			else foreach (RectangleF q in many)
				{
					int x0 = Math.Max(0, (int)Math.Round(q.X)), y0 = Math.Max(0, (int)Math.Round(q.Y)), x1 = Math.Min(bw, (int)Math.Round(q.Right)), y1 = Math.Min(bh, (int)Math.Round(q.Bottom)); if (x1 <= x0 || y1 <= y0 || x0 >= mxx || x1 <= mnx || y0 >= mxy || y1 <= mny) continue;
					Rast(sp, st, w, h, s, Ax, Ay, Ux, Uy, Vx, Vy, A, x0, y0, x1, y1);
				}
		}
		finally { b.UnlockBits(bd); }
		return true;
	}
	private static int[] xi = new int[2048], xf = new int[2048];
	private static void Rast(uint* sp, int st, int w, int h, RectangleF s, double Ax, double Ay, double Ux, double Uy, double Vx, double Vy, int al, int cx0, int cy0, int cx1, int cy1)
	{
		// 그림에서 쓸 수 있는 칸 범위
		int lx = Math.Max(0, (int)Math.Floor(s.X + 0.001f)), hx = Math.Min(w, (int)Math.Ceiling(s.Right - 0.001f)) - 1, ly = Math.Max(0, (int)Math.Floor(s.Y + 0.001f)), hy = Math.Min(h, (int)Math.Ceiling(s.Bottom - 0.001f)) - 1; if (hx < lx || hy < ly) return;
		if (Math.Abs(Uy) < 0.01 && Math.Abs(Vx) < 0.01)
		{
			if (Math.Abs(Ux) < 0.01 || Math.Abs(Vy) < 0.01) return;
			// 돌리지 않은 그림: 가로 칸 계산을 한 번만 해 두고 줄마다 재사용해요
			int x0 = Math.Max(cx0, (int)Math.Ceiling(Math.Min(Ax, Ax + Ux) - 0.5)), x1 = Math.Min(cx1, (int)Math.Ceiling(Math.Max(Ax, Ax + Ux) - 0.5)), y0 = Math.Max(cy0, (int)Math.Ceiling(Math.Min(Ay, Ay + Vy) - 0.5)), y1 = Math.Min(cy1, (int)Math.Ceiling(Math.Max(Ay, Ay + Vy) - 0.5)); int n = x1 - x0; if (n <= 0 || y1 <= y0) return;
			double du = s.Width / Ux, dv = s.Height / Vy, u0 = s.X + (x0 + 0.5 - Ax) * du - 0.5, v0 = s.Y + (y0 + 0.5 - Ay) * dv - 0.5;
			// 크기가 그대로면(1:1) 계산 없이 붙여요
			if (Math.Abs(du - 1.0) < 0.0008 && Math.Abs(dv - 1.0) < 0.0008 && Math.Abs(u0 - Math.Round(u0)) < 0.03 && Math.Abs(v0 - Math.Round(v0)) < 0.03)
			{
				int sx = (int)Math.Round(u0), sy = (int)Math.Round(v0); if (sx < lx) { x0 += lx - sx; sx = lx; } if (sy < ly) { y0 += ly - sy; sy = ly; } x1 = Math.Min(x1, x0 + (hx - sx + 1)); y1 = Math.Min(y1, y0 + (hy - sy + 1));
				Same(sp + sy * (long)st + sx, st, x0, y0, x1, y1, al); return;
			}
			if (xi.Length < n) { xi = new int[n + 256]; xf = new int[n + 256]; }
			fixed (int* XI = xi, XF = xf)
			{
				for (int i = 0; i < n; i++) { double q = u0 + du * i; int a = (int)Math.Floor(q), f = (int)((q - a) * 256.0); if (a < lx) { a = lx; f = 0; } else if (a >= hx) { a = hx; f = 0; } XI[i] = a; XF[i] = f; }
				for (int y = y0; y < y1; y++)
				{
					double q = v0 + dv * (y - y0); int a = (int)Math.Floor(q), fy = (int)((q - a) * 256.0); if (a < ly) { a = ly; fy = 0; } else if (a >= hy) { a = hy; fy = 0; }
					uint* r0 = sp + a * (long)st, r1 = fy > 0 ? r0 + st : r0, d = (uint*)(bits + y * (long)bst) + x0; ulong gy = (ulong)fy, hyw = 256UL - gy;
					for (int i = 0; i < n; i++, d++)
					{
						int k = XI[i], f = XF[i], k1 = f > 0 ? k + 1 : k; uint c00 = r0[k], c01 = r0[k1], c10 = r1[k], c11 = r1[k1]; if ((c00 | c01 | c10 | c11) == 0) continue;
						ulong wx = (ulong)f, ww = 256UL - wx, t0 = ((X(c00) * ww + X(c01) * wx) >> 8) & M, t1 = ((X(c10) * ww + X(c11) * wx) >> 8) & M, v = ((t0 * hyw + t1 * gy) >> 8) & M; if (al < 256) v = ((v * (ulong)al) >> 8) & M;
						uint sa = (uint)(v >> 48); if (sa >= 255) *d = P(v); else if (sa != 0) *d = P(v + (((X(*d) * (256UL - (sa + (sa >> 7)))) >> 8) & M));
					}
				}
			}
			return;
		}
		// 돌린 그림: 화면 점마다 그림 위의 자리를 거꾸로 찾아서 그려요 (가장자리는 부드럽게)
		double det = Ux * Vy - Vx * Uy; if (Math.Abs(det) < 0.01) return;
		double mny = Ay + Math.Min(0, Uy) + Math.Min(0, Vy), mxy = Ay + Math.Max(0, Uy) + Math.Max(0, Vy); int ry0 = Math.Max(cy0, (int)Math.Floor(mny - 1)), ry1 = Math.Min(cy1, (int)Math.Ceiling(mxy + 1));
		double sux = Vy / det * s.Width, suy = -Vx / det * s.Width, svx = -Uy / det * s.Height, svy = Ux / det * s.Height;
		double lo_u = lx - 1 + 0.004, hi_u = hx + 1 - 0.004, lo_v = ly - 1 + 0.004, hi_v = hy + 1 - 0.004; int du16 = (int)Math.Round(sux * 65536.0), dv16 = (int)Math.Round(svx * 65536.0);
		for (int y = ry0; y < ry1; y++)
		{
			double bx = 0.5 - Ax, by = y + 0.5 - Ay, u = s.X + bx * sux + by * suy - 0.5, v = s.Y + bx * svx + by * svy - 0.5, t0 = cx0, t1 = cx1;   // x = 0 일 때의 (u,v) 와, 그림 안에 들어오는 x 구간
			if (!Span(u, sux, lo_u, hi_u, ref t0, ref t1) || !Span(v, svx, lo_v, hi_v, ref t0, ref t1)) continue; int x0 = Math.Max(cx0, (int)Math.Ceiling(t0)), x1 = Math.Min(cx1, (int)Math.Floor(t1) + 1); if (x1 <= x0) continue;
			int U = (int)Math.Round((u + sux * x0) * 65536.0), V = (int)Math.Round((v + svx * x0) * 65536.0); uint* d = (uint*)(bits + y * (long)bst) + x0;
			for (int x = x0; x < x1; x++, d++, U += du16, V += dv16)
			{
				int px = U >> 16, py = V >> 16; uint c00, c01, c10, c11;
				if (px >= lx && px < hx && py >= ly && py < hy) { uint* q = sp + py * (long)st + px; c00 = q[0]; c01 = q[1]; q += st; c10 = q[0]; c11 = q[1]; }
				else
				{
					if (px < lx - 1 || px > hx || py < ly - 1 || py > hy) continue; bool xa = px >= lx, xb = px < hx, ya = py >= ly, yb = py < hy; uint* q = sp + py * (long)st + px;
					c00 = xa && ya ? q[0] : 0u; c01 = xb && ya ? q[1] : 0u; c10 = xa && yb ? q[st] : 0u; c11 = xb && yb ? q[st + 1] : 0u;
				}
				if ((c00 | c01 | c10 | c11) == 0) continue;
				ulong wx = (ulong)((U >> 8) & 255), ww = 256UL - wx, wy = (ulong)((V >> 8) & 255), wz = 256UL - wy, a0 = ((X(c00) * ww + X(c01) * wx) >> 8) & M, a1 = ((X(c10) * ww + X(c11) * wx) >> 8) & M, r = ((a0 * wz + a1 * wy) >> 8) & M; if (al < 256) r = ((r * (ulong)al) >> 8) & M;
				uint sa = (uint)(r >> 48); if (sa >= 255) *d = P(r); else if (sa != 0) *d = P(r + (((X(*d) * (256UL - (sa + (sa >> 7)))) >> 8) & M));
			}
		}
	}
	// lo ≤ a + b·x ≤ hi 를 만족하는 x 구간으로 좁혀요
	private static bool Span(double a, double b, double lo, double hi, ref double t0, ref double t1)
	{
		if (Math.Abs(b) < 1e-9) return a >= lo && a <= hi; double p = (lo - a) / b, q = (hi - a) / b; if (p > q) { double t = p; p = q; q = t; } if (p > t0) t0 = p; if (q < t1) t1 = q; return t0 <= t1;
	}
	private static void Same(uint* s, int st, int x0, int y0, int x1, int y1, int al)
	{
		int n = x1 - x0; if (n <= 0) return;
		for (int y = y0; y < y1; y++, s += st)
		{
			uint* p = s, q = s + n, d = (uint*)(bits + y * (long)bst) + x0;
			if (al >= 256) { for (; p < q; p++, d++) { uint c = *p, a = c >> 24; if (a == 255) *d = c; else if (a != 0) *d = P(X(c) + (((X(*d) * (256UL - (a + (a >> 7)))) >> 8) & M)); } }
			else for (; p < q; p++, d++) { uint c = *p; if (c == 0) continue; ulong v = ((X(c) * (ulong)al) >> 8) & M; uint a = (uint)(v >> 48); if (a != 0) *d = P(v + (((X(*d) * (256UL - (a + (a >> 7)))) >> 8) & M)); }
		}
	}
	// 글씨처럼 이미 화면 크기로 그려 둔 그림을 화면 픽셀 (x,y) 에 그대로 붙여요 (e = g 의 변환). 못 그리면 false
	public static bool Stamp(Graphics g, float[] e, Bitmap b, int x, int y, int alpha255)
	{
		if (!On(g)) return false; int c0, c1, c2, c3; RectangleF[] many = null; int w = b.Width, h = b.Height; if (x >= bw || y >= bh || x + w <= 0 || y + h <= 0) return true;
		if (Clipped(g, e, out c0, out c1, out c2, out c3) == 2) { using (Region r = g.Clip) using (Matrix m = g.Transform) many = r.GetRegionScans(m); if (many.Length > 900) return false; }
		BitmapData bd; try { bd = b.LockBits(new Rectangle(0, 0, w, h), ImageLockMode.ReadOnly, PixelFormat.Format32bppPArgb); } catch { return false; }
		try
		{
			int al = alpha255 >= 254 ? 256 : alpha255 + (alpha255 >> 7), n = many == null ? 1 : many.Length;
			for (int i = 0; i < n; i++)
			{
				int x0 = Math.Max(c0, x), y0 = Math.Max(c1, y), x1 = Math.Min(c2, x + w), y1 = Math.Min(c3, y + h);
				if (many != null) { RectangleF q = many[i]; x0 = Math.Max(x0, (int)Math.Round(q.X)); y0 = Math.Max(y0, (int)Math.Round(q.Y)); x1 = Math.Min(x1, (int)Math.Round(q.Right)); y1 = Math.Min(y1, (int)Math.Round(q.Bottom)); }
				if (x1 > x0 && y1 > y0) Same((uint*)bd.Scan0 + (y0 - y) * (long)(bd.Stride / 4) + (x0 - x), bd.Stride / 4, x0, y0, x1, y1, al);
			}
		}
		finally { b.UnlockBits(bd); }
		return true;
	}
}
// GDI 를 쓸 수 없는 곳(리눅스 시험 환경 등)에서 게임 화면을 그려 두는 메모리
internal sealed class MemBuf : IDisposable
{
	public readonly int W, H; public readonly Bitmap Bmp; public IntPtr Bits;
	public MemBuf(int w, int h) { W = w; H = h; Bits = System.Runtime.InteropServices.Marshal.AllocHGlobal(w * h * 4); Bmp = new Bitmap(w, h, w * 4, PixelFormat.Format32bppPArgb, Bits); using (Graphics g = Graphics.FromImage(Bmp)) g.Clear(Color.Black); }
	public void Dispose() { try { Bmp.Dispose(); } catch { } if (Bits != IntPtr.Zero) { System.Runtime.InteropServices.Marshal.FreeHGlobal(Bits); Bits = IntPtr.Zero; } }
}
