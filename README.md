# 법령 찾기 (LawFinder) v5

글을 긁고 Ctrl+Alt+L 을 누르면(또는 복사하면) 관련 조문을 찾아 주는 Windows 프로그램입니다. 자료는 법제처 국가법령정보(law.go.kr)와 법제처 MCP 를 씁니다. API 키는 필요 없습니다.

## 내려받기

- [LawFinder.zip](https://github.com/kuh01041461581-ux/ukukuk/raw/lawfinder/download/LawFinder.zip) 또는 [LawFinder.exe](https://github.com/kuh01041461581-ux/ukukuk/raw/lawfinder/download/LawFinder.exe) (Windows 10/11 64비트)
- 서명이 없는 프로그램이라 처음 켤 때 "Windows의 PC 보호" 창이 뜨면 [추가 정보] → [실행]을 누르세요.

## 하는 일

- 자주 쓰는 법령 888개의 조문(2026. 12. 29. 기준)을 담고 있어 바로 찾고, 보여주는 조문은 법제처의 현행 조문과 맞춰 봅니다.
- 글의 뜻(현상변경, 약식영향진단, 수의계약…)을 알아듣고 근거 조문, 시행령·별표, 벌칙을 묶어 보여줍니다.
- 요점은 조문에서 그대로 옮긴 구절입니다. 지어낸 글이 아닙니다.
- 담지 않은 법령은 필요할 때 법제처에서 받고, 일주일에 한 번 바뀐 법령을 새로 맞춥니다.

## 직접 빌드

    GOOS=windows GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -ldflags "-s -w -H windowsgui" -o LawFinder.exe .

시험은 `go test ./...`, 윈도우가 아닌 곳에서 화면을 볼 때는 `go run . 127.0.0.1:9200` 입니다.

참고용이며 법률 자문이 아닙니다. 적용하기 전에 원문을 확인하세요.
