using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Text;
using System.Windows.Forms;

// ── 사주 여러 명 저장 · 위쪽 이름 줄에서 사람 고르기 · 정보 입력 화면 · 이름에 맞춘 조사 ─────────────────
internal sealed partial class FortuneForm
{
	private static readonly string[] KinNm = { "나", "연인·부부", "가족", "친구", "동료" }, KinDf = { "나", "연인", "가족", "친구", "동료" };
	private const int MaxMen = 30;

	// 한 사람의 생일 정보. 0번은 늘 '나'이고 예전처럼 saju2.txt 에, 나머지는 saju_people.txt 에 저장해요
	internal sealed class Man
	{
		public string Name = "나", Mb = ""; public int Kin, Cal, Y = 1990, M = 1, D = 1, H = -1, Min, G, Reg = 1; public bool Leap; public DateTime Solar; public Saju.Pil P;
		public string Raw { get { return Cal + "|" + Y + "|" + M + "|" + D + "|" + H + "|" + Min + "|" + G + "|" + (Leap ? 1 : 0) + "|" + Reg + "|" + Mb; } }
		public string Key { get { return Cal + "-" + Y + "-" + M + "-" + D + "-" + H + "-" + Min + "-" + G + "-" + Mb; } }
		public Man Copy() { return (Man)MemberwiseClone(); }
		public void Set(Man o) { Name = o.Name; Kin = o.Kin; Mb = o.Mb; Cal = o.Cal; Y = o.Y; M = o.M; D = o.D; H = o.H; Min = o.Min; G = o.G; Reg = o.Reg; Leap = o.Leap; }
		public void Calc() { Solar = SolarOf(Cal, Y, M, D, Leap); P = Saju.Calc(Solar.AddHours(H >= 0 ? H : 12).AddMinutes(H >= 0 ? Min : 0), H >= 0, Reg, G); }
		public static Man Parse(string s, string name, int kin)
		{
			try
			{
				string[] p = s.Trim().Split('|'); Man m = new Man { Name = name, Kin = kin, Cal = int.Parse(p[0]), Y = int.Parse(p[1]), M = int.Parse(p[2]), D = int.Parse(p[3]), H = int.Parse(p[4]), Min = int.Parse(p[5]), G = int.Parse(p[6]), Leap = p[7] == "1", Reg = int.Parse(p[8]), Mb = p.Length > 9 ? p[9] : "" };
				bool bad = m.Cal < 0 || m.Cal > 1 || m.Y < 1930 || m.Y > DateTime.Now.Year || m.M < 1 || m.M > 12 || m.D < 1 || m.D > 31 || m.H < -1 || m.H > 23 || m.Min < 0 || m.Min > 59 || m.G < 0 || m.G > 1 || m.Reg < 0 || m.Reg >= Saju.Reg.Length;
				if (m.Mb != "" && Array.IndexOf(MB, m.Mb) < 0) m.Mb = ""; return bad ? null : m;
			}
			catch { return null; }
		}
	}
	private static string MenPath { get { return Path.Combine(Program.DataDir, "saju_people.txt"); } }
	private readonly List<Man> men = new List<Man>(); private Man man, mA, mB; private bool noMe, menBad;   // 저장한 사람들 · 지금 보는 사람 · 궁합을 볼 두 사람
	private sealed class PairKin { public Man A, B; public int K; } private readonly List<PairKin> pairKin = new List<PairKin>();   // '나'가 끼지 않은 두 사람의 관계를 따로 골랐을 때

	private void LoadMen()
	{
		men.Clear(); pairKin.Clear(); Man me = null; try { if (File.Exists(SavePath0)) me = Man.Parse(File.ReadAllText(SavePath0), "나", 0); } catch { }
		noMe = me == null; men.Add(me ?? new Man());
		try
		{
			if (File.Exists(MenPath))
			{
				foreach (string l in File.ReadAllLines(MenPath))
				{
					string[] q = l.Split(new[] { '|' }, 3); int k; if (q.Length < 3 || !int.TryParse(q[1], out k)) continue; k = Math.Max(1, Math.Min(4, k));
					if (q[0] == "~") { string[] t = q[2].Split('|'); int i, j; if (t.Length == 2 && int.TryParse(t[0], out i) && int.TryParse(t[1], out j) && i > 0 && j > 0 && i != j && i < men.Count && j < men.Count) pairKin.Add(new PairKin { A = men[i], B = men[j], K = k }); continue; }
					Man m = Man.Parse(q[2], CleanName(q[0]), k); if (m == null) continue; if (m.Name == "") m.Name = KinDf[k]; if (men.Count <= MaxMen) men.Add(m);
				}
			}
			else
			{
				string old = Path.Combine(Program.DataDir, "saju2b.txt"); Man m = File.Exists(old) ? Man.Parse(File.ReadAllText(old), "상대", 1) : null; if (m != null) { men.Add(m); SaveMen(); }   // 예전 버전에 넣어 둔 상대방 한 명을 옮겨 와요
			}
		}
		catch (Exception ex) { menBad = true; Program.LogErr(ex); }
		foreach (Man m in men) m.Calc(); man = mA = men[0]; mB = Other(mA); Use(man);
	}
	private bool SaveMen()
	{
		try
		{
			Directory.CreateDirectory(Program.DataDir); if (menBad && File.Exists(MenPath)) File.Copy(MenPath, MenPath + ".bak", true); menBad = false;   // 읽지 못한 목록을 덮어쓰게 되면 원래 것을 남겨 둬요
			List<string> L = new List<string>(); for (int i = 1; i < men.Count; i++) L.Add(men[i].Name + "|" + men[i].Kin + "|" + men[i].Raw);
			foreach (PairKin p in pairKin) { int i = men.IndexOf(p.A), j = men.IndexOf(p.B); if (i > 0 && j > 0) L.Add("~|" + p.K + "|" + i + "|" + j); }
			AtomicIO.WriteLines(MenPath, L.ToArray(), new UTF8Encoding(false)); return true;
		}
		catch (Exception ex) { Program.LogErr(ex); return false; }
	}
	private bool SaveMe() { try { Directory.CreateDirectory(Program.DataDir); AtomicIO.WriteLines(SavePath0, new[] { men[0].Raw }, new UTF8Encoding(false)); noMe = false; return true; } catch (Exception ex) { Program.LogErr(ex); return false; } }
	private void Use(Man m) { cal = m.Cal; by = m.Y; bm = m.M; bd = m.D; bh = m.H; bmin = m.Min; bg = m.G; leap = m.Leap; reg = m.Reg; mbti = m.Mb; solar = m.Solar; pil = m.P; }
	private Man Other(Man a) { foreach (Man m in men) if (m != a) return m; return null; }
	private static string CleanName(string s) { StringBuilder b = new StringBuilder(); foreach (char c in s ?? "") if (c >= ' ' && "|~{}\\/:*?\"<>".IndexOf(c) < 0) b.Append(c); string r = b.ToString().Trim(); return r.Length > 8 ? r.Substring(0, 8).Trim() : r; }
	private void Toast(string s) { FHist.Note = s; Timer t = new Timer(); t.Interval = 2500; t.Tick += delegate { t.Stop(); t.Dispose(); FHist.Note = ""; try { Invalidate(); } catch { } }; t.Start(); Invalidate(); }

	// ── 이름에 맞춰 조사를 붙여요: {A가} {A는} {A를} {A의} {A에게} {A와} {A} (B도 같아요). '나'는 내가·나는·나를·내·나에게·나와로 바뀌어요 ──
	private static bool Bat(string n) { char c = n.Length > 0 ? n[n.Length - 1] : ' '; if (c >= '가' && c <= '힣') return (c - '가') % 28 != 0; return "013678LMNRlmnr".IndexOf(c) >= 0; }
	private static string Nm(string s, Man a, Man b = null)
	{
		if (s == null || s.IndexOf('{') < 0) return s;
		for (int k = 0; k < 2; k++)
		{
			Man m = k == 0 ? a : b; if (m == null) continue; string w = k == 0 ? "{A" : "{B", n = m.Name; bool me = m.Kin == 0, t = Bat(n);
			s = s.Replace(w + "가}", me ? "내가" : n + (t ? "이" : "가")).Replace(w + "는}", me ? "나는" : n + (t ? "은" : "는")).Replace(w + "를}", me ? "나를" : n + (t ? "을" : "를")).Replace(w + "의}", me ? "내" : n + "의").Replace(w + "에게}", me ? "나에게" : n + "에게").Replace(w + "와}", me ? "나와" : n + (t ? "과" : "와")).Replace(w + "}", n);
		}
		return s;
	}
	private string Mine(string s) { return Nm(s, man); }

	// ── 두 사람의 관계 ──
	private int KinOf(Man a, Man b)
	{
		if (a.Kin == 0) return b.Kin; if (b.Kin == 0) return a.Kin; foreach (PairKin p in pairKin) if ((p.A == a && p.B == b) || (p.A == b && p.B == a)) return p.K;
		if (a.Kin == b.Kin) return a.Kin == 1 ? 3 : a.Kin; return a.Kin + b.Kin == 3 ? 2 : 3;   // 배우자와 가족은 가족으로, 그 밖에는 친구로 봐요
	}
	private void SetKin(Man a, Man b, int k)
	{
		if (a.Kin == 0) b.Kin = k; else if (b.Kin == 0) a.Kin = k; else { pairKin.RemoveAll(p => (p.A == a && p.B == b) || (p.A == b && p.B == a)); pairKin.Add(new PairKin { A = a, B = b, K = k }); }
		mc.Clear(); if (!SaveMen()) Toast("저장하지 못했어요");
	}

	// ── 위쪽 두 줄: 이름 줄 + 정보 줄 ──
	private readonly List<RectangleF> chR = new List<RectangleF>(); private readonly List<Man> chM = new List<Man>(); private float chSc, chMax; private bool chShow = true; private RectangleF chAdd, chL, chN, edR;
	private void Pill(Graphics g, RectangleF r, string t, bool on, float pt = 9.5f) { Box(g, r, r.Height / 2f, on ? PRed : PCard, on ? PRed : PLine); FUi.Text(g, t, FUi.F(pt, 1), on ? Color.White : PInk, r, StringAlignment.Center, StringAlignment.Center, false); }
	private void Drop(Graphics g, int i, RectangleF r, string t, float pt = 9.5f, bool dis = false)
	{
		fR[i] = r; bool on = pk == i; Box(g, r, r.Height / 2f, on ? PSoft : PCard, on ? PRed : PLine, on ? 1.8f : 1f);
		FUi.Text(g, t, FUi.F(pt, 1), dis ? PMut : PInk, new RectangleF(r.X + 8, r.Y, r.Width - 26, r.Height), StringAlignment.Center, StringAlignment.Center, false);
		float ax = r.Right - 13, ay = r.Y + r.Height / 2f; using (SolidBrush b = new SolidBrush(dis ? PMut : PTx)) g.FillPolygon(b, new[] { new PointF(ax - 4, ay - 2), new PointF(ax + 4, ay - 2), new PointF(ax, ay + 3) });
	}
	private void DrawTop(Graphics g)
	{
		for (int i = 0; i < fR.Length; i++) fR[i] = RectangleF.Empty; edR = chAdd = chL = chN = RectangleF.Empty; if (exporting) { DrawTopCard(g); return; }
		bool mt = tab == 8; chM.Clear(); chR.Clear(); foreach (Man m in men) if (!mt || m != mA) chM.Add(m); Man on = mt ? mB : man;
		const float y = 64f, h = 28f; float aw = chM.Count < 2 ? 104f : 62f, x1 = 406f - aw - 6f, x0 = 14f, tot = 0; List<float> W = new List<float>(); List<string> S = new List<string>();
		foreach (Man m in chM) { string s = mt && !(noMe && (mA.Kin == 0 || m.Kin == 0)) ? MatchOf(mA, m, KinOf(mA, m)).Score.ToString() : null; float w = Math.Max(46f, Gfx.NeedL(m.Name, Theme.F(9.5f, 1)) + 24f + (s != null ? Gfx.NeedL(s, Theme.F(8.5f, 1)) + 5f : 0f)); S.Add(s); W.Add(w); tot += w + 6f; }
		tot -= 6f; bool more = chM.Count > 0 && tot > x1 - x0; if (more) { chL = new RectangleF(14, y, 22, h); chN = new RectangleF(x1 - 22f, y, 22, h); x0 = 40f; x1 -= 26f; }
		chMax = more ? tot - (x1 - x0) : 0f; if (chShow) { float cx = 0; for (int i = 0; i < chM.Count; i++) { if (chM[i] == on) { if (cx < chSc) chSc = cx; if (cx + W[i] > chSc + x1 - x0) chSc = cx + W[i] - (x1 - x0); } cx += W[i] + 6f; } chShow = false; } chSc = Math.Max(0f, Math.Min(chMax, chSc));
		GraphicsState gs = g.Save(); g.SetClip(new RectangleF(x0 - 1f, y - 2f, x1 - x0 + 2f, h + 4f)); float x = x0 - chSc;
		for (int i = 0; i < chM.Count; i++)
		{
			RectangleF r = new RectangleF(x, y, W[i], h); bool sel = chM[i] == on; x += W[i] + 6f; chR.Add(RectangleF.Intersect(r, new RectangleF(x0, y, x1 - x0, h))); if (r.Right < x0 || r.X > x1) continue; if (S[i] == null) { Pill(g, r, chM[i].Name, sel); continue; }
			Box(g, r, 14, sel ? PRed : PCard, sel ? PRed : PLine); float sw = Gfx.NeedL(S[i], Theme.F(8.5f, 1)) + 5f; int v = int.Parse(S[i]);
			FUi.Text(g, chM[i].Name, FUi.F(9.5f, 1), sel ? Color.White : PInk, new RectangleF(r.X + 6, r.Y, r.Width - sw - 12, h), StringAlignment.Center, StringAlignment.Center, false); FUi.Text(g, S[i], FUi.F(8.5f, 1), sel ? Color.White : (v >= 80 ? Theme.Green : (v < 60 ? Theme.Amber : PMut)), new RectangleF(r.Right - sw - 9, r.Y, sw + 2, h), StringAlignment.Center, StringAlignment.Center, false);
		}
		if (more) for (int i = 0; i < 2; i++) if (i == 0 ? chSc > 0.5f : chSc < chMax - 0.5f) { RectangleF q = new RectangleF(i == 0 ? x0 - 1f : x1 - 13f, y - 2f, 14f, h + 4f); using (LinearGradientBrush b = new LinearGradientBrush(new RectangleF(q.X - 0.5f, q.Y, q.Width + 1f, q.Height), i == 0 ? PBg : Color.FromArgb(0, PBg), i == 0 ? Color.FromArgb(0, PBg) : PBg, 0f)) g.FillRectangle(b, q); }
		g.Restore(gs);
		if (more) for (int i = 0; i < 2; i++) { RectangleF r = i == 0 ? chL : chN; bool can = i == 0 ? chSc > 0.5f : chSc < chMax - 0.5f; Box(g, r, 11, PCard, PLine); FUi.Text(g, i == 0 ? "◀" : "▶", FUi.F(8f, 1), can ? PTx : PLine, r, StringAlignment.Center, StringAlignment.Center, false); }
		chAdd = chM.Count < 2 && !more ? new RectangleF(Math.Max(14f, x), y, aw, h) : new RectangleF(406f - aw, y, aw, h); Box(g, chAdd, 14, PSoft, PRed); FUi.Text(g, aw > 80f ? "+ 사람 추가" : "+ 추가", FUi.F(9.5f, 1), PTx, chAdd, StringAlignment.Center, StringAlignment.Center, false);
		// 정보 줄
		edR = new RectangleF(334, 98, 72, 28);
		if (!mt)
		{
			bool ask = noMe && man.Kin == 0; FUi.Text(g, ask ? "생일을 넣으면 내 운세가 나와요" : InfoLine(man), FUi.F(9.5f, 1), ask ? PTx : PSub, new RectangleF(18, 98, 310, 28), StringAlignment.Near, StringAlignment.Center, false); Pill(g, edR, ask ? "입력하기" : "고치기", ask); return;
		}
		if (mB == null) { edR = RectangleF.Empty; FUi.Text(g, "가족·친구·동료의 생일을 넣어 두면 골라 볼 수 있어요", FUi.F(9f, 0), PMut, new RectangleF(18, 98, 380, 28), StringAlignment.Near, StringAlignment.Center, false); return; }
		int kn = KinOf(mA, mB); Drop(g, 10, new RectangleF(14, 98, 92, 28), mA.Name); FUi.Text(g, kn <= 2 ? "♥" : "&", FUi.F(11f, 1), PTx, new RectangleF(106, 98, 22, 28), StringAlignment.Center, StringAlignment.Center, false);
		FUi.Text(g, mB.Name, FUi.F(10.5f, 1), PInk, new RectangleF(128, 98, 100, 28), StringAlignment.Near, StringAlignment.Center, false); Drop(g, 11, new RectangleF(232, 98, 96, 28), KinNm[kn], 9f); Pill(g, edR, "고치기", false);
	}
	private static string InfoLine(Man m) { return (m.Cal == 0 ? "" : "음력 ") + m.Y + "." + m.M.ToString("00") + "." + m.D.ToString("00") + (m.Cal == 1 && m.Leap ? "(윤)" : "") + (m.H >= 0 ? " " + m.H.ToString("00") + ":" + m.Min.ToString("00") : " · 시간 모름") + " · " + (m.G == 0 ? "남성" : "여성") + (m.Mb != "" ? " · " + m.Mb : ""); }
	// 저장(PDF·그림)할 때는 단추 대신 누구의 풀이인지 적어 둬요
	private void DrawTopCard(Graphics g)
	{
		Box(g, new RectangleF(14, 64, 392, 62), 14, PCard, PRed, 1.4f);
		if (tab != 8 || mB == null) { FUi.Text(g, man.Kin == 0 ? "나의 정보" : man.Name, FUi.F(10.5f, 1), PTx, new RectangleF(26, 70, 368, 22), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, InfoLine(man) + (man.Reg > 0 ? " · " + Saju.Reg[man.Reg] : ""), FUi.F(9.5f, 1), PInk, new RectangleF(26, 95, 368, 22), StringAlignment.Near, StringAlignment.Center, false); return; }
		for (int i = 0; i < 2; i++) { Man m = i == 0 ? mA : mB; FUi.Text(g, m.Name, FUi.F(10f, 1), i == 0 ? PTx : PInk, new RectangleF(26, 70 + i * 26, 92, 22), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, InfoLine(m), FUi.F(9f, 1), PSub, new RectangleF(118, 70 + i * 26, 280, 22), StringAlignment.Near, StringAlignment.Center, false); }
	}
	private bool TopDown(float x, float y)
	{
		if (y < 60f || y > 130f) return false;
		if (chAdd.Contains(x, y)) { Sfx.Play("tick"); EdOpen(null); return true; } if (edR.Contains(x, y)) { Sfx.Play("tick"); EdOpen(tab == 8 ? mB : man); return true; }
		if (chL.Contains(x, y) || chN.Contains(x, y)) { chSc += chL.Contains(x, y) ? -150f : 150f; Invalidate(); return true; }
		for (int i = 0; i < chR.Count && i < chM.Count; i++) if (chR[i].Contains(x, y)) { Sfx.Play("tick"); Choose(chM[i]); return true; }
		for (int i = 10; i < 12; i++) if (fR[i].Contains(x, y)) { OpenPick(i); return true; }
		return true;
	}
	private void Choose(Man m) { if (tab == 8) { if (m != mA) mB = m; } else { man = m; Use(m); if (m != mA) mB = m; } ySc = 0; chShow = true; Invalidate(); }
	private void OpenPick(int i) { pk = i; pkScroll = Math.Max(0, Math.Min(Opts(i).Length - PkVis(i), Cur(i) - PkVis(i) / 2)); pkHov = -1; Sfx.Play("tick"); Invalidate(); }

	// ── 정보 입력 화면 (새 사람 · 고치기) ──
	private Man ed, edOf; private TextBox edBox; private bool delAsk; private readonly RectangleF[] edK = new RectangleF[4], edG = new RectangleF[2], edB = new RectangleF[3]; private const float EdNameY = 84f;
	private void EdOpen(Man of)
	{
		if (of == null && men.Count > MaxMen) { Toast(MaxMen + "명까지 저장돼요"); return; }
		edOf = of; ed = of != null ? of.Copy() : new Man { Name = "", Kin = men.Count > 1 ? men[men.Count - 1].Kin : 2 }; if (of == null && ed.Kin == 1) ed.Kin = 2; ed.Calc(); Use(ed); pk = -1; delAsk = false;
		if (ed.Kin > 0)
		{
			edBox = new TextBox { BorderStyle = BorderStyle.None, MaxLength = 8, Font = new Font("맑은 고딕", 16f * sc, FontStyle.Regular, GraphicsUnit.Pixel), BackColor = PCard, ForeColor = PInk, Text = ed.Name };
			edBox.Width = (int)(270 * sc); edBox.Location = new Point((int)(110 * sc), (int)((EdNameY + 19f) * sc) - edBox.Height / 2); edBox.KeyDown += delegate(object s, KeyEventArgs e) { if (e.KeyCode == Keys.Enter) { e.SuppressKeyPress = true; ActiveControl = null; Invalidate(); } };
			edBox.GotFocus += delegate { Invalidate(); }; edBox.LostFocus += delegate { Invalidate(); }; Controls.Add(edBox); if (of == null) edBox.Focus();
		}
		Invalidate();
	}
	private void EdClose()
	{
		ed = edOf = null; pk = -1; delAsk = false; if (edBox != null) { TextBox t = edBox; edBox = null; Controls.Remove(t); Font f = t.Font; t.Dispose(); f.Dispose(); }
		for (int i = 0; i < fR.Length; i++) fR[i] = RectangleF.Empty; Use(man); chShow = true; Invalidate();
	}
	private void EdSync() { ed.Cal = cal; ed.Y = by; ed.M = bm; ed.D = bd; ed.H = bh; ed.Min = bmin; ed.G = bg; ed.Leap = leap; ed.Reg = reg; ed.Mb = mbti; ed.Calc(); solar = ed.Solar; pil = ed.P; delAsk = false; Invalidate(); }
	private void EdSave()
	{
		if (ed.Kin > 0) { string n = CleanName(edBox != null ? edBox.Text : ed.Name); ed.Name = n.Length > 0 ? n : KinDf[ed.Kin]; }
		Man m = edOf; if (m == null) { m = ed.Copy(); men.Add(m); } else m.Set(ed); m.Calc(); mc.Clear(); bool ok = m.Kin == 0 ? SaveMe() : SaveMen();
		if (tab == 8) { if (m != mA) mB = m; } else { man = m; if (m != mA) mB = m; }
		EdClose(); ySc = 0; Sfx.Play(ok ? "ok" : "no"); if (!ok) Toast("저장하지 못했어요");
	}
	private void EdDelete()
	{
		if (edOf == null || edOf.Kin == 0) return; if (!delAsk) { delAsk = true; Sfx.Play("tick"); Invalidate(); return; }
		Man m = edOf; men.Remove(m); pairKin.RemoveAll(p => p.A == m || p.B == m); if (man == m) man = men[0]; if (mA == m) mA = men[0]; if (mB == m || mB == mA) mB = Other(mA); mc.Clear(); bool ok = SaveMen(); EdClose(); ySc = 0; Sfx.Play("tick"); if (!ok) Toast("저장하지 못했어요");
	}
	private void EdDown(float x, float y)
	{
		if (edBox != null && edBox.Focused) { string t0 = edBox.Text; ActiveControl = null; if (edBox.Text.Length < t0.Length) edBox.Text = t0; }   // 이름 칸 밖을 누르면 한글 마지막 글자를 끝맺고, 휠이 목록으로 가게 해요
		for (int i = 0; i < 4; i++) if (edK[i].Contains(x, y)) { ed.Kin = i + 1; Sfx.Play("tick"); Invalidate(); return; }
		for (int i = 0; i < 2; i++) if (edG[i].Contains(x, y)) { bg = i; EdSync(); Sfx.Play("tick"); return; }
		if (fR[1].Contains(x, y)) { leap = !leap; EdSync(); Sfx.Play("tick"); return; }
		for (int i = 0; i < 10; i++) if (i != 1 && fR[i].Contains(x, y)) { if (i == 9 && bh < 0) return; delAsk = false; OpenPick(i); return; }
		if (edB[0].Contains(x, y)) EdDelete(); else if (edB[1].Contains(x, y)) { Sfx.Play("tick"); EdClose(); } else if (edB[2].Contains(x, y)) EdSave();
	}
	private void Lab(Graphics g, string t, float y) { FUi.Text(g, t, FUi.F(10f, 1), PSub, new RectangleF(28, y, 70, 38), StringAlignment.Near, StringAlignment.Center, false); }
	private static bool HasLeap(int y, int m) { try { return new System.Globalization.KoreanLunisolarCalendar().GetLeapMonth(y) == m + 1; } catch { return false; } }
	private void DrawEditor(Graphics g)
	{
		bool add = edOf == null, me = ed.Kin == 0; for (int i = 0; i < fR.Length; i++) fR[i] = RectangleF.Empty; for (int i = 0; i < 4; i++) edK[i] = RectangleF.Empty; edB[0] = RectangleF.Empty; int dm = pil.D % 10; Saju.An an = Saju.Look(pil);
		FUi.Text(g, add ? "새 사람 추가" : (me ? (noMe ? "내 생일 넣기" : "내 정보 고치기") : edOf.Name + " 정보 고치기"), FUi.F(15f, 1), PInk, new RectangleF(16, 10, 300, 28), StringAlignment.Near, StringAlignment.Center, false);
		FUi.Text(g, me ? "생일은 이 PC에만 저장돼요" : "이름과 생일은 이 PC에만 저장돼요", FUi.F(8.5f, 0), PMut, new RectangleF(16, 38, 300, 18), StringAlignment.Near, StringAlignment.Center, false);
		const float h = 38f, st = 50f; Box(g, new RectangleF(14, 70, 392, me ? 288 : 388), 16, PPage, PLine); float y = EdNameY;
		if (!me)
		{
			bool f = edBox != null && edBox.Focused; Lab(g, "이름", y); Box(g, new RectangleF(98, y, 294, h), 12, PCard, f ? PRed : PLine, f ? 1.8f : 1f); y += st;
			Lab(g, "관계", y); for (int i = 0; i < 4; i++) { edK[i] = new RectangleF(98 + i * 74.2f, y + 1, 71.4f, 36); Pill(g, edK[i], KinNm[i + 1], ed.Kin == i + 1, 9.5f); } y += st;
		}
		Lab(g, "생일", y); Drop(g, 0, new RectangleF(98, y, 66, h), FieldText(0)); Drop(g, 5, new RectangleF(167, y, 92, h), FieldText(5), 10.5f); Drop(g, 6, new RectangleF(262, y, 63, h), FieldText(6), 10.5f); Drop(g, 7, new RectangleF(328, y, 64, h), FieldText(7), 10.5f); y += h + 3f;
		bool lp = cal == 1 && HasLeap(by, bm); FUi.Text(g, cal == 0 ? LunarText(solar) : "양력으로 " + solar.ToString("yyyy.MM.dd"), FUi.F(9f, 0), PMut, new RectangleF(106, y, 200, 22), StringAlignment.Near, StringAlignment.Center, false); if (lp) { fR[1] = new RectangleF(312, y, 80, 24); Pill(g, fR[1], "윤달이에요", leap, 8.5f); } y += 28f;
		Lab(g, "시간", y); Drop(g, 8, new RectangleF(98, y, 110, h), FieldText(8), 10f); Drop(g, 9, new RectangleF(212, y, 74, h), FieldText(9), 10f, bh < 0); FUi.Text(g, "모르면 그대로", FUi.F(9f, 0), PMut, new RectangleF(294, y, 102, h), StringAlignment.Near, StringAlignment.Center, false); y += st;
		Lab(g, "성별", y); for (int i = 0; i < 2; i++) { edG[i] = new RectangleF(98 + i * 74.2f, y + 1, 71.4f, 36); Pill(g, edG[i], i == 0 ? "남성" : "여성", bg == i, 10f); } y += st;
		Lab(g, "태어난 곳", y); Drop(g, 4, new RectangleF(98, y, 188, h), FieldText(4), 10f); y += st;
		Lab(g, "MBTI", y); Drop(g, 3, new RectangleF(98, y, 110, h), mbti == "" ? "모름" : mbti, 10f); FUi.Text(g, "몰라도 괜찮아요", FUi.F(9f, 0), PMut, new RectangleF(216, y, 176, h), StringAlignment.Near, StringAlignment.Center, false);
		y = (me ? 358f : 458f) + 14f; MiniPil(g, 14, y, pil, "미리 보기", true); Box(g, new RectangleF(204, y, 202, 84), 10, PSoft, Color.Empty);
		FUi.Text(g, Saju.AnA[pil.Y % 12] + "띠 · " + Saju.SK[dm] + "(" + Saju.EN[Saju.SE(dm)] + ") 일간", FUi.F(10f, 1), PInk, new RectangleF(214, y + 8, 184, 20), StringAlignment.Near, StringAlignment.Center, false);
		FUi.Text(g, Saju.Animal(pil.D) + "의 날", FUi.F(9f, 0), PSub, new RectangleF(214, y + 32, 184, 18), StringAlignment.Near, StringAlignment.Center, false); FUi.Text(g, StrName[an.Grade] + " · 필요한 기운 " + Saju.EN[an.Yong], FUi.F(9f, 0), PSub, new RectangleF(214, y + 54, 184, 18), StringAlignment.Near, StringAlignment.Center, false); y += 102f;
		if (!add && !me) { edB[0] = new RectangleF(14, y, 118, 44); Box(g, edB[0], 22, delAsk ? Theme.Red : PCard, delAsk ? Theme.Red : PLine); FUi.Text(g, delAsk ? "정말 지울까요?" : "지우기", FUi.F(10f, 1), delAsk ? Color.White : Theme.Red, edB[0], StringAlignment.Center, StringAlignment.Center, false); }
		edB[1] = new RectangleF(174, y, 104, 44); Box(g, edB[1], 22, PCard, PLine); FUi.Text(g, "취소", FUi.F(10.5f, 1), PSub, edB[1], StringAlignment.Center, StringAlignment.Center, false); edB[2] = new RectangleF(286, y, 120, 44); Box(g, edB[2], 22, PRed, PRed); FUi.Text(g, "저장", FUi.F(11.5f, 1), Color.White, edB[2], StringAlignment.Center, StringAlignment.Center, false);
	}
}
