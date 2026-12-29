//go:build windows

package main

import (
	"regexp"
	"runtime"
	"strconv"
	"strings"
	"syscall"
	"testing"
	"time"
	"unsafe"
)

func TestClipboard(t *testing.T) {
	want := "국가유산 현상변경\r\n허가 신청 ㆍ ① 100㎡ 「문화유산법」"
	before := clipboardSeq()
	if err := writeClipboard(want, "<table><tr><td>허가</td></tr></table>"); err != nil {
		t.Fatal(err)
	}
	if clipboardSeq() == before {
		t.Error("클립보드가 바뀌면 번호도 바뀌어야 한다")
	}
	got, err := readClipboard()
	if err != nil || got != want {
		t.Errorf("%q %v", got, err)
	}
}

// 한글·엑셀이 읽는 'HTML Format' 의 머리말에 적힌 자리가 맞는지
func TestHTMLFormat(t *testing.T) {
	frag := "<table><tr><td>국가유산</td></tr></table>"
	b := string(cfHTML(frag))
	at := func(k string) int {
		m := regexp.MustCompile(k + `:(\d+)`).FindStringSubmatch(b)
		n, _ := strconv.Atoi(m[1])
		return n
	}
	if got := b[at("StartFragment"):at("EndFragment")]; got != frag {
		t.Errorf("조각 %q", got)
	}
	if !strings.HasPrefix(b[at("StartHTML"):], "<html>") || !strings.HasSuffix(b[:at("EndHTML")], "</html>") {
		t.Error("머리말의 자리가 틀렸다")
	}
}

func TestHotkey(t *testing.T) {
	reg := make(chan string, 1)
	startHotkeyLoop(func() {}, reg)
	select {
	case s := <-reg:
		if s == "" {
			t.Error("등록할 수 있는 단축키가 없다")
		}
		t.Log("단축키", s)
	case <-time.After(3 * time.Second):
		t.Error("단축키 등록이 끝나지 않는다")
	}
}

// oldWindow 는 예전 판의 창을 흉내 낸다. 창이 닫히면 done 이 닫힌다.
func oldWindow(t *testing.T, title string) (done chan struct{}) {
	done = make(chan struct{})
	up := make(chan uintptr)
	go func() {
		runtime.LockOSThread()
		defer close(done)
		type wndClass struct {
			Size, Style                        uint32
			Proc                               uintptr
			ClsExtra, WndExtra                 int32
			Instance, Icon, Cursor, Background uintptr
			Menu, Class                        *uint16
			IconSm                             uintptr
		}
		c, _ := syscall.UTF16PtrFromString("webview")
		n, _ := syscall.UTF16PtrFromString(title)
		wc := wndClass{Proc: user32.NewProc("DefWindowProcW").Addr(), Class: c}
		wc.Size = uint32(unsafe.Sizeof(wc))
		user32.NewProc("RegisterClassExW").Call(uintptr(unsafe.Pointer(&wc)))
		h, _, _ := user32.NewProc("CreateWindowExW").Call(0, uintptr(unsafe.Pointer(c)), uintptr(unsafe.Pointer(n)), 0x00CF0000, 10, 10, 200, 100, 0, 0, 0, 0)
		up <- h
		var m winMsg
		for {
			if r, _, _ := pIsWindow.Call(h); r == 0 {
				return
			}
			pGetMessageW.Call(uintptr(unsafe.Pointer(&m)), 0, 0, 0)
			user32.NewProc("DispatchMessageW").Call(uintptr(unsafe.Pointer(&m)))
		}
	}()
	if h := <-up; h == 0 {
		t.Skip("창을 만들 수 없는 환경")
	}
	return done
}

func TestSingleInstance(t *testing.T) {
	if !singleInstance(appTitle, oldTitles...) {
		t.Fatal("처음 켤 때는 켜져야 한다")
	}
	done := oldWindow(t, oldTitles[0])
	if !singleInstance(appTitle, oldTitles...) {
		t.Error("예전 판이 켜져 있으면 닫고 켜져야 한다")
	}
	select {
	case <-done:
	case <-time.After(3 * time.Second):
		t.Error("예전 판의 창이 닫히지 않았다")
	}
	oldWindow(t, appTitle)
	if singleInstance(appTitle, oldTitles...) {
		t.Error("같은 판이 켜져 있으면 새로 켜지 않는다")
	}
}
