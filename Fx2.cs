using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Reflection;

// 오락실 반짝이 이펙트 (Kenney Particle Pack · CC0). 작은 알파 스프라이트를 색을 입혀 겹쳐 그려요.
internal sealed class Glints
{
	private static readonly Dictionary<string, Bitmap> spr = new Dictionary<string, Bitmap>();
	private static readonly Dictionary<int, Bitmap> tint = new Dictionary<int, Bitmap>();
	private class P { public float X, Y, Vx, Vy, Age, Life, Size, Rot, Spin; public string K; public Color C; }
	private readonly List<P> ps = new List<P>(); private static readonly Random R = new Random();
	private static Bitmap Load(string n)
	{
		Bitmap b; if (spr.TryGetValue(n, out b)) return b;
		try { using (Stream st = Assembly.GetExecutingAssembly().GetManifestResourceStream("fx." + n + ".png")) { if (st != null) b = new Bitmap(new MemoryStream(ReadAll(st))); } } catch { b = null; }
		spr[n] = b; return b;
	}
	private static byte[] ReadAll(Stream s) { byte[] b = new byte[s.Length]; int o = 0; while (o < b.Length) { int r = s.Read(b, o, b.Length - o); if (r <= 0) break; o += r; } return b; }
	private static Bitmap Tinted(string k, Color c)
	{
		int key = k.GetHashCode() * 31 + (c.ToArgb() & 0xFFFFFF); Bitmap t; if (tint.TryGetValue(key, out t)) return t;
		Bitmap s = Load(k); if (s == null) { tint[key] = null; return null; }
		t = new Bitmap(s.Width, s.Height, PixelFormat.Format32bppPArgb);
		ColorMatrix cm = new ColorMatrix(new float[][] { new float[] { c.R / 255f, 0, 0, 0, 0 }, new float[] { 0, c.G / 255f, 0, 0, 0 }, new float[] { 0, 0, c.B / 255f, 0, 0 }, new float[] { 0, 0, 0, 1, 0 }, new float[] { 0, 0, 0, 0, 1 } });
		using (ImageAttributes ia = new ImageAttributes()) using (Graphics g = Graphics.FromImage(t)) { ia.SetColorMatrix(cm); g.DrawImage(s, new Rectangle(0, 0, s.Width, s.Height), 0, 0, s.Width, s.Height, GraphicsUnit.Pixel, ia); }
		tint[key] = t; return t;
	}
	public void Clear() { ps.Clear(); }
	// 한 곳에서 별/불꽃 알갱이가 사방으로 튀어요
	public void Burst(float x, float y, Color c, int n)
	{
		if (ps.Count > 120) return;
		ps.Add(new P { X = x, Y = y, K = "glow", C = c, Size = 74, Life = 0.35f });
		ps.Add(new P { X = x, Y = y, K = "ring", C = Color.White, Size = 20, Life = 0.4f, Spin = 0 });
		for (int i = 0; i < n; i++)
		{
			double a = R.NextDouble() * 6.283, sp = 70 + R.NextDouble() * 170;
			ps.Add(new P { X = x, Y = y, Vx = (float)(Math.Cos(a) * sp), Vy = (float)(Math.Sin(a) * sp - 50), K = i % 3 == 0 ? "spark" : "star", C = i % 2 == 0 ? c : Color.White, Size = 12 + (float)R.NextDouble() * 16, Life = 0.5f + (float)R.NextDouble() * 0.35f, Rot = (float)(R.NextDouble() * 360), Spin = (float)(R.NextDouble() * 360 - 180) });
		}
	}
	public void Update(float dt)
	{
		for (int i = ps.Count - 1; i >= 0; i--) { P p = ps[i]; p.Age += dt; if (p.Age >= p.Life) { ps.RemoveAt(i); continue; } p.X += p.Vx * dt; p.Y += p.Vy * dt; p.Vy += 260f * dt; p.Vx *= (1f - 2f * dt); p.Rot += p.Spin * dt; }
	}
	public void Draw(Graphics g)
	{
		if (ps.Count == 0) return;
		foreach (P p in ps)
		{
			float u = p.Age / p.Life; float a = 1f - u; a *= a; Bitmap b = Tinted(p.K, p.C); if (b == null) continue;
			float sz = p.K == "ring" ? p.Size + u * 70f : p.K == "glow" ? p.Size * (0.6f + u * 0.8f) : p.Size * (1f - 0.5f * u);
			Px.Spin(g, b, p.X, p.Y, sz, sz, p.Rot, false, a);
		}
	}
}
// 큰 그림을 화면에 쓰는 크기로 한 번만 줄여 두고 재사용 (프레임마다 큰 그림을 줄여 그리면 느려요)
internal static class ImgCache
{
	private sealed class Ent { public Bitmap B; public int Use; }
	private static readonly Dictionary<System.Drawing.Image, Dictionary<int, Ent>> cache = new Dictionary<System.Drawing.Image, Dictionary<int, Ent>>(); private static int tick; private static long bytes; private const long Max = 10L * 1024 * 1024;   // 크기 맞춘 그림은 모두 합쳐 10MB까지만
	// 10MB를 넘으면 가장 오래 안 쓴 것부터 버려요 (멀고 가까운 크기가 계속 생기는 카트 같은 게임에서 메모리가 불어나지 않게)
	private static void Trim()
	{
		List<KeyValuePair<Dictionary<int, Ent>, int>> all = new List<KeyValuePair<Dictionary<int, Ent>, int>>(); foreach (Dictionary<int, Ent> dd in cache.Values) foreach (int k in dd.Keys) all.Add(new KeyValuePair<Dictionary<int, Ent>, int>(dd, k));
		all.Sort((a, b) => a.Key[a.Value].Use.CompareTo(b.Key[b.Value].Use));
		foreach (KeyValuePair<Dictionary<int, Ent>, int> q in all) { if (bytes <= Max * 7 / 10) break; Ent e = q.Key[q.Value]; bytes -= e.B.Width * (long)e.B.Height * 4; e.B.Dispose(); q.Key.Remove(q.Value); }
	}
	public static void Clear() { foreach (Dictionary<int, Ent> dd in cache.Values) { foreach (Ent x in dd.Values) x.B.Dispose(); dd.Clear(); } cache.Clear(); bytes = 0; Px.ClearBg(); Px.ClearConv(); Scene.ClearStrips(); Art.Clear(); Balls.Clear();
		// 게임마다 따로 만들어 둔 그림도 같이 돌려줘요 (안 그러면 다른 게임을 할 때도 메모리에 계속 남아 있어요)
		Vfx.ClearTint(); BatGame.ClearCache(); CoverGame.ClearCache(); SurvivalGame.ClearCache(); SoliGame.ClearCache(); RandomTdGame.ClearCache(); CurlGame.ClearCache(); CityHallGame.ClearCache(); }
	public static float Scale(Graphics g) { try { float[] e; using (Matrix m = g.Transform) e = m.Elements; return (float)Math.Sqrt(e[0] * e[0] + e[1] * e[1]); } catch { return 1f; } }
	// 화면에 pw×ph 픽셀로 그릴 거면 그 크기에 맞춰 줄인 그림을 돌려줘요 (이미 작으면 원본)
	public static System.Drawing.Image Get(System.Drawing.Image src, float pwF, float phF)
	{
		if (src == null) return null; if (Spr.LogOn) Spr.NoteSz(src, Math.Max(pwF, phF * src.Width / Math.Max(1f, src.Height)));
		int pw = 8; while (pw < pwF) pw = pw < 32 ? pw + 6 : (int)(pw * 1.22f) / 4 * 4; int ph = Math.Max(1, (int)Math.Ceiling(phF * pw / Math.Max(1f, pwF)));
		if (pw < 8 || src.Width <= pw * 1.2f) return src;
		Dictionary<int, Ent> d; if (!cache.TryGetValue(src, out d)) { d = new Dictionary<int, Ent>(); cache[src] = d; }
		Ent en; if (d.TryGetValue(pw, out en)) { en.Use = ++tick; return en.B; }
		if (bytes > Max) Trim(); Bitmap b;
		int h2 = Math.Max(1, (int)Math.Round((double)src.Height * pw / src.Width));
		b = new Bitmap(pw, h2, PixelFormat.Format32bppPArgb);
		using (Graphics g = Graphics.FromImage(b)) { g.InterpolationMode = InterpolationMode.HighQualityBicubic; g.PixelOffsetMode = PixelOffsetMode.HighQuality; g.CompositingMode = CompositingMode.SourceCopy; g.DrawImage(src, new Rectangle(0, 0, pw, h2), 0, 0, src.Width, src.Height, GraphicsUnit.Pixel); }
		d[pw] = new Ent { B = b, Use = ++tick }; bytes += pw * (long)h2 * 4; return b;
	}
}
// 스프라이트(그림) 불러오기·그리기: looneybits 야구·농구 팩(CC0)에서 가져온 고해상도 그림
internal static class Spr
{
	private static readonly Dictionary<string, Bitmap> cache = new Dictionary<string, Bitmap>();
	public static readonly Dictionary<System.Drawing.Image, float> LogSzB = new Dictionary<System.Drawing.Image, float>();
	public static void NoteSz(System.Drawing.Image b, float w) { float o; if (!LogSzB.TryGetValue(b, out o) || w > o) LogSzB[b] = w; }
	public static string[] DumpSizes() { List<string> r = new List<string>(); foreach (KeyValuePair<string, Bitmap> kv in cache) { float o; if (kv.Value != null && LogSzB.TryGetValue(kv.Value, out o)) r.Add(kv.Key + " " + kv.Value.Width + " " + kv.Value.Height + " " + o.ToString("0.0")); } return r.ToArray(); }
	// 메뉴로 돌아가거나 오락실을 닫을 때, 불러 둔 그림을 놓아줘서 메모리를 돌려줘요 (다음 게임을 시작할 때 필요한 것만 다시 불러와요)
	public static void ReleaseAll() { lock (cache) cache.Clear(); ImgCache.Clear(); try { Vfx.ClearTint(); } catch { } try { Preload.Forget(); System.Threading.ThreadPool.QueueUserWorkItem(delegate { try { GC.Collect(); } catch { } }); } catch { } }
	public static readonly HashSet<string> LogReq = new HashSet<string>(); public static bool LogOn;
	// 용량을 줄이려고 작게 저장한 그림은 처음 불러올 때 원래 크기로 되돌려요 (코드가 그림 크기를 기준으로 계산하는 곳이 있어서)
	private static Dictionary<string, int[]> dims;
	private static void OrigDim(string n, ref int w, ref int h)
	{
		if (dims == null)
		{
			dims = new Dictionary<string, int[]>();
			try { using (Stream ds = Assembly.GetExecutingAssembly().GetManifestResourceStream("sprdims.txt")) if (ds != null) using (StreamReader sr = new StreamReader(ds)) { string ln; while ((ln = sr.ReadLine()) != null) { string[] p = ln.Split(' '); int a, b2; if (p.Length == 3 && int.TryParse(p[1], out a) && int.TryParse(p[2], out b2)) dims[p[0]] = new int[] { a, b2 }; } } } catch { }
		}
		int[] d; if (dims.TryGetValue(n, out d)) { w = d[0]; h = d[1]; }
	}
	// 작게 줄여 둔 그림도 "원래 크기" 기준으로 계산하는 곳(동작 그림 배율 등)을 위해 원래 가로·세로를 돌려줘요
	public static float OW(string n, Bitmap b) { OrigEnsure(); int[] d; return dims.TryGetValue(n, out d) ? d[0] : b.Width; }
	public static float OH(string n, Bitmap b) { OrigEnsure(); int[] d; return dims.TryGetValue(n, out d) ? d[1] : b.Height; }
	private static void OrigEnsure() { if (dims == null) { int w = 0, h = 0; OrigDim("", ref w, ref h); } }
	public static Bitmap Get(string n)
	{
		lock (cache) { return GetLocked(n); }
	}
	// 그림이 있는지만 확인 (불러오지 않아요)
	private static HashSet<string> names;
	public static bool Has(string n)
	{
		if (names == null) { names = new HashSet<string>(); try { foreach (string r in Assembly.GetExecutingAssembly().GetManifestResourceNames()) if (r.StartsWith("spr.")) names.Add(r); } catch { } }
		return names.Contains("spr." + n + ".png");
	}
	// 배경처럼 큰 그림: 화면 크기로 맞춰 둔 뒤에는 원본이 필요 없어서, 기억해 두지 않고 한 번만 불러와요 (쓴 쪽이 치워요)
	public static Bitmap Load(string n)
	{
		if (LogOn) LogReq.Add(n);
		try { using (Stream st = Assembly.GetExecutingAssembly().GetManifestResourceStream("spr." + n + ".png")) return st == null ? null : new Bitmap(new MemoryStream(ReadAll(st))); } catch { return null; }
	}
	private static byte[] ReadAll(Stream st) { byte[] raw = new byte[st.Length]; int o = 0; while (o < raw.Length) { int r = st.Read(raw, o, raw.Length - o); if (r <= 0) break; o += r; } return raw; }
	private static Bitmap GetLocked(string n)
	{
		if (LogOn) LogReq.Add(n);
		Bitmap b; if (cache.TryGetValue(n, out b)) return b;
		try
		{
			using (Stream st = Assembly.GetExecutingAssembly().GetManifestResourceStream("spr." + n + ".png"))
			{
				if (st != null) { byte[] raw = new byte[st.Length]; int o = 0; while (o < raw.Length) { int r = st.Read(raw, o, raw.Length - o); if (r <= 0) break; o += r; } using (Bitmap src = new Bitmap(new MemoryStream(raw))) { int tw = src.Width, th = src.Height; b = new Bitmap(tw, th, PixelFormat.Format32bppPArgb); using (Graphics g = Graphics.FromImage(b)) { if (tw != src.Width || th != src.Height) { g.InterpolationMode = InterpolationMode.HighQualityBicubic; g.PixelOffsetMode = PixelOffsetMode.HighQuality; g.CompositingMode = CompositingMode.SourceCopy; g.DrawImage(src, new Rectangle(0, 0, tw, th), 0, 0, src.Width, src.Height, GraphicsUnit.Pixel); } else g.DrawImage(src, 0, 0, src.Width, src.Height); } } }
			}
		}
		catch { b = null; }
		cache[n] = b; return b;
	}
	// 시트에서 오린 동작 그림: 발 아래(bottom) 가운데에 맞춰, 원본 픽셀 × sc 배율로 그려요 (frame마다 크기가 달라도 같은 비율). flip=true면 좌우 반전
	public static bool Frame(Graphics g, string n, float cx, float bottom, float sc, float rot, bool flip)
	{
		Bitmap b = Get(n); if (b == null) return false; float w = OW(n, b) * sc, h = OH(n, b) * sc;
		return Draw(g, n, cx, bottom - h / 2f, flip ? -w : w, h, rot);
	}
	// 아래쪽이 가로선 y = clipY 에서 잘리는 그림 (언덕 뒤로 가려지는 소품). 잘라 그리기(SetClip) 없이 보이는 만큼만 그려요
	public static bool DrawCut(Graphics g, string n, float cx, float cy, float w, float h, float clipY)
	{
		if (cy + h / 2f <= clipY) return Draw(g, n, cx, cy, w, h, 0f); Bitmap b = Get(n); if (b == null) return false; float vis = clipY - (cy - h / 2f); if (vis <= 0.5f) return true;
		float sc = ImgCache.Scale(g); System.Drawing.Image im = ImgCache.Get(b, Math.Abs(w) * sc, h * sc); Px.Part(g, im, new RectangleF(cx - w / 2f, cy - h / 2f, w, vis), new RectangleF(0, 0, im.Width, im.Height * vis / h), 1f); return true;
	}
	// 가운데(cx,cy)에 w×h 로, rot 도만큼 돌려서 그려요. 없으면 false
	public static bool Draw(Graphics g, string n, float cx, float cy, float w, float h, float rot)
	{
		Bitmap b = Get(n); if (b == null) return false;
		float sc = ImgCache.Scale(g); System.Drawing.Image im = ImgCache.Get(b, Math.Abs(w) * sc, Math.Abs(h) * sc);
		Px.Spin(g, im, cx, cy, w, h, rot, false, 1f); return true;   // 너비가 음수면 좌우 반전
	}
}