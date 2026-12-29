using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Windows.Forms;

// 측정 전용 (배포 exe 에는 들어가지 않아요)
internal static class WinBench
{
	private static readonly BindingFlags BF = BindingFlags.Instance | BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public;
	private static string outDir; private static StringBuilder sb = new StringBuilder();
	private static void W(string s) { Console.WriteLine(s); sb.AppendLine(s); }
	public static void Run(string mode, string dir, string arg)
	{
		outDir = dir; Directory.CreateDirectory(dir); if (mode == "wins") { Wins(arg); return; } Application.EnableVisualStyles(); using (Bitmap wb = new Bitmap(4, 4)) using (Graphics wg = Graphics.FromImage(wb)) wg.Clear(Color.Red);
		try
		{
			if (mode == "gdip") Gdip();
			else if (mode == "games") Games(arg);
			else if (mode == "shots") Shots(arg);
			else if (mode == "scene") Scenes(arg);
			else if (mode == "fort") Fort(arg);
			else if (mode == "people") People(arg);
			else if (mode == "dist") Dist(arg);
			else if (mode == "tarot") Tarot(arg);
			else if (mode == "lotto") Lotto(arg);
			else if (mode == "wins") Wins(arg);
		}
		catch (Exception ex) { W("FATAL " + ex); }
		File.WriteAllText(Path.Combine(dir, mode + ".txt"), sb.ToString(), new UTF8Encoding(true));
	}
	private static double Ms(long t) { return t * 1000.0 / Stopwatch.Frequency; }

	// ── GDI+ 그리기 방식별 비용 ──
	private static double Time(Action a, int n)
	{
		a(); double best = 1e9; for (int r = 0; r < 3; r++) { long t0 = Stopwatch.GetTimestamp(); for (int i = 0; i < n; i++) a(); best = Math.Min(best, Ms(Stopwatch.GetTimestamp() - t0) / n); } return best;
	}
	private static Bitmap Noise(int w, int h, PixelFormat pf, bool alpha)
	{
		Bitmap b = new Bitmap(w, h, pf);
		using (Graphics g = Graphics.FromImage(b)) { if (!alpha) g.Clear(Color.SteelBlue); Random r = new Random(3); g.SmoothingMode = SmoothingMode.AntiAlias; for (int i = 0; i < 60; i++) using (SolidBrush br = new SolidBrush(Color.FromArgb(alpha ? 160 : 255, r.Next(256), r.Next(256), r.Next(256)))) g.FillEllipse(br, r.Next(w), r.Next(h), w / 5, h / 5); }
		return b;
	}
	private static void Gdip()
	{
		try { W("gdiplus " + FileVersionInfo.GetVersionInfo(Process.GetCurrentProcess().Modules.Cast<ProcessModule>().First(x => x.ModuleName.ToLower() == "gdiplus.dll").FileName).FileVersion); } catch (Exception ex) { W("gdiplus ? " + ex.Message); }
		W("OS " + Environment.OSVersion + " CLR " + Environment.Version + " 64bit=" + Environment.Is64BitProcess + " CPU " + Environment.ProcessorCount);
		SmoothingMode[] sms = { SmoothingMode.None, SmoothingMode.AntiAlias }; PixelOffsetMode[] pos = { PixelOffsetMode.None, PixelOffsetMode.Half };
		W("== 1) 배경 한 장 (400x600 PArgb) 을 배율별로 화면 전체에 그리기 [ms]");
		foreach (float S in new[] { 1f, 0.93f, 1.0116f, 0.8f, 1.25f, 1.5f })
			using (Bitmap dst = new Bitmap((int)Math.Ceiling(400 * S), (int)Math.Ceiling(600 * S), PixelFormat.Format32bppPArgb)) using (Bitmap src = Noise(400, 600, PixelFormat.Format32bppPArgb, false))
			{
				dst.SetResolution(96f * S, 96f * S); StringBuilder ln = new StringBuilder("배율 " + S.ToString("0.000") + ": ");
				foreach (SmoothingMode sm in sms) foreach (PixelOffsetMode po in pos) foreach (InterpolationMode im in new[] { InterpolationMode.NearestNeighbor, InterpolationMode.Bilinear, InterpolationMode.HighQualityBilinear, InterpolationMode.HighQualityBicubic }) foreach (CompositingMode cm in new[] { CompositingMode.SourceCopy, CompositingMode.SourceOver })
						using (Graphics g = Graphics.FromImage(dst)) { g.SmoothingMode = sm; g.PixelOffsetMode = po; g.InterpolationMode = im; g.CompositingMode = cm; g.ScaleTransform(S, S); double t = Time(delegate { g.DrawImage(src, new Rectangle(0, 0, 400, 600), 0, 0, 400, 600, GraphicsUnit.Pixel); }, 4); ln.Append(sm == SmoothingMode.None ? "N" : "A").Append(po == PixelOffsetMode.None ? "0" : "h").Append(im == InterpolationMode.NearestNeighbor ? "nn" : im == InterpolationMode.Bilinear ? "bl" : im == InterpolationMode.HighQualityBilinear ? "HL" : "HC").Append(cm == CompositingMode.SourceCopy ? "c" : "o").Append("=").Append(t.ToString("0.00")).Append("  "); }
				W(ln.ToString());
			}
		W("== 2) 이미 화면 크기에 맞춰 둔 그림을 1:1 로 붙이기 [ms]");
		foreach (PixelFormat pf in new[] { PixelFormat.Format32bppPArgb, PixelFormat.Format32bppRgb, PixelFormat.Format32bppArgb, PixelFormat.Format24bppRgb })
			using (Bitmap dst = new Bitmap(372, 558, PixelFormat.Format32bppPArgb)) using (Bitmap src = Noise(372, 558, pf, false))
			{
				string ln = pf + ": ";
				foreach (SmoothingMode sm in sms) foreach (PixelOffsetMode po in pos) foreach (InterpolationMode im in new[] { InterpolationMode.NearestNeighbor, InterpolationMode.Bilinear }) foreach (CompositingMode cm in new[] { CompositingMode.SourceCopy, CompositingMode.SourceOver })
						using (Graphics g = Graphics.FromImage(dst)) { g.SmoothingMode = sm; g.PixelOffsetMode = po; g.InterpolationMode = im; g.CompositingMode = cm; ln += (sm == SmoothingMode.None ? "N" : "A") + (po == PixelOffsetMode.None ? "0" : "h") + (im == InterpolationMode.NearestNeighbor ? "nn" : "bl") + (cm == CompositingMode.SourceCopy ? "c" : "o") + "=" + Time(delegate { g.DrawImage(src, new Rectangle(0, 0, 372, 558), 0, 0, 372, 558, GraphicsUnit.Pixel); }, 20).ToString("0.000") + "  "; }
				W(ln);
			}
		W("== 3) 투명 스프라이트 (원본 120x120 → 100x100 논리) [ms]");
		foreach (float S in new[] { 1f, 0.93f, 1.0116f, 1.25f })
			using (Bitmap dst = new Bitmap(500, 700, PixelFormat.Format32bppPArgb)) using (Bitmap src = Noise(120, 120, PixelFormat.Format32bppPArgb, true)) using (Bitmap same = Noise((int)Math.Round(100 * S), (int)Math.Round(100 * S), PixelFormat.Format32bppPArgb, true))
			{
				string ln = "배율 " + S.ToString("0.000") + ": ";
				foreach (SmoothingMode sm in sms) foreach (PixelOffsetMode po in pos) foreach (InterpolationMode im in new[] { InterpolationMode.NearestNeighbor, InterpolationMode.Bilinear })
						using (Graphics g = Graphics.FromImage(dst))
						{
							g.SmoothingMode = sm; g.PixelOffsetMode = po; g.InterpolationMode = im; g.ScaleTransform(S, S); string k = (sm == SmoothingMode.None ? "N" : "A") + (po == PixelOffsetMode.None ? "0" : "h") + (im == InterpolationMode.NearestNeighbor ? "nn" : "bl");
							ln += k + "=" + Time(delegate { g.DrawImage(src, new RectangleF(50.3f, 60.7f, 100, 100), new RectangleF(0, 0, 120, 120), GraphicsUnit.Pixel); }, 60).ToString("0.000");
							GraphicsState st = g.Save(); g.TranslateTransform(100, 100); g.RotateTransform(12f); ln += " 회전=" + Time(delegate { g.DrawImage(src, new RectangleF(-50, -50, 100, 100), new RectangleF(0, 0, 120, 120), GraphicsUnit.Pixel); }, 60).ToString("0.000"); g.Restore(st);
							g.ResetTransform(); ln += " 1:1=" + Time(delegate { g.DrawImage(same, new Rectangle(50, 60, same.Width, same.Height), 0, 0, same.Width, same.Height, GraphicsUnit.Pixel); }, 60).ToString("0.000") + " | "; g.ScaleTransform(S, S);
						}
				W(ln);
			}
		W("== 3b) 투명 스프라이트 100x100, 곱게(HighQualityBilinear)·색행렬·정수 위치 [ms]");
		foreach (float S in new[] { 1f, 0.93f, 1.5f })
			using (Bitmap dst = new Bitmap(500, 700, PixelFormat.Format32bppPArgb)) using (Bitmap src = Noise(120, 120, PixelFormat.Format32bppPArgb, true)) using (Bitmap same = Noise((int)Math.Round(100 * S), (int)Math.Round(100 * S), PixelFormat.Format32bppPArgb, true)) using (ImageAttributes ia = new ImageAttributes())
			{
				ColorMatrix cmx = new ColorMatrix(); cmx.Matrix33 = 0.5f; ia.SetColorMatrix(cmx); string ln = "배율 " + S.ToString("0.000") + ": ";
				foreach (SmoothingMode sm in sms) foreach (InterpolationMode im in new[] { InterpolationMode.NearestNeighbor, InterpolationMode.Bilinear, InterpolationMode.HighQualityBilinear })
						using (Graphics g = Graphics.FromImage(dst))
						{
							g.SmoothingMode = sm; g.PixelOffsetMode = PixelOffsetMode.Half; g.InterpolationMode = im; g.ScaleTransform(S, S); ln += (sm == SmoothingMode.None ? "N" : "A") + (im == InterpolationMode.NearestNeighbor ? "nn" : im == InterpolationMode.Bilinear ? "bl" : "HL") + " 소수위치=" + Time(delegate { g.DrawImage(src, new RectangleF(50.3f, 60.7f, 100, 100), new RectangleF(0, 0, 120, 120), GraphicsUnit.Pixel); }, 60).ToString("0.000");
							ln += " 정수위치=" + Time(delegate { g.DrawImage(src, new Rectangle(50, 60, 100, 100), 0, 0, 120, 120, GraphicsUnit.Pixel); }, 60).ToString("0.000") + " 색행렬=" + Time(delegate { g.DrawImage(src, new Rectangle(50, 60, 100, 100), 0, 0, 120, 120, GraphicsUnit.Pixel, ia); }, 60).ToString("0.000");
							GraphicsState st = g.Save(); g.TranslateTransform(100, 100); g.RotateTransform(12f); ln += " 회전=" + Time(delegate { g.DrawImage(src, new RectangleF(-50, -50, 100, 100), new RectangleF(0, 0, 120, 120), GraphicsUnit.Pixel); }, 60).ToString("0.000"); g.Restore(st);
							g.ResetTransform(); ln += " 1:1색행렬=" + Time(delegate { g.DrawImage(same, new Rectangle(50, 60, same.Width, same.Height), 0, 0, same.Width, same.Height, GraphicsUnit.Pixel, ia); }, 60).ToString("0.000") + " | "; g.ScaleTransform(S, S);
						}
				W(ln);
			}
		W("== 4) 도형·그라데이션 (배율 1 / 0.93) [ms]");
		foreach (float S in new[] { 1f, 0.93f }) foreach (SmoothingMode sm in sms)
				using (Bitmap dst = new Bitmap(500, 700, PixelFormat.Format32bppPArgb)) using (Graphics g = Graphics.FromImage(dst))
				{
					g.SmoothingMode = sm; g.PixelOffsetMode = PixelOffsetMode.HighQuality; g.ScaleTransform(S, S); string ln = "배율 " + S + " " + sm + ": ";
					using (SolidBrush b = new SolidBrush(Color.FromArgb(60, 10, 20, 60))) { ln += "반투명 전체=" + Time(delegate { g.FillRectangle(b, 0, 0, 400, 600); }, 10).ToString("0.00"); ln += " 반투명 원100=" + Time(delegate { g.FillEllipse(b, 50, 50, 100, 100); }, 60).ToString("0.000"); }
					using (SolidBrush b = new SolidBrush(Color.FromArgb(10, 20, 60))) { ln += " 불투명 전체=" + Time(delegate { g.FillRectangle(b, 0, 0, 400, 600); }, 10).ToString("0.00"); ln += " 불투명 원100=" + Time(delegate { g.FillEllipse(b, 50, 50, 100, 100); }, 60).ToString("0.000") + " 작은원6=" + Time(delegate { g.FillEllipse(b, 50, 50, 6, 6); }, 200).ToString("0.0000"); }
					ln += " 선형그라데이션 전체=" + Time(delegate { using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(0, -1, 400, 602), Color.Red, Color.Blue, 90f)) g.FillRectangle(lb, 0, 0, 400, 600); }, 5).ToString("0.00");
					ln += " 방사그라데이션100=" + Time(delegate { using (GraphicsPath p = new GraphicsPath()) { p.AddEllipse(50, 50, 100, 100); using (PathGradientBrush pb = new PathGradientBrush(p)) { pb.CenterColor = Color.White; pb.SurroundColors = new[] { Color.Black }; g.FillPath(pb, p); } } }, 30).ToString("0.000");
					using (Pen pn = new Pen(Color.FromArgb(200, 255, 255, 255), 2f)) ln += " 선200=" + Time(delegate { g.DrawLine(pn, 20, 20, 200, 120); }, 100).ToString("0.0000");
					using (Font f = new Font("Malgun Gothic", 12f)) ln += " 글자=" + Time(delegate { g.DrawString("점수 1234점 마룡이", f, Brushes.White, 20, 20); }, 60).ToString("0.000");
					W(ln);
				}
		W("== 5) 화면에 붙이기 (GDI StretchBlt) [ms]");
		using (Form f = new Form { FormBorderStyle = FormBorderStyle.None, ClientSize = new Size(1200, 900), StartPosition = FormStartPosition.Manual, Location = new Point(0, 0), ShowInTaskbar = false })
		{
			f.Show(); Application.DoEvents();
			foreach (int[] z in new[] { new[] { 720, 600, 669, 558 }, new[] { 400, 600, 372, 558 }, new[] { 720, 600, 720, 600 }, new[] { 468, 390, 669, 558 }, new[] { 720, 600, 1080, 900 } })
				using (GdiBuf d = new GdiBuf(z[0], z[1])) using (BufferedGraphics bg = BufferedGraphicsManager.Current.Allocate(f.CreateGraphics(), f.ClientRectangle))
				{
					Action<bool> bl = fast => { IntPtr h = bg.Graphics.GetHdc(); d.Blit(h, 0, 0, z[2], z[3], z[0] != z[2] || z[1] != z[3], fast); bg.Graphics.ReleaseHdc(h); };
					W(z[0] + "x" + z[1] + " → " + z[2] + "x" + z[3] + ": 곱게=" + Time(delegate { bl(false); }, 10).ToString("0.00") + " 빠르게=" + Time(delegate { bl(true); }, 10).ToString("0.00") + " 화면표시=" + Time(delegate { bg.Render(); }, 10).ToString("0.00"));
				}
		}
	}

	// ── 게임별 그리기 시간 (실제 오락실 창의 OnPaint 를 그대로 불러요) ──
	private static object Get(object o, string n) { FieldInfo f = Fld(o is Type ? (Type)o : o.GetType(), n); return f.GetValue(o is Type ? null : o); }
	private static void Set(object o, string n, object v) { FieldInfo f = Fld(o.GetType(), n); f.SetValue(o, v); }
	private static FieldInfo Fld(Type t, string n) { for (Type q = t; q != null; q = q.BaseType) { FieldInfo f = q.GetField(n, BF | BindingFlags.DeclaredOnly); if (f != null) return f; } throw new MissingFieldException(t.Name + "." + n); }
	private static object Call(object o, string n, params object[] a) { for (Type q = o.GetType(); q != null; q = q.BaseType) foreach (MethodInfo m in q.GetMethods(BF | BindingFlags.DeclaredOnly)) if (m.Name == n && m.GetParameters().Length == a.Length) return m.Invoke(o, a); throw new MissingMethodException(n); }
	private static string LogPath { get { return Path.Combine(Program.DataDir, "error.log"); } }
	private sealed class Res { public double Avg, Med, P95, Max; public int N, Errs; public string Err = ""; public int Ql; }
	private static MaryongGame OpenArcade()
	{
		Sfx.GameOn = false; MaryongGame.OpenMenu(); for (int i = 0; i < 20; i++) { Application.DoEvents(); System.Threading.Thread.Sleep(5); }
		return (MaryongGame)Get(typeof(MaryongGame), "cur");
	}
	private static readonly Dictionary<string, int> Pk = new Dictionary<string, int>();   // pk=surv:2+cover:4 처럼 코스·근무지·무기를 골라요
	private static readonly Keys[] KS = { Keys.Left, Keys.Right, Keys.Up, Keys.Down, Keys.Space, Keys.A, Keys.D, Keys.W, Keys.S, Keys.Enter };
	// 게임 하나를 봇으로 돌리며 그리기 시간을 재요. ql = -1 이면 앱이 스스로 화질을 조절하게 둬요
	private static Res Drive(MaryongGame f, MiniGame m, Size client, int ql, int steps, int every, string shot)
	{
		Res r = new Res(); List<double> ts = new List<double>(); Random rn = new Random(7);
		Set(f, "g", m); Fld(typeof(MiniGame), "Rnd").SetValue(m, new Random(11)); try { m.Reset(); } catch (Exception ex) { r.Errs++; r.Err = "Reset " + ex.GetType().Name; }
		Action pick = delegate { if (m.Key == "kart" || m.Key == "surv" || m.Key == "cover") try { int pv; if (!Pk.TryGetValue(m.Key, out pv)) pv = m.Key == "kart" ? 2 : 1; m.Press(m.Key == "surv" ? Keys.D1 : (Keys)((int)Keys.D0 + pv)); if (m.Key == "surv") Fld(m.GetType(), "stage").SetValue(null, pv - 1); } catch { } };   // 코스·근무지·무기를 골라서 진짜 게임 화면을 재요
		Set(f, "state", 2); Set(f, "paused", false); f.ClientSize = client; Call(f, "Relayout"); Call(f, "StartGame"); Set(f, "introT", 0f); Set(f, "finT", 0f); f.ClientSize = client; Call(f, "Relayout");
		GameInput inp = (GameInput)Get(f, "inp"); pick(); HashSet<Keys> down = (HashSet<Keys>)Get(f, "down"); double tt = 0; bool hold = false; int holdN = 0; float mx = 200, my = 300, gx = 200, gy = 300; string errs = "";
		using (Graphics fg = f.CreateGraphics()) using (BufferedGraphics bg = BufferedGraphicsManager.Current.Allocate(fg, f.ClientRectangle))
			for (int i = 0; i < steps; i++)
			{
				if (i % 24 == 0) { gx = 20 + (float)rn.NextDouble() * (m.LW - 40); gy = 60 + (float)rn.NextDouble() * 500; }
				mx += (gx - mx) * 0.12f; my += (gy - my) * 0.12f; inp.Mx = mx; inp.My = my; inp.MouseMoved = true;
				if (holdN-- <= 0) { hold = !hold; holdN = hold ? 12 + rn.Next(30) : 4 + rn.Next(14); if (hold) { try { m.Click(mx, my); } catch (Exception ex) { r.Errs++; errs = "Click " + ex.GetType().Name + " " + First(ex); } } else { try { m.Swipe((float)rn.NextDouble() * 200 - 100, (float)rn.NextDouble() * 200 - 100); } catch (Exception ex) { r.Errs++; errs = "Swipe " + ex.GetType().Name + " " + First(ex); } } }
				if (i % 9 == 0) { down.Clear(); Keys k = KS[rn.Next(KS.Length)]; down.Add(k); try { if (!m.NeedsInput) m.Press(k); } catch (Exception ex) { r.Errs++; errs = "Press " + ex.GetType().Name + " " + First(ex); } }
				inp.Down = down; inp.Hold = hold; inp.L = down.Contains(Keys.Left) || down.Contains(Keys.A); inp.R = down.Contains(Keys.Right) || down.Contains(Keys.D);
				tt += 1 / 60.0; m.PlayT += 1 / 60f; try { m.Update(1 / 60f, inp, tt); m.Fx.Update(1 / 60f); } catch (Exception ex) { r.Errs++; errs = "Update " + ex.GetType().Name + " " + First(ex); }
				Set(f, "tt", tt); if (m.Shake > 0f) m.Shake = Math.Max(0f, m.Shake - 2.5f / 60f);
				if (m.Over || m.PlayT > 55f) { try { m.Reset(); m.PlayT = 0f; m.Over = false; pick(); } catch (Exception ex) { r.Errs++; errs = "Reset " + ex.GetType().Name + " " + First(ex); } }
				if (i == every * 6) Prof.Reset();
				if (i % every != 0) continue;
				Set(f, "paused", false); Set(f, "state", 2); if (ql >= 0) { Set(f, "ql", ql); Set(f, "qSkip", 90); }
				long t0 = Stopwatch.GetTimestamp(); Call(f, "OnPaint", new PaintEventArgs(bg.Graphics, f.ClientRectangle)); double ms = Ms(Stopwatch.GetTimestamp() - t0);
				if (i >= every * 6) ts.Add(ms);
				if (shot != null && i / every == steps / every * 2 / 3) { try { using (Bitmap fb = new Bitmap(f.ClientSize.Width, f.ClientSize.Height, PixelFormat.Format24bppRgb)) { using (Graphics q = Graphics.FromImage(fb)) bg.Render(q); fb.Save(shot, ImageFormat.Png); } } catch { SaveFrame(f, shot); } }   // 글씨까지 얹은 최종 화면
			}
		r.Ql = (int)Get(f, "ql"); ts.Sort(); r.N = ts.Count; if (ts.Count > 0) { r.Avg = ts.Average(); r.Med = ts[ts.Count / 2]; r.P95 = ts[(int)(ts.Count * 0.95)]; r.Max = ts[ts.Count - 1]; } if (errs != "") r.Err = errs; return r;
	}
	// 게임 화면 메모리를 그대로 저장
	private static void SaveFrame(MaryongGame f, string path)
	{
		Bitmap src = null; foreach (string n in new[] { "dib", "off", "offBmp" }) { try { object o = Get(f, n); if (o == null) continue; src = o as Bitmap; if (src == null) src = (Bitmap)Get(o, "Bmp"); break; } catch (MissingFieldException) { } }
		if (src == null) return; using (Bitmap b = new Bitmap(src.Width, src.Height, PixelFormat.Format24bppRgb)) { b.SetResolution(96, 96); using (Graphics g = Graphics.FromImage(b)) { g.Clear(Color.Black); g.InterpolationMode = InterpolationMode.NearestNeighbor; g.PixelOffsetMode = PixelOffsetMode.Half; g.DrawImage(src, new Rectangle(0, 0, b.Width, b.Height), 0, 0, src.Width, src.Height, GraphicsUnit.Pixel); } b.Save(path, ImageFormat.Png); }
	}
	private static string First(Exception ex) { string s = (ex is TargetInvocationException && ex.InnerException != null ? ex.InnerException : ex).StackTrace ?? ""; int i = s.IndexOf('\n'); return (i > 0 ? s.Substring(0, i) : s).Trim(); }
	private static void Games(string arg)
	{
		// arg: "이름:가로x세로비율:ql[,…]" 대신 간단히 배율 목록 · 예) 1@0,0.93@0
		int steps = 900, every = 6; bool prof = Prof.On; string only = null; int top = 10; List<KeyValuePair<float, int>> cfg = new List<KeyValuePair<float, int>>(); bool shots = false;
		foreach (string p in arg.Split(new[] { ',' })) { if (p.StartsWith("pk=")) { foreach (string kv in p.Substring(3).Split('+')) { string[] z = kv.Split(':'); Pk[z[0]] = int.Parse(z[1]); } } else if (p.StartsWith("steps=")) steps = int.Parse(p.Substring(6)); else if (p.StartsWith("every=")) every = int.Parse(p.Substring(6)); else if (p.StartsWith("only=")) only = p.Substring(5); else if (p.StartsWith("top=")) top = int.Parse(p.Substring(4)); else if (p == "shots") shots = true; else { string[] q = p.Split(new[] { '@' }); cfg.Add(new KeyValuePair<float, int>(float.Parse(q[0], System.Globalization.CultureInfo.InvariantCulture), int.Parse(q[1]))); } }
		string lp = LogPath; if (File.Exists(lp)) File.Delete(lp);
		MaryongGame f = OpenArcade(); ((Timer0)new Timer0(Get(f, "tm"))).Stop(); f.Hide();
		List<MiniGame> games = new List<MiniGame>((MiniGame[])Get(f, "games")); if (!games.Any(x => x is CityHallGame)) { MiniGame h = new CityHallGame(); h.Mascot = Program.OutfitImage(h.Costume) ?? Program.BaseMascotImage(); h.Reset(); games.Add(h); }
		W("게임 수 " + games.Count + " · 한 프레임 그리기 ms (평균/중앙/95%/최대)"); W("이름".PadRight(16) + string.Join("", cfg.Select(c => ("배율" + c.Key + (c.Value >= 0 ? "·화질" + c.Value : "·자동")).PadLeft(30)).ToArray()));
		foreach (MiniGame m in games)
		{
			if (only != null && !only.Split(new[] { '+' }).Contains(m.Key)) continue; string ln = (m.Key + " " + m.Name).PadRight(16); string er = "";
			foreach (KeyValuePair<float, int> c in cfg)
			{
				Spr.ReleaseAll(); ImgCache.Clear(); MiniGame.ClearTxt(); Set(f, "lastGKey", "");
				Prof.Reset(); Size cs = new Size((int)Math.Round(m.LW * c.Key), (int)Math.Round(600 * c.Key)); Res r = Drive(f, m, cs, c.Value, steps, every, shots ? Path.Combine(outDir, "g_" + m.Key + "_" + c.Key + "_" + c.Value + ".png") : null);
				ln += (r.Avg.ToString("0.0") + "/" + r.Med.ToString("0.0") + "/" + r.P95.ToString("0.0") + "/" + r.Max.ToString("0") + (c.Value < 0 ? " q" + r.Ql : "")).PadLeft(30); if (r.Errs > 0) er += " [오류 " + r.Errs + " " + r.Err + "]";
				if (prof) { W("  -- " + m.Key + " 배율 " + c.Key + " 화질 " + c.Value + " 평균 " + r.Avg.ToString("0.0") + "ms"); foreach (string s in Prof.Dump(Math.Max(1, r.N), top)) W("     " + s); }
			}
			GC.Collect(); GC.WaitForPendingFinalizers(); using (Process pr = Process.GetCurrentProcess()) W(ln + er + "  | " + (pr.PrivateMemorySize64 / 1048576) + "MB (관리 " + GC.GetTotalMemory(false) / 1048576 + ")" + CacheMB());
		}
		if (File.Exists(lp)) { string t = File.ReadAllText(lp); W("== error.log (" + t.Length + "자)"); W(t.Substring(0, Math.Min(6000, t.Length))); } else W("== error.log 없음");
	}
	// 그림 캐시가 차지하는 메모리(MB): 원본 · 크기 맞춘 그림 · 배경 · 글씨
	private static string CacheMB()
	{
		Func<object, double> mb = null; HashSet<object> seen = new HashSet<object>(); mb = delegate(object o) { if (o == null || !seen.Add(o)) return 0; Bitmap b = o as Bitmap; try { if (b != null) return b.Width * (double)b.Height * 4 / 1048576; } catch { return 0; } System.Collections.IDictionary d = o as System.Collections.IDictionary; double s = 0; if (d != null) { foreach (object v in d.Values) s += mb(v); return s; } System.Collections.IEnumerable en = o as System.Collections.IEnumerable; if (en != null && !(o is string)) { foreach (object v in en) s += mb(v); return s; } if (o.GetType().IsClass && !(o is string)) foreach (string n in new[] { "B", "Bmp" }) { FieldInfo f = o.GetType().GetField(n, BF); if (f != null) s += mb(f.GetValue(o)); } return s; };
		StringBuilder q = new StringBuilder(); Assembly a = typeof(MaryongGame).Assembly; foreach (string[] n in new[] { new[] { "원본", "Spr", "cache" }, new[] { "맞춘", "ImgCache", "cache" }, new[] { "배경", "Px", "exs" }, new[] { "변환", "Px", "conv" }, new[] { "띠", "Scene", "strips" }, new[] { "글씨", "MiniGame", "txtCache" }, new[] { "단색배경", "MiniGame", "bgCache" }, new[] { "색조", "Vfx", "tint" }, new[] { "옷", "Program", "outfitCache" } })
			try { Type t = a.GetType(n[1]); FieldInfo f = t == null ? null : t.GetField(n[2], BF); if (f == null) continue; double v = mb(f.GetValue(null)); if (v > 0.05) q.Append(" " + n[0] + " " + v.ToString("0.0")); } catch { }
		return q.ToString();
	}
	private sealed class Timer0 { private readonly object t; public Timer0(object o) { t = o; } public void Stop() { Call(t, "Stop"); } }
	// ── 실제 앱을 그대로 켜서(트레이·펫·설정 포함) 창을 하나씩 열어 보고, 마지막에 게임을 실제로 돌려 초당 프레임을 재요 ──
	private static void SM(string type, string m, params object[] a)
	{
		Type t = typeof(MaryongGame).Assembly.GetType(type); foreach (MethodInfo mi in t.GetMethods(BF)) if (mi.Name == m && mi.GetParameters().Length == a.Length) { mi.Invoke(null, a); return; } throw new MissingMethodException(type + "." + m);
	}
	// 운세·타로 창의 전체 내용을 이미지로 저장 (글이 칸을 넘치는지 확인)
	private static void Fort(string arg)
	{
		Directory.CreateDirectory(Program.DataDir); string[] pf = { "0|1990|5|14|7|20|0|0|1|ENFP", "0|1988|7|9|23|10|1|0|1|", "1|1958|8|20|-1|0|0|0|10|ISTJ" };
		for (int k = 0; k < pf.Length; k++)
		{
			if (arg.Contains("one") && k > 0) break; File.WriteAllText(Path.Combine(Program.DataDir, "saju2.txt"), pf[k]); File.WriteAllText(Path.Combine(Program.DataDir, "saju2b.txt"), "0|1992|11|3|13|40|1|0|1|ISTJ"); try { File.Delete(Path.Combine(Program.DataDir, "saju_people.txt")); } catch { }
			Type t = typeof(MaryongGame).Assembly.GetType("FortuneForm"); object f = Activator.CreateInstance(t, true); ((Form)f).Show(); Application.DoEvents();
			for (int tab = 0; tab < 9; tab++)
			{
				try { Set(f, "tab", tab); Stopwatch w = Stopwatch.StartNew(); using (Bitmap b = (Bitmap)Call(f, "RenderFull")) { b.Save(Path.Combine(outDir, "f" + k + "_" + tab + ".png"), ImageFormat.Png); W("탭 " + tab + " " + b.Width + "x" + b.Height + " " + w.ElapsedMilliseconds + "ms"); } } catch (Exception ex) { W("탭 " + tab + " 오류 " + (ex.InnerException ?? ex)); }
			}
			((Form)f).Close(); W("한 줄: " + Call0("FortuneForm", "TodayLine"));
		}
		if (File.Exists(LogPath)) W("error.log " + File.ReadAllText(LogPath)); else W("== error.log 없음");
	}
	// ── 사주 여러 명: 옮겨 오기 → 추가 → 고치기 → 지우기 → 궁합을 마우스로 눌러 가며 확인 ──
	private static void Clk(Form f, float x, float y) { float s = (float)Get(f, "sc"); typeof(Control).GetMethod("OnMouseDown", BF).Invoke(f, new object[] { new MouseEventArgs(MouseButtons.Left, 1, (int)(x * s), (int)(y * s), 0) }); Application.DoEvents(); }
	private static void Whl(Form f, float x, float y, int d) { float s = (float)Get(f, "sc"); typeof(Control).GetMethod("OnMouseWheel", BF).Invoke(f, new object[] { new MouseEventArgs(MouseButtons.None, 0, (int)(x * s), (int)(y * s), d) }); Application.DoEvents(); }
	private static void Ctr(Form f, string fld, int i) { object o = Get(f, fld); RectangleF r = i < 0 ? (RectangleF)o : (o is RectangleF[] ? ((RectangleF[])o)[i] : ((List<RectangleF>)o)[i]); if (r.IsEmpty) { W("!! 빈 단추 " + fld + " " + i); fails++; return; } Clk(f, r.X + r.Width / 2f, r.Y + r.Height / 2f); }
	private static int fails, oks; private static void Ck(string n, bool ok) { if (ok) oks++; else { fails++; W("!! 틀림: " + n); } }
	private static string Names(object f) { StringBuilder b = new StringBuilder(); foreach (object m in (System.Collections.IEnumerable)Get(f, "men")) b.Append(b.Length > 0 ? "," : "").Append(Get(m, "Name")).Append(Get(m, "Kin")); return b.ToString(); }
	private static string Nam(object f, string fld) { object m = Get(f, fld); return m == null ? "-" : (string)Get(m, "Name"); }
	private static Form NewFort() { Type t = typeof(MaryongGame).Assembly.GetType("FortuneForm"); Form f = (Form)Activator.CreateInstance(t, true); f.Show(); f.Refresh(); Application.DoEvents(); return f; }
	private static void PickOp(Form f, int fld, int idx) { Ctr(f, "fR", fld); f.Refresh(); Ck("목록 열림 " + fld, (int)Get(f, "pk") == fld); Set(f, "pkScroll", Math.Max(0, idx - 2)); f.Refresh(); RectangleF r = (RectangleF)Call(f, "PkRect", fld); Clk(f, r.X + r.Width / 2f, r.Y + 6 + (idx - (int)Get(f, "pkScroll")) * 30f + 15f); f.Refresh(); Ck("목록 닫힘 " + fld, (int)Get(f, "pk") == -1); }
	private static void AddMan(Form f, string name, int kin, int year, int mon, int day, int hour, int min, int gender, bool lunar, int mb, string shot)
	{
		f.Refresh(); Ctr(f, "chAdd", -1); f.Refresh(); Ck("입력 화면 열림", Get(f, "ed") != null); if (Get(f, "ed") == null) return; TextBox tb = (TextBox)Get(f, "edBox"); if (shot != null) Shot(f, shot + "_0"); tb.Text = name; Ctr(f, "edK", kin - 1); if (lunar) PickOp(f, 0, 1);
		PickOp(f, 5, DateTime.Now.Year - year); PickOp(f, 6, mon - 1); PickOp(f, 7, day - 1); if (hour >= 0) { PickOp(f, 8, hour + 1); PickOp(f, 9, min); } Ctr(f, "edG", gender); if (mb > 0) PickOp(f, 3, mb); f.Refresh(); if (shot != null) { Shot(f, shot + "_1"); Grab(f, shot + "_real"); W("이름 칸 " + tb.Bounds + " 글꼴 " + tb.Font.Name + " " + tb.Font.Height + " 포커스 " + tb.Focused); } Ctr(f, "edB", 2); f.Refresh(); Ck("저장 뒤 닫힘", Get(f, "ed") == null);
	}
	private static void Grab(Form f, string name) { try { f.TopMost = true; f.Activate(); f.Refresh(); for (int i = 0; i < 12; i++) { Application.DoEvents(); System.Threading.Thread.Sleep(25); } Rectangle r = f.Bounds; using (Bitmap b = new Bitmap(r.Width, r.Height)) { using (Graphics g = Graphics.FromImage(b)) g.CopyFromScreen(r.Location, Point.Empty, r.Size); b.Save(Path.Combine(outDir, name + ".png"), ImageFormat.Png); } } catch (Exception ex) { W("화면 찍기 실패 " + ex.Message); } }
	private static void People(string arg)
	{
		string dd = Program.DataDir; Directory.CreateDirectory(dd); foreach (string n in new[] { "saju2.txt", "saju2b.txt", "saju_people.txt" }) try { File.Delete(Path.Combine(dd, n)); } catch { }
		// 1) 처음 켠 사람: 내 생일 넣기 화면이 먼저
		Form f = NewFort(); Ck("처음엔 입력 화면", Get(f, "ed") != null); Shot(f, "p_first"); PickOp(f, 5, DateTime.Now.Year - 1990); PickOp(f, 6, 4); PickOp(f, 7, 13); PickOp(f, 8, 8); PickOp(f, 9, 20); f.Refresh(); Shot(f, "p_first1"); Ctr(f, "edB", 2); f.Refresh();
		Ck("내 정보 저장", File.Exists(Path.Combine(dd, "saju2.txt")) && File.ReadAllText(Path.Combine(dd, "saju2.txt")).Trim() == "0|1990|5|14|7|20|0|0|1|"); W("내 정보 " + File.ReadAllText(Path.Combine(dd, "saju2.txt")).Trim()); Shot(f, "p_me"); Set(f, "tab", 8); f.Refresh(); Shot(f, "p_empty"); f.Close();
		// 1-2) 내 생일 없이 다른 사람부터 넣은 경우
		File.Delete(Path.Combine(dd, "saju2.txt")); f = NewFort(); Ctr(f, "edB", 1); f.Refresh(); Ck("취소하면 닫힘", Get(f, "ed") == null); Shot(f, "p_nome"); AddMan(f, "김철수", 3, 1988, 7, 7, 10, 10, 0, false, 0, null); Ctr2(f, 8); f.Refresh(); Shot(f, "p_nome2"); { RectangleF r = (RectangleF)Get(f, "emR"); Clk(f, r.X + 70, r.Y + 20 + 38f); f.Refresh(); Ck("내 생일 넣기로", Get(f, "ed") != null && (int)Get(Get(f, "ed"), "Kin") == 0); Ctr(f, "edB", 2); f.Refresh(); Ck("넣으면 궁합", !(bool)Get(f, "noMe") && ((RectangleF)Get(f, "emR")).IsEmpty); Shot(f, "p_nome3"); } f.Close();
		// 2) 예전 버전에서 온 사람: 상대방 한 명을 옮겨 와요
		File.Delete(Path.Combine(dd, "saju_people.txt")); File.WriteAllText(Path.Combine(dd, "saju2b.txt"), "0|1992|11|3|13|40|1|0|1|ISTJ"); File.WriteAllText(Path.Combine(dd, "saju2.txt"), "0|1990|5|14|7|20|0|0|1|ENFP"); f = NewFort(); Ck("옮겨 오기", Names(f) == "나0,상대1" && Get(f, "ed") == null); W("사람 " + Names(f)); Shot(f, "p_mig");
		// 3) 추가
		AddMan(f, "엄마", 2, 1965, 3, 2, 5, 30, 1, true, 0, "p_add"); Ck("추가1", Names(f) == "나0,상대1,엄마2" && Nam(f, "man") == "엄마"); Shot(f, "p_mom"); AddMan(f, "김과장", 4, 1975, 8, 21, -1, 0, 0, false, 13, null); AddMan(f, "박주무관", 4, 1994, 1, 9, 23, 50, 1, false, 5, null); AddMan(f, "단짝 친구", 3, 1990, 12, 31, 12, 0, 0, false, 11, null); W("사람 " + Names(f)); Ck("추가4", Names(f) == "나0,상대1,엄마2,김과장4,박주무관4,단짝 친구3"); f.Refresh(); Shot(f, "p_many");
		// 4) 모든 탭
		for (int tab = 0; tab < 8; tab++) { Ctr2(f, tab); f.Refresh(); if (tab == 5 || tab == 3) Shot(f, "p_tab" + tab); }
		// 5) 궁합: 이름 줄에서 고르기, 관계 바꾸기, 두 사람 다 다른 사람으로
		Ctr2(f, 8); f.Refresh(); W("궁합 " + Nam(f, "mA") + " × " + Nam(f, "mB")); for (int i = 0; i < 5; i++) { Set(f, "chSc", i < 3 ? 0f : 999f); f.Refresh(); Ctr(f, "chR", i); f.Refresh(); Shot(f, "m" + i); W("궁합 " + i + " " + Nam(f, "mA") + " × " + Nam(f, "mB")); using (Bitmap b = (Bitmap)Call(f, "RenderFull")) b.Save(Path.Combine(outDir, "mf" + i + ".png"), ImageFormat.Png); f.Refresh(); }
		PickOp(f, 10, 2); f.Refresh(); W("A 바꿈 → " + Nam(f, "mA") + " × " + Nam(f, "mB")); Ck("A 바꾸기", Nam(f, "mA") == "엄마"); Shot(f, "m_ab"); Set(f, "chSc", 0f); f.Refresh(); Ctr(f, "chR", 1); f.Refresh(); W("→ " + Nam(f, "mA") + " × " + Nam(f, "mB")); PickOp(f, 11, 0); f.Refresh(); Shot(f, "m_kin"); W("사람 " + Names(f)); W(File.ReadAllText(Path.Combine(dd, "saju_people.txt"), Encoding.UTF8));
		Whl(f, 200, 400, -1200); f.Refresh(); Shot(f, "m_scroll"); int rk = ((List<RectangleF>)Get(f, "rkR")).Count; Ck("순서 줄", rk == 5); { RectangleF r = ((List<RectangleF>)Get(f, "rkR"))[0]; float cy = r.Y + 16 - (float)Get(f, "ySc") + 38f; string want = (string)Get(((System.Collections.IList)Get(f, "rkM"))[0], "Name"); if (cy > 180 && cy < 770) { Clk(f, r.X + 100, cy); Ck("순서 눌러 고르기", Nam(f, "mB") == want); } else W("순서 줄이 화면 밖 " + cy); }
		// 6) 다시 열어도 그대로
		string n0 = Names(f), raw0 = File.ReadAllText(Path.Combine(dd, "saju_people.txt")); f.Close(); f = NewFort(); Ck("다시 열기", Names(f) == n0); Call(f, "SaveMen"); Ck("다시 저장", raw0 == File.ReadAllText(Path.Combine(dd, "saju_people.txt")));
		// 7) 고치기 · 지우기
		Ctr(f, "chR", 3); f.Refresh(); Ck("고르기", Nam(f, "man") == "김과장"); Ctr(f, "edR", -1); f.Refresh(); Shot(f, "p_edit"); Grab(f, "p_edit_real"); Ctr(f, "fR", 5); f.Refresh(); { RectangleF r = (RectangleF)Call(f, "PkRect", 5); int s0 = (int)Get(f, "pkScroll"); Clk(f, r.Right - 8, r.Bottom - 8); f.Refresh(); int s1 = (int)Get(f, "pkScroll"); Ck("막대로 옮기기 " + s0 + "→" + s1, s1 > s0 + 20 && (int)Get(f, "pk") == 5); Shot(f, "p_year"); float sc = (float)Get(f, "sc"); typeof(Control).GetMethod("OnMouseMove", BF).Invoke(f, new object[] { new MouseEventArgs(MouseButtons.Left, 0, (int)((r.Right - 8) * sc), (int)((r.Y + 8) * sc), 0) }); Ck("끌어 올리기", (int)Get(f, "pkScroll") == 0); typeof(Control).GetMethod("OnMouseUp", BF).Invoke(f, new object[] { new MouseEventArgs(MouseButtons.Left, 0, 0, 0, 0) }); Ck("놓기", !(bool)Get(f, "pkDrag")); Whl(f, r.X + 20, r.Y + 40, -120); Ck("휠 네 줄", (int)Get(f, "pkScroll") == 4); Clk(f, 20, 700); f.Refresh(); Ck("밖을 누르면 닫힘", (int)Get(f, "pk") == -1); } ((TextBox)Get(f, "edBox")).Text = "이|국~장/님"; Ctr(f, "edB", 2); f.Refresh(); Ck("이름 정리", Nam(f, "man") == "이국장님"); W("고친 뒤 " + Names(f));
		Ctr(f, "edR", -1); f.Refresh(); Ctr(f, "edB", 0); f.Refresh(); Ck("한 번 더 묻기", Get(f, "ed") != null && Names(f).Contains("이국장님")); Shot(f, "p_del"); Ctr(f, "edB", 0); f.Refresh(); Ck("지우기", Get(f, "ed") == null && !Names(f).Contains("이국장님") && Nam(f, "man") == "나"); W("지운 뒤 " + Names(f));
		Ctr(f, "edR", -1); f.Refresh(); Ck("나는 지우기 없음", ((RectangleF[])Get(f, "edB"))[0].IsEmpty); Shot(f, "p_editme"); Ctr(f, "edB", 1); f.Refresh();
		// 8) 많이 저장
		{ System.Collections.IList ML = (System.Collections.IList)Get(f, "men"); Type mt = ML[0].GetType(); for (int i = 0; ML.Count <= 30; i++) { object m = Activator.CreateInstance(mt, true); Set(m, "Name", new[] { "홍길동", "이", "김수한무거북이", "Kim", "최팀장", "A1", "강아지", "선생님" }[i % 8]); Set(m, "Kin", 1 + i % 4); Set(m, "Y", 1950 + i); Set(m, "M", 1 + i % 12); Set(m, "D", 1 + i % 28); Set(m, "H", i % 24); Set(m, "Min", i); Set(m, "G", i % 2); Set(m, "Cal", i % 3 == 0 ? 1 : 0); Call(m, "Calc"); ML.Add(m); } Set(f, "man", ML[30]); Set(f, "chShow", true); Call(f, "SaveMen"); }
		W("많이 " + ((System.Collections.ICollection)Get(f, "men")).Count + "명"); f.Refresh(); Shot(f, "p_full"); Ctr(f, "chAdd", -1); f.Refresh(); Ck("30명 제한", Get(f, "ed") == null); W("알림 " + Call0Fld("FHist", "Note")); Ctr2(f, 8); f.Refresh(); Shot(f, "m_full"); { RectangleF r = (RectangleF)Get(f, "rkMore"); Ck("더 보기 줄", !r.IsEmpty); Set(f, "ySc", r.Y - 500f); f.Refresh(); Shot(f, "m_more"); Clk(f, r.X + 100, r.Y + 15 - (float)Get(f, "ySc") + 38f); f.Refresh(); Ck("모두 보기", ((List<RectangleF>)Get(f, "rkR")).Count == 30); Set(f, "ySc", 0f); f.Refresh(); } Ctr(f, "chL", -1); f.Refresh(); Ctr(f, "chL", -1); f.Refresh(); Shot(f, "m_full2"); Whl(f, 200, 78, -480); f.Refresh();
		Stopwatch sw = Stopwatch.StartNew(); for (int i = 0; i < 20; i++) f.Refresh(); W("30명 궁합 화면 한 번 " + (sw.ElapsedMilliseconds / 20.0).ToString("0.0") + "ms"); f.Close();
		// 9) 망가진 파일
		File.WriteAllText(Path.Combine(dd, "saju_people.txt"), "이상한 줄\n|||\n가|9|0|1990|1|1|-1|0|0|0|1|\n나나|2|0|3000|1|1|-1|0|0|0|1|\n~|2|1|99\n~|2|x|1\n끝사람|3|1|1980|2|30|25|0|0|0|1|\n정상|3|1|1980|2|30|5|0|0|1|1|ABCD\n"); f = NewFort(); W("망가진 파일 → " + Names(f)); Ck("망가진 파일", Names(f) == "나0,가4,정상3"); Ctr2(f, 8); f.Refresh(); f.Close();
		if (File.Exists(LogPath)) { fails++; W("error.log " + File.ReadAllText(LogPath)); } else W("== error.log 없음"); W("== 확인 " + oks + "가지 통과 · 틀림 " + fails);
	}
	// 관계별 점수가 어떻게 퍼지는지 + 아무 두 사람이나 그려도 오류가 없는지
	private static void Dist(string arg)
	{
		string dd = Program.DataDir; Directory.CreateDirectory(dd); File.WriteAllText(Path.Combine(dd, "saju2.txt"), "0|1990|5|14|7|20|0|0|1|ENFP"); Form f = NewFort(); System.Collections.IList ML = (System.Collections.IList)Get(f, "men"); Type mt = ML[0].GetType(); Random r = new Random(5); string[] mb = (string[])Fld(f.GetType(), "MB").GetValue(null); int N = arg.Contains("big") ? 6000 : 2500;
		Func<object> rnd = delegate { object m = Activator.CreateInstance(mt, true); Set(m, "Name", new[] { "엄마", "김철수", "과장님", "Kim" }[r.Next(4)]); Set(m, "Kin", 1 + r.Next(4)); Set(m, "Y", 1945 + r.Next(65)); Set(m, "M", 1 + r.Next(12)); Set(m, "D", 1 + r.Next(28)); Set(m, "H", r.Next(25) - 1); Set(m, "Min", r.Next(60)); Set(m, "G", r.Next(2)); Set(m, "Cal", r.Next(2)); Set(m, "Reg", r.Next(13)); if (r.Next(2) == 0) Set(m, "Mb", mb[r.Next(16)]); Call(m, "Calc"); return m; };
		for (int k = 1; k <= 4; k++)
		{
			double s = 0, q = 0; int[] h = new int[6]; int lo = 100, hi = 0; double[] ps = new double[6]; for (int i = 0; i < N; i++) { object R = Call(f, "MatchOf", rnd(), rnd(), k); int v = (int)Get(R, "Score"); s += v; q += v * v; h[(int)Get(R, "Lv")]++; lo = Math.Min(lo, v); hi = Math.Max(hi, v); int z = 0; foreach (string n in new[] { "S1", "S2", "S3", "S4", "S6" }) ps[z++] += (int)Get(R, n); }
			double m0 = s / N; W("관계 " + k + " 평균 " + m0.ToString("0.0") + " 흩어짐 " + Math.Sqrt(q / N - m0 * m0).ToString("0.0") + " 범위 " + lo + "~" + hi + " 단계별 % " + string.Join(" / ", h.Select(x => (x * 100.0 / N).ToString("0.0")).ToArray()) + " · 항목 평균 " + string.Join(" ", ps.Take(5).Select(x => (x / N).ToString("0")).ToArray()));
		}
		Set(f, "tab", 8); int bad = 0; for (int i = 0; i < 160; i++) { object a = rnd(), b = rnd(); while (ML.Count > 1) ML.RemoveAt(1); ML.Add(a); ML.Add(b); Set(f, "mA", i % 3 == 0 ? ML[0] : a); Set(f, "mB", b); Set(f, "man", a); Set(f, "tab", 8); using (Bitmap bm = (Bitmap)Call(f, "RenderFull")) if (bm.Height < 2000) bad++; }
		W("아무나 160쌍 그리기 끝 · 이상 " + bad); f.Close(); if (File.Exists(LogPath)) W("error.log " + File.ReadAllText(LogPath)); else W("== error.log 없음");
	}
	private static void Ctr2(Form f, int tab) { RectangleF r = ((RectangleF[])Get(f, "tabR"))[tab]; Clk(f, r.X + r.Width / 2f, r.Y + 38f + 14f); Ck("탭 " + tab, (int)Get(f, "tab") == tab); }
	private static object Call0Fld(string type, string fld) { return typeof(MaryongGame).Assembly.GetType(type).GetField(fld, BF).GetValue(null); }
	private static void Tarot(string arg)
	{
		Directory.CreateDirectory(Program.DataDir); Type t = typeof(MaryongGame).Assembly.GetType("TarotForm"); object f = Activator.CreateInstance(t, true); Form fm = (Form)f; fm.Show(); Application.DoEvents(); int[][] run = { new[] { 1, 1 }, new[] { 3, 2 }, new[] { 6, 0 }, new[] { 5, 3 }, new[] { 4, 0 }, new[] { 9, 1 }, new[] { 10, 4 }, new[] { 7, 0 }, new[] { 8, 0 } };
		using (Bitmap b = new Bitmap(fm.ClientSize.Width, fm.ClientSize.Height)) { fm.DrawToBitmap(b, new Rectangle(0, 0, b.Width, b.Height)); b.Save(Path.Combine(outDir, "t_idle.png"), ImageFormat.Png); }
		foreach (int[] q in run)
		{
			try
			{
				Call(f, "SetMode", q[0]); Set(f, "topic", q[1]); Call(f, "StartShuffle"); if (Fld2(f, "handMix")) for (int k = 0; k < 30; k++) Call(f, "HandMix", 100f + (k % 2) * 60f, 300f + k * 5f);
				Pump(f, 0.6); if (q[0] == 1) Shot(fm, "t_shuffle"); for (int k = 0; k < 900 && Get(f, "st").ToString() == "Shuffle"; k++) Pump(f, 0.02); for (int k = 0; k < 300 && (float)Get(f, "spreadT") < 1f; k++) Pump(f, 0.02); if (q[0] == 1) Shot(fm, "t_pick");
				int n = ((Array)Get(f, "slots")).Length; for (int k = 0; k < n; k++) Call(f, "Pick", 3 + k * 5); for (int k = 0; k < 600 && Get(f, "st").ToString() != "Read"; k++) Pump(f, 0.02); Pump(f, 0.9); if (q[0] == 6 || q[0] == 1) Shot(fm, "t_read" + q[0]);
				using (Bitmap b = (Bitmap)Call(f, "RenderFull")) { b.Save(Path.Combine(outDir, "t" + q[0] + ".png"), ImageFormat.Png); W("보기 " + q[0] + " " + b.Width + "x" + b.Height); }
			}
			catch (Exception ex) { W("보기 " + q[0] + " 오류 " + (ex.InnerException ?? ex)); }
		}
		fm.Close(); if (File.Exists(LogPath)) W("error.log " + File.ReadAllText(LogPath)); else W("== error.log 없음");
	}
	private static bool Fld2(object o, string n) { try { Fld(o.GetType(), n); return true; } catch { return false; } }
	private static void Pump(object f, double sec) { Stopwatch w = Stopwatch.StartNew(); while (w.Elapsed.TotalSeconds < sec) { Application.DoEvents(); System.Threading.Thread.Sleep(4); } }
	private static void Shot(Form fm, string name) { using (Bitmap b = new Bitmap(fm.ClientSize.Width, fm.ClientSize.Height)) { fm.DrawToBitmap(b, new Rectangle(0, 0, b.Width, b.Height)); b.Save(Path.Combine(outDir, name + ".png"), ImageFormat.Png); } }
	private static void Lotto(string arg)
	{
		Directory.CreateDirectory(Program.DataDir); Type t = typeof(MaryongGame).Assembly.GetType("LottoForm"); object f = Activator.CreateInstance(t, true); Form fm = (Form)f; fm.Show(); Application.DoEvents(); Call(Get(f, "tm"), "Stop"); W("창 " + fm.ClientSize);
		MethodInfo st = null, rs = null; foreach (MethodInfo m in t.GetMethods(BF)) { if (m.Name == "Step") st = m; if (m.Name == "Reset") rs = m; } Action<float> step = (Action<float>)Delegate.CreateDelegate(typeof(Action<float>), f, st); Action reset = (Action)Delegate.CreateDelegate(typeof(Action), f, rs); FieldInfo run = Fld(t, "running"), fin = Fld(t, "finished"), drf = Fld(t, "drawn"), cd = Fld(t, "pullCd");
		bool neu = Fld2(f, "keep"); Action paint = delegate { using (Graphics fg = fm.CreateGraphics()) using (BufferedGraphics bg = BufferedGraphicsManager.Current.Allocate(fg, fm.ClientRectangle)) { Stopwatch w = Stopwatch.StartNew(); Call(f, "OnPaint", new PaintEventArgs(bg.Graphics, fm.ClientRectangle)); pt.Add(w.Elapsed.TotalMilliseconds); } };
		reset(); paint(); Shot(fm, "l_idle"); pt.Clear(); run.SetValue(f, true); cd.SetValue(f, 1f); int k = 0; double secs = 0; for (; k < 3000 && !(bool)fin.GetValue(f); k++) { step(0.0083f); step(0.0083f); secs += 0.0166; if (k % 3 == 0) paint(); if (k == 60) Shot(fm, "l_mix"); if (((List<int>)drf.GetValue(f)).Count == 3 && !File.Exists(Path.Combine(outDir, "l_tube.png"))) Shot(fm, "l_tube"); }
		pt.Sort(); W("추첨 한 번 " + secs.ToString("0.0") + "초 · 그리기 평균 " + pt.Average().ToString("0.00") + "ms · 95% " + pt[(int)(pt.Count * 0.95)].ToString("0.00") + " · 최대 " + pt[pt.Count - 1].ToString("0.0")); for (k = 0; k < 260; k++) step(0.0166f); Shot(fm, "l_result");
		if (neu)
		{
			Set(f, "five", true); Call(f, "MakeExtra"); Shot(fm, "l_five"); Set(f, "five", false); reset(); Set(f, "panel", 1); HashSet<int> kp = (HashSet<int>)Get(f, "keep"), bn = (HashSet<int>)Get(f, "ban"); kp.Add(7); kp.Add(33); bn.Add(4); bn.Add(13); bn.Add(44); Set(f, "panelT", 1f); Shot(fm, "l_pick"); Set(f, "panel", 2); Shot(fm, "l_hist"); Set(f, "panel", 0); reset(); Shot(fm, "l_keep"); kp.Clear(); bn.Clear(); reset();
		}
		// 공정함: 여러 번 추첨해서 번호마다 나온 횟수를 재요 (카이제곱, 자유도 44 → 95% 기준 60.5)
		int N = 0; int[] all = new int[46], first = new int[46]; Stopwatch sw = Stopwatch.StartNew(); double lim = arg.Contains("long") ? 60 : 12; while (sw.Elapsed.TotalSeconds < lim) { reset(); run.SetValue(f, true); cd.SetValue(f, 0.15f); for (k = 0; k < 4000 && !(bool)fin.GetValue(f); k++) step(0.012f); List<int> d = (List<int>)drf.GetValue(f); if (d.Count < 7) { W("끝나지 않은 추첨"); break; } if (d.Distinct().Count() != 7) W("겹친 번호!"); first[d[0]]++; foreach (int x in d) all[x]++; N++; }
		double e1 = N / 45.0, e7 = N * 7 / 45.0, c1 = 0, c7 = 0; for (int x = 1; x <= 45; x++) { c1 += (first[x] - e1) * (first[x] - e1) / e1; c7 += (all[x] - e7) * (all[x] - e7) / e7; } W("모의 추첨 " + N + "번 · 첫 공 카이제곱 " + c1.ToString("0.0") + " · 일곱 공 " + (c7 * 44 / 38.0).ToString("0.0") + " (44 안팎이면 고름, 60.5 를 넘으면 치우침 의심) · 번호별 " + all.Skip(1).Min() + "~" + all.Max() + "번 (기대 " + e7.ToString("0.0") + ")");
		fm.Close(); if (File.Exists(LogPath)) W("error.log " + File.ReadAllText(LogPath)); else W("== error.log 없음");
	}
	private static readonly List<double> pt = new List<double>();
	private static object Call0(string type, string m) { return typeof(MaryongGame).Assembly.GetType(type).GetMethod(m, BF).Invoke(null, null); }
	private static string Mem0() { using (Process p = Process.GetCurrentProcess()) { p.Refresh(); return "전용 " + p.PrivateMemorySize64 / 1048576 + "MB · 작업집합 " + p.WorkingSet64 / 1048576 + "MB · GDI " + GetGuiResources(p.Handle, 0) + " · USER " + GetGuiResources(p.Handle, 1); } }
	[System.Runtime.InteropServices.DllImport("user32.dll")] private static extern int GetGuiResources(IntPtr h, int f);
	private static void ScreenShot(string name) { Rectangle b = Screen.PrimaryScreen.Bounds; using (Bitmap bm = new Bitmap(b.Width, b.Height, PixelFormat.Format24bppRgb)) { using (Graphics g = Graphics.FromImage(bm)) g.CopyFromScreen(b.Location, Point.Empty, b.Size); bm.Save(Path.Combine(outDir, name + ".png"), ImageFormat.Png); } }
	private static void Wins(string arg)
	{
		File.WriteAllText(Path.Combine(Program.DataDir, "perf.on"), "1"); string lp = LogPath; if (File.Exists(lp)) File.Delete(lp); W("화면 " + Screen.PrimaryScreen.Bounds + " · DPI " + Dpi.Scale);
		List<KeyValuePair<string, Action>> st = new List<KeyValuePair<string, Action>>(); Action<string, Action> add = (n, a) => st.Add(new KeyValuePair<string, Action>(n, a)); List<Form> baseF = null;
		add("00_first", delegate { }); add("01_settings", delegate { SM("Program", "OpenSettingsPublic"); });
		for (int q = 0; q < 13; q++) { int pg = q; add("02_page" + q.ToString("00"), delegate { ((Action<int>)Fld(typeof(Program), "settingsGo").GetValue(null))(pg); }); }
		foreach (string f in new[] { "JournalForm", "ReviewForm", "LottoForm", "TarotForm", "FortuneForm", "PalmForm", "FaceForm", "RaiseForm" }) { string fn = f; add("03_" + f, delegate { SM(fn, "Open"); }); }
		add("04_palette", delegate { SM("PaletteForm", "Toggle"); }); add("04_charpad", delegate { ((Form)Activator.CreateInstance(typeof(MaryongGame).Assembly.GetType("CharPad"), true)).Show(); });
		add("05_status", delegate { SM("Program", "ShowStatusToast"); }); add("05_break", delegate { SM("Program", "ShowBreakToast", (object)new[] { "0", "잠깐 쉬어요", "물 한 잔 어때요?", "10:00" }); }); add("05_quit", delegate { SM("Program", "ShowQuitToast", DateTime.Now.AddMinutes(3), false); });
		add("06_confetti", delegate { SM("Confetti", "Fire", new Rectangle(200, 100, 600, 500)); }); add("07_arcade", delegate { MaryongGame.OpenMenu(); }); add("07_arcade_wide", delegate { MaryongGame c = (MaryongGame)Get(typeof(MaryongGame), "cur"); c.ClientSize = new Size(669, 558); });
		string[] play = (arg.Length > 0 ? arg : "flap+kart+volley+surv+hall").Split('+'); foreach (string p0 in play) { string pk = p0; add("08_play_" + pk, delegate { MaryongGame c = (MaryongGame)Get(typeof(MaryongGame), "cur"); if (c == null || c.IsDisposed) MaryongGame.OpenGame(pk); else { Set(c, "state", 0); MaryongGame.OpenGame(pk); } c = (MaryongGame)Get(typeof(MaryongGame), "cur"); c.Activate(); Call(c, "StartGame"); Set(c, "introT", 0f); MiniGame g = (MiniGame)Get(c, "g"); try { g.Click(120, 200); } catch { } }); }
		add("09_close", delegate { MaryongGame c = (MaryongGame)Get(typeof(MaryongGame), "cur"); if (c != null) c.Close(); });
		int k = -1; bool shot = false; Timer t = null; string cur = "";
		EventHandler step = delegate
		{
			t.Stop();
			try
			{
				if (shot) { ScreenShot(cur); W(cur + " · " + Mem0() + " · 창 " + string.Join(",", Application.OpenForms.Cast<Form>().Where(f => f.Visible).Select(f => f.GetType().Name).ToArray())); shot = false; if (baseF != null && !cur.StartsWith("02") && !cur.StartsWith("01") && !cur.StartsWith("07") && !cur.StartsWith("08")) foreach (Form f in Application.OpenForms.Cast<Form>().ToArray()) if (!baseF.Contains(f)) try { f.Close(); } catch { } if (cur == "02_page12") foreach (Form f in Application.OpenForms.Cast<Form>().ToArray()) if (f.GetType().Name == "SettingsForm") try { f.Close(); } catch { } if (baseF == null) baseF = new List<Form>(Application.OpenForms.Cast<Form>()); t.Interval = 350; t.Start(); return; }
				k++; if (k >= st.Count) { string pl = Path.Combine(Program.DataDir, "perf.log"); if (File.Exists(pl)) foreach (string l in File.ReadAllLines(pl)) if (l.Contains("프레임/초")) W("PERF " + l); W("끝 · " + Mem0()); if (File.Exists(lp)) W("== error.log\n" + File.ReadAllText(lp)); else W("== error.log 없음"); File.WriteAllText(Path.Combine(outDir, "wins.txt"), sb.ToString(), new UTF8Encoding(true)); Environment.Exit(0); }
				cur = st[k].Key; try { st[k].Value(); } catch (Exception ex) { W("!! " + cur + " " + First(ex) + " " + (ex.InnerException ?? ex).Message); } shot = true; t.Interval = cur.StartsWith("08") ? 16000 : (cur.StartsWith("09") ? 6000 : 1500);
			}
			catch (Exception ex) { W("!! 단계 " + cur + " " + ex); }
			t.Start();
		};
		// 앱의 메시지 루프가 돌기 시작한 뒤에 단계를 시작해요 (미리 창을 만들면 앱의 오류 처리 설정이 실패해요)
		System.Threading.Thread th = new System.Threading.Thread(delegate() { Control ui = null; for (int i = 0; i < 100; i++) { System.Threading.Thread.Sleep(300); ui = (Control)Fld(typeof(Program), "ui").GetValue(null); if (ui != null && ui.IsHandleCreated) break; } System.Threading.Thread.Sleep(2500); if (ui == null) { W("앱 창을 못 찾았어요"); Environment.Exit(3); } ui.BeginInvoke((Action)delegate { t = new Timer(); t.Interval = 1500; t.Tick += step; t.Start(); }); });
		th.IsBackground = true; th.Start(); SM("Program", "Main"); W("앱이 먼저 끝났어요"); Environment.Exit(4);
	}
	private static void Scenes(string arg)
	{
		Type sc = typeof(MaryongGame).Assembly.GetType("Scene"); if (sc == null) return;
		foreach (string n in new[] { "Night", "Dusk", "Table", "Clock", "Stage", "Arena", "Lobby" }) foreach (int w in new[] { 400, 720 })
			using (Bitmap b = new Bitmap(w, 600, PixelFormat.Format32bppPArgb)) { long t0 = Stopwatch.GetTimestamp(); using (Graphics g = Graphics.FromImage(b)) { Gfx.HQ(g); sc.GetMethod(n).Invoke(null, new object[] { g, (float)w }); } W(n + " " + w + " " + Ms(Stopwatch.GetTimestamp() - t0).ToString("0") + "ms"); b.Save(Path.Combine(outDir, "s_" + n.ToLower() + "_" + w + ".png"), ImageFormat.Png); }
	}
	// ── 화면별 모습 저장: 메뉴 · 설명 · 카운트다운 · 일시정지 · 결과 · 이름 · 랭킹 ──
	private static void Snap(MaryongGame f, string name)
	{
		Size cs = f.ClientSize; using (Bitmap cb = new Bitmap(Math.Max(1, cs.Width), Math.Max(1, cs.Height), PixelFormat.Format32bppRgb)) using (Graphics cg = Graphics.FromImage(cb))
		{
			for (int i = 0; i < 3; i++) Call(f, "OnPaint", new PaintEventArgs(cg, new Rectangle(0, 0, cs.Width, cs.Height)));
			cg.Flush(); using (Bitmap o = new Bitmap(cb.Width, cb.Height, PixelFormat.Format24bppRgb)) { using (Graphics g = Graphics.FromImage(o)) g.DrawImageUnscaled(cb, 0, 0); o.Save(Path.Combine(outDir, name + ".png"), ImageFormat.Png); }
		}
	}
	private static void Shots(string arg)
	{
		float sc = 1f; string only = null; foreach (string p in arg.Split(',')) { if (p.StartsWith("scale=")) sc = float.Parse(p.Substring(6), System.Globalization.CultureInfo.InvariantCulture); if (p.StartsWith("only=")) only = p.Substring(5); }
		string lp = LogPath; if (File.Exists(lp)) File.Delete(lp);
		MaryongGame f = OpenArcade(); new Timer0(Get(f, "tm")).Stop(); f.Hide(); MiniGame[] games = (MiniGame[])Get(f, "games"); Set(f, "ql", 0);
		Action<MiniGame, bool> size = (m, wide) => { MiniGame.WantWide = wide; int lw = m == null ? 400 : m.LW; f.ClientSize = new Size((int)Math.Round(lw * sc), (int)Math.Round(600 * sc)); Call(f, "Relayout"); };
		// 랭킹에 보일 기록 몇 개
		foreach (string k in new[] { "bat", "kart" }) { try { File.WriteAllLines((string)Call(f, "RankPath", k), new[] { "홍길동|320", "마룡이|250", "주무관|180" }); } catch (Exception ex) { W("rank " + ex.Message); } }
		Set(f, "state", 0); size(null, false); Set(f, "tt", 3.0); for (int pg = 0; pg < 12; pg++) { Set(f, "page", pg); try { if (pg >= (int)f.GetType().GetProperty("Pages", BF).GetValue(f, null)) break; Snap(f, "u_menu" + pg); } catch (Exception ex) { W("menu " + ex.GetType().Name + " " + First(ex)); break; } }
		GameInput im = (GameInput)Get(f, "inp"); im.Mx = 200; im.My = 300; for (int q = 0; q < 12; q++) { Set(f, "tt", 3.0 + q * 0.05); Snap(f, "u_menu_hover"); } im.Mx = -50; im.My = -50;
		Set(f, "state", 0); f.ClientSize = new Size((int)Math.Round(720 * sc), (int)Math.Round(600 * sc)); Call(f, "Relayout"); foreach (int tb in new[] { 1, 0, 2, 3, 4, 5 }) { Fld(f.GetType(), "tab").SetValue(null, tb); Set(f, "page", 0); Snap(f, "u_menuW_tab" + tb); } Fld(f.GetType(), "tab").SetValue(null, 1);
		Set(f, "state", 5); Set(f, "rkIdx", 5); Snap(f, "u_rankW");
		Set(f, "state", 5); Set(f, "rkIdx", Array.FindIndex(games, x => x.Key == "bat")); Set(f, "g", games[0]); size(null, false); Snap(f, "u_rank");
		foreach (MiniGame m in games)
		{
			if (only != null && !only.Split('+').Contains(m.Key)) continue;
			for (int wd = 0; wd < (m.WideCap ? 2 : 1); wd++)
			{
				Spr.ReleaseAll(); ImgCache.Clear(); MiniGame.ClearTxt(); Set(f, "lastGKey", ""); Set(f, "g", m); try { m.Reset(); } catch { } size(m, wd == 1); try { m.Reset(); } catch { } string sfx = m.Key + (wd == 1 ? "_w" : "_p");
				Set(f, "state", 1); Set(f, "lastDrawState", 1); Set(f, "stSince", -10.0); Set(f, "tt", 3.0); Snap(f, "u_help_" + sfx);
				if (m.Key == "bat" || m.Key == "kart" || m.Key == "volley" || m.Key == "surv")
				{
					Call(f, "StartGame"); size(m, wd == 1); Set(f, "introT", 1.6f); Set(f, "introNum", 2); Snap(f, "u_intro_" + sfx); Set(f, "introT", 0f);
					Set(f, "paused", true); Snap(f, "u_pause_" + sfx); Set(f, "paused", false); Set(f, "finT", 0.6f); Snap(f, "u_fin_" + sfx); Set(f, "finT", 0f);
					m.Score = 280; Set(f, "board", Call(f, "LoadBoard", m.Key)); foreach (bool nr in new[] { true, false }) { Set(f, "newRecord", nr); Set(f, "prevBest", 250); Set(f, "pendScore", 280); Set(f, "thisKey", "마룡이"); foreach (int st in new[] { 3, 4 }) { Set(f, "state", st); Set(f, "lastDrawState", st); Snap(f, "u_" + (st == 3 ? "result" : "name") + (nr ? "N_" : "_") + sfx); } }
				}
			}
		}
		W("화면 저장 끝"); if (File.Exists(lp)) { string t = File.ReadAllText(lp); W("== error.log (" + t.Length + "자)"); W(t.Substring(0, Math.Min(6000, t.Length))); } else W("== error.log 없음");
	}
}
