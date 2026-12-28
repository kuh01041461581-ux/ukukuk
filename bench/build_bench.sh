#!/bin/bash
# 측정용 빌드 (리눅스·윈도우 git-bash 공용): build_bench.sh <소스폴더> <출력.exe>
set -e
SRC=$(cd "$1" && pwd); OUT=$2; HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p "$(dirname "$OUT")"; OUT="$(cd "$(dirname "$OUT")" && pwd)/$(basename "$OUT")"
CSC=$(ls /usr/lib/dotnet/sdk/*/Roslyn/bincore/csc.dll 2>/dev/null | tail -1 || true); [ -n "$CSC" ] || CSC=$(ls "/c/Program Files/dotnet/sdk/"*/Roslyn/bincore/csc.dll | tail -1)
R=${REFDIR:-}; if [ -z "$R" ]; then if [ -d /usr/lib/mono/4.8-api ]; then R=/usr/lib/mono/4.8-api; else R="/c/Program Files (x86)/Reference Assemblies/Microsoft/Framework/.NETFramework/v4.8"; [ -d "$R" ] || R="/c/Program Files (x86)/Reference Assemblies/Microsoft/Framework/.NETFramework/v4.7.2"; fi; fi
W() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else echo "$1"; fi; }
cd "$SRC"; [ -f Secrets.cs ] || cp Secrets.example.cs Secrets.cs
sed 's#\\#/#g' build.rsp > /tmp/bench.rsp; export DOTNET_CLI_TELEMETRY_OPTOUT=1 MSYS2_ARG_CONV_EXCL='*'
dotnet "$(W "$CSC")" -nostdlib "-r:$(W "$R/mscorlib.dll")" -nologo -target:winexe "-out:$(W "$OUT")" -langversion:latest -optimize+ -unsafe -debug:embedded -win32icon:app.ico -win32manifest:app.manifest "-r:$(W "$R/System.dll")" "-r:$(W "$R/System.Core.dll")" "-r:$(W "$R/System.Drawing.dll")" "-r:$(W "$R/System.Windows.Forms.dll")" "-r:$(W "$R/System.Xml.dll")" "@$(W /tmp/bench.rsp)" "$(W "$HERE/WinBench.cs")" "$(W "$HERE/Prof.cs")" 2>&1 | grep -v "warning CS" || true
ls -l "$OUT"
EXT="-nologo -nostdlib"; dotnet "$(W "$CSC")" -nologo -nostdlib "-r:$(W "$R/mscorlib.dll")" "-r:$(W "$R/System.dll")" "-r:$(W "$R/System.Core.dll")" -langversion:latest -platform:anycpu "-out:$(W "$(dirname "$OUT")/launch.exe")" "$(W "$HERE/Launch.cs")"
