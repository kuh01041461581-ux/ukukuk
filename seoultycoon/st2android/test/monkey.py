"""실행기를 고친 뒤 돌리는 동일성 시험(원숭이 시험).
난수와 시계를 고정한 시험용 실행기로 같은 키를 아무렇게나 눌러, 메모리 청소를 끈 게임과 켠 게임의 화면·글자 기록이 끝까지 같은지 본다.
사용: python3 st2android/test/monkey.py [씨앗 1 2 3 …] [--mod 폴더] [--gc 0|1|2] [--n 누를 횟수]
  --mod  모드 그림·글자 폴더(기본: 빌드가 만든 앱 자료 st2android/mod)   --gc  2(기본) = 매 틱 청소하고 치운 자리를 독으로 채움, 1 = 매 틱 청소, 0 = 제품과 같게
Host/Heap/Lib/GfxLib 를 손대면 최소 씨앗 4개를 gc 2 로 돌려 모두 '같음'이어야 한다."""
import sys, os, re, subprocess, shutil, tempfile
from concurrent.futures import ThreadPoolExecutor
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); J = R + '/st2android/src/com/seoultycoon/st2/'
def opt(k, d):
    if k in sys.argv: i = sys.argv.index(k); v = sys.argv[i + 1]; del sys.argv[i:i + 2]; return v
    return d
mod, gc, cnt = os.path.abspath(opt('--mod', R + '/st2android/mod')), opt('--gc', '2'), opt('--n', '220'); seeds = sys.argv[1:] or ['1', '2']
T = tempfile.mkdtemp(prefix='monkey'); env = {k: v for k, v in os.environ.items() if k not in ('JAVA_TOOL_OPTIONS', '_JAVA_OPTIONS')}
def javac(*f): subprocess.run(['javac', '-nowarn', '-encoding', 'UTF-8', '-cp', T + '/cls', '-d', T + '/cls', *f], check=True, env=env, stderr=subprocess.DEVNULL)
def fixed(name, *pairs):
    s = open(J + name, encoding='utf-8').read()
    for a, b in pairs: assert s.count(a) == 1, (name, a); s = s.replace(a, b)
    open(T + '/' + name, 'w', encoding='utf-8').write(s); return T + '/' + name
os.makedirs(T + '/cls'); javac(*[J + f for f in os.listdir(J) if f.endswith('.java')])
javac(fixed('Lib.java', ('new Random()', 'new Random(4242 + H.vnow)'), ('java.util.Calendar.getInstance()', 'new java.util.GregorianCalendar(2026, 11, 28, 10, 30, 0)'), ('new Date()', 'new Date(1790000000000L)')), fixed('Surf.java', ('System.currentTimeMillis()', '0L')), R + '/st2android/test/JvmRun.java')
START = 't 900\nk 56\nt 60\n' + 'k 53\nt 60\n' * 11 + 'k 48\nt 60\n'          # 새 게임 → 안내를 넘기고 시청 앞까지
def run(seed, mode):
    D = f'{T}/{seed}_{mode}'; os.makedirs(D + '/repl'); os.makedirs(D + '/out/save'); shutil.copy(mod + '/data1.pak', D + '/out/save/')
    open(D + '/repl/cmd', 'w').write(START + f'rich {seed}\nmk {seed} {cnt} 25\nq\n')
    with open(D + '/log', 'w') as f: subprocess.run(['java', '-Xmx1200m', '-cp', T + '/cls', 'JvmRun', 'work/st2/client.bin1116', 'work/st2', D + '/out', 'android/assets/galmuri11.ttf', '1', ''], cwd=R, stdout=f, stderr=subprocess.STDOUT, timeout=300, env=dict(env, REPL=D + '/repl', MOD=mod, ST2GC=mode, TXLOG='1', AUTOTUT='1'))
    L = open(D + '/log', errors='replace').read().split('\n'); return [re.sub(r'id=\d+', 'id', l) for l in L if l[:3] in ('MK ', 'TX ', 'PLA', 'MKE')], sorted({l[:120] for l in L if 'IMPL-ERR' in l or 'THROW' in l or 'GC-ERR' in l or 'unmapped' in l})
bad = 0
with ThreadPoolExecutor(min(4, os.cpu_count() or 2)) as ex:
    F = {(s, m): ex.submit(run, s, m) for s in seeds for m in ('-1', gc)}
    for s in seeds:
        (a, _), (b, e) = F[s, '-1'].result(), F[s, gc].result(); ok = a == b and a and a[-1].startswith('MKEND') and not e; bad += not ok; i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None)
        print(f'씨앗 {s}: 기록 {len(a)}줄', '같음' if ok else f'다름! 처음 {i}: {a[i] if i is not None else ""} / {b[i] if i is not None else ""}', *e, flush=True)
shutil.rmtree(T, ignore_errors=True); sys.exit(1 if bad else 0)
