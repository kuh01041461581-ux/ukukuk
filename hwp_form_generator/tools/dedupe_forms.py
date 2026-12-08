# -*- coding: utf-8 -*-
"""양식 파일(forms/*/template.hwpx) 안의 큰 서식 정의(header.xml)·그림(BinData)·바탕쪽이 다른 양식과 똑같으면
forms/_shared/<해시> 에 한 번만 두고 양식에는 '.ref'(해시) 표시만 남겨 프로그램 용량을 줄인다. 다시 돌려도 안전.
   사용: python tools/dedupe_forms.py     (양식을 새로 만든 뒤에는 꼭 한 번 돌리세요)"""
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import hashlib
import io
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FORMS = os.path.join(HERE, "forms")
SHARE = os.path.join(FORMS, "_shared")


def main():
    os.makedirs(SHARE, exist_ok=True)
    before = after = 0
    used = set()
    for d in sorted(os.listdir(FORMS)):
        p = os.path.join(FORMS, d, "template.hwpx")
        if not os.path.isfile(p):
            continue
        zin = zipfile.ZipFile(p)
        items = [(i, zin.read(i.filename)) for i in zin.infolist()]
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            for info, data in items:
                name = info.filename
                big = name.endswith("header.xml") or name.startswith("BinData/") or "masterpage" in name
                if big and not name.endswith(".ref") and len(data) > 1000:
                    h = hashlib.sha1(data).hexdigest()
                    sp = os.path.join(SHARE, h)
                    if not os.path.exists(sp):
                        with open(sp, "wb") as f:
                            f.write(data)
                    name, data = name + ".ref", h.encode("ascii")
                if name.endswith(".ref"):
                    used.add(data.decode("ascii").strip())
                zi = zipfile.ZipInfo(name, date_time=info.date_time)
                zi.compress_type = info.compress_type
                z.writestr(zi, data)
        before += os.path.getsize(p)
        with open(p, "wb") as f:
            f.write(out.getvalue())
        after += os.path.getsize(p)
    for fn in os.listdir(SHARE):                              # 더 이상 안 쓰는 공유 파일 정리
        if fn not in used:
            os.remove(os.path.join(SHARE, fn))
    shared = sum(os.path.getsize(os.path.join(SHARE, f)) for f in os.listdir(SHARE))
    print("양식 %.1f MB → %.1f MB + 공유 %.1f MB(압축 전)" % (before / 1e6, after / 1e6, shared / 1e6))


if __name__ == "__main__":
    main()
