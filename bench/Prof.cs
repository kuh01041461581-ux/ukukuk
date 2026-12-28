using System;
using System.Collections.Generic;
using System.Diagnostics;

// 그리기 호출 하나하나의 시간을 모아요 (Instr 가 호출 앞뒤에 Enter/Leave 를 끼워 넣어요)
internal static class Prof
{
	public static bool On = false; public static string[] Names = new string[0];
	private static long[] tick = new long[60000]; private static int[] cnt = new int[60000]; private static long[] st = new long[64]; private static int sp;
	[ThreadStatic] private static bool main; private static int tid = -1;
	public static void Enter(int id) { if (System.Threading.Thread.CurrentThread.ManagedThreadId != tid) return; st[sp & 63] = Stopwatch.GetTimestamp(); sp++; }
	public static void Leave(int id) { if (System.Threading.Thread.CurrentThread.ManagedThreadId != tid) return; sp--; if (sp < 0) { sp = 0; return; } tick[id] += Stopwatch.GetTimestamp() - st[sp & 63]; cnt[id]++; }
	public static void Reset() { tid = System.Threading.Thread.CurrentThread.ManagedThreadId; sp = 0; Array.Clear(tick, 0, tick.Length); Array.Clear(cnt, 0, cnt.Length); }
	public static List<string> Dump(int frames, int top)
	{
		List<string> r = new List<string>(); List<int> ids = new List<int>(); double tot = 0; for (int i = 0; i < tick.Length; i++) if (cnt[i] > 0) { ids.Add(i); tot += tick[i]; }
		ids.Sort((a, b) => tick[b].CompareTo(tick[a])); double f = 1000.0 / Stopwatch.Frequency; r.Add("그리기 호출 합계 " + (tot * f / frames).ToString("0.0") + "ms/프레임");
		for (int k = 0; k < Math.Min(top, ids.Count); k++) { int i = ids[k]; r.Add((tick[i] * f / frames).ToString("0.00").PadLeft(7) + "ms/프레임  " + (cnt[i] / (double)frames).ToString("0.0").PadLeft(6) + "회 × " + (tick[i] * f * 1000 / cnt[i]).ToString("0").PadLeft(6) + "µs  " + (i < Names.Length ? Names[i] : "#" + i)); }
		return r;
	}
}
