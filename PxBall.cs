using System;
using System.Drawing;

// ── 3D 공 그리기 ─ 로또공·농구공·볼링공·배구공처럼 구르는 공을 진짜 구면으로 그려요 ─────────────────
// 화소마다 구면의 방향을 구해서 그 방향의 무늬를 읽고, 빛(명암·창문 반사·하늘빛 테두리)은 미리 계산해 둔 표를 곱해요. 그래서 여러 개를 그려도 가벼워요
internal static unsafe partial class Px
{
	private const int SN = 160; private static ushort[] sMul; private static byte[] sAdd;
	private static void Light()
	{
		ushort[] m = new ushort[SN * SN]; byte[] a = new byte[SN * SN * 3]; double ll = Math.Sqrt(0.46 * 0.46 + 0.62 * 0.62 + 0.64 * 0.64), lx = -0.46 / ll, ly = -0.62 / ll, lz = 0.64 / ll, hl = Math.Sqrt(lx * lx + ly * ly + (lz + 1) * (lz + 1)), hx = lx / hl, hy = ly / hl, hz = (lz + 1) / hl;
		for (int j = 0; j < SN; j++) for (int i = 0; i < SN; i++)
		{
			double x = i * 2.0 / (SN - 1) - 1, y = j * 2.0 / (SN - 1) - 1, q = x * x + y * y; if (q > 1) { double s = Math.Sqrt(q); x /= s; y /= s; q = 1; } double z = Math.Sqrt(Math.Max(0, 1 - q));
			double d = Math.Max(0, x * lx + y * ly + z * lz), rim = Math.Pow(1 - z, 3), bounce = Math.Max(0, x * 0.28 + y * 0.86 + z * 0.12); double mul = 0.40 + 0.70 * d + 0.12 * bounce - 0.14 * rim * (1 - d);
			double h = Math.Max(0, x * hx + y * hy + z * hz), spec = Math.Pow(h, 120) * 200 + Math.Pow(h, 16) * 34;
			// 창문 반사: 반사된 시선이 네모난 창에 닿으면 밝게 (가운데 창틀은 어둡게)
			double rx = 2 * z * x, ry = 2 * z * y, rz = 2 * z * z - 1, u = (rx * -ly + ry * lx) / Math.Sqrt(lx * lx + ly * ly), v = (rx * lx + ry * ly) / Math.Sqrt(lx * lx + ly * ly) - 0.77; double wu = Math.Min(1, Math.Max(0, (0.21 - Math.Abs(u)) * 14)), wv = Math.Min(1, Math.Max(0, (0.15 - Math.Abs(v)) * 14)); if (rz > 0) spec += 92 * wu * wv * (Math.Abs(u) < 0.02 ? 0.45 : 1);
			int k = j * SN + i; m[k] = (ushort)Math.Max(0, Math.Min(330, mul * 256)); a[k * 3] = (byte)Math.Min(255, spec + rim * 34 + bounce * 12); a[k * 3 + 1] = (byte)Math.Min(255, spec + rim * 44 + bounce * 9); a[k * 3 + 2] = (byte)Math.Min(255, spec + rim * 64 + bounce * 4);
		}
		sAdd = a; sMul = m;
	}
	// 공 무늬: 모든 방향을 정사각형 하나에 펼친 그림(팔면체 전개) + 멀리 보일 때 쓰는 작은 판
	public sealed class Skin { internal uint[][] M; internal int N; }
	public static Skin MakeSkin(int n, Func<float, float, float, Color> f)
	{
		Skin s = new Skin { N = n, M = new uint[3][] }; uint[] t = new uint[n * n];
		for (int j = 0; j < n; j++) for (int i = 0; i < n; i++)
		{
			int r = 0, g = 0, b = 0; for (int k = 0; k < 4; k++) { float x = (i + 0.25f + 0.5f * (k & 1)) * 2f / n - 1f, y = (j + 0.25f + 0.5f * (k >> 1)) * 2f / n - 1f, z = 1f - Math.Abs(x) - Math.Abs(y); if (z < 0f) { float ox = x; x = (1f - Math.Abs(y)) * (x >= 0f ? 1f : -1f); y = (1f - Math.Abs(ox)) * (y >= 0f ? 1f : -1f); } float l = (float)Math.Sqrt(x * x + y * y + z * z); Color c = f(x / l, y / l, z / l); r += c.R; g += c.G; b += c.B; }
			t[j * n + i] = 0xFF000000u | (uint)(r / 4) << 16 | (uint)(g / 4) << 8 | (uint)(b / 4);
		}
		s.M[0] = t; for (int q = 1; q < 3; q++) { int h = n >> q; uint[] p = s.M[q - 1], o = new uint[h * h]; for (int j = 0; j < h; j++) for (int i = 0; i < h; i++) { uint a = p[j * 2 * h * 2 + i * 2], b = p[j * 2 * h * 2 + i * 2 + 1], c = p[(j * 2 + 1) * h * 2 + i * 2], d = p[(j * 2 + 1) * h * 2 + i * 2 + 1]; uint v = 0xFF000000u; for (int sh = 0; sh <= 16; sh += 8) v |= ((((a >> sh) & 255) + ((b >> sh) & 255) + ((c >> sh) & 255) + ((d >> sh) & 255)) >> 2) << sh; o[j * h + i] = v; } s.M[q] = o; }
		return s;
	}
	// 공 하나: (cx,cy) 가운데 · r 반지름 · R 방향(3×3 회전 행렬) · skin 무늬가 없으면 색 c + 번호판(gl: gn×gn 글자 농도). fog 는 유리 너머로 흐려지는 색
	public static bool Sphere(Graphics g, float cx, float cy, float r, Color c, Skin skin, byte[] gl, int gn, float[] R, Color fog, float fogK, float al)
	{
		if (!On(g) || r <= 0.3f) return false; if (sMul == null) Light(); float[] e = T(g); int k0, k1, k2, k3; if (Clipped(g, e, out k0, out k1, out k2, out k3) == 2) return false;
		float X = cx * e[0] + cy * e[2] + e[4], Y = cx * e[1] + cy * e[3] + e[5], Q = r * (float)Math.Sqrt(e[0] * e[0] + e[1] * e[1]), inv = 1f / Q; int x0 = Math.Max(k0, (int)Math.Floor(X - Q - 1f)), y0 = Math.Max(k1, (int)Math.Floor(Y - Q - 1f)), x1 = Math.Min(k2, (int)Math.Ceiling(X + Q + 1f)), y1 = Math.Min(k3, (int)Math.Ceiling(Y + Q + 1f)); if (x0 >= x1 || y0 >= y1) return true;
		float r0 = R[0], r1 = R[1], r2 = R[2], r3 = R[3], r4 = R[4], r5 = R[5], r6 = R[6], r7 = R[7], r8 = R[8], lim = (1f + inv) * (1f + inv), edge = Math.Max(0f, 1f - 0.5f * inv); edge *= edge; int cr = c.R, cg = c.G, cb = c.B, fk = (int)(fogK * 256f), fr = fog.R, fg = fog.G, fb = fog.B, A = (int)(al * 256f);
		int lv = 0, sn = 0; uint[] tx = null; if (skin != null) { float want = skin.N * 0.5f; while (lv < 2 && want > Q * 1.9f) { lv++; want *= 0.5f; } tx = skin.M[lv]; sn = skin.N >> lv; } const float DR = 0.60f; float gs = gn / (2f * DR), gh = gn * 0.5f - 0.5f;
		fixed (ushort* mt = sMul) fixed (byte* at = sAdd) fixed (byte* gp = gl) fixed (uint* tp = tx)
			for (int y = y0; y < y1; y++)
			{
				float ny0 = (y + 0.5f - Y) * inv, yy = ny0 * ny0; if (yy >= lim) continue; uint* d = (uint*)(bits + y * (long)bst) + x0;
				for (int x = x0; x < x1; x++, d++)
				{
					float nx = (x + 0.5f - X) * inv, ny = ny0, q = nx * nx + yy, nz; if (q >= lim) continue; int cov = 256;
					if (q > edge) { float ds = (float)Math.Sqrt(q); cov = (int)(((1f - ds) * Q + 0.5f) * 256f); if (cov <= 0) continue; if (cov > 256) cov = 256; if (ds > 0.999f) { float k = 0.999f / ds; nx *= k; ny *= k; q = 0.998f; } } nz = (float)Math.Sqrt(1f - q);
					float bx = r0 * nx + r3 * ny + r6 * nz, by = r1 * nx + r4 * ny + r7 * nz, bz = r2 * nx + r5 * ny + r8 * nz; int pr = cr, pg = cg, pb = cb;
					if (tp != null)
					{
						float s = 1f / (Math.Abs(bx) + Math.Abs(by) + Math.Abs(bz)), u = bx * s, v = by * s; if (bz < 0f) { float ou = u; u = (1f - Math.Abs(v)) * (u >= 0f ? 1f : -1f); v = (1f - Math.Abs(ou)) * (v >= 0f ? 1f : -1f); }
						float fu = Math.Max(0f, Math.Min(sn - 1.001f, (u + 1f) * 0.5f * sn - 0.5f)), fv = Math.Max(0f, Math.Min(sn - 1.001f, (v + 1f) * 0.5f * sn - 0.5f)); int iu = (int)fu, iv = (int)fv; uint wu = (uint)((fu - iu) * 256f), wv = (uint)((fv - iv) * 256f); uint* p = tp + iv * sn + iu;
						ulong t = ((X2(p[0], p[1], wu) * (256 - wv) + X2(p[sn], p[sn + 1], wu) * wv) >> 8) & M; uint tc = P(t); pr = (int)(tc >> 16) & 255; pg = (int)(tc >> 8) & 255; pb = (int)tc & 255;
					}
					else if (gp != null && (bz > 0.7f || bz < -0.7f))
					{
						float gx = bz > 0f ? bx : -bx, rho = (float)Math.Sqrt(gx * gx + by * by); int dk = (int)(((DR - rho) * Q + 0.5f) * 256f);
						if (dk > 0)
						{
							if (dk > 256) dk = 256; float fu = gx * gs + gh, fv = by * gs + gh; int ga = 0; if (fu >= 0f && fv >= 0f && fu < gn - 1 && fv < gn - 1) { int iu = (int)fu, iv = (int)fv, wu = (int)((fu - iu) * 256f), wv = (int)((fv - iv) * 256f); byte* p = gp + iv * gn + iu; ga = ((p[0] * (256 - wu) + p[1] * wu) * (256 - wv) + (p[gn] * (256 - wu) + p[gn + 1] * wu) * wv) >> 16; }
							int wr = 252 - ((252 - 34) * ga >> 8), wg = 252 - ((252 - 34) * ga >> 8), wb = 247 - ((247 - 46) * ga >> 8); pr += (wr - pr) * dk >> 8; pg += (wg - pg) * dk >> 8; pb += (wb - pb) * dk >> 8;
						}
					}
					int li = (int)((ny * 0.5f + 0.5f) * (SN - 1) + 0.5f) * SN + (int)((nx * 0.5f + 0.5f) * (SN - 1) + 0.5f), mu = mt[li]; byte* ad = at + li * 3; pr = (pr * mu >> 8) + ad[0]; pg = (pg * mu >> 8) + ad[1]; pb = (pb * mu >> 8) + ad[2]; if (pr > 255) pr = 255; if (pg > 255) pg = 255; if (pb > 255) pb = 255;
					if (fk > 0) { pr += (fr - pr) * fk >> 8; pg += (fg - pg) * fk >> 8; pb += (fb - pb) * fk >> 8; }
					int w = cov * A >> 8; if (w >= 255) { *d = 0xFF000000u | (uint)pr << 16 | (uint)pg << 8 | (uint)pb; continue; } uint o = *d; int or = (int)(o >> 16) & 255, og = (int)(o >> 8) & 255, ob = (int)o & 255; *d = 0xFF000000u | (uint)(or + ((pr - or) * w >> 8)) << 16 | (uint)(og + ((pg - og) * w >> 8)) << 8 | (uint)(ob + ((pb - ob) * w >> 8));
				}
			}
		return true;
	}
	// 굴린 만큼 돌리기: 화면에서 (dx,dy) 만큼 구르면 그 방향으로 공이 돌아가요
	public static void Roll(float[] R, float dx, float dy, float r) { float l = (float)Math.Sqrt(dx * dx + dy * dy); if (l < 0.001f || r <= 0f) return; Turn(R, -dy / l, dx / l, 0f, l / r); }
	public static readonly float[] I3 = { 1, 0, 0, 0, 1, 0, 0, 0, 1 };   // 돌리지 않은 방향 (고치지 말 것)
	public static float[] Ident() { return new float[] { 1, 0, 0, 0, 1, 0, 0, 0, 1 }; }
	// 축 (kx,ky,kz) 둘레로 a 라디안 (로드리게스 공식) + 오차가 쌓이지 않게 바로잡기
	public static void Turn(float[] R, float kx, float ky, float kz, float a)
	{
		float l = (float)Math.Sqrt(kx * kx + ky * ky + kz * kz); if (l < 1e-6f || Math.Abs(a) < 1e-6f) return; kx /= l; ky /= l; kz /= l; float c = (float)Math.Cos(a), s = (float)Math.Sin(a), v = 1f - c;
		float m0 = c + kx * kx * v, m1 = kx * ky * v - kz * s, m2 = kx * kz * v + ky * s, m3 = ky * kx * v + kz * s, m4 = c + ky * ky * v, m5 = ky * kz * v - kx * s, m6 = kz * kx * v - ky * s, m7 = kz * ky * v + kx * s, m8 = c + kz * kz * v;
		for (int j = 0; j < 3; j++) { float x = R[j], y = R[3 + j], z = R[6 + j]; R[j] = m0 * x + m1 * y + m2 * z; R[3 + j] = m3 * x + m4 * y + m5 * z; R[6 + j] = m6 * x + m7 * y + m8 * z; }
		float n = (float)Math.Sqrt(R[0] * R[0] + R[3] * R[3] + R[6] * R[6]); R[0] /= n; R[3] /= n; R[6] /= n; float d = R[0] * R[1] + R[3] * R[4] + R[6] * R[7]; R[1] -= d * R[0]; R[4] -= d * R[3]; R[7] -= d * R[6]; n = (float)Math.Sqrt(R[1] * R[1] + R[4] * R[4] + R[7] * R[7]); R[1] /= n; R[4] /= n; R[7] /= n; R[2] = R[3] * R[7] - R[6] * R[4]; R[5] = R[6] * R[1] - R[0] * R[7]; R[8] = R[0] * R[4] - R[3] * R[1];
	}
}
