# -*- coding: utf-8 -*-
"""설치된 양식 목록과 생성 진입점.

양식 폴더는 두 곳에서 찾는다: 프로그램에 들어 있는 forms/ (기본 양식) 와
사용자 폴더 %APPDATA%/HwpFormGenerator/forms/ (사용자가 추가한 양식, 같은 id 면 사용자 것이 우선).
양식 폴더 하나 = form.json(이름·입력 칸·서식 규칙) + template.hwpx(틀) + protos.xml(문단·표 견본).
"""
import json
import re
import os
import shutil
import sys
import tempfile

from . import report, weekly

KINDS = {
    "report": report.ReportForm,
    "weekly_plan": weekly.WeeklyPlanForm,
    "weekly_schedule": weekly.WeeklyScheduleForm,
    "weekly_cover": weekly.WeeklyCoverForm,
}


def app_dir():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def version():
    """이 프로그램이 만들어진 때와 커밋: '2026. 12. 29. 14:05 (a1b2c3d)'. 빌드할 때 assets/version.txt 로 넣는다 / 없으면 '개발용'"""
    try:
        with open(os.path.join(app_dir(), "assets", "version.txt"), encoding="utf-8") as f:
            return " ".join(f.read().split()) or "개발용"
    except OSError:
        return "개발용"


def user_dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    d = os.path.join(base, "HwpFormGenerator")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:                                       # 쓸 수 없는 폴더면 임시 폴더라도 써서 프로그램은 열리게
        d = os.path.join(tempfile.gettempdir(), "HwpFormGenerator_data")
        os.makedirs(d, exist_ok=True)
    return d


def form_roots(extra=None):
    roots = [os.path.join(app_dir(), "forms"), os.path.join(user_dir(), "forms")]
    if extra:
        roots.append(extra)
    return roots


_broken = {}


def broken_forms():
    """마지막으로 목록을 읽을 때 건너뛴 양식 {폴더: 까닭}"""
    return dict(_broken)


def _read_meta(folder):
    """양식 폴더의 form.json → 내용. 쓸 수 없는 양식이면 ValueError"""
    with open(os.path.join(folder, "form.json"), encoding="utf-8") as f:
        meta = json.load(f)
    if not isinstance(meta, dict):
        raise ValueError("form.json 의 꼴이 달라요")
    for k in ("id", "name", "kind"):
        if not isinstance(meta.get(k), str) or not meta[k]:
            raise ValueError("form.json 에 %s 가 없어요" % k)
    if meta["kind"] not in KINDS:
        raise ValueError("모르는 종류의 양식이에요: %s" % meta["kind"])
    if not os.path.isfile(os.path.join(folder, "template.hwpx")):
        raise ValueError("양식의 틀(template.hwpx)이 없어요")
    return meta


def list_forms(roots=None):
    """[(id, 폴더, form.json 내용)] — 사용자 폴더가 기본 양식을 덮어쓴다. 깨진 양식은 건너뛴다(broken_forms 로 알 수 있다)."""
    found = {}
    _broken.clear()
    for root in (roots or form_roots()):
        if not os.path.isdir(root):
            continue
        for name in sorted(os.listdir(root)):
            fj = os.path.join(root, name, "form.json")
            if os.path.isfile(fj):
                try:
                    meta = _read_meta(os.path.join(root, name))
                except (OSError, ValueError) as e:            # 양식 하나가 깨졌다고 전체가 안 열리면 안 된다
                    _broken[os.path.join(root, name)] = str(e)
                    continue
                if meta.get("audience") == "문화교육국 보고":              # 옛 이름으로 저장된 사용자 양식도 같은 묶음에
                    meta["audience"] = "문화유산과 보고"
                found[meta["id"]] = (meta["id"], os.path.join(root, name), meta)
    return list(found.values())


_BAD_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]")


def clean_text(s):
    """XML 에 못 들어가는 제어 글자(한글에서 복사한 글에 섞여 오는 \x02·\x0b 같은 것)를 뺀다 — 안 빼면 '만들 수 없어요'로 멈춘다"""
    return _BAD_XML.sub("", s) if isinstance(s, str) else s


def deep_clean(o):
    if isinstance(o, str):
        return clean_text(o)
    if isinstance(o, dict):
        return {k: deep_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return type(o)(deep_clean(v) for v in o)
    return o


def load_form(form_id, roots=None):
    for fid, folder, meta in list_forms(roots):
        if fid == form_id:
            form = KINDS[meta["kind"]](folder)
            raw = form.render

            def render(*a, **k):                          # 입력(칸 값·본문·일정)의 제어 글자를 먼저 걸러 낸다
                return raw(*deep_clean(a), **deep_clean(k))
            form.render = render
            return form
    raise KeyError("양식을 찾을 수 없어요: %s" % form_id)


def add_report_form(sample_path, form_id, name, audience, fields, note="", **kw):
    """사용자가 준 hwpx 샘플로 보고서 양식을 사용자 폴더에 등록한다."""
    out = os.path.join(user_dir(), "forms", form_id)
    if os.path.isdir(out):
        shutil.rmtree(out)
    return report.register_report(sample_path, out, form_id, name, audience, fields, note=note, **kw)


def remove_user_form(form_id):
    out = os.path.join(user_dir(), "forms", form_id)
    if os.path.isdir(out):
        shutil.rmtree(out)
        return True
    return False
