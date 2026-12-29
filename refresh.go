package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"runtime/debug"
	"strings"
	"sync"
	"time"

	"lawfinder/lawidx"
)

// 담아 둔 법령을 새로 맞추는 일. 현행 법령 목록을 한 번에 받아 시행일이 달라진 법령만 다시 받는다.
// 일주일에 한 번 뒤에서 하고, 설정 화면의 단추로도 할 수 있다.

type libState struct {
	Checked string   `json:"checked"` // 마지막으로 목록과 맞춰 본 날 (20270105)
	Gone    []string `json:"gone"`    // 폐지되었거나 이름이 바뀐 법령
}

func (l *Library) statePath() string { return filepath.Join(l.dir, "state.json") }

func (l *Library) readState() (s libState) {
	if l.dir != "" {
		if b, err := os.ReadFile(l.statePath()); err == nil {
			json.Unmarshal(b, &s)
		}
	}
	if d := strings.TrimSpace(lawsDate); len(s.Checked) != 8 || s.Checked < d {
		s = libState{Checked: d} // 프로그램에 담긴 자료가 더 새것이다
	}
	return
}

func (l *Library) writeState(s libState) {
	if l.dir == "" {
		return
	}
	os.MkdirAll(l.dir, 0o755)
	b, _ := json.Marshal(s)
	os.WriteFile(l.statePath(), b, 0o644)
}

// Stale: 일주일 넘게 맞춰 보지 않았는지
func (l *Library) Stale(now time.Time) bool {
	t, err := time.ParseInLocation("20060102", l.readState().Checked, now.Location())
	return err == nil && now.Sub(t) > 7*24*time.Hour
}

// Refresh 는 담아 둔 법령을 현행 법령 목록과 맞춘다. 바뀐 법령의 수를 돌려준다.
func (l *Library) Refresh(progress func(done, total int)) (changed int, err error) {
	if !l.refreshing.CompareAndSwap(false, true) {
		return 0, fmt.Errorf("이미 새로 받는 중이에요")
	}
	defer l.refreshing.Store(false)
	l.Index()
	all, err := l.c.lawNames("", 6000)
	if err != nil {
		return 0, err
	}
	if len(all) < 3000 { // 목록이 온전하지 않으면 손대지 않는다
		return 0, fmt.Errorf("법령 목록을 다 받지 못했어요. 잠시 뒤 다시 해 보세요")
	}
	now := map[string]Law{}
	for _, x := range all {
		now[lawidx.NormName(x.Name)] = x
	}
	l.mu.Lock()
	sts := append([]lawidx.Statute{}, l.sts...)
	l.mu.Unlock()
	st := l.readState()
	var want []Law
	base := map[string]string{}
	gone := map[string]bool{}
	for i := range sts {
		s := &sts[i]
		x, ok := now[lawidx.NormName(s.Name)]
		if !ok {
			gone[lawidx.NormName(s.Name)] = true
			st.Gone = append(st.Gone, s.Name)
			continue
		}
		if x.EfYd > s.Ef || x.EfYd == s.Ef && x.MST != s.MST {
			want = append(want, x)
			base[x.Name] = s.Base
		}
	}
	st.Gone = uniq(st.Gone)
	// 담아 둔 법률에 시행령이나 시행규칙이 새로 생겼으면 함께 받는다.
	have := map[string]bool{}
	for i := range sts {
		have[lawidx.NormName(sts[i].Name)] = true
	}
	for i := range sts {
		for _, tail := range []string{" 시행령", " 시행규칙"} {
			k := lawidx.NormName(sts[i].Base + tail)
			if x, ok := now[k]; ok && !have[k] {
				have[k] = true
				want = append(want, x)
				base[x.Name] = sts[i].Base
			}
		}
	}
	l.renewNames(all, now)
	var got []lawidx.Statute
	miss, done := 0, 0
	var mu sync.Mutex
	var wg sync.WaitGroup
	jobs := make(chan Law)
	for i := 0; i < 2; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for x := range jobs {
				s, err := l.page(x)
				mu.Lock()
				if err != nil {
					miss++
				} else {
					s.Base = base[x.Name]
					got = append(got, s)
				}
				done++
				d := done
				mu.Unlock()
				progress(d, len(want))
				time.Sleep(250 * time.Millisecond) // 법제처에 부담을 주지 않게 천천히
			}
		}()
	}
	for _, x := range want {
		jobs <- x
	}
	close(jobs)
	wg.Wait()
	if len(got) > 0 || len(gone) > 0 {
		l.mu.Lock()
		var keep []lawidx.Statute
		for _, s := range l.sts {
			if !gone[lawidx.NormName(s.Name)] {
				keep = append(keep, s)
			}
		}
		l.sts = l.merge(keep, got)
		l.ix.Store(lawidx.Build(l.sts))
		l.mu.Unlock()
		l.save(got)
	}
	if miss == 0 {
		st.Checked = time.Now().Format("20060102")
	}
	l.writeState(st)
	debug.FreeOSMemory()
	if miss > 0 {
		return len(got), fmt.Errorf("%d개는 받지 못했어요. 다음에 이어서 받을게요", miss)
	}
	return len(got), nil
}

func (l *Library) namesPath() string { return filepath.Join(l.dir, "names.tsv") }

// savedNames 는 새로 맞추며 받아 둔 이름표. 프로그램에 담긴 것이 더 새것이면 쓰지 않는다.
func (l *Library) savedNames() string {
	if l.dir == "" || l.readState().Checked <= strings.TrimSpace(lawsDate) {
		return ""
	}
	b, err := os.ReadFile(l.namesPath())
	if err != nil || strings.Count(string(b), "\n") < 1500 {
		return ""
	}
	return string(b)
}

// renewNames 는 법령 이름표를 새 목록으로 바꾼다. 새로 생긴 법률도 이름으로 알아볼 수 있다.
func (l *Library) renewNames(all []Law, now map[string]Law) {
	var sb strings.Builder
	n := 0
	for _, x := range all {
		if subPart(x.Name) != "" {
			if _, ok := now[lawidx.NormName(baseLaw(x.Name))]; ok {
				continue // 법률의 시행령ㆍ시행규칙은 법률 이름으로 찾는다
			}
		}
		n++
		fmt.Fprintf(&sb, "%s\t%s\t%s\t%s\n", x.Name, x.Short, x.Type, x.Ministry)
	}
	if n < 1500 {
		return
	}
	l.names.Store(lawidx.ParseNames(sb.String()))
	if l.dir != "" {
		os.MkdirAll(l.dir, 0o755)
		os.WriteFile(l.namesPath(), []byte(sb.String()), 0o644)
	}
}

// page 는 법령 하나의 본문 화면을 받아 조문으로 푼다.
func (l *Library) page(x Law) (lawidx.Statute, error) {
	h, err := l.c.Get(lawPage(x))
	if err != nil {
		return lawidx.Statute{}, err
	}
	s, err := lawidx.Parse(h)
	if err != nil {
		return lawidx.Statute{}, err
	}
	s.Name, s.Short, s.Type, s.Ministry, s.MST, s.Ef = x.Name, x.Short, x.Type, x.Ministry, x.MST, x.EfYd
	return s, nil
}

func (l *Library) save(sts []lawidx.Statute) {
	if l.dir == "" {
		return
	}
	os.MkdirAll(l.dir, 0o755)
	for _, s := range sts {
		if b, err := lawidx.Pack([]lawidx.Statute{s}); err == nil {
			f := filepath.Join(l.dir, fileName(s.Name)+".law")
			if os.WriteFile(f+".tmp", b, 0o644) == nil {
				os.Rename(f+".tmp", f)
			}
		}
	}
}
