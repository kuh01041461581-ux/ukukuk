using System;
using System.Collections.Generic;
using System.Security.Cryptography;

// ── 공정한 뽑기 ─ 로또추첨기와 타로가 함께 써요 ──────────────────────────────
// 보통 난수(Random)는 씨앗이 약 21억 가지뿐이라 78장을 섞는 모든 순서를 만들지 못해요.
// 그래서 Windows 의 암호용 난수를 쓰고, 나머지 연산에서 생기는 쏠림도 버려서 모든 경우가 똑같은 확률로 나오게 해요
internal static class Fair
{
	private static readonly RNGCryptoServiceProvider src = new RNGCryptoServiceProvider(); private static readonly byte[] buf = new byte[256]; private static int at = 256;
	private static uint U32() { if (at > 252) { src.GetBytes(buf); at = 0; } uint v = BitConverter.ToUInt32(buf, at); at += 4; return v; }
	// 0 이상 n 미만
	public static int Next(int n) { if (n <= 1) return 0; uint un = (uint)n, lim = uint.MaxValue - (uint.MaxValue % un + 1) % un, v; do v = U32(); while (v > lim); return (int)(v % un); }
	public static double Unit() { return U32() / 4294967296.0; }
	// 피셔–예이츠 섞기: 모든 순서가 똑같은 확률
	public static void Shuffle<T>(IList<T> a) { for (int i = a.Count - 1; i > 0; i--) { int j = Next(i + 1); T t = a[i]; a[i] = a[j]; a[j] = t; } }
}
