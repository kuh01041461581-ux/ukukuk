package main

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"runtime/debug"
	"sort"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"lawfinder/lawidx"
)

// Library 는 프로그램 안에 넣은 법령 색인과, 쓰면서 새로 받은 법령(개정본·색인에 없던 법령)을 함께 관리한다.
// 조문을 고르는 일은 이 색인으로 하고, 보여주는 조문은 법제처의 현행 조문과 맞춰 본다.

//go:embed lawidx/data/laws.gz
var lawsGz []byte

//go:embed lawidx/data/date.txt
var lawsDate string

//go:embed lawidx/data/names.gz
var namesGz []byte

type Library struct {
	c     *MCPClient
	dir   string // 새로 받은 법령을 두는 곳 (빈 글이면 저장하지 않는다)
	ix    atomic.Pointer[lawidx.Index]
	names atomic.Pointer[lawidx.Names] // 현행 법령 전체의 이름
	ready chan struct{}
	mu    sync.Mutex // sts, tried
	sts   []lawidx.Statute
	tried map[string]time.Time
	added int

	refreshing atomic.Bool
}

func NewLibrary(c *MCPClient, dir string) *Library {
	return &Library{c: c, dir: dir, ready: make(chan struct{}), tried: map[string]time.Time{}}
}

// Load 는 시작할 때 뒤에서 색인을 푼다 (1초 안팎).
func (l *Library) Load() {
	defer close(l.ready)
	if t := l.savedNames(); t != "" {
		l.names.Store(lawidx.ParseNames(t))
	} else {
		l.names.Store(lawidx.LoadNames(namesGz))
	}
	sts, err := lawidx.Unpack(lawsGz)
	if err != nil {
		sts = nil
	}
	l.mu.Lock()
	l.sts = l.merge(sts, l.saved())
	if gone := l.readState().Gone; len(gone) > 0 {
		out := map[string]bool{}
		for _, n := range gone {
			out[lawidx.NormName(n)] = true
		}
		var keep []lawidx.Statute
		for _, s := range l.sts {
			if !out[lawidx.NormName(s.Name)] {
				keep = append(keep, s)
			}
		}
		l.sts = keep
	}
	ix := lawidx.Build(l.sts)
	l.mu.Unlock()
	l.ix.Store(ix)
	go func() { time.Sleep(3 * time.Second); debug.FreeOSMemory() }() // 색인을 만들며 쓴 메모리를 돌려준다
}

func (l *Library) Index() *lawidx.Index {
	<-l.ready
	return l.ix.Load()
}

// Names 는 현행 법령 전체의 이름표.
func (l *Library) Names() *lawidx.Names {
	<-l.ready
	return l.names.Load()
}

func (l *Library) Ready() bool { return l.ix.Load() != nil }

// saved 는 전에 받아 둔 법령을 읽는다. 깨진 파일은 건너뛴다.
func (l *Library) saved() []lawidx.Statute {
	if l.dir == "" {
		return nil
	}
	fs, _ := filepath.Glob(filepath.Join(l.dir, "*.law"))
	sort.Strings(fs)
	var out []lawidx.Statute
	for _, f := range fs {
		b, err := os.ReadFile(f)
		if err != nil {
			continue
		}
		if s, err := lawidx.Unpack(b); err == nil {
			out = append(out, s...)
		} else {
			os.Remove(f)
		}
	}
	return out
}

// merge 는 이름이 같은 법령을 더 새로운 시행일의 것으로 바꾸고, 없던 법령은 더한다.
func (l *Library) merge(base, more []lawidx.Statute) []lawidx.Statute {
	at := map[string]int{}
	for i := range base {
		at[lawidx.NormName(base[i].Name)] = i
	}
	for _, s := range more {
		k := lawidx.NormName(s.Name)
		if i, ok := at[k]; ok {
			if s.Ef >= base[i].Ef {
				if s.Short == "" {
					s.Short = base[i].Short
				}
				base[i] = s
			}
			continue
		}
		at[k] = len(base)
		base = append(base, s)
		l.added++
	}
	return base
}

func (l *Library) put(sts []lawidx.Statute) {
	l.mu.Lock()
	defer l.mu.Unlock()
	l.sts = l.merge(append([]lawidx.Statute{}, l.sts...), sts)
	l.ix.Store(lawidx.Build(l.sts))
	l.save(sts)
}

var reFile = regexp.MustCompile(`[^\p{L}\p{N} ]+`)

func fileName(s string) string {
	return truncate(strings.TrimSpace(reFile.ReplaceAllString(s, "_")), 80)
}

// once 는 같은 일을 짧은 사이에 되풀이하지 않게 한다.
func (l *Library) once(key string, gap time.Duration) bool {
	l.mu.Lock()
	defer l.mu.Unlock()
	if t, ok := l.tried[key]; ok && time.Since(t) < gap {
		return false
	}
	l.tried[key] = time.Now()
	return true
}

// Fetch 는 법령 하나와 그 시행령·시행규칙을 법제처에서 받아 색인에 넣는다.
func (l *Library) Fetch(name string) (added []string, err error) {
	base := baseLaw(name)
	if !l.once("fetch|"+lawidx.NormName(base), 10*time.Minute) {
		return nil, fmt.Errorf("방금 받아 본 법령입니다")
	}
	ls, err := l.c.lawNames(base, 60)
	if err != nil {
		return nil, err
	}
	want := map[string]bool{lawidx.NormName(base): true, lawidx.NormName(base + "시행령"): true, lawidx.NormName(base + "시행규칙"): true}
	var fam []Law
	for _, x := range ls {
		if want[lawidx.NormName(x.Name)] {
			fam = append(fam, x)
		}
	}
	if len(fam) == 0 {
		return nil, fmt.Errorf("「%s」%s 찾지 못했습니다", base, josa(base, "을", "를"))
	}
	return l.download(base, fam)
}

func (l *Library) download(base string, fam []Law) (added []string, err error) {
	got := make([]*lawidx.Statute, len(fam))
	errs := make([]error, len(fam))
	var wg sync.WaitGroup
	for i, x := range fam {
		wg.Add(1)
		go func(i int, x Law) {
			defer wg.Done()
			s, err := l.page(x)
			if err != nil {
				errs[i] = err
				return
			}
			s.Base = base
			got[i] = &s
		}(i, x)
	}
	wg.Wait()
	var sts []lawidx.Statute
	for i, s := range got {
		if s != nil {
			sts = append(sts, *s)
			added = append(added, s.Name)
		} else if err == nil {
			err = errs[i]
		}
	}
	if len(sts) > 0 {
		l.put(sts)
		err = nil
	}
	return added, err
}

// lawBase 는 법령 화면 주소의 앞부분. 시험할 때만 바꾼다.
var lawBase = "https://www.law.go.kr"

func lawPage(x Law) string {
	// ancYnChk=0 이 있어야 그 시행일에 실제로 시행 중인 글이 온다. 없으면 나중에 시행될 개정문까지 섞인다.
	return lawBase + "/LSW/lsInfoR.do?lsiSeq=" + url.QueryEscape(x.MST) + "&efYd=" + url.QueryEscape(x.EfYd) + "&ancYnChk=0"
}

// Renew 는 색인의 법령이 개정된 것을 알았을 때 새 본문으로 바꾼다.
func (l *Library) Renew(name string) bool {
	if !l.once("renew|"+lawidx.NormName(name), 6*time.Hour) {
		return false
	}
	ix := l.Index()
	st, _ := ix.Statute(name)
	if st == nil {
		return false
	}
	x := l.c.lawInfo(st.Name)
	if x.MST == "" || x.EfYd <= st.Ef {
		return false
	}
	a, err := l.download(st.Base, []Law{x})
	return err == nil && len(a) > 0
}

// Asof 는 색인 기준일을 보기 좋게 적는다.
func (l *Library) Asof() string {
	return dateText(l.readState().Checked)
}

// ───────── 현행 조문과 맞춰 보기 ─────────

// articleLines 는 get_article 응답을 색인과 같은 줄 모양으로 편다.
func articleLines(a obj) []string {
	var out []string
	add := func(s string) {
		s, _ = cleanLawText(s)
		s = strings.TrimSpace(reHeadArt.ReplaceAllString(s, ""))
		if s != "" {
			out = append(out, s)
		}
	}
	// 항 번호 없이 첫머리 다음에 바로 호가 이어지는 조문은 첫머리가 본문에만 있다.
	body, first := str(a["본문"]), ""
	if hs := children(a, "항"); len(hs) > 0 {
		first = squash(str(hs[0]["내용"]))
	}
	if first == "" || !strings.Contains(squash(body), first) {
		add(body)
	}
	var walk func(m obj)
	walk = func(m obj) {
		for _, key := range []string{"항", "호", "목"} {
			for _, c := range children(m, key) {
				add(str(c["내용"]))
				walk(c)
			}
		}
	}
	walk(a)
	return out
}

// 가운뎃점은 법제처 안에서도 화면마다 ㆍ(U+318D, 글자로 분류된다)와 ·(U+00B7)로 다르다. 견줄 때는 뺀다.
var reLoose = regexp.MustCompile(`[^\p{L}\p{N}]+|[ㆍᆞ]+`)

func looseText(ls []string) string {
	return reLoose.ReplaceAllString(strings.Join(ls, ""), "")
}

type liveArt struct {
	Lines   []string
	Title   string
	Ef      string
	Changed bool
	Fuller  bool // 글은 같은데 색인에 없던 표가 더 들어 있다
	Source  string
}

// Check 는 조문을 법제처에서 다시 받아 색인의 글과 견준다.
func (l *Library) Check(law string, no int, br string, have []string) (liveArt, error) {
	a, err := l.c.article(law, no, br)
	if err != nil {
		return liveArt{}, err
	}
	v := liveArt{Lines: articleLines(a), Title: str(a["제목"]), Ef: str(a["시행일자"]), Source: str(a["출처"])}
	if v.Ef == "" {
		v.Ef = str(a["법령_시행일자"])
	}
	x, y := looseText(have), looseText(v.Lines)
	if x != y && !nearSame(x, y) {
		v.Fuller = holds(y, x)
		v.Changed = !v.Fuller
	}
	return v, nil
}

// holds: long 이 short 의 앞뒤를 그대로 두고 가운데에 덧붙인 글인지 (조문 안의 표는 색인에 담지 않는다)
func holds(long, short string) bool {
	x, y := []rune(long), []rune(short)
	if len(y) == 0 || len(x) <= len(y) {
		return false
	}
	i, j := 0, 0
	for i < len(y) && x[i] == y[i] {
		i++
	}
	for j < len(y)-i && x[len(x)-1-j] == y[len(y)-1-j] {
		j++
	}
	return i+j == len(y)
}

// nearSame: 표기만 조금 다른 글인지 (한자 병기, 개정 표시 등)
func nearSame(a, b string) bool {
	x, y := []rune(a), []rune(b)
	if len(x) == 0 || len(y) == 0 {
		return false
	}
	d := len(x) - len(y)
	if d < 0 {
		d = -d
	}
	if d*50 > len(x) { // 길이가 2% 넘게 다르면 다른 글
		return false
	}
	// 앞뒤에서 같은 만큼을 뺀 가운데가 아주 짧으면 같은 글로 본다.
	i := 0
	for i < len(x) && i < len(y) && x[i] == y[i] {
		i++
	}
	j := 0
	for j < len(x)-i && j < len(y)-i && x[len(x)-1-j] == y[len(y)-1-j] {
		j++
	}
	return len(x)-i-j <= 2 && len(y)-i-j <= 2
}

func jsonObj(s string) obj {
	var o obj
	json.Unmarshal([]byte(s), &o)
	return o
}
