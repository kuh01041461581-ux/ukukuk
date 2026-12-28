package com.seoultycoon.st2;

import java.util.*;

/**
 * 게임 힙(0x50000000~)의 자리 배정과 청소.
 * 원본은 휴대폰의 자바 가상머신이 다 쓴 객체·그림을 치워 주는 것을 전제로 만들어졌는데, 예전 호스트는 한 번 만든 것을 끝까지 쥐고 있어서
 * 지역을 오갈 때마다 약 1.8MB 씩 쌓였다(오래 하면 메모리 부족). 여기서는 더 이상 어디에서도 가리키지 않는 것만 골라 치운다.
 *  - 보수적 표시-쓸기: 게임 코드가 쥐고 있을 수 있는 모든 곳(이미지·클래스 영역, 살아 있는 스레드의 레지스터와 스택, 호스트가 쥔 핸들)에서
 *    힙을 가리키는 것처럼 보이는 값은 전부 살아 있는 것으로 본다(블록 중간을 가리켜도 마찬가지).
 *  - tick0 의 맨 앞에서만 부른다(그 순간에는 실행 중인 게임 코드가 없고 스레드는 모두 저장된 상태).
 */
final class Heap {
    static final int BASE = Host.HI, GR = 4;                                              // 16바이트 칸
    static final byte FREE = 1, PERM = 2, HANDLE = 3, OBJ = 4, PRIM = 5, MARK = 0x40;      // 빈 자리 / 영구(표·런타임 자료) / 핸들 / 객체·참조 배열 / 숫자 배열
    static final int VM_LIMIT = 4 << 20, PIX_LIMIT = 24 << 20, OBJ_LIMIT = 60000;         // 이만큼 새로 만들면 청소
    /** 시험용: 0 보통, 1 매 틱 청소, 2 매 틱 청소 + 치운 자리를 독으로 채우고 다시 쓰지 않음, -1 청소 안 함 */
    static int mode = System.getenv("ST2GC") != null ? Integer.parseInt(System.getenv("ST2GC")) : 0;
    static final int POISON = 0xDEADBEEF;

    final Host H; final ThumbVm vm;
    byte[] kind = new byte[1 << 17];                       // 칸 번호 → 그 칸에서 시작하는 블록의 종류(이어지는 칸은 0)
    int end;                                               // 쓰고 있는 칸 수(힙 끝)
    int mapped;                                            // 페이지를 붙여 둔 바이트 수
    int[] runAt = new int[256], runLen = new int[256]; int runs, cur, maxRun;
    int[] perm = new int[256]; int perms;                  // 영구 블록 (시작 칸, 칸 수)
    int vmNew, objNew; long pixNew;
    public int collections; public long lastFreed, lastNanos;

    Heap(Host h) { H = h; vm = h.vm; }

    int limit() { return BASE + (end << GR); }
    int alloc(int n, byte k) {
        int g = Math.max(1, (n + 15) >> GR); vmNew += g << GR; objNew++;
        int at = take(g);
        if (at < 0) { at = end; end += g; grow(); }
        kind[at] = k;
        if (k == PERM) { if (perms + 2 > perm.length) perm = Arrays.copyOf(perm, perm.length * 2); perm[perms++] = at; perm[perms++] = g; }
        return BASE + (at << GR);
    }
    private void grow() {
        while (mapped < (end << GR)) { vm.map(BASE + mapped, 0x10000); mapped += 0x10000; }
        if (end > kind.length) kind = Arrays.copyOf(kind, Math.max(end, kind.length * 2));
    }
    /** 빈 자리에서 g 칸을 떼어 준다. 작은 것은 앞에서부터 차례로, 큰 것은 들어갈 자리를 찾는다. 없으면 -1 */
    private int take(int g) {
        if (g > maxRun) return -1;
        for (int i = cur; i < runs; i++) {
            if (runLen[i] >= g) {
                int at = runAt[i]; runAt[i] += g; runLen[i] -= g;
                if (runLen[i] > 0) kind[runAt[i]] = FREE; else if (i == cur) cur++;
                if (mode == 2) fill(at, at + g, 0);
                return at;
            }
            if (i == cur && runLen[i] <= 2) cur++;          // 자투리는 다음 청소 때 이웃과 합쳐진다
        }
        maxRun = g - 1; return -1;
    }
    private void fill(int g0, int g1, int v) {
        int a = BASE + (g0 << GR), e = BASE + (g1 << GR);
        while (a < e) { int o = a & 4095, l = Math.min(4096 - o, e - a); byte[] p = vm.pg[a >>> 12];
            if (v == 0) Arrays.fill(p, o, o + l, (byte) 0); else for (int i = 0; i < l; i += 4) vm.w32(a + i, v);
            a += l; }
    }

    // ================================================================ 표시
    private int[] todo = new int[1024]; private int top; private static final byte[] ZERO = new byte[4096];      // 한 번도 안 쓴 페이지는 건너뛴다
    void mark(int p) {
        int d = p - BASE; if (d < 0 || (d >>= GR) >= end) return;
        while (kind[d] == 0) d--;
        byte k = kind[d]; if (k == FREE || k == PERM || (k & MARK) != 0) return;
        kind[d] = (byte) (k | MARK); if (k == PRIM) return;
        if (top == todo.length) todo = Arrays.copyOf(todo, top * 2); todo[top++] = d;
    }
    /** [a, e) 의 낱말 가운데 힙을 가리키는 값을 모두 표시한다 */
    private void scan(int a, int e) {
        while (a < e) {
            int o = a & 4095, lim = Math.min(4096, o + (e - a)); byte[] p = vm.pg[a >>> 12];
            if (p != null && !(lim - o == 4096 && Arrays.equals(p, ZERO))) for (int i = o; i + 3 < lim; i += 4) {
                int hi = p[i + 3]; if ((hi & 0xF0) != 0x50) continue;
                mark((p[i] & 0xff) | (p[i + 1] & 0xff) << 8 | (p[i + 2] & 0xff) << 16 | hi << 24); }
            a += lim - o;
        }
    }
    private void drain() {
        while (top > 0) {
            int g = todo[--top], a = BASE + (g << GR);
            if (kind[g] == (HANDLE | MARK)) {
                mark(vm.r32(a)); Object o = H.st.get(a);
                if (o instanceof ArrayList) { for (Object v : (ArrayList<?>) o) if (v instanceof Integer) mark((Integer) v); }       // java.util.Stack
                else if (o instanceof int[]) for (int v : (int[]) o) mark(v);                                                       // Thread 의 대상
            } else { int e = g + 1; while (e < end && kind[e] == 0) e++; scan(a, BASE + (e << GR)); }
        }
    }
    private boolean dead(int h) { int d = h - BASE; return d >= 0 && (d >>= GR) < end && (kind[d] & MARK) == 0 && kind[d] != PERM; }

    // ================================================================ 청소
    void maybe() {
        if (mode < 0) return;
        if (mode > 0 || vmNew >= VM_LIMIT || pixNew >= PIX_LIMIT || objNew >= OBJ_LIMIT)
            try { collect(); } catch (RuntimeException ex) { H.pf.log("[GC-ERR] " + ex); if (H.verbose) ex.printStackTrace(); mode = -1; runs = 0; maxRun = 0; }      // 만일의 경우 예전처럼 안 치우고 계속 간다
    }
    void collect() {
        long t0 = System.nanoTime(); top = 0;
        // 1) 뿌리
        for (int[] r : new int[][]{{0, 0x1000}, {Host.BASE, Host.BASE + Host.IMGSZ}, {Host.LOW, H.lowPtr}}) scan(r[0], r[1]);
        for (int i = 0; i < perms; i += 2) scan(BASE + (perm[i] << GR), BASE + ((perm[i] + perm[i + 1]) << GR));
        for (Lib.Thr t : H.threads) { if (t.done) continue; mark(t.h); mark(t.target); if (t.ctx == null) continue;
            for (int i = 0; i < 16; i++) mark(t.ctx[i]); scan(t.ctx[13] & ~3, Host.stackTop(t.n)); }
        for (int h : H.singletons.values()) mark(h);
        for (int h : H.playing) mark(h);
        mark(H.currentCard); mark(H.gfxScreen); mark(H.jlet);
        drain();
        // 2) 호스트가 핸들마다 들고 있던 것(그림·글자·파일…)을 놓아 준다
        for (Iterator<Integer> it = H.st.keySet().iterator(); it.hasNext(); ) if (dead(it.next())) it.remove();
        for (Iterator<Integer> it = H.ar.keySet().iterator(); it.hasNext(); ) if (dead(it.next())) it.remove();
        for (Iterator<Integer> it = H.thrOf.keySet().iterator(); it.hasNext(); ) if (dead(it.next())) it.remove();
        // 3) 쓸기: 이웃한 빈 자리는 하나로 합친다
        long freed = 0; int start = -1; runs = 0; cur = 0; maxRun = 0;
        for (int g = 0; g < end; ) {
            int e = g + 1; while (e < end && kind[e] == 0) e++;
            byte k = kind[g];
            if (k == PERM || (k & MARK) != 0) { kind[g] = (byte) (k & ~MARK); if (start >= 0) { run(start, g); start = -1; } }
            else { if (k != FREE) { fill(g, e, mode == 2 ? POISON : 0); freed += e - g; } kind[g] = 0; if (start < 0) { start = g; kind[g] = FREE; } }
            g = e;
        }
        if (start >= 0) { if (mode == 2) run(start, end); else { kind[start] = 0; end = start; } }                                   // 맨 끝의 빈 자리는 돌려준다
        if (mode == 2) { runs = 0; maxRun = 0; }
        vmNew = objNew = 0; pixNew = 0; collections++; lastFreed = freed << GR; lastNanos = System.nanoTime() - t0;
    }
    private void run(int a, int b) {
        if (runs == runAt.length) { runAt = Arrays.copyOf(runAt, runs * 2); runLen = Arrays.copyOf(runLen, runs * 2); }
        runAt[runs] = a; runLen[runs++] = b - a; maxRun = Math.max(maxRun, b - a);
    }
}
