using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;

// ── 운세 확장: 내년 운세(애정·재물·출세·건강) · 평생 사주(대운) · 궁합 · 마룡이 보고용 한 줄 ───────────────
internal sealed partial class FortuneForm
{
	private static readonly string[][] LoveT = { null, new[] { "인연이 엇갈리기 쉬운 해예요. 말 한마디를 부드럽게!" }, new[] { "연애보다 나를 가꾸기 좋은 해예요. 조급함은 금물!" }, new[] { "잔잔한 흐름이에요. 먼저 다가가면 문이 열려요." }, new[] { "좋은 인연이 닿는 해예요. 모임·소개 자리를 놓치지 마세요." }, new[] { "설레는 인연과 결실의 해! 마음을 표현해 보세요." } };
	private static readonly string[][] WealthTx = { null, new[] { "지출·손실 수가 있어요. 큰 투자·보증은 피해요." }, new[] { "새는 돈을 막는 게 곧 이익이에요. 계획 소비를!" }, new[] { "수입과 지출이 균형을 이뤄요. 꾸준히 모아 보세요." }, new[] { "일한 만큼 돈이 따라와요. 부수입 기회도 있어요." }, new[] { "재물이 크게 붙는 해! 단, 욕심과 충동구매는 금물." } };
	private static readonly string[][] CareerTx = { null, new[] { "책임은 늘고 인정은 더딘 해예요. 버티면 큰 힘이 돼요." }, new[] { "무리한 승부보다 실력 쌓기가 이득이에요." }, new[] { "맡은 일을 꾸준히 하면 평가가 따라와요." }, new[] { "인정받고 직책·기회가 열려요. 준비해 둔 만큼 잡아요." }, new[] { "승진·합격·명예 운이 활짝! 과감히 도전하세요." } };
	private static readonly string[][] HealthTx = { null, new[] { "컨디션 관리가 최우선! 건강검진을 꼭 받아요." }, new[] { "무리하면 탈이 나요. 수면·식사를 규칙적으로!" }, new[] { "무난해요. 가벼운 운동을 꾸준히 해요." }, new[] { "활력이 좋아요. 운동을 시작하기 좋은 해예요." }, new[] { "몸도 마음도 가벼운 해! 체력을 키워 두세요." } };
	private static readonly string[] SamName = { "", "들삼재", "눌삼재", "날삼재" };
	private static readonly string[] SamTip = { "", "삼재가 시작되는 해예요. 무리한 확장·이사는 천천히!", "삼재 한가운데예요. 조심조심 지키는 해로 보내요.", "삼재의 마지막 해예요. 곧 지나가니 마무리를 잘해요." };

	private void DrawCatBlock(Graphics g, float y, string name, int s, string text, string tag)
	{
		using (GraphicsPath gp = Gfx.Round(new RectangleF(24, y, 372, 66), 10)) using (SolidBrush b = new SolidBrush(PCard)) g.FillPath(b, gp);
		FUi.Text(g, name, FUi.F(10f, 1), PInk, new RectangleF(34, y + 4, 70, 22), StringAlignment.Near, StringAlignment.Center, false); Star(g, 104, y + 6, s);
		FUi.Text(g, tag, FUi.F(8.5f, 1), s >= 4 ? Theme.Green : (s <= 2 ? PRed : PSub), new RectangleF(220, y + 4, 168, 22), StringAlignment.Far, StringAlignment.Center, false);
		FUi.Text(g, text, FUi.F(9f, 0), PSub, new RectangleF(34, y + 28, 352, 34), StringAlignment.Near, StringAlignment.Near, true);
	}
	private static readonly string[] LoveTag = { "", "엇갈림 주의", "나를 가꿔요", "잔잔해요", "인연 가득", "사랑 폭발!" }, WealthTag = { "", "지갑 닫기", "아껴 쓰기", "무난해요", "돈이 붙어요", "대박 기운!" }, CareerTag = { "", "버티는 해", "실력 쌓기", "꾸준히", "인정받아요", "승진·합격운" }, HealthTag = { "", "검진 필수", "무리 금지", "보통이에요", "활기차요", "컨디션 최고" };

	private void DrawNext(Graphics g, DateTime now)
	{
		int yr = tY4, idx = Saju.Calc(new DateTime(yr, 6, 1, 12, 0, 0), false, true, 0).Y; Saju.LuckR r = Saju.Luck(pil, bg, idx); int dm = pil.D % 10, me = Saju.SE(dm);
		FUi.Text(g, yr + "년 " + Saju.Name(idx) + "(" + Saju.Hanja(idx) + ")년 · " + Saju.Animal(idx) + "의 해", FUi.F(11f, 1), PInk, new RectangleF(26, 146, 372, 22), StringAlignment.Near, StringAlignment.Center, false);
		FUi.Text(g, Mine("{A의} 일간 ") + Saju.SK[dm] + "(" + Saju.EN[me] + ") 기준 · 천간 " + r.G1 + " · 지지 " + r.G2 + " · " + (r.Strong ? "신강" : "신약") + " 사주", FUi.F(8.5f, 0), PMut, new RectangleF(26, 168, 372, 18), StringAlignment.Near, StringAlignment.Center, false);
		float y = 192f; FUi.Text(g, "총운", FUi.F(11f, 1), PInk, new RectangleF(26, y, 60, 24), StringAlignment.Near, StringAlignment.Center, false); Star(g, 76, y + 1, r.Total);
		FUi.Text(g, new[] { "", "조심조심", "차분하게", "무난한", "좋아요", "아주 좋아요!" }[r.Total], FUi.F(10f, 1), r.Total >= 4 ? Theme.Green : (r.Total <= 2 ? Theme.Red : PSub), new RectangleF(200, y, 190, 24), StringAlignment.Far, StringAlignment.Center, false);
		y = 222f;
		DrawCatBlock(g, y, "애정운", r.S[0], LoveT[r.S[0]][0], LoveTag[r.S[0]]); y += 70f;
		DrawCatBlock(g, y, "재물운", r.S[1], WealthTx[r.S[1]][0], WealthTag[r.S[1]]); y += 70f;
		DrawCatBlock(g, y, "출세운", r.S[2], CareerTx[r.S[2]][0], CareerTag[r.S[2]]); y += 70f;
		DrawCatBlock(g, y, "건강운", r.S[3], HealthTx[r.S[3]][0], HealthTag[r.S[3]]); y += 74f;
		for (int i = 0; i < r.Notes.Count && i < 3; i++) { FUi.Text(g, "● " + r.Notes[i], FUi.F(8.5f, 0), PSub, new RectangleF(26, y, 372, 18), StringAlignment.Near, StringAlignment.Center, false); y += 18f; }
		int sj = Saju.Samjae(pil.Y % 12, idx % 12);
		FUi.Text(g, sj == 0 ? "삼재: 이 해는 해당 없어요 (" + Saju.AnA[pil.Y % 12] + "띠)" : "삼재: " + SamName[sj] + " · " + SamTip[sj], FUi.F(8.5f, 1), sj == 0 ? PSub : PRed, new RectangleF(26, y, 372, 18), StringAlignment.Near, StringAlignment.Center, false); y += 20f;
		FUi.Text(g, "건강 포인트: " + r.Organs, FUi.F(8.5f, 0), PSub, new RectangleF(26, y, 372, 32), StringAlignment.Near, StringAlignment.Near, true);
		// 월별 흐름
		float by0 = 636f; int best = 1, worst = 1, bk = -1, wk = 99; int[] mt = new int[13];
		for (int m = 1; m <= 12; m++) { Saju.LuckR mr = Saju.Luck(pil, bg, Saju.Calc(new DateTime(yr, m, 15, 12, 0, 0), false, true, 0).M); mt[m] = mr.Total; int k = mr.Total * 100 + mr.S[0] + mr.S[1] + mr.S[2] + mr.S[3]; if (k > bk) { bk = k; best = m; } if (k < wk) { wk = k; worst = m; } }
		FUi.Text(g, "월별 흐름 (월주 기준)", FUi.F(9.5f, 1), PInk, new RectangleF(26, by0, 180, 18), StringAlignment.Near, StringAlignment.Center, false);
		FUi.Text(g, "좋은 달 " + best + "월 · 조심할 달 " + worst + "월", FUi.F(8.5f, 1), PRed, new RectangleF(200, by0, 190, 18), StringAlignment.Far, StringAlignment.Center, false);
		for (int m = 1; m <= 12; m++)
		{
			float x = 28f + (m - 1) * 30f, hgt = 6f + mt[m] * 7f; RectangleF br = new RectangleF(x, by0 + 24f + (42f - hgt), 22, hgt);
			using (GraphicsPath gp = Gfx.Round(br, 4)) using (SolidBrush b = new SolidBrush(m == best ? Theme.Green : (m == worst ? Theme.Amber : (mt[m] >= 4 ? Color.FromArgb(150, 86, 168, 98) : Color.FromArgb(140, 190, 168, 136))))) g.FillPath(b, gp);
			FUi.Text(g, m + "", FUi.F(7.5f, 0), PMut, new RectangleF(x - 4, by0 + 68f, 30, 12), StringAlignment.Center, StringAlignment.Center, false);
		}
		FUi.Text(g, "▼ 스크롤하면 분야별·분기별·월별 자세한 풀이가 나와요", FUi.F(8f, 1), PRed, new RectangleF(26, 718, 372, 18), StringAlignment.Near, StringAlignment.Center, false);
		contentH = YearDetail(g, 748f, yr, idx, r);
	}

	private static readonly string[] Dsc = { "동료·경쟁의 시기", "재능·표현의 시기", "재물·성과의 시기", "직장·명예의 시기", "학업·귀인의 시기" };
	private static readonly string[] TGJob = { "독립 사업·전문직·프리랜서처럼 자기 주도로 하는 일", "영업·스포츠·승부가 있는 분야 (동업은 신중히)", "요리·교육·서비스·콘텐츠 등 꾸준히 베푸는 일", "기획·방송·예술·IT 등 창의와 표현이 필요한 일", "무역·영업·투자·유통 등 활동적인 사업", "회계·금융·공공 등 안정적인 관리·재무 분야", "군·경·법조·의료 등 책임과 카리스마가 필요한 일", "공직·대기업·행정 등 조직 안의 정통 커리어", "연구·기술·상담·예술 등 독창적인 전문 분야", "교육·학문·출판·복지 등 가르치고 돌보는 일" };
	private void DrawLife(Graphics g, DateTime now)
	{
		int age = now.Year - solar.Year + 1, dm = pil.D % 10; List<int[]> rows = new List<int[]>();
		if (pil.StartAge > 1) rows.Add(new[] { 1, pil.StartAge - 1, pil.M }); for (int k = 0; k < 8; k++) rows.Add(new[] { pil.StartAge + k * 10, pil.StartAge + k * 10 + 9, pil.Dae[k] });
		List<Saju.LuckR> LL = LifeLuck(); FUi.Text(g, "평생 사주 · 대운 흐름", FUi.F(11f, 1), PInk, new RectangleF(26, 146, 250, 22), StringAlignment.Near, StringAlignment.Center, false);
		FUi.Text(g, "대운 " + pil.StartAge + "세부터 " + (pil.Fwd ? "순행" : "역행") + " · 지금 " + age + "세 · 애 재 출 건 = 애정·재물·출세·건강", FUi.F(8.5f, 0), PMut, new RectangleF(26, 168, 372, 18), StringAlignment.Near, StringAlignment.Center, false);
		string[] lab = { "애", "재", "출", "건" }; int[][] S = new int[rows.Count][]; int[] TT = new int[rows.Count]; float y = 190f;
		for (int i = 0; i < rows.Count; i++)
		{
			int[] rw = rows[i]; Saju.LuckR r = LL[i]; S[i] = r.S; TT[i] = r.Total; bool now0 = age >= rw[0] && age <= rw[1]; int di = rw[2];
			RectangleF rc = new RectangleF(24, y, 372, 34);
			using (GraphicsPath gp = Gfx.Round(rc, 8)) { using (SolidBrush b = new SolidBrush(now0 ? PSoft : PCard)) g.FillPath(b, gp); using (Pen p = new Pen(now0 ? PRed : PLine, now0 ? 1.8f : 1f)) g.DrawPath(p, gp); }
			FUi.Text(g, (i == 0 && pil.StartAge > 1 ? "초년 " : "") + rw[0] + "~" + rw[1] + "세", FUi.F(8.5f, 1), now0 ? PRed : PSub, new RectangleF(30, y + 2, 76, 16), StringAlignment.Near, StringAlignment.Center, false);
			FUi.Text(g, Saju.Hanja(di), FUi.F(11f, 1), EC[Saju.SE(di % 10)], new RectangleF(100, y + 1, 46, 18), StringAlignment.Center, StringAlignment.Center, false);
			for (int c = 0; c < 4; c++)
			{
				float gx = 150f + c * 62f; FUi.Text(g, lab[c], FUi.F(8f, 1), PMut, new RectangleF(gx, y + 2, 12, 16), StringAlignment.Center, StringAlignment.Center, false);
				for (int k = 0; k < 5; k++) using (SolidBrush b = new SolidBrush(k < r.S[c] ? (c == 3 ? Theme.Green : Theme.Gold) : PLine)) g.FillEllipse(b, gx + 14 + k * 9, y + 7, 7, 7);
			}
			FUi.Text(g, "천간 " + r.G1 + " · 지지 " + r.G2 + " — " + Dsc[Saju.Rel(Saju.SE(dm), Saju.SE(di % 10))], FUi.F(7.5f, 0), PMut, new RectangleF(32, y + 19, 358, 14), StringAlignment.Near, StringAlignment.Center, false);
			y += 36f;
		}
		y += 2f; FUi.Text(g, "평생 운 요약", FUi.F(10f, 1), PInk, new RectangleF(26, y, 200, 18), StringAlignment.Near, StringAlignment.Center, false); y += 20f;
		string[] cn = { "애정운", "재물운", "출세운" };
		for (int c = 0; c < 3; c++)
		{
			int bi = 0; for (int i = 1; i < rows.Count; i++) if (S[i][c] > S[bi][c]) bi = i;
			FUi.Text(g, "● " + cn[c] + " 최고: " + rows[bi][0] + "~" + rows[bi][1] + "세", FUi.F(8.5f, 0), PSub, new RectangleF(26 + (c % 2) * 190, y + (c / 2) * 18, 186, 18), StringAlignment.Near, StringAlignment.Center, false);
		}
		{ int w0 = pil.StartAge > 1 ? 1 : 0, wi = w0; for (int i = w0 + 1; i < rows.Count; i++) if (S[i][3] < S[wi][3]) wi = i; FUi.Text(g, "● 건강 주의: " + rows[wi][0] + "~" + rows[wi][1] + "세", FUi.F(8.5f, 0), PRed, new RectangleF(216, y + 18, 186, 18), StringAlignment.Near, StringAlignment.Center, false); }
		y += 40f;
		FUi.Text(g, "타고난 신살: " + Saju.NatalSin(pil), FUi.F(8.5f, 1), PSub, new RectangleF(26, y, 372, 18), StringAlignment.Near, StringAlignment.Center, false); y += 20f;
		int tgi = Saju.TGIndex(dm, Saju.BMain[pil.M % 12]);
		FUi.Text(g, "어울리는 일: " + TGJob[tgi], FUi.F(8.5f, 0), PSub, new RectangleF(26, y, 372, 32), StringAlignment.Near, StringAlignment.Near, true);
				y += 38f; FUi.Text(g, "인생 흐름 그래프 (총운)", FUi.F(9.5f, 1), PInk, new RectangleF(26, y, 220, 16), StringAlignment.Near, StringAlignment.Center, false);
		{
			int n = rows.Count; float gx0 = 44f, gw = 332f, gy0 = y + 22f, gh = 28f; PointF[] pts = new PointF[n];
			for (int i = 0; i < n; i++) pts[i] = new PointF(gx0 + gw * i / Math.Max(1, n - 1), gy0 + gh * (1f - Math.Max(0f, Math.Min(1f, (LL[i].P100 - 25) / 65f))));
			using (Pen gl = new Pen(PLine, 1f)) { g.DrawLine(gl, gx0 - 8, gy0 + gh / 2, gx0 + gw + 8, gy0 + gh / 2); }
			int lo = 100, hi = 0; foreach (Saju.LuckR q in LL) { lo = Math.Min(lo, q.P100); hi = Math.Max(hi, q.P100); } if (hi - lo < 24) { int mid = (hi + lo) / 2; lo = mid - 12; hi = mid + 12; } for (int i = 0; i < n; i++) pts[i].Y = gy0 + gh * (1f - (LL[i].P100 - lo) / (float)(hi - lo));
			if (n > 1) using (Pen lp = new Pen(PRed, 2f)) g.DrawLines(lp, pts);
			for (int i = 0; i < n; i++) { bool cur = age >= rows[i][0] && age <= rows[i][1]; using (SolidBrush b = new SolidBrush(cur ? PRed : Theme.Gold)) g.FillEllipse(b, pts[i].X - (cur ? 5 : 3.5f), pts[i].Y - (cur ? 5 : 3.5f), cur ? 10 : 7, cur ? 10 : 7); FUi.Text(g, rows[i][0] + "", FUi.F(7f, 0), PMut, new RectangleF(pts[i].X - 14, gy0 + gh + 4, 28, 12), StringAlignment.Center, StringAlignment.Center, false); }
		}
		FUi.Text(g, "▼ 스크롤하면 대운별 자세한 풀이가 나와요", FUi.F(8f, 1), PRed, new RectangleF(26, 718, 372, 18), StringAlignment.Near, StringAlignment.Center, false);
		contentH = LifeDetail(g, 748f);
	}

	private static readonly string[] TGMean = { "친구 같은 동료", "경쟁하며 자극을 주는 사이", "편하게 베푸는 사이", "재치와 자극을 주는 사이", "활동적이고 신나는 인연", "안정과 현실을 챙겨 주는 사이", "카리스마 있고 긴장감 있는 인연", "반듯하게 이끌어 주는 사이", "독특한 영감을 주는 사이", "품어 주고 보살피는 사이" };
	private void MiniPil(Graphics g, float x, float y, Saju.Pil p, string title, bool isMe)
	{
		using (GraphicsPath gp = Gfx.Round(new RectangleF(x, y, 182, 84), 10)) { using (SolidBrush b = new SolidBrush(PCard)) g.FillPath(b, gp); using (Pen pn = new Pen(isMe ? PRed : PLine, isMe ? 1.8f : 1f)) g.DrawPath(pn, gp); }
		FUi.Text(g, title, FUi.F(9f, 1), isMe ? PRed : PInk, new RectangleF(x + 8, y + 3, 166, 18), StringAlignment.Near, StringAlignment.Center, false);
		int[] ix = { p.H, p.D, p.M, p.Y }; string[] lb = { "시", "일", "월", "연" };
		for (int i = 0; i < 4; i++)
		{
			float cx = x + 8 + i * 42f; FUi.Text(g, lb[i], FUi.F(7.5f, 0), PMut, new RectangleF(cx, y + 22, 40, 12), StringAlignment.Center, StringAlignment.Center, false);
			if (ix[i] < 0) { FUi.Text(g, "—", FUi.F(11f, 0), PMut, new RectangleF(cx, y + 36, 40, 40), StringAlignment.Center, StringAlignment.Center, false); continue; }
			FUi.Text(g, Saju.SH[ix[i] % 10], FUi.F(14f, 1), EC[Saju.SE(ix[i] % 10)], new RectangleF(cx, y + 34, 40, 22), StringAlignment.Center, StringAlignment.Center, false);
			FUi.Text(g, Saju.BH[ix[i] % 12], FUi.F(14f, 1), EC[Saju.BE(ix[i] % 12)], new RectangleF(cx, y + 56, 40, 22), StringAlignment.Center, StringAlignment.Center, false);
		}
	}
	private void MatchBar(Graphics g, float y, string name, int s, string note)
	{
		FUi.Text(g, name, FUi.F(9f, 1), PInk, new RectangleF(26, y, 86, 20), StringAlignment.Near, StringAlignment.Center, false);
		using (GraphicsPath gp = Gfx.Round(new RectangleF(112, y + 5, 150, 10), 5)) using (SolidBrush b = new SolidBrush(PLine)) g.FillPath(b, gp);
		using (GraphicsPath gp = Gfx.Round(new RectangleF(112, y + 5, 150f * s / 100f, 10), 5)) using (SolidBrush b = new SolidBrush(s >= 80 ? Theme.Green : (s < 55 ? Theme.Amber : PRed))) g.FillPath(b, gp);
		FUi.Text(g, s + "점", FUi.F(8.5f, 1), PSub, new RectangleF(266, y, 40, 20), StringAlignment.Near, StringAlignment.Center, false);
		FUi.Text(g, note, FUi.F(8f, 0), PMut, new RectangleF(306, y, 92, 20), StringAlignment.Near, StringAlignment.Center, false);
	}
}
