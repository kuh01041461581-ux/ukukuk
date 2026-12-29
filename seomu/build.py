#!/usr/bin/env python3
"""서무 종합프로그램 빌드: shell.html 의 {{B64:이름}} 자리에 tools/이름.html 을 base64 로 넣어 한 파일로 만든다.
사용:  python3 seomu/build.py        -> seomu/dist/서무종합프로그램.html
"""
import base64, pathlib, re, shutil, subprocess, sys
root = pathlib.Path(__file__).resolve().parent

def include(text):
    """/*@include 파일*/ 를 shared/파일 내용으로 바꾼다. 넣은 파일 안의 include 도 이어서 푼다."""
    pat = re.compile(r"/\*@include ([\w.]+)\*/")
    while pat.search(text):
        text = pat.sub(lambda m: (root / "shared" / m.group(1)).read_text(encoding="utf-8"), text)
    return text

shell = include((root / "shell.html").read_text(encoding="utf-8"))

def b64inc(text):
    """/*@b64 파일*/ 를 shared/파일 의 base64 로 바꾼다(양식 엑셀을 도구 안에 넣을 때)."""
    return re.sub(r"/\*@b64 ([\w.]+)\*/", lambda m: base64.b64encode((root / "shared" / m.group(1)).read_bytes()).decode("ascii"), text)

def check(name, html):
    """스크립트 문법을 확인한다(node 가 있을 때). 따옴표 하나만 틀려도 그 도구가 통째로 열리지 않는다."""
    node = shutil.which("node")
    for m in re.finditer(r'<script(?![^>]*(?:src=|type="text/plain"))[^>]*>([\s\S]*?)</script>', html) if node else ():
        r = subprocess.run([node, "--check", "-"], input=m.group(1).encode("utf-8"), capture_output=True)
        if r.returncode:
            sys.exit(f"{name}: 스크립트 문법이 틀려 파일을 만들지 않았습니다.\n" + r.stderr.decode("utf-8", "replace")[:800])

def put(m):
    name = m.group(1)
    text = b64inc(include((root / "tools" / f"{name}.html").read_text(encoding="utf-8")))
    check(name, text)
    return base64.b64encode(text.encode("utf-8")).decode("ascii")

check("shell", shell)
out = re.sub(r"\{\{B64:(\w+)\}\}", put, shell)
dest = root / "dist" / "서무종합프로그램.html"
dest.parent.mkdir(exist_ok=True)
dest.write_text(out, encoding="utf-8")
print(f"built {dest} ({len(out):,} chars)")
