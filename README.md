# 법령 찾기 (LawFinder)

글을 긁고 Ctrl+Alt+L 을 누르면 관련 법령을 찾아주는 Windows 프로그램입니다. 법제처 국가법령정보 MCP(law.go.kr)에서 조문을 가져옵니다.

- 내려받기: [LawFinder.exe](https://github.com/kuh01041461581-ux/ukukuk/raw/lawfinder/download/LawFinder.exe) 또는 [LawFinder.zip](https://github.com/kuh01041461581-ux/ukukuk/raw/lawfinder/download/LawFinder.zip) (Windows 10/11 64비트)
- 직접 빌드: `GOOS=windows GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -ldflags "-s -w -H windowsgui" -o LawFinder.exe .`
- 시험: `go test -run "TestMock|TestHeritage|TestConcepts|TestRefRe|TestSSE" .` (`TestLive` 는 법제처 서버에 접속합니다)

참고용이며 법률 자문이 아닙니다.
