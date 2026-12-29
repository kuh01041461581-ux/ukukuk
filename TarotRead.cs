using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

// ── 타로 읽기: 역방향 56장 · 자리의 역할 · 원소의 어울림 · 숨은 열쇠 카드 · 다시 나온 카드 · 직접 섞기 ─────────────
internal sealed partial class TarotForm
{
	private bool useRev = true; private int handMix; private float mixIdle = 9f, mixDist, mixSpin, mixHold, mixX = -1f, mixY; private string repeatNote;
	private static string RevPath { get { return Path.Combine(Program.DataDir, "tarot_rev.txt"); } }
	private void LoadRev() { try { if (File.Exists(RevPath)) useRev = File.ReadAllText(RevPath).Trim() != "0"; } catch { } }
	private void ToggleRev() { useRev = !useRev; try { Directory.CreateDirectory(Program.DataDir); File.WriteAllText(RevPath, useRev ? "1" : "0"); } catch { } if (st != St.Idle) { st = St.Idle; ResetSlots(); } }
	// 섞는 동안 마우스를 저으면 그만큼 더 섞여요: 덱을 떼어 옮기고(컷), 몇 장은 자리를 바꾸고, 가끔 한 장이 뒤집혀요
	private void HandMix(float x, float y)
	{
		if (mixX < 0f) { mixX = x; mixY = y; return; } float d = (float)Math.Sqrt((x - mixX) * (x - mixX) + (y - mixY) * (y - mixY)); mixX = x; mixY = y; if (d < 0.5f) return; mixDist += d; mixSpin += d * 0.012f; mixIdle = 0f;
		while (mixDist >= 46f && rest.Count > 2)
		{
			mixDist -= 46f; handMix++; int k = 1 + Fair.Next(rest.Count - 1); List<int> top = rest.GetRange(0, k); rest.RemoveRange(0, k); rest.AddRange(top);
			for (int i = 0; i < 6; i++) { int a = Fair.Next(rest.Count), b = Fair.Next(rest.Count), t = rest[a]; rest[a] = rest[b]; rest[b] = t; } if (useRev && mode != 8) { int c = rest[Fair.Next(rest.Count)]; revAll[c] = Fair.Next(100) < 35; }
		}
	}
	private static readonly string[] MinorRv = {
		"불씨는 있는데 좀처럼 붙지 않아요. 시작을 막는 작은 걱정 하나부터 치워 보세요.", "계획만 세우고 발이 떨어지지 않아요. 익숙한 곳에서 한 걸음만 나가 보세요.", "기다리던 결과가 늦어져요. 배가 돌아올 길을 다시 점검하면 돼요.", "축하할 일이 미뤄지거나 집안이 어수선해요. 가까운 사람과의 자리를 먼저 챙기세요.", "다툼이 잦아들거나 속으로 쌓여요. 피하지 말고 차분히 규칙을 정하세요.",
		"기대한 만큼 알아주지 않아 서운해요. 남의 박수보다 내 기준으로 돌아보세요.", "버티다 지쳐 자신감이 흔들려요. 모든 싸움에 응하지 않아도 괜찮아요.", "소식이 늦거나 엇갈려요. 서두르면 실수가 나니 한 번 더 확인하세요.", "경계심이 지나쳐 마음이 쉬지 못해요. 이제는 내려놓고 도움을 받아도 돼요.", "짐이 한계를 넘었어요. 내려놓을 것 하나를 오늘 정하세요.",
		"시작은 반짝이는데 금세 식어요. 하나를 끝낸 뒤 다음으로 가세요.", "성급함이 앞서 방향이 자꾸 바뀌어요. 출발 전에 지도를 펴 보세요.", "자신감이 떨어지거나 질투가 스며들어요. 남과 견주지 말고 내 빛을 챙기세요.", "기대가 높아 주변이 숨 막혀 해요. 지시보다 부탁으로 말해 보세요.",
		"마음의 잔이 엎질러져 허전해요. 남에게 주기 전에 나부터 채우세요.", "마음의 온도가 어긋나요. 서운함을 짐작하지 말고 말로 꺼내세요.", "어울림이 지나쳐 지치거나 뒷말이 돌아요. 가까운 몇 사람에게 집중하세요.", "긴 무심함에서 깨어나요. 지나쳤던 제안이 다시 눈에 들어와요.", "상실감에서 조금씩 걸어 나와요. 남은 잔을 알아보는 순간 회복이 빨라져요.",
		"옛 기억에 머물러 지금을 놓쳐요. 추억은 간직하고 오늘의 사람을 보세요.", "안개 같던 선택지가 걷혀요. 현실적인 하나가 또렷하게 보여요.", "떠나야 할지 남아야 할지 망설여요. 미련과 애정을 구분해 보세요.", "채워도 채워지지 않는 느낌이에요. 겉의 만족보다 속마음을 돌아보세요.", "겉은 평온해도 속 이야기가 쌓여 있어요. 가족이나 연인과 솔직하게 나누세요.",
		"기분에 휘둘리거나 반가운 소식이 늦어져요. 상상을 사실처럼 믿지 마세요.", "달콤한 말에 비해 행동이 모자라요. 약속은 실행으로 확인하세요.", "남의 감정까지 떠안아 지쳐요. 다정함에도 울타리가 필요해요.", "감정을 억누르다 엉뚱한 곳에서 터져요. 마음 상태를 먼저 말해 주세요.",
		"생각이 엉켜 판단이 흐려요. 결론을 미루고 사실부터 정리하세요.", "미뤄 온 결정을 더는 미룰 수 없어요. 눈가리개를 풀고 고르면 편해져요.", "아팠던 마음이 아물기 시작해요. 용서는 천천히 해도 괜찮아요.", "쉬지 못한 피로가 쌓였어요. 멈추는 것도 일정에 넣으세요.", "다툼을 끝내고 화해할 틈이 보여요. 먼저 손 내밀면 잃은 것이 돌아와요.",
		"떠나려 해도 발이 묶여 있어요. 정리하지 못한 일부터 매듭지으세요.", "감춘 일이 드러나거나 마음에 걸려요. 솔직하게 바로잡는 편이 빨라요.", "묶인 끈이 느슨해져요. 스스로 걸어 나올 수 있다는 것을 알게 돼요.", "긴 밤이 지나고 걱정이 옅어져요. 털어놓을수록 빨리 가벼워져요.", "최악은 지나갔어요. 아물 시간을 주면서 천천히 일어나세요.",
		"말이 가볍거나 소문에 흔들리기 쉬워요. 들은 말은 확인하고 옮기세요.", "밀어붙이다 부딪히거나 힘이 빠져요. 속도를 반으로 줄이면 실수가 사라져요.", "말이 차갑게 들려 거리가 생겨요. 옳은 말에 따뜻한 말투를 얹으세요.", "원칙이 고집이 되기 쉬워요. 다른 의견을 끝까지 듣고 정하세요.",
		"좋은 기회인데 준비가 덜 됐어요. 서두른 계약보다 조건 확인이 먼저예요.", "일과 돈이 한꺼번에 몰려 균형을 잃어요. 공 하나는 내려놓으세요.", "손발이 안 맞아 결과가 들쭉날쭉해요. 역할과 기준을 글로 맞추세요.", "움켜쥔 손을 조금 펴게 돼요. 쓸 곳에 쓰면 흐름이 살아나요.", "어려운 시기가 풀리기 시작해요. 내밀어 준 손을 편하게 잡으세요.",
		"주고받는 저울이 기울어 있어요. 조건이 붙은 호의는 한 번 더 살피세요.", "기다림에 지쳐 그만두고 싶어져요. 계속할 것과 접을 것을 나눠 보세요.", "반복에 지쳐 마무리가 거칠어져요. 양을 줄이고 완성도를 올리세요.", "겉은 넉넉해도 혼자 애쓰느라 지쳐요. 누군가와 나누면 여유가 돌아와요.", "집안의 돈이나 기대가 부담이 돼요. 당장의 이익보다 오래갈 약속을 지키세요.",
		"배우다 말거나 계획이 느슨해져요. 작은 목표 하나를 끝까지 해 보세요.", "너무 느리거나 같은 자리를 맴돌아요. 방식을 하나만 바꿔 보세요.", "남을 챙기다 내 살림이 뒷전이에요. 나를 위한 시간과 돈을 먼저 떼어 두세요.", "돈과 지위에 마음이 쏠려 사람을 놓쳐요. 숫자보다 믿음을 챙기세요." };
	// 거꾸로 나왔을 때의 열쇳말
	private static readonly string[] KWr = { "무모함", "흩어진 집중", "숨긴 마음", "지나친 돌봄", "고집", "답답한 틀", "엇갈림", "과속", "흔들리는 자신감", "외로움", "어긋난 때", "치우침", "헛된 희생", "놓지 못함", "과하거나 모자람", "풀려남", "미뤄진 변화", "옅어진 희망", "걷히는 안개", "잠깐 가려짐", "미련", "덜 된 마무리" }, RankKwr = { "막힌 시작", "길어진 망설임", "어긋난 손발", "굳은 안정", "풀리는 갈등", "기운 저울", "지친 인내", "더딘 걸음", "커진 불안", "넘친 짐", "서툰 시작", "성급함", "지나친 간섭", "고집" };
	private static string Kw(Slot s) { return !s.Rev ? CardKw(s.Card) : (s.Card < 22 ? KWr[s.Card] : RankKwr[(s.Card - 22) % 14]); }
	// 카드마다의 기운(−2 막힘 … +2 활짝): 역방향은 단순히 뒤집지 않고 카드별로 따로 매겨요 (탑·악마처럼 뒤집히면 오히려 풀리는 카드도 있어요)
	private static readonly int[] MajU = { 1, 1, 0, 2, 1, 0, 1, 2, 1, 0, 1, 0, 0, -1, 1, -1, -2, 2, -1, 2, 1, 2 }, MajR = { -1, -1, -1, -1, -1, 0, -1, -1, -1, -1, -1, -1, 0, -1, -1, 1, -1, -1, 1, 0, -1, 0 };
	private static readonly int[] MinU = { 2, 1, 1, 2, -1, 2, 0, 2, 0, -1, 1, 1, 1, 1, 2, 2, 2, -1, -2, 1, -1, -1, 2, 2, 1, 1, 1, 1, 1, -1, -2, 0, -2, 1, -1, -1, -2, -2, 0, 0, 0, 1, 2, 0, 1, 0, -2, 1, 0, 1, 2, 2, 1, 1, 1, 2 };
	private static readonly int[] MinR = { -1, -1, -1, 0, 0, -1, -1, -1, -1, -2, -1, -1, -1, -1, -1, -1, -1, 1, 1, 0, 1, 0, -1, -1, -1, -1, -1, -1, -1, 0, 1, -1, 1, -1, 0, 1, 1, 1, -1, -1, -1, -1, -1, -1, -1, 1, 1, -1, -1, -1, -1, -1, -1, -1, -1, -1 };
	private static int YesScore(int id, bool rev) { return id < 22 ? (rev ? MajR[id] : MajU[id]) : (rev ? MinR[id - 22] : MinU[id - 22]); }
	private static int YesPct(int s) { return new[] { 12, 31, 50, 70, 88 }[s + 2]; }

	// 자리의 역할: 0 보통 · 1 걸림돌 · 2 조언 · 3 앞날·결과 · 4 숨은 마음 · 5 지나온 길
	private static readonly int[][] Role = { new[] { 0 }, new[] { 5, 0, 3 }, new[] { 0, 0, 3 }, new[] { 0, 1, 2, 3, 3 }, new[] { 0 }, new[] { 0, 3, 3, 2 }, new[] { 0, 1, 5, 5, 0, 3, 0, 0, 4, 3 }, new int[12], new[] { 0 }, new[] { 0, 0, 0, 1, 2 }, new[] { 5, 0, 4, 1, 0, 2, 3 }, new[] { 0, 0, 2 } };
	private int RoleOf(int i) { int[] r = Role[mode]; return i < r.Length ? r[i] : 0; }
	private string RoleLine(int i)
	{
		int s = Sc(i), k = s >= 1 ? 0 : (s <= -1 ? 2 : 1); switch (RoleOf(i))
		{
			case 1: return new[] { "걸림돌 자리라서, 좋은 기운도 지나치면 발목을 잡는다는 뜻으로 읽어요.", "크게 막는 힘은 아니라 알아차리는 것만으로도 가벼워져요.", "이 부분만 풀어도 절반은 해결돼요." }[k];
			case 2: return new[] { "이 카드의 모습 그대로 움직이라는 조언이에요.", "서두르지 말고 균형을 지키라는 조언이에요.", "이 카드의 모습에서 벗어나라는 조언이에요. 반대로 해 보면 길이 열려요." }[k];
			case 3: return new[] { "지금 흐름을 이어 가면 닿게 될 모습이에요.", "아직 열려 있는 결과라 앞으로의 선택이 정해 줘요.", "정해진 결말이 아니라 미리 보내는 신호예요. 방향을 조금만 틀면 달라져요." }[k];
			case 4: return mode == 6 ? "바라면서도 두려워하는 마음이 한 카드에 함께 담겨 있어요." : "겉으로 드러나지 않아 스스로 알아차리기 어려운 부분이에요.";
			case 5: return new[] { "지나온 시간이 든든한 밑거름이 되어 줘요.", "지금까지 이어져 온 배경이에요.", "이미 지나간 일이니 배운 것만 남기고 내려놓아도 돼요." }[k];
		}
		return "";
	}
	// 전체 흐름: 앞날 자리는 크게, 지나온 길은 작게 보고 조언 자리는 빼요. 걸림돌 자리는 좋은 카드라도 덕으로 치지 않아요
	private double Flow()
	{
		double s = 0, w = 0; for (int i = 0; i < slots.Length; i++) { int r = RoleOf(i); double q = r == 3 ? 2 : (r == 5 ? 0.5 : (r == 2 ? 0 : (r == 1 ? 0.8 : (r == 4 ? 0.7 : 1.2)))), v = Sc(i); if (r == 1) v = Math.Min(0, v); int d = Dig(i); v *= 1 + 0.14 * d * (v >= 0 ? 1 : -1); s += v * q; w += q; }
		return w <= 0 ? 0 : s / w;
	}
	// 네 원소 (0 불 · 1 물 · 2 공기 · 3 흙): 마이너는 무늬, 메이저는 전통적으로 짝지어 온 원소를 써요
	private static readonly int[] MajEl = { 2, 2, 1, 3, 0, 3, 2, 1, 0, 3, 0, 2, 1, 1, 0, 3, 0, 2, 1, 0, 0, 3 };
	private static readonly string[] ElNm = { "불", "물", "공기", "흙" }, ElMean = { "열정과 행동", "감정과 관계", "생각과 말", "돈과 현실" }, ElDo = { "몸을 움직이고 먼저 말을 꺼내 보세요.", "마음을 나눌 사람을 만나 보세요.", "머릿속을 글로 정리해 보세요.", "숫자와 일정을 눈으로 확인해 보세요." };
	private static int El(int id) { return id < 22 ? MajEl[id] : (id - 22) / 14; }
	// 이웃한 두 원소: 같거나 불·공기, 물·흙이면 서로 북돋우고(+1), 불·물, 공기·흙이면 서로 눌러요(−1)
	private static int ElPairV(int a, int b) { if (a == b) return 1; int m = Math.Min(a, b), x = Math.Max(a, b); if ((m == 0 && x == 2) || (m == 1 && x == 3)) return 1; if ((m == 0 && x == 1) || (m == 2 && x == 3)) return -1; return 0; }
	private int Dig(int i) { int d = 0, n = slots.Length; if (i > 0) d += ElPairV(El(slots[i].Card), El(slots[i - 1].Card)); if (i + 1 < n) d += ElPairV(El(slots[i].Card), El(slots[i + 1].Card)); return Math.Max(-1, Math.Min(1, d)); }
	// 숨은 열쇠 카드: 뽑힌 카드의 숫자를 모두 더해 22 아래로 줄이면 메이저 한 장이 나와요 (타로 수비학에서 쓰는 방법)
	private int KeyCard() { int s = 0; foreach (Slot q in slots) s += q.Card < 22 ? q.Card : (q.Card - 22) % 14 + 1; while (s > 22) { int t = 0; for (int v = s; v > 0; v /= 10) t += v % 10; s = t; } return s == 22 ? 0 : s; }
	private string Balance()
	{
		int N = slots.Length; if (N < 3 || mode == 5 || mode == 8) return null; StringBuilder sb = new StringBuilder(); int up = 0, dn = 0; int[] e = new int[4]; for (int i = 0; i < N; i++) { int s = Sc(i); if (s >= 1) up++; else if (s <= -1) dn++; e[El(slots[i].Card)]++; }
		sb.Append("● 힘이 되는 카드 ").Append(up).Append("장, 살펴볼 카드 ").Append(dn).Append("장이에요."); int mx = 0, zero = -1; for (int k = 1; k < 4; k++) if (e[k] > e[mx]) mx = k; for (int k = 0; k < 4; k++) if (e[k] == 0) { zero = k; break; }
		sb.Append("\n● 네 원소 · 불 ").Append(e[0]).Append(" · 물 ").Append(e[1]).Append(" · 공기 ").Append(e[2]).Append(" · 흙 ").Append(e[3]).Append("\n").Append(e[mx] * 2 >= N ? ElNm[mx] + "의 원소(" + ElMean[mx] + ")가 이야기를 이끌어요." : "어느 한쪽에 치우치지 않고 고르게 섞여 있어요."); if (zero >= 0) sb.Append(" 비어 있는 ").Append(ElNm[zero]).Append("(").Append(ElMean[zero]).Append(")은 스스로 채우면 좋아요. ").Append(ElDo[zero]);
		int hp = -1, hn = -1; for (int i = 0; i + 1 < N; i++) { int v = ElPairV(El(slots[i].Card), El(slots[i + 1].Card)); if (v > 0 && hp < 0) hp = i; if (v < 0 && hn < 0) hn = i; }
		if (hp >= 0) sb.Append("\n● 서로 북돋우는 이웃 · ").Append(CdS(hp)).Append(" + ").Append(CdS(hp + 1)).Append("\n두 자리(").Append(posN[hp]).Append(" · ").Append(posN[hp + 1]).Append(")의 뜻이 더 또렷해져요."); if (hn >= 0) sb.Append("\n● 서로 누르는 이웃 · ").Append(CdS(hn)).Append(" ↔ ").Append(CdS(hn + 1)).Append("\n한쪽을 앞세우면 다른 쪽이 약해져요. 순서를 정해 하나씩 다루세요.");
		int kc = KeyCard(); sb.Append("\n● 숨은 열쇠 카드 · ").Append(KR[kc]).Append("(").Append(KW[kc]).Append(")\n뽑힌 숫자를 모두 더해 나온 카드로, 이 질문 전체의 숙제를 알려 줘요. ").Append(MajAct[kc]); if (!string.IsNullOrEmpty(repeatNote)) sb.Append("\n● ").Append(repeatNote); return sb.ToString();
	}
	// 지난 두 주 안에 나왔던 카드가 또 나왔는지
	private void FindRepeat()
	{
		repeatNote = null; try { List<string> hit = new List<string>(); string day = null; foreach (string[] h in FHist.Recent("타로", 14)) foreach (Slot s in slots) { string n = CardName(s.Card); if (hit.Count < 2 && !hit.Contains(n) && (h[1] + ",").Replace("(역)", "").IndexOf(" " + n + ",") >= 0) { hit.Add(n); if (day == null) day = h[0]; } } if (hit.Count > 0) { DateTime d; string dt = DateTime.TryParse(day, out d) ? (d.Date == DateTime.Today ? "오늘 앞서 뽑은 카드" : d.Month + "월 " + d.Day + "일") : "얼마 전"; repeatNote = "'" + string.Join("', '", hit.ToArray()) + "' 카드는 " + dt + "에도 나왔어요. 아직 끝나지 않은 이야기라는 뜻이라 한 번 더 눈여겨보세요."; } } catch { }
	}
}
