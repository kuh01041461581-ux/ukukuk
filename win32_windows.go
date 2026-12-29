//go:build windows

package main

import (
	"errors"
	"fmt"
	"runtime"
	"syscall"
	"time"
	"unsafe"
)

var (
	user32   = syscall.NewLazyDLL("user32.dll")
	kernel32 = syscall.NewLazyDLL("kernel32.dll")
	shell32  = syscall.NewLazyDLL("shell32.dll")

	pRegisterHotKey             = user32.NewProc("RegisterHotKey")
	pGetMessageW                = user32.NewProc("GetMessageW")
	pOpenClipboard              = user32.NewProc("OpenClipboard")
	pCloseClipboard             = user32.NewProc("CloseClipboard")
	pGetClipboardData           = user32.NewProc("GetClipboardData")
	pIsClipboardFormatAvailable = user32.NewProc("IsClipboardFormatAvailable")
	pGetClipboardSequenceNumber = user32.NewProc("GetClipboardSequenceNumber")
	pSendInput                  = user32.NewProc("SendInput")
	pGetAsyncKeyState           = user32.NewProc("GetAsyncKeyState")
	pShowWindow                 = user32.NewProc("ShowWindow")
	pIsIconic                   = user32.NewProc("IsIconic")
	pSetForegroundWindow        = user32.NewProc("SetForegroundWindow")
	pGetForegroundWindow        = user32.NewProc("GetForegroundWindow")
	pSetWindowPos               = user32.NewProc("SetWindowPos")
	pFindWindowW                = user32.NewProc("FindWindowW")
	pPostMessageW               = user32.NewProc("PostMessageW")
	pIsWindow                   = user32.NewProc("IsWindow")
	pFlashWindow                = user32.NewProc("FlashWindow")
	pMessageBoxW                = user32.NewProc("MessageBoxW")
	pGlobalLock                 = kernel32.NewProc("GlobalLock")
	pGlobalUnlock               = kernel32.NewProc("GlobalUnlock")
	pCreateMutexW               = kernel32.NewProc("CreateMutexW")
	pShellExecuteW              = shell32.NewProc("ShellExecuteW")
)

const (
	modAlt      = 0x0001
	modControl  = 0x0002
	modShift    = 0x0004
	modNoRepeat = 0x4000
	wmHotkey    = 0x0312
	cfUnicode   = 13
	vkControl   = 0x11
	vkShift     = 0x10
	vkMenu      = 0x12
	vkLWin      = 0x5B
	vkC         = 0x43
	keyUp       = 0x0002
)

type winMsg struct {
	Hwnd    uintptr
	Message uint32
	WParam  uintptr
	LParam  uintptr
	Time    uint32
	PtX     int32
	PtY     int32
	_       [8]byte
}

type hotkeyDef struct {
	Mods  uint32
	Key   uint32
	Label string
}

// 첫 번째로 등록에 성공한 단축키를 쓴다.
var hotkeyCandidates = []hotkeyDef{
	{modControl | modAlt, 'L', "Ctrl + Alt + L"},
	{modControl | modShift, 'Y', "Ctrl + Shift + Y"},
	{modControl | modAlt, 'K', "Ctrl + Alt + K"},
}

// startHotkeyLoop 는 전용 OS 스레드에서 전역 단축키를 등록하고 눌릴 때마다 onPress 를 부른다.
func startHotkeyLoop(onPress func(), registered chan<- string) {
	go func() {
		runtime.LockOSThread()
		label := ""
		for i, hk := range hotkeyCandidates {
			r, _, _ := pRegisterHotKey.Call(0, uintptr(i+1), uintptr(hk.Mods|modNoRepeat), uintptr(hk.Key))
			if r != 0 {
				label = hk.Label
				break
			}
		}
		registered <- label
		if label == "" {
			return
		}
		var m winMsg
		for {
			r, _, _ := pGetMessageW.Call(uintptr(unsafe.Pointer(&m)), 0, 0, 0)
			if int32(r) <= 0 {
				return
			}
			if m.Message == wmHotkey {
				go onPress()
			}
		}
	}()
}

func keyDown(vk int) bool {
	r, _, _ := pGetAsyncKeyState.Call(uintptr(vk))
	return r&0x8000 != 0
}

type keyInput struct {
	Type      uint32
	_         uint32
	Vk        uint16
	Scan      uint16
	Flags     uint32
	Time      uint32
	_         uint32
	ExtraInfo uintptr
	_         [8]byte
}

func sendKeys(events []keyInput) {
	if len(events) == 0 {
		return
	}
	pSendInput.Call(uintptr(len(events)), uintptr(unsafe.Pointer(&events[0])), unsafe.Sizeof(events[0]))
}

// copySelection 은 현재 앞에 있는 프로그램에 Ctrl+C 를 보내 선택한 텍스트를 가져온다.
func copySelection() (string, error) {
	// 사용자가 단축키에서 손을 뗄 때까지 잠깐 기다린다 (Alt 가 눌린 채로 Ctrl+C 가 가면 안 됨).
	deadline := time.Now().Add(1500 * time.Millisecond)
	for time.Now().Before(deadline) {
		if !keyDown(vkMenu) && !keyDown(vkShift) && !keyDown(vkControl) && !keyDown(vkLWin) {
			break
		}
		time.Sleep(15 * time.Millisecond)
	}
	before := clipboardSeq()
	ev := []keyInput{
		{Type: 1, Vk: vkControl},
		{Type: 1, Vk: vkC},
		{Type: 1, Vk: vkC, Flags: keyUp},
		{Type: 1, Vk: vkControl, Flags: keyUp},
	}
	sendKeys(ev)
	end := time.Now().Add(700 * time.Millisecond)
	for time.Now().Before(end) {
		time.Sleep(25 * time.Millisecond)
		if clipboardSeq() != before {
			time.Sleep(40 * time.Millisecond)
			return readClipboard()
		}
	}
	return "", errors.New("선택된 텍스트가 없습니다")
}

func clipboardSeq() uint32 {
	r, _, _ := pGetClipboardSequenceNumber.Call()
	return uint32(r)
}

func readClipboard() (string, error) {
	r, _, _ := pIsClipboardFormatAvailable.Call(cfUnicode)
	if r == 0 {
		return "", errors.New("클립보드에 텍스트가 없습니다")
	}
	opened := false
	for i := 0; i < 15; i++ {
		r, _, _ = pOpenClipboard.Call(0)
		if r != 0 {
			opened = true
			break
		}
		time.Sleep(20 * time.Millisecond)
	}
	if !opened {
		return "", errors.New("클립보드를 열 수 없습니다")
	}
	defer pCloseClipboard.Call()
	h, _, _ := pGetClipboardData.Call(cfUnicode)
	if h == 0 {
		return "", errors.New("클립보드에 텍스트가 없습니다")
	}
	p, _, _ := pGlobalLock.Call(h)
	if p == 0 {
		return "", errors.New("클립보드를 읽을 수 없습니다")
	}
	defer pGlobalUnlock.Call(h)
	var buf []uint16
	for i := 0; i < 2_000_000; i++ {
		c := *(*uint16)(unsafe.Pointer(p + uintptr(i)*2))
		if c == 0 {
			break
		}
		buf = append(buf, c)
	}
	return syscall.UTF16ToString(buf), nil
}

func foregroundWindow() uintptr {
	r, _, _ := pGetForegroundWindow.Call()
	return r
}

var (
	hwndTopmost   = ^uintptr(0)     // -1
	hwndNoTopmost = ^uintptr(0) - 1 // -2
)

const (
	swpNoSize     = 0x0001
	swpNoMove     = 0x0002
	swpNoActivate = 0x0010
	swpShowWindow = 0x0040
)

func setTopmost(hwnd uintptr, on bool) {
	after := hwndNoTopmost
	if on {
		after = hwndTopmost
	}
	pSetWindowPos.Call(hwnd, after, 0, 0, 0, 0, swpNoMove|swpNoSize|swpNoActivate)
}

// bringToFront 는 창을 복원하고 맨 앞으로 가져온다.
func bringToFront(hwnd uintptr, pinned bool) {
	if r, _, _ := pIsIconic.Call(hwnd); r != 0 {
		pShowWindow.Call(hwnd, 9) // SW_RESTORE
	} else {
		pShowWindow.Call(hwnd, 5) // SW_SHOW
	}
	// 포커스를 못 얻더라도 눈에 보이도록 잠깐 최상위로 올렸다가 되돌린다.
	pSetWindowPos.Call(hwnd, hwndTopmost, 0, 0, 0, 0, swpNoMove|swpNoSize|swpShowWindow)
	if !pinned {
		pSetWindowPos.Call(hwnd, hwndNoTopmost, 0, 0, 0, 0, swpNoMove|swpNoSize|swpShowWindow)
	}
	r, _, _ := pSetForegroundWindow.Call(hwnd)
	if r == 0 {
		pFlashWindow.Call(hwnd, 1)
	}
}

func openURL(u string) {
	verb, _ := syscall.UTF16PtrFromString("open")
	target, _ := syscall.UTF16PtrFromString(u)
	pShellExecuteW.Call(0, uintptr(unsafe.Pointer(verb)), uintptr(unsafe.Pointer(target)), 0, 0, 1)
}

// singleInstance 는 이미 실행 중이면 그 창을 앞으로 불러오고 false 를 돌려준다.
// 예전 판(old)이 켜져 있으면 닫고 이어서 켠다. 같은 단축키와 자료 폴더를 쓰므로 둘이 함께 있을 수 없다.
func singleInstance(title string, old ...string) bool {
	name, _ := syscall.UTF16PtrFromString("Local\\LawFinder.SingleInstance")
	_, _, err := pCreateMutexW.Call(0, 0, uintptr(unsafe.Pointer(name)))
	if errno, ok := err.(syscall.Errno); !ok || errno != 183 { // ERROR_ALREADY_EXISTS
		return true
	}
	for i := 0; i < 12; i++ { // 막 켜지는 중이면 창이 아직 없을 수 있다
		if h := findWindow(title); h != 0 {
			bringToFront(h, false)
			return false
		}
		for _, t := range old {
			if h := findWindow(t); h != 0 {
				closeWindow(h)
				return true
			}
		}
		time.Sleep(250 * time.Millisecond)
	}
	return false
}

// findWindow 는 이 프로그램이 만든 창만 찾는다 (제목이 같은 탐색기 폴더 창은 아니다).
func findWindow(title string) uintptr {
	c, _ := syscall.UTF16PtrFromString("webview")
	t, _ := syscall.UTF16PtrFromString(title)
	h, _, _ := pFindWindowW.Call(uintptr(unsafe.Pointer(c)), uintptr(unsafe.Pointer(t)))
	return h
}

// closeWindow 는 창에 닫으라고 알리고, 단축키와 자료 폴더가 풀릴 때까지 잠깐 기다린다.
func closeWindow(h uintptr) {
	pPostMessageW.Call(h, 0x0010, 0, 0) // WM_CLOSE
	for i := 0; i < 40; i++ {
		if r, _, _ := pIsWindow.Call(h); r == 0 {
			break
		}
		time.Sleep(100 * time.Millisecond)
	}
	time.Sleep(900 * time.Millisecond)
}

func messageBox(title, text string) {
	t, _ := syscall.UTF16PtrFromString(title)
	m, _ := syscall.UTF16PtrFromString(text)
	pMessageBoxW.Call(0, uintptr(unsafe.Pointer(m)), uintptr(unsafe.Pointer(t)), 0x40)
}

var (
	pEmptyClipboard           = user32.NewProc("EmptyClipboard")
	pSetClipboardData         = user32.NewProc("SetClipboardData")
	pRegisterClipboardFormatW = user32.NewProc("RegisterClipboardFormatW")
	pGlobalAlloc              = kernel32.NewProc("GlobalAlloc")
)

func globalBytes(b []byte) uintptr {
	h, _, _ := pGlobalAlloc.Call(0x0002, uintptr(len(b))) // GMEM_MOVEABLE
	if h == 0 {
		return 0
	}
	p, _, _ := pGlobalLock.Call(h)
	if p == 0 {
		return 0
	}
	copy(unsafe.Slice((*byte)(unsafe.Pointer(p)), len(b)), b)
	pGlobalUnlock.Call(h)
	return h
}

// writeClipboard 는 일반 텍스트와 (있으면) HTML 표를 함께 클립보드에 넣는다.
func writeClipboard(text, html string) error {
	opened := false
	for i := 0; i < 15; i++ {
		if r, _, _ := pOpenClipboard.Call(0); r != 0 {
			opened = true
			break
		}
		time.Sleep(20 * time.Millisecond)
	}
	if !opened {
		return errors.New("클립보드를 열 수 없습니다")
	}
	defer pCloseClipboard.Call()
	pEmptyClipboard.Call()
	u16, _ := syscall.UTF16FromString(text)
	tb := unsafe.Slice((*byte)(unsafe.Pointer(&u16[0])), len(u16)*2)
	if h := globalBytes(tb); h != 0 {
		pSetClipboardData.Call(cfUnicode, h)
	}
	if html != "" {
		name, _ := syscall.UTF16PtrFromString("HTML Format")
		cf, _, _ := pRegisterClipboardFormatW.Call(uintptr(unsafe.Pointer(name)))
		if cf != 0 {
			if h := globalBytes(cfHTML(html)); h != 0 {
				pSetClipboardData.Call(cf, h)
			}
		}
	}
	return nil
}

// cfHTML 은 Windows 'HTML Format' 머리말(바이트 위치)을 붙인다.
func cfHTML(fragment string) []byte {
	const hdr = "Version:0.9\r\nStartHTML:%010d\r\nEndHTML:%010d\r\nStartFragment:%010d\r\nEndFragment:%010d\r\n"
	pre := "<html><head><meta charset=\"utf-8\"></head><body><!--StartFragment-->"
	post := "<!--EndFragment--></body></html>"
	hl := len(fmt.Sprintf(hdr, 0, 0, 0, 0))
	startHTML := hl
	startFrag := startHTML + len(pre)
	endFrag := startFrag + len(fragment)
	endHTML := endFrag + len(post)
	return []byte(fmt.Sprintf(hdr, startHTML, endHTML, startFrag, endFrag) + pre + fragment + post + "\x00")
}
