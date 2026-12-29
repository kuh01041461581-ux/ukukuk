using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Windows.Forms;

// ── 오락실 화면 꾸밈 ─────────────────────────────────────────────────────────────
// 메뉴 · 랭킹 · 설명 카드 · 카운트다운 · 일시정지 · 위쪽 버튼 (게임 진행과 창 관리는 Game.cs)
internal sealed partial class MaryongGame
{
	// ── 게임 갈래 ──
	private static readonly string[] TabName = { "최근", "전체", "스포츠", "액션", "퍼즐", "순발력" };
	private static readonly Color[] TabCol = { Color.FromArgb(255, 208, 104), Color.FromArgb(255, 208, 104), Color.FromArgb(76, 212, 186), Color.FromArgb(255, 136, 112), Color.FromArgb(160, 150, 255), Color.FromArgb(255, 186, 72) };
	internal static int CatOf(string key)
	{
		switch (key)
		{
			case "volley": case "bat": case "kick": case "golf": case "hoop": case "bowl": case "archery": case "curl": case "climb": case "rope": case "shoot": return 2;
			case "kart": case "jump": case "run": case "flap": case "cover": case "surv": case "hall": case "catch": case "sling": return 3;
			case "soli": case "suika": case "memory": case "g2048": case "ice": case "puzzle": case "rtd": case "tower2": return 4;
			default: return 5;
		}
	}
	// 최근에 한 게임 (메뉴 '최근' 칸)
	private static List<string> recent;
	private static string RecentPath { get { return Path.Combine(Program.DataDir, "arcade_recent.txt"); } }
	private static List<string> Recent { get { if (recent == null) { recent = new List<string>(); try { if (File.Exists(RecentPath)) foreach (string l in File.ReadAllLines(RecentPath)) { string k = l.Trim(); if (k.Length > 0 && !recent.Contains(k)) recent.Add(k); } } catch { } } return recent; } }
	private static void AddRecent(string key)
	{
		List<string> r = Recent; if (r.Count > 0 && r[0] == key) return; r.Remove(key); r.Insert(0, key); while (r.Count > 15) r.RemoveAt(r.Count - 1);
		try { Directory.CreateDirectory(Program.DataDir); File.WriteAllLines(RecentPath, r.ToArray()); } catch { }
	}

	// ── 메뉴 자리 잡기 ── 창이 가로로 넓으면 5칸, 아니면 3칸
	private int MenuW { get { return ClientSize.Width >= ClientSize.Height * 1.12f ? 720 : MiniGame.W; } }
	private bool Wd { get { return CW >= 700; } }
	private int Cols { get { return Wd ? 5 : 3; } }
	private int PerPage { get { return Cols * 3; } }
	private float GridY { get { return Wd ? 100f : 138f; } }
	private float CardH { get { return Wd ? 134f : 120f; } }
	private RectangleF CardRect(int k) { float gap = 8f, cw = (CW - 24f - gap * (Cols - 1)) / Cols; return new RectangleF(12f + (k % Cols) * (cw + gap), GridY + (k / Cols) * (CardH + gap), cw, CardH); }
	private RectangleF DayRect { get { return Wd ? new RectangleF(208f, 7f, CW - 208f - 134f, 46f) : new RectangleF(12f, 45f, CW - 24f, 48f); } }
	private RectangleF RankBtn { get { return new RectangleF(CW - 126f, 7f, 82f, 28f); } }
	private float TabW(int i) { return Wd ? 92f : (CW - 24f - 25f) / 6f; }
	private RectangleF TabRect(int i) { return new RectangleF(12f + i * (TabW(0) + 5f), Wd ? 63f : 102f, TabW(0), 27f); }
	private RectangleF PrevBtn { get { return new RectangleF(12f, 526f, 74f, 30f); } }
	private RectangleF NextBtn { get { return new RectangleF(CW - 86f, 526f, 74f, 30f); } }
	private static int tab = 1; private int selI = -1; private List<int> view = new List<int>(); private string viewSig = "";
	private List<int> View()
	{
		string sig = tab + ":" + games.Length + ":" + (tab == 0 ? string.Join(",", Recent.ToArray()) : "");
		if (sig != viewSig)
		{
			viewSig = sig; view = new List<int>();
			if (tab == 0) { foreach (string k in Recent) { int i = Array.FindIndex(games, m => m.Key == k); if (i >= 0) view.Add(i); } }
			else for (int i = 0; i < games.Length; i++) if (tab == 1 || CatOf(games[i].Key) == tab) view.Add(i);
		}
		return view;
	}
	private int Pages { get { return Math.Max(1, (View().Count + PerPage - 1) / PerPage); } }
	private void Turn(int d) { if (Pages > 1) { page = (page + d + Pages) % Pages; selI = -1; Sfx.Play("ui_click"); } }
	private void SetTab(int i) { if (i == tab) return; tab = i; page = 0; selI = -1; Sfx.Play("ui_click"); }
	private void OpenAt(int gi) { g = games[gi]; g.Reset(); WarmLater(); state = 1; Sfx.Play("ui_open"); }
	private void MenuTap(float x, float y)
	{
		for (int i = 0; i < TabName.Length; i++) if (TabRect(i).Contains(x, y)) { SetTab(i); return; }
		if (RankBtn.Contains(x, y)) { List<int> v0 = View(); OpenRank(v0.Count > 0 ? v0[Math.Min(v0.Count - 1, page * PerPage)] : 0); return; }
		if (dOk && DayRect.Contains(x, y)) { int di = Array.FindIndex(games, m => m.Key == dKey); if (di >= 0) { OpenAt(di); return; } }
		List<int> v = View(); for (int k = 0; k < PerPage; k++) { int q = page * PerPage + k; if (q < v.Count && CardRect(k).Contains(x, y)) { OpenAt(v[q]); return; } }
		if (Pages > 1) { if (PrevBtn.Contains(x, y)) Turn(-1); else if (NextBtn.Contains(x, y)) Turn(1); }
	}
	// 방향키로 카드를 고르고 Enter 로 열어요
	private void MenuKey(Keys k)
	{
		int n = View().Count;
		if (k == Keys.PageUp) { Turn(-1); return; } if (k == Keys.PageDown) { Turn(1); return; } if (n == 0) return;
		if (k == Keys.Left || k == Keys.Right || k == Keys.Up || k == Keys.Down)
		{
			if (selI < 0 || selI >= n) selI = Math.Min(n - 1, page * PerPage);
			else { int s = selI + (k == Keys.Left ? -1 : k == Keys.Right ? 1 : k == Keys.Up ? -Cols : Cols); if (s < 0) s = k == Keys.Up ? selI : n - 1; if (s >= n) s = k == Keys.Down ? selI : 0; selI = s; }
			page = selI / PerPage; Sfx.Play("tick"); return;
		}
		if ((k == Keys.Enter || k == Keys.Space) && selI >= 0 && selI < n) OpenAt(View()[selI]);
	}
	protected override void OnMouseWheel(MouseEventArgs e)
	{
		base.OnMouseWheel(e); if (e.Delta == 0) return; int d = e.Delta > 0 ? -1 : 1;
		if (state == 0) Turn(d); else if (state == 5) RankTurn(d);
	}

	// ── 오늘의 도전 ── 기록 파일을 매 프레임 읽지 않도록 잠깐씩 기억해 둬요
	private string dKey = "", dName = ""; private int dGoal; private bool dOk, dDone; private double dayAt = -99;
	private void Day() { if (tt >= dayAt && tt - dayAt < 5.0) return; dayAt = tt; try { dOk = Arcade.Today(out dKey, out dName, out dGoal, out dDone); } catch { dOk = false; } }
	private string DayGoal { get { return dGoal <= 1 ? "한 판 해 보기" : dGoal.ToString("N0") + "점 이상"; } }

	// ── 그리기 도구 ──
	private static void Rr(Graphics gr, RectangleF r, float rad, Color c) { using (GraphicsPath p = Gfx.Round(r, rad)) using (SolidBrush b = new SolidBrush(c)) gr.FillPath(b, p); }
	private static void RrPen(Graphics gr, RectangleF r, float rad, Color c, float w) { using (GraphicsPath p = Gfx.Round(r, rad)) using (Pen pn = new Pen(c, w)) gr.DrawPath(pn, p); }
	private static Color Al(int a, Color c) { return Color.FromArgb(Math.Max(0, Math.Min(255, a)), c.R, c.G, c.B); }
	private void Btn(Graphics gr, RectangleF r, string s, bool main, float hx = float.NaN)
	{
		bool hot = r.Contains(float.IsNaN(hx) ? inp.Mx : hx, inp.My); if (hot) r = new RectangleF(r.X - 1.5f, r.Y - 1f, r.Width + 3f, r.Height + 2f); float rad = Math.Min(r.Height / 2f, 16f);
		if (main) Rr(gr, new RectangleF(r.X, r.Y + 3f, r.Width, r.Height), rad, Color.FromArgb(120, 116, 58, 6)); else Rr(gr, new RectangleF(r.X, r.Y + 2f, r.Width, r.Height), rad, Color.FromArgb(60, 2, 4, 18));
		using (GraphicsPath p = Gfx.Round(r, rad))
		{
			if (main) using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(r.X, r.Y - 1f, r.Width, r.Height + 2f), Color.FromArgb(255, 255, hot ? 234 : 224, hot ? 142 : 116), Color.FromArgb(255, 255, hot ? 184 : 168, hot ? 76 : 56), 90f)) gr.FillPath(lb, p);
			else { using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(r.X, r.Y - 1f, r.Width, r.Height + 2f), Color.FromArgb(255, hot ? 82 : 62, hot ? 98 : 76, hot ? 158 : 130), Color.FromArgb(255, hot ? 62 : 44, hot ? 76 : 56, hot ? 132 : 104), 90f)) gr.FillPath(lb, p); using (Pen pn = new Pen(Color.FromArgb(hot ? 210 : 120, 180, 205, 255), 1.2f)) gr.DrawPath(pn, p); }
		}
		if (main) using (Pen hp = new Pen(Color.FromArgb(150, 255, 255, 255), 1.4f) { StartCap = LineCap.Round, EndCap = LineCap.Round }) gr.DrawLine(hp, r.X + rad, r.Y + 2.2f, r.Right - rad, r.Y + 2.2f);
		MiniGame.Txt(gr, s, r.Height < 34f ? 11f : 12.5f, 2, main ? Color.FromArgb(60, 38, 8) : Color.White, r.X, r.Y, r.Width, r.Height, StringAlignment.Center);
	}
	private void GameIcon(Graphics gr, MiniGame m, float cx, float cy, float max, float rot)
	{
		string n; Bitmap b = null; if (MiniGame.IconSpr.TryGetValue(m.Key, out n)) b = Spr.Get(n);
		if (b == null) { GraphicsState st = gr.Save(); gr.TranslateTransform(cx, cy); float k = max / 43f; gr.ScaleTransform(k, k); if (Math.Abs(rot) > 0.01f) gr.RotateTransform(rot); try { m.Icon(gr, 0f, 0f); } finally { gr.Restore(st); } return; }
		float h = max, w = h * b.Width / b.Height; if (w > max * 1.08f) { w = max * 1.08f; h = w * b.Height / b.Width; } Spr.Draw(gr, n, cx, cy, w, h, rot);
	}
	private static string ShortName(string s, float pt, float w) { return s.StartsWith("마룡이 ") && MiniGame.TxtW(s, pt, 2) > w ? s.Substring(4) : s; }
	private void Lobby(Graphics gr) { if (!Scene.Draw(gr, "lobby", CW, 0f, Scene.Lobby)) using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(0, -1, CW, MiniGame.H + 2), Color.FromArgb(14, 18, 54), Color.FromArgb(44, 56, 126), 90f)) gr.FillRectangle(lb, 0, 0, CW, MiniGame.H); }

	// ── 메뉴 ── 움직이지 않는 부분(배경·카드)은 한 장으로 그려 두고, 마우스가 올라간 카드와 버튼만 매번 그려요
	private MemBuf menuBuf; private string menuSig = ""; private float[] menuHv; private float menuT;
	private void DropMenu() { if (menuBuf != null) menuBuf.Dispose(); menuBuf = null; menuSig = ""; }
	private void PaintMenu(Graphics gr)
	{
		Day(); List<int> v = View(); if (page >= Pages) page = Pages - 1; if (page < 0) page = 0;
		int bestSum = 0; foreach (int b in best.Values) bestSum += b;
		string sig = CW + "/" + paintScale + "/" + page + "/" + viewSig + "/" + bestSum + "/" + playedN + "/" + (dOk ? dKey + dDone : "");
		if (menuBuf == null || sig != menuSig)
		{
			DropMenu(); menuSig = sig; menuBuf = new MemBuf(Math.Max(1, (int)Math.Round(CW * paintScale)), Math.Max(1, (int)Math.Round(MiniGame.H * paintScale))); menuBuf.Bmp.SetResolution(96f * paintScale, 96f * paintScale); Px.Keep keep = Px.Hold();
			try { using (Graphics q = Graphics.FromImage(menuBuf.Bmp)) { Px.Begin(q, menuBuf.Bits, menuBuf.W, menuBuf.H); Gfx.HQ(q); q.InterpolationMode = InterpolationMode.Bilinear; q.ScaleTransform(paintScale, paintScale); MenuBase(q, v); } } finally { Px.Back(keep); }
		}
		if (!Px.CopyBg(gr, menuBuf.Bmp, 0f, 0f)) { InterpolationMode im = gr.InterpolationMode; gr.InterpolationMode = InterpolationMode.NearestNeighbor; gr.DrawImage(menuBuf.Bmp, new RectangleF(0, 0, CW, MiniGame.H), new RectangleF(0, 0, menuBuf.W, menuBuf.H), GraphicsUnit.Pixel); gr.InterpolationMode = im; }
		// 오늘의 도전
		if (dOk)
		{
			RectangleF r = DayRect; bool hot = r.Contains(inp.Mx, inp.My); Color c = dDone ? TabCol[2] : TabCol[0]; MiniGame dm = games.FirstOrDefault(m => m.Key == dKey);
			using (GraphicsPath p = Gfx.Round(r, 15f)) { using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(r.X - 1f, r.Y, r.Width + 2f, r.Height), Theme.Mix(Color.FromArgb(30, 34, 82), c, hot ? 0.5 : 0.36), Color.FromArgb(30, 34, 82), 0f)) gr.FillPath(lb, p); using (Pen pn = new Pen(Al(hot ? 255 : 190, c), hot ? 2f : 1.4f)) gr.DrawPath(pn, p); }
			Rr(gr, new RectangleF(r.X + 6f, r.Y + 5f, r.Height - 10f, r.Height - 10f), 11f, Color.FromArgb(110, 8, 10, 34)); if (dm != null) GameIcon(gr, dm, r.X + 6f + (r.Height - 10f) / 2f, r.Y + r.Height / 2f, r.Height - 17f, hot ? (float)Math.Sin(tt * 9) * 6f : 0f);
			float tx = r.X + r.Height + 4f, gw = MiniGame.TxtW(dDone ? "완료!" : DayGoal, 11f, 2) + 22f; MiniGame.Txt(gr, "오늘의 도전" + (Arcade.Streak >= 2 ? " · " + Arcade.Streak + "번 연속 성공" : ""), 9f, 2, c, tx, r.Y + 4f, r.Width - gw - r.Height - 14f, 17f, StringAlignment.Near);
			MiniGame.Txt(gr, dName, 13f, 2, Color.White, tx, r.Y + 19f, r.Width - gw - r.Height - 14f, 23f, StringAlignment.Near);
			RectangleF gp = new RectangleF(r.Right - gw - 9f, r.Y + (r.Height - 26f) / 2f, gw, 26f); Rr(gr, gp, 13f, Al(255, c)); MiniGame.Txt(gr, dDone ? "완료!" : DayGoal, 11f, 2, Color.FromArgb(44, 30, 8), gp.X, gp.Y, gp.Width, gp.Height, StringAlignment.Center);
		}
		// 갈래 고르기
		for (int i = 0; i < TabName.Length; i++)
		{
			RectangleF r = TabRect(i); bool on = i == tab, hot = r.Contains(inp.Mx, inp.My); Rr(gr, r, 13f, on ? TabCol[i] : Color.FromArgb(hot ? 74 : 38, 200, 215, 255)); if (!on && i >= 2) Rr(gr, new RectangleF(r.X + r.Width / 2f - 7f, r.Bottom - 4.5f, 14f, 2.4f), 1.2f, Al(200, TabCol[i]));
			MiniGame.Txt(gr, TabName[i], 10.5f, 2, on ? Color.FromArgb(40, 28, 10) : Color.FromArgb(hot ? 255 : 220, 255, 255, 255), r.X, r.Y - (on || i < 2 ? 0f : 1f), r.Width, r.Height, StringAlignment.Center);
		}
		// 마우스가 올라간 카드 · 방향키로 고른 카드
		float mdt = (float)Math.Min(0.05, Math.Max(0.0, tt - menuT)); menuT = (float)tt; if (menuHv == null || menuHv.Length != PerPage) menuHv = new float[PerPage];
		for (int k = 0; k < PerPage; k++)
		{
			int q = page * PerPage + k; if (q >= v.Count) { menuHv[k] = 0f; continue; } RectangleF r = CardRect(k); bool hot = r.Contains(inp.Mx, inp.My), sel = q == selI; if (hot && inp.MouseMoved) { selI = -1; }
			menuHv[k] += ((hot || sel ? 1f : 0f) - menuHv[k]) * Math.Min(1f, mdt * 16f); if (menuHv[k] > 0.02f) DrawCard(gr, r, v[q], menuHv[k]);
		}
		inp.MouseMoved = false;
		if (Pages > 1)
		{
			Btn(gr, PrevBtn, "◀ 이전", false); Btn(gr, NextBtn, "다음 ▶", false); float dx = CW / 2f - (Pages - 1) * 9f;
			for (int i = 0; i < Pages; i++) { bool on = i == page; float dr = on ? 4.6f : 3f; using (SolidBrush b = new SolidBrush(on ? TabCol[tab] : Color.FromArgb(110, 255, 255, 255))) gr.FillEllipse(b, dx + i * 18f - dr, 541f - dr, dr * 2f, dr * 2f); }
		}
		{ RectangleF r = RankBtn; bool hot = r.Contains(inp.Mx, inp.My); Rr(gr, r, 14f, Color.FromArgb(hot ? 120 : 74, 255, 208, 104)); if (Spr.Get("ms_ui_cup") != null) Spr.Draw(gr, "ms_ui_cup", r.X + 19f, r.Y + 14f, 20f, 21.6f, hot ? (float)Math.Sin(tt * 10) * 7f : 0f); MiniGame.Txt(gr, "랭킹", 11f, 2, Color.FromArgb(255, 238, 180), r.X + 31f, r.Y, r.Width - 34f, r.Height, StringAlignment.Center); }
	}
	private void MenuBase(Graphics gr, List<int> v)
	{
		Lobby(gr); Image mi = Program.BaseMascotImage(); float mh = Wd ? 44f : 34f, mw = mi == null ? 0f : mh * mi.Width / mi.Height; if (mi != null) Px.Img(gr, mi, 12f, Wd ? 6f : 4f, mw, mh);
		MiniGame.Txt(gr, "마룡이 오락실", Wd ? 17f : 16.5f, 2, Color.White, 16f + mw, Wd ? 5f : 4f, 190f, Wd ? 28f : 34f, StringAlignment.Near); if (Wd) MiniGame.Txt(gr, "게임 " + games.Length + "가지", 9f, 1, Color.FromArgb(170, 200, 214, 255), 17f + mw, 31f, 150f, 18f, StringAlignment.Near);
		if (v.Count == 0) MiniGame.Txt(gr, "아직 해 본 게임이 없어요\n'전체'에서 마음에 드는 게임을 골라 보세요", 12f, 1, Color.FromArgb(210, 255, 255, 255), 20f, GridY + 120f, CW - 40f, 60f, StringAlignment.Center, true);
		for (int k = 0; k < PerPage; k++) { int q = page * PerPage + k; if (q < v.Count) DrawCard(gr, CardRect(k), v[q], 0f); }
		if (!hiddenOpen) MiniGame.Txt(gr, "비밀 게임 1가지 · 모든 게임을 한 번씩 해 보면 열려요 (" + playedN + " / " + totalN + ")", 9f, 1, Color.FromArgb(200, 255, 226, 140), 0, Pages > 1 ? 558f : 530f, CW, 18f, StringAlignment.Center);
		MiniGame.Txt(gr, "방향키 · Enter 로 고르기  ·  휠로 넘기기  ·  M 소리  ·  Esc 닫기", 9f, 0, Color.FromArgb(140, 220, 228, 255), 0, 577f, CW, 18f, StringAlignment.Center);
	}
	private void DrawCard(Graphics gr, RectangleF r, int gi, float hv)
	{
		MiniGame m = games[gi]; Color c = TabCol[CatOf(m.Key)]; if (hv > 0f) r = new RectangleF(r.X - 3.5f * hv, r.Y - 5f * hv, r.Width + 7f * hv, r.Height + 7f * hv); bool today = dOk && m.Key == dKey, has = best.ContainsKey(m.Key) && best[m.Key] > 0;
		Rr(gr, new RectangleF(r.X + 1f, r.Y + 4f + 3f * hv, r.Width - 2f, r.Height), 17f, Color.FromArgb((int)(70 + 50 * hv), 2, 4, 20));
		using (GraphicsPath p = Gfx.Round(r, 17f))
		{
			Color t0 = Theme.Mix(Color.FromArgb(38, 44, 100), c, 0.44 + 0.14 * hv), t1 = Theme.Mix(Color.FromArgb(32, 37, 88), c, 0.10 + 0.06 * hv);
			using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(r.X, r.Y - 1f, r.Width, r.Height + 2f), t0, t1, 90f)) { Blend bl = new Blend(3); bl.Positions = new float[] { 0f, 0.62f, 1f }; bl.Factors = new float[] { 0f, 0.86f, 1f }; lb.Blend = bl; gr.FillPath(lb, p); }
			using (Pen pn = new Pen(hv > 0.4f ? Al((int)(120 + 135 * hv), Color.FromArgb(255, 230, 140)) : Color.FromArgb(58, 220, 230, 255), 1.2f + 1f * hv)) gr.DrawPath(pn, p);
		}
		float ah = r.Height * 0.53f, cy = r.Y + ah * 0.55f; using (SolidBrush b = new SolidBrush(Color.FromArgb(34, 255, 255, 255))) gr.FillEllipse(b, r.X + r.Width * 0.62f - ah * 0.52f, cy - ah * 0.46f, ah * 1.04f, ah * 0.96f);
		if (m.Mascot != null) { float mh = ah * 0.84f, mw = mh * m.Mascot.Width / m.Mascot.Height; Px.Img(gr, m.Mascot, r.X + r.Width * 0.29f - mw / 2f, cy - mh / 2f - 2f * hv, mw, mh); }
		GameIcon(gr, m, r.X + r.Width * 0.70f, cy - 2f * hv, ah * (0.78f + 0.06f * hv), hv > 0.02f ? hv * (float)Math.Sin(tt * 9) * 6f : 0f);
		string nm = ShortName(m.Name, 11.5f, r.Width - 6f); MiniGame.Txt(gr, nm, 11.5f, 2, Color.White, r.X + 3f, r.Y + ah + 7f, r.Width - 6f, 22f, StringAlignment.Center);
		if (Wd && MiniGame.TxtW(m.Desc, 8.5f, 0) < (r.Width - 10f) * 1.28f) MiniGame.Txt(gr, m.Desc, 8.5f, 0, Color.FromArgb(185, 232, 238, 255), r.X + 5f, r.Y + ah + 27f, r.Width - 10f, 16f, StringAlignment.Center);
		MiniGame.Txt(gr, has ? "★ " + best[m.Key].ToString("N0") + "점" : "첫 도전!", 9.5f, has ? 2 : 1, has ? Color.FromArgb(255, 220, 110) : Color.FromArgb(150, 220, 230, 255), r.X + 4f, r.Bottom - 22f, r.Width - 8f, 17f, StringAlignment.Center);
		if (today) { RectangleF b = new RectangleF(r.X + r.Width / 2f - 26f, r.Y - 6f, 52f, 17f); Rr(gr, b, 8.5f, dDone ? TabCol[2] : TabCol[0]); MiniGame.Txt(gr, dDone ? "성공" : "오늘", 8.5f, 2, Color.FromArgb(48, 30, 6), b.X, b.Y, b.Width, b.Height, StringAlignment.Center); }
	}

	// ── 랭킹 ──
	private RectangleF RkPrev { get { return new RectangleF(26, 78, 48, 34); } }
	private RectangleF RkNext { get { return new RectangleF(326, 78, 48, 34); } }
	private RectangleF RkBack { get { return new RectangleF(120, 532, 160, 40); } }
	private void PaintRank(Graphics gr)
	{
		Lobby(gr); GraphicsState ox = gr.Save(); gr.TranslateTransform((CW - MiniGame.W) / 2f, 0f); MiniGame m5 = games[rkIdx]; string key5 = m5.Key; int st5 = Rank.Status(key5); Color c = TabCol[CatOf(key5)];
		if (Spr.Get("ms_ui_cup") != null) { Spr.Draw(gr, "ms_ui_cup", MiniGame.W / 2f - 88f, 50f, 27f, 29f, 0f); Spr.Draw(gr, "ms_ui_cup", MiniGame.W / 2f + 88f, 50f, 27f, 29f, 0f); }
		MiniGame.Txt(gr, "명예의 전당", 20f, 2, Color.White, 0, 30, MiniGame.W, 40, StringAlignment.Center);
		Rr(gr, new RectangleF(84f, 78f, MiniGame.W - 168f, 34f), 17f, Al(66, c)); MiniGame.Txt(gr, m5.Name, 14f, 2, Theme.Mix(c, Color.White, 0.45), 88, 78, MiniGame.W - 176, 34, StringAlignment.Center); Btn(gr, RkPrev, "◀", false); Btn(gr, RkNext, "▶", false);
		List<KeyValuePair<string, int>> rows = Rank.On && st5 == 2 ? Rank.Get(key5) : LoadBoard(key5);
		string sub = !Rank.On ? "이 PC의 기록 (랭킹 서버가 연결되면 전체 순위가 나와요)" : (st5 == 1 ? "전체 순위를 불러오는 중..." : (st5 == 2 ? "전체 TOP 10 (온라인)" : (st5 == 3 ? "서버에 연결하지 못했어요 · 이 PC의 기록이에요" : "")));
		MiniGame.Txt(gr, sub, 9.5f, 1, Color.FromArgb(200, 214, 224, 255), 0, 117, MiniGame.W, 20, StringAlignment.Center);
		Color[] medal = { Color.FromArgb(255, 208, 80), Color.FromArgb(208, 218, 234), Color.FromArgb(230, 158, 104) };
		for (int i = 0; i < 10; i++)
		{
			float ry = 142f + i * 38f; RectangleF rr = new RectangleF(26, ry, 348, 34); bool has = i < rows.Count, top = has && i < 3; Rr(gr, rr, 12f, top ? Theme.Mix(Color.FromArgb(38, 44, 104), medal[i], 0.24) : Color.FromArgb(has ? 58 : 26, 170, 190, 255)); if (top) RrPen(gr, rr, 12f, Al(150, medal[i]), 1.2f);
			Color mc = i < 3 ? medal[i] : Color.FromArgb(150, 170, 210); using (SolidBrush mb = new SolidBrush(Al(has ? 255 : 80, mc))) gr.FillEllipse(mb, 35, ry + 5, 24, 24); MiniGame.Txt(gr, (i + 1).ToString(), 10.5f, 2, Color.FromArgb(has ? 255 : 150, 30, 26, 54), 35, ry + 5, 24, 24, StringAlignment.Center);
			if (has) { MiniGame.Txt(gr, rows[i].Key, 12.5f, i < 3 ? 2 : 1, Color.White, 72, ry + 3, 176, 28, StringAlignment.Near); MiniGame.Txt(gr, rows[i].Value.ToString("N0") + "점", 12.5f, 2, i < 3 ? mc : Color.FromArgb(235, 255, 255, 255), 236, ry + 3, 128, 28, StringAlignment.Far); }
			else MiniGame.Txt(gr, "비어 있어요", 10f, 0, Color.FromArgb(80, 220, 230, 255), 72, ry + 3, 176, 28, StringAlignment.Near);
		}
		Btn(gr, RkBack, "게임 메뉴", false); gr.Restore(ox);
	}

	// ── 위쪽 오른쪽 버튼 ── 0 소리 · 1 가로/세로 · 2 일시정지
	private readonly int[] icons = new int[3]; private int iconN;
	private void Icons() { iconN = 0; icons[iconN++] = 0; if ((state == 1 || state == 2 || state == 3) && g != null) { if (g.WideCap) icons[iconN++] = 1; if (state == 2) icons[iconN++] = 2; } }
	private RectangleF IconR(int i) { return new RectangleF(CW - 38f - 34f * i, 7f, 30f, 28f); }
	private float IconsLeft { get { Icons(); return IconR(iconN - 1).X; } }
	private bool IconTap(float x, float y)
	{
		Icons(); for (int i = 0; i < iconN; i++) { RectangleF r = IconR(i); r.Inflate(2f, 5f); if (!r.Contains(x, y)) continue; if (icons[i] == 0) { Sfx.GameOn = !Sfx.GameOn; if (Sfx.GameOn) Sfx.Play("ok"); } else if (icons[i] == 1) ToggleOrient(); else if (introT <= 0f && finT <= 0f) { paused = !paused; Sfx.Play("ui_click"); } return true; }
		return false;
	}
	private void DrawIcons(Graphics gr)
	{
		Icons(); float hx = inp.Mx + POX;
		for (int i = 0; i < iconN; i++)
		{
			RectangleF r = IconR(i); bool hot = r.Contains(hx, inp.My); Rr(gr, r, 10f, hot ? Color.FromArgb(200, 60, 78, 140) : Color.FromArgb(128, 10, 16, 40)); float x = r.X + 15f, y = r.Y + 14f; int k = icons[i]; bool on = k != 0 || (Sfx.GameOn && Program.SoundOn); Color c = Color.FromArgb(on ? 240 : 140, 255, 255, 255);
			if (k == 0)
			{
				using (SolidBrush b = new SolidBrush(c)) gr.FillPolygon(b, new PointF[] { new PointF(x - 10f, y - 3f), new PointF(x - 5.5f, y - 3f), new PointF(x + 0.5f, y - 7.5f), new PointF(x + 0.5f, y + 7.5f), new PointF(x - 5.5f, y + 3f), new PointF(x - 10f, y + 3f) });
				using (Pen p = new Pen(c, 1.6f) { StartCap = LineCap.Round, EndCap = LineCap.Round }) { if (on) { gr.DrawArc(p, x - 1f, y - 4.5f, 7f, 9f, -60, 120); gr.DrawArc(p, x + 1f, y - 7.5f, 10f, 15f, -60, 120); } else { gr.DrawLine(p, x + 4f, y - 3.5f, x + 10.5f, y + 3.5f); gr.DrawLine(p, x + 10.5f, y - 3.5f, x + 4f, y + 3.5f); } }
			}
			else if (k == 1) { bool w = CW > MiniGame.W; using (Pen p = new Pen(c, 1.7f)) gr.DrawPath(p, w ? RotW(x, y) : RotP(x, y)); }
			else using (SolidBrush b = new SolidBrush(introT > 0f || finT > 0f ? Al(90, c) : c)) { if (paused) gr.FillPolygon(b, new PointF[] { new PointF(x - 4.5f, y - 7f), new PointF(x + 7f, y), new PointF(x - 4.5f, y + 7f) }); else { gr.FillRectangle(b, x - 6f, y - 6.5f, 4.2f, 13f); gr.FillRectangle(b, x + 1.8f, y - 6.5f, 4.2f, 13f); } }
		}
		if (orientPend && g != null && state == 2) MiniGame.TxtP(gr, MiniGame.WantWide ? "다음 판부터 세로 화면" : "다음 판부터 가로 화면", 10.5f, 2, Color.FromArgb(255, 236, 150), CW / 2f, 560f, 190);
	}
	private static GraphicsPath rotW, rotP;
	private static GraphicsPath RotW(float x, float y) { if (rotW != null) rotW.Dispose(); rotW = Gfx.Round(new RectangleF(x - 10f, y - 6f, 20f, 12f), 2.5f); return rotW; }
	private static GraphicsPath RotP(float x, float y) { if (rotP != null) rotP.Dispose(); rotP = Gfx.Round(new RectangleF(x - 6f, y - 10f, 12f, 20f), 2.5f); return rotP; }

	// ── 3·2·1·시작! ──
	private void PaintIntro(Graphics gr)
	{
		bool go = introNum <= 0; float cx = CW / 2f, cy = 262f, ph = Math.Max(0f, Math.Min(1f, go ? introT / 0.6f : ((introT - 0.6f) % 0.65f) / 0.65f)); Px.Fill(gr, Color.FromArgb(go ? (int)(96 * ph) : 96, 6, 8, 26), 0, 0, CW, MiniGame.H);
		if (go) { float sc = 1f + 0.55f * ph * ph; int a = (int)(255 * Math.Min(1f, ph * 3f)); MiniGame.Txt(gr, "시작!", 38f * sc, 2, Color.FromArgb(a * 120 / 255, 20, 10, 0), 3f, cy - 57f, CW, 120, StringAlignment.Center); MiniGame.Txt(gr, "시작!", 38f * sc, 2, Color.FromArgb(a, 255, 220, 100), 0, cy - 60f, CW, 120, StringAlignment.Center); return; }
		const float R = 62f; using (SolidBrush b = new SolidBrush(Color.FromArgb(214, 20, 26, 66))) gr.FillEllipse(b, cx - R, cy - R, R * 2f, R * 2f); using (Pen p = new Pen(Color.FromArgb(60, 255, 255, 255), 7f)) gr.DrawEllipse(p, cx - R, cy - R, R * 2f, R * 2f);
		if (ph > 0.01f) using (Pen p = new Pen(Color.FromArgb(255, 255, 208, 90), 7f) { StartCap = LineCap.Round, EndCap = LineCap.Round }) gr.DrawArc(p, cx - R, cy - R, R * 2f, R * 2f, -90f, 360f * ph);
		float k = Math.Max(0f, (ph - 0.7f) / 0.3f); MiniGame.Txt(gr, introNum.ToString(), 44f * (1f + 0.5f * k * k), 2, Color.White, cx - 90f, cy - 62f, 180f, 120f, StringAlignment.Center); MiniGame.TxtP(gr, g.Name, 13f, 2, Color.White, cx, cy + R + 30f, 170);
	}
	private void PaintFin(Graphics gr)
	{
		float u = Math.Min(1f, (1.25f - finT) / 0.22f), e = 1f - (1f - u) * (1f - u), sc = 2f - e; Px.Fill(gr, Color.FromArgb((int)(120 * u), 6, 8, 26), 0, 0, CW, MiniGame.H);
		using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(-1f, 0, CW + 2f, 10f), Color.Transparent, Color.Transparent, 0f)) { ColorBlend cb = new ColorBlend(3); cb.Colors = new Color[] { Color.FromArgb(0, 16, 20, 60), Color.FromArgb((int)(225 * u), 16, 20, 60), Color.FromArgb(0, 16, 20, 60) }; cb.Positions = new float[] { 0f, 0.5f, 1f }; lb.InterpolationColors = cb; gr.FillRectangle(lb, 0f, 224f, CW, 126f); }
		MiniGame.Txt(gr, "끝!", 34f * sc, 2, Color.FromArgb(255, 220, 100), 0, 226f, CW, 84, StringAlignment.Center); if (u >= 1f) MiniGame.Txt(gr, g.Score.ToString("N0") + "점", 16f, 2, Color.White, 0, 306f, CW, 30, StringAlignment.Center);
	}

	// ── 일시정지 ── 계속하기 · 처음부터 · 게임 메뉴
	private RectangleF PauseBtn(int i) { return new RectangleF(CW / 2f - 118f, 234f + i * 55f, 236f, 45f); }
	private void PaintPause(Graphics gr)
	{
		float hx = inp.Mx + POX; Px.Fill(gr, Color.FromArgb(176, 6, 8, 26), 0, 0, CW, MiniGame.H); Card(gr, new RectangleF(CW / 2f - 150f, 146f, 300f, 268f));
		MiniGame.Txt(gr, "잠깐 멈췄어요", 20f, 2, Color.White, CW / 2f - 150f, 160f, 300f, 38f, StringAlignment.Center); MiniGame.Txt(gr, "아무 키나 누르면 바로 이어져요", 10.5f, 1, Color.FromArgb(210, 200, 216, 255), CW / 2f - 150f, 198f, 300f, 22f, StringAlignment.Center);
		Btn(gr, PauseBtn(0), "계속하기", true, hx); Btn(gr, PauseBtn(1), "처음부터 다시", false, hx); Btn(gr, PauseBtn(2), gated ? "다음 게임" : "게임 메뉴", false, hx);
	}
	private void PauseTap(float x, float y)
	{
		if (PauseBtn(1).Contains(x, y)) { paused = false; StartGame(); return; } if (PauseBtn(2).Contains(x, y)) { paused = false; GoMenu(); return; }
		paused = false; mouseHeld = false; if (tb.Visible) tb.Focus();
	}

	// ── 이름 적기 (순위에 들었을 때) ──
	private void PlaceTb()
	{
		// 이름 칸은 카드 안에, 공문 타자의 입력칸은 게임이 정한 자리에 (예전엔 이름 칸이 카드 밖 왼쪽 아래에 있었어요)
		try { if (tb == null) return; if (state == 4) tb.SetBounds(gx + (int)((POX + 104f) * S), gy + (int)(214f * S), (int)(192f * S), (int)(34f * S)); else tb.SetBounds(gx + (int)(20 * S), gy + (int)((g != null ? g.InputY : 516f) * S), (int)(360 * S), (int)(34 * S)); } catch { }
	}
	private void PaintName(Graphics gr)
	{
		float cx = MiniGame.W / 2f;
		if (newRecord) { Spr.Draw(gr, "ms_cray", cx, 108f, 330f, 330f, (float)(tt * 25) % 360f); float cp = 1f + 0.04f * (float)Math.Sin(tt * 6); Spr.Draw(gr, "ms_cf", cx, 86f, 350f * cp, 350f * cp * 198f / 300f, 0f); }
		Card(gr, new RectangleF(22f, 62f, MiniGame.W - 44f, 420f));
		if (newRecord)
		{
			float wob = (float)Math.Sin(tt * 4) * 4f; Spr.Draw(gr, "ms_glow", 54f, 92f + wob, 80f, 80f, wob); Spr.Draw(gr, "ms_glow", MiniGame.W - 54f, 92f - wob, -80f, 80f, -wob); Spr.Draw(gr, "ms_rib", cx, 84f, 250f, 118f, 0f);
			MiniGame.Txt(gr, "신기록!", 26f, 2, Color.FromArgb(150, 8, 30, 100), 1.5f, 46.5f, MiniGame.W, 50, StringAlignment.Center); MiniGame.Txt(gr, "신기록!", 26f, 2, Color.White, 0, 45f, MiniGame.W, 50, StringAlignment.Center);
		}
		else { Spr.Draw(gr, "ms_crn", cx, 52f, 52f, 42f, (float)Math.Sin(tt * 3) * 4f); MiniGame.Txt(gr, "랭킹 진입!", 24f, 2, Color.FromArgb(255, 218, 100), 0, 74f, MiniGame.W, 44, StringAlignment.Center); }
		MiniGame.Txt(gr, pendScore.ToString("N0") + "점", 30f, 2, Color.White, 0, 122f, MiniGame.W, 46, StringAlignment.Center); MiniGame.Txt(gr, g.Name, 10.5f, 1, Color.FromArgb(190, 214, 224, 255), 0, 166f, MiniGame.W, 18, StringAlignment.Center);
		MiniGame.Txt(gr, "이름을 적어 주세요 (8글자까지)", 12f, 2, Color.FromArgb(205 + (int)(50 * Math.Sin(tt * 5)), 150, 240, 212), 0, 188f, MiniGame.W, 22, StringAlignment.Center); RrPen(gr, new RectangleF(100f, 210f, 200f, 42f), 9f, Color.FromArgb(220, 255, 214, 100), 2f); Rr(gr, new RectangleF(101f, 211f, 198f, 40f), 8f, Color.White);
		// 다른 사람들 기록: 온라인 순위(받아오면) 또는 이 PC의 기록 위에 내 점수가 어디 끼는지 미리 보여 줘요
		bool onl = Rank.On && Rank.Status(g.Key) == 2; List<KeyValuePair<string, int>> pv = new List<KeyValuePair<string, int>>(onl ? Rank.Get(g.Key) : LoadBoard(g.Key));
		MiniGame.Txt(gr, onl ? "다른 사람들 기록 (온라인 TOP)" : (Rank.On && Rank.Status(g.Key) == 1 ? "다른 사람들 기록을 불러오는 중…" : (Rank.On ? "서버에 연결하지 못했어요 · 이 PC의 기록" : "이 PC의 기록")), 9.5f, 1, Color.FromArgb(210, 176, 204, 255), 0, 260f, MiniGame.W, 18, StringAlignment.Center);
		int mi = 0; while (mi < pv.Count && pv[mi].Value >= pendScore) mi++; pv.Insert(mi, new KeyValuePair<string, int>("(나) 이름 입력 중", pendScore));
		for (int i = 0; i < Math.Min(7, pv.Count); i++) RankRow(gr, new RectangleF(40f, 281f + i * 19f, MiniGame.W - 80f, 18f), i, pv[i].Key, pv[i].Value, i == mi, 10f);
		Btn(gr, OkBtn, "등록하기", true); if (Rank.On) MiniGame.Txt(gr, "온라인 랭킹에도 올라가요", 9.5f, 0, Color.FromArgb(200, 255, 226, 140), 0, 488f, MiniGame.W, 18, StringAlignment.Center);
	}
	private static void RankRow(Graphics gr, RectangleF r, int i, string name, int score, bool me, float pt)
	{
		if (me) { Rr(gr, r, r.Height / 2f, Color.FromArgb(84, 120, 230, 190)); RrPen(gr, r, r.Height / 2f, Color.FromArgb(170, 140, 235, 200), 1f); } Color tc = me ? Color.FromArgb(160, 250, 218) : (i == 0 ? Color.FromArgb(255, 222, 116) : Color.White);
		MiniGame.Txt(gr, (i + 1).ToString(), pt, 2, i < 3 ? Color.FromArgb(255, 222, 116) : Color.FromArgb(190, 255, 255, 255), r.X + 6f, r.Y, 22f, r.Height, StringAlignment.Center); MiniGame.Txt(gr, name, pt, i == 0 || me ? 1 : 0, tc, r.X + 34f, r.Y, 170f, r.Height, StringAlignment.Near); MiniGame.Txt(gr, score.ToString("N0") + "점", pt, 1, tc, r.Right - 106f, r.Y, 98f, r.Height, StringAlignment.Far);
	}

	// ── 결과 ──
	private void PaintResult(Graphics gr)
	{
		float cx = MiniGame.W / 2f, el = (float)Math.Max(0.0, tt - stSince); Day(); if (dOk && dKey == g.Key && dayAt < stSince) dayAt = -99;
		if (newRecord) Spr.Draw(gr, "ms_cray", cx, 118f, 320f, 320f, (float)(tt * 22) % 360f); Card(gr, new RectangleF(22f, 96f, MiniGame.W - 44f, 362f));
		{ float wob = (float)Math.Sin(tt * 4) * 4f; string cp = newRecord ? "ms_ch0" : ((prevBest <= 0 || g.Score * 10 >= prevBest * 5) ? "ms_ch5" : (g.Score <= 0 ? "ms_ch4" : "ms_ch2")), cq = newRecord ? "ms_ch3" : (cp == "ms_ch5" ? "ms_ch1" : cp); if (newRecord) { Spr.Draw(gr, cp, 56f, 92f + wob, 82f, 84f, 0f); Spr.Draw(gr, cq, MiniGame.W - 56f, 92f - wob, -82f, 82f, 0f); } else { Spr.Draw(gr, cp, 52f, 94f, 70f, 72f, 0f); Spr.Draw(gr, cq, MiniGame.W - 52f, 94f, -70f, 72f, 0f); } }
		float ratio = newRecord ? 1f : (prevBest > 0 ? g.Score / (float)prevBest : 0.5f); int ns = newRecord ? 3 : (ratio >= 0.7f ? 2 : (ratio >= 0.35f ? 1 : 0));
		for (int si = 0; si < 3; si++)
		{
			float u = Math.Max(0f, Math.Min(1f, (el - 0.35f - si * 0.18f) / 0.22f)), pop = si < ns ? (u <= 0f ? 0f : 1f + 0.9f * (1f - u) * (1f - u)) : 1f; Spr.Draw(gr, "ms_ui_st2", cx + (si - 1) * 40f, 52f - (si == 1 ? 5f : 0f), 32f, 31f, 0f);   // 별이 하나씩 톡톡 채워져요
			if (si < ns && pop > 0f) { float k = pop * (newRecord && u >= 1f ? 1f + 0.05f * (float)Math.Sin(tt * 6 + si) : 1f); Spr.Draw(gr, "ms_ui_st1", cx + (si - 1) * 40f, 52f - (si == 1 ? 5f : 0f), 34f * k, 33f * k, 0f); }
		}
		if (newRecord) { Spr.Draw(gr, "ms_rib", cx, 114f, 194f, 92f, 0f); MiniGame.Txt(gr, "신기록!", 21f, 2, Color.FromArgb(150, 8, 30, 100), 1f, 84f, MiniGame.W, 40, StringAlignment.Center); MiniGame.Txt(gr, "신기록!", 21f, 2, Color.White, 0, 83f, MiniGame.W, 40, StringAlignment.Center); } else MiniGame.Txt(gr, "끝!", 22f, 2, Color.White, 0, 108, MiniGame.W, 40, StringAlignment.Center);
		float cu = Math.Min(1f, el / 0.6f); cu = 1f - (1f - cu) * (1f - cu) * (1f - cu); MiniGame.Txt(gr, ((int)Math.Round(g.Score * cu)).ToString("N0") + "점", 34f, 2, Color.White, 0, 148, MiniGame.W, 54, StringAlignment.Center);
		bool day = dOk && dKey == g.Key; string sub = newRecord ? (prevBest > 0 ? "이전 최고 " + prevBest.ToString("N0") + "점 → +" + (g.Score - prevBest).ToString("N0") + "점!" : "첫 기록이에요!") : (prevBest > g.Score ? "최고 기록까지 " + (prevBest - g.Score).ToString("N0") + "점" : ""); if (day) sub += (sub.Length > 0 ? "  ·  " : "") + (dDone ? "오늘의 도전 성공!" : "오늘의 도전은 " + DayGoal);
		MiniGame.Txt(gr, sub, 11f, 1, Color.FromArgb(255, 255, 218, 104), 30, 202, MiniGame.W - 60, 22, StringAlignment.Center); using (Pen dp = new Pen(Color.FromArgb(60, 190, 215, 255), 1f)) gr.DrawLine(dp, 46f, 234f, MiniGame.W - 46f, 234f);
		MiniGame.Txt(gr, g.Name + "  TOP 5", 10.5f, 1, Color.FromArgb(200, 176, 204, 255), 0, 240, MiniGame.W, 20, StringAlignment.Center);
		if (board.Count == 0) MiniGame.Txt(gr, "아직 순위에 오른 기록이 없어요", 11f, 1, Color.FromArgb(150, 220, 230, 255), 0, 306, MiniGame.W, 24, StringAlignment.Center);
		for (int i = 0; i < board.Count; i++) RankRow(gr, new RectangleF(38f, 264f + i * 27f, MiniGame.W - 76f, 24f), i, board[i].Key, board[i].Value, board[i].Key == thisKey && board[i].Value == g.Score, 11f);
		if (quipG != g || quipS != g.Score) { quip = Quips.Get(g.Key, g.Score, newRecord); quipG = g; quipS = g.Score; Bond.Game(); }
		MiniGame.Txt(gr, quip, 11f, 1, Color.FromArgb(225, 255, 255, 255), 38, 404, MiniGame.W - 76, 48, StringAlignment.Center, true);
		Btn(gr, ListBtn, gated ? "다음 게임" : "게임 메뉴", false); Btn(gr, AgainBtn, "다시 하기", true);
	}

	// ── 게임 시작 전 설명 카드 ──
	private string hlKey = ""; private float hlPt, hlLh, hlH; private readonly List<List<string>> hlText = new List<List<string>>(); private readonly List<string> hlChip = new List<string>();
	private const string Circ = "①②③④⑤⑥⑦⑧";
	private void HelpLayout(MiniGame m, float tw, float maxH)
	{
		string k = m.Key + "|" + m.Help + "|" + maxH; if (k == hlKey) return; hlKey = k; List<string> raw = new List<string>();
		foreach (string l0 in (m.Help ?? "").Split('\n')) { string l = l0.Trim(); int st = 0; for (int i = 1; i <= l.Length; i++) if (i == l.Length || Circ.IndexOf(l[i]) >= 0) { string p = l.Substring(st, i - st).Trim().TrimEnd('→', '·', ' ').Trim(); if (p.Length > 0) raw.Add(p); st = i; } }   // 한 줄에 ①②가 같이 있으면 단계마다 줄을 나눠요
		foreach (float pt in new float[] { 11.5f, 11f, 10.5f, 10f, 9.5f, 9f })
		{
			hlPt = pt; Font f = Theme.F(pt, 0); hlLh = pt * 1.72f + 1f; hlText.Clear(); hlChip.Clear(); hlH = 0f;
			foreach (string r in raw) { bool c = Circ.IndexOf(r[0]) >= 0; hlChip.Add(c ? (Circ.IndexOf(r[0]) + 1).ToString() : null); List<string> w = Gfx.WrapWords(c ? r.Substring(1).Trim() : r, f, tw); hlText.Add(w); hlH += w.Count * hlLh + 8f; }
			if (hlH <= maxH) break;
		}
	}
	private void HelpCard(Graphics gr, MiniGame m, int bestScore, double t)
	{
		Day(); bool day = dOk && dKey == m.Key; float ex = (day ? 26f : 0f) + (Arcade.Diff != 1 ? 20f : 0f), tw = 290f; HelpLayout(m, tw, 600f - 48f - 60f - 24f - 104f - ex); Color c = TabCol[CatOf(m.Key)];
		float ch = 60f + 14f + hlH + 8f, total = ch + 14f + 46f + 8f + ex + 22f, y0 = Math.Max(46f, 46f + (546f - total) / 2f); RectangleF card = new RectangleF(22f, y0, MiniGame.W - 44f, ch);
		Card(gr, card); GraphicsState cs = gr.Save();
		using (GraphicsPath hp = new GraphicsPath()) { float d = 40f; hp.AddArc(card.X, card.Y, d, d, 180, 90); hp.AddArc(card.Right - d, card.Y, d, d, 270, 90); hp.AddLine(card.Right, card.Y + 60f, card.X, card.Y + 60f); hp.CloseFigure(); using (LinearGradientBrush lb = new LinearGradientBrush(new RectangleF(card.X, card.Y - 1f, card.Width, 62f), Theme.Mix(Color.FromArgb(40, 48, 110), c, 0.62), Theme.Mix(Color.FromArgb(34, 40, 96), c, 0.34), 90f)) gr.FillPath(lb, hp); }
		gr.Restore(cs); using (Pen p = new Pen(Al(170, c), 1.4f)) gr.DrawLine(p, card.X + 1f, card.Y + 60f, card.Right - 1f, card.Y + 60f);
		GameIcon(gr, m, card.X + 38f, card.Y + 30f, 42f, (float)Math.Sin(t * 2.4) * 4f); if (m.Mascot != null) { float mh = 52f, mw = mh * m.Mascot.Width / m.Mascot.Height; Px.Img(gr, m.Mascot, card.Right - 38f - mw / 2f, card.Y + 4f, mw, mh); }
		MiniGame.Txt(gr, m.Name, 18f, 2, Color.FromArgb(110, 0, 0, 20), card.X + 66f, card.Y + 11.5f, card.Width - 132f, 38f, StringAlignment.Center); MiniGame.Txt(gr, m.Name, 18f, 2, Color.White, card.X + 66f, card.Y + 10f, card.Width - 132f, 38f, StringAlignment.Center);
		float y = card.Y + 74f;
		for (int i = 0; i < hlText.Count; i++)
		{
			float mid = y + hlLh / 2f; if (hlChip[i] != null) { using (SolidBrush b = new SolidBrush(c)) gr.FillEllipse(b, card.X + 14f, mid - 9f, 18f, 18f); MiniGame.Txt(gr, hlChip[i], 9.5f, 2, Color.FromArgb(30, 22, 50), card.X + 14f, mid - 9f, 18f, 18f, StringAlignment.Center); } else Rr(gr, new RectangleF(card.X + 20f, mid - 3.5f, 7f, 7f), 2.4f, c);
			foreach (string s in hlText[i]) { MiniGame.Txt(gr, s, hlPt, 0, Color.FromArgb(255, 234, 240, 253), card.X + 42f, y, tw + 14f, hlLh, StringAlignment.Near); y += hlLh; } y += 8f;
		}
		float by = card.Bottom + 14f, pulse = 1f + 0.03f * (float)Math.Sin(t * 4), sw = 200f * pulse, sh = 46f * pulse; Btn(gr, new RectangleF((MiniGame.W - sw) / 2f, by + 23f - sh / 2f, sw, sh), "화면을 눌러 시작", true); float ny = by + 46f + 8f;
		MiniGame.Txt(gr, bestScore > 0 ? "내 최고 기록 " + bestScore.ToString("N0") + "점" : "첫 기록에 도전해 보세요", 11f, 1, Color.FromArgb(255, 255, 226, 130), 0, ny, MiniGame.W, 20, StringAlignment.Center); ny += 24f;
		if (day) { MiniGame.TxtP(gr, dDone ? "오늘의 도전 성공!" : "오늘의 도전 · " + DayGoal + (Arcade.Diff == 0 ? " (보통 이상)" : ""), 10.5f, 2, dDone ? TabCol[2] : TabCol[0], MiniGame.W / 2f, ny + 9f, 170); ny += 26f; }
		if (Arcade.Diff != 1) MiniGame.Txt(gr, "난이도 " + Arcade.DiffNames[Arcade.Diff] + " · 기록은 보통에서만 올라가요", 9.5f, 0, Color.FromArgb(210, 200, 220, 255), 0, ny, MiniGame.W, 18, StringAlignment.Center);
	}
}
