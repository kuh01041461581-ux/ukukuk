# -*- coding: utf-8 -*-
"""내 정보(국·과·계·담당자)와 주 단위 데이터를 이 PC 에만 저장한다 (저장소·양식 파일에는 들어가지 않는다)."""
import datetime
import json
import os
import time

from . import registry

PROFILE_FIELDS = [
    ("org", "국 이름", "문화교육국"),
    ("dept", "과 이름", ""),
    ("team", "계(팀) 이름", ""),
    ("head_name", "과장 이름", ""), ("head_ext", "과장 내선", ""), ("head_cell", "과장 휴대폰", ""),
    ("lead_name", "계장 이름", ""), ("lead_ext", "계장 내선", ""), ("lead_cell", "계장 휴대폰", ""),
    ("staff_name", "담당자 이름", ""), ("staff_ext", "담당자 내선", ""), ("staff_cell", "담당자 휴대폰", ""),
]


PROBLEMS = []               # 읽지 못해 따로 남겨 둔 파일 이름(화면이 한 번 알려 준다)


def _path(name):
    return os.path.join(registry.user_dir(), name)


def _aside(path):
    """깨진 파일을 덮어써서 잃지 않게 이름을 바꿔 남겨 둔다"""
    base, ext = os.path.splitext(path)
    stamp = datetime.datetime.now().strftime("%y%m%d_%H%M%S")
    for i in range(100):
        new = "%s.broken_%s%s%s" % (base, stamp, "_%d" % i if i else "", ext)
        if not os.path.exists(new):
            try:
                os.replace(path, new)
                PROBLEMS.append(os.path.basename(new))
            except OSError:
                pass
            return


def _read(path):
    """JSON 파일 → 사전. 없으면 빈 사전, 깨졌으면 따로 남겨 두고 빈 사전"""
    for wait in (0.05, 0.15, None):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
            break
        except FileNotFoundError:
            return {}
        except OSError:                                 # 백신 검사 등으로 잠깐 잠긴 것일 수 있다
            if wait is None:
                break
            time.sleep(wait)
        except ValueError:
            break
    _aside(path)
    return {}


def _write(path, data, indent=None):
    """다 쓴 다음에 바꿔치기한다 — 쓰는 도중에 꺼지거나 실패해도 예전 파일이 그대로 남는다"""
    text = json.dumps(data, ensure_ascii=False, indent=indent)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        for wait in (0.05, 0.1, 0.2, 0.4, None):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:                     # 다른 프로그램이 잠깐 잡고 있을 때
                if wait is None:
                    raise
                time.sleep(wait)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _text(v, default=""):
    return v if isinstance(v, str) else (str(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default)


def load_profile():
    data = _read(_path("profile.json"))
    out = {k: _text(data.get(k), d) for k, _, d in PROFILE_FIELDS}
    out["autofill"] = bool(data.get("autofill", True))      # 끄면 이름·전화는 늘 빈칸으로 만든다
    return out


def save_profile(data):
    _write(_path("profile.json"), data, indent=2)


def _who(p, who, full):
    name, ext, cell = p.get(who + "_name", ""), p.get(who + "_ext", ""), p.get(who + "_cell", "")
    if not name:
        return ""
    if full:
        return " ".join(x for x in (name, ext) if x) + (" / " + cell if cell else "")
    return name + ("(%s)" % ext if ext else "")


def profile_value(p, key):
    """양식 입력 칸의 profile 키 → 값"""
    if key in p:
        return p[key]
    if key == "head":
        return _who(p, "head", False)
    if key == "lead":
        return _who(p, "lead", False)
    if key == "staff":
        return _who(p, "staff", False)
    if key == "head_full":
        return _who(p, "head", True)
    if key == "lead_full":
        return _who(p, "lead", True)
    if key == "staff_full":
        return _who(p, "staff", True)
    if key == "staff_name_ext":
        return " ".join(x for x in (p.get("staff_name", ""), p.get("staff_ext", "")) if x)
    if key in ("head_tel", "lead_tel", "staff_tel"):          # 859- + 내선 (익산시 대표번호 앞자리)
        ext = p.get(key.split("_")[0] + "_ext", "")
        return ("859-" + ext) if ext else ""
    if key == "team_title":
        return (p.get("team", "") + "계장") if p.get("team") else ""
    if key == "dept_team":
        return " ".join(x for x in (p.get("dept", ""), p.get("team", "")) if x)
    return ""


# ---- 주 단위 자료 (주간업무계획 항목)
def week_file(monday):
    d = os.path.join(registry.user_dir(), "weeks")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "%s.json" % monday.isoformat())


_ITEM_TEXT = ("title", "date", "time", "end_time", "end_date", "place", "dept", "staff", "phone", "attend", "note", "extra", "when_raw", "when_note", "when_label")


def _clean_item(it):
    """저장된 일정 하나를 화면·문서가 쓸 수 있는 꼴로(글 칸은 글로, 줄 목록은 (이름, 값) 짝으로)"""
    out = {k: v for k, v in it.items() if k not in _ITEM_TEXT and k != "lines"}
    for k in _ITEM_TEXT:
        if it.get(k) is not None:
            out[k] = _text(it[k])
    if isinstance(it.get("lines"), list):
        out["lines"] = [(_text(x[0]), _text(x[1])) for x in it["lines"] if isinstance(x, (list, tuple)) and len(x) == 2]
    return out


def load_week(monday):
    data = _read(week_file(monday))
    items = data.get("items")
    data["items"] = [_clean_item(i) for i in items if isinstance(i, dict)] if isinstance(items, list) else []
    return data


def save_week(monday, data):
    _write(week_file(monday), data, indent=2)


# ---- 위젯 화면 설정(마지막 탭, 최근 쓴 양식·기호) — 이 PC 에만
_NUM = (int, float)
_UI_TYPES = {"tab": str, "alpha": _NUM, "x": int, "y": int, "week_offset": int, "shape": int, "tb_rows": int, "tb_cols": int, "favorites": list,
             "recent_syms": list, "recent_forms": list, "ai_key": str, "ai_model": str, "insert_mode": str, "insert_delay": _NUM}


def load_ui():
    """화면 설정. 형식이 다른 값은 버려서 기본값을 쓰게 한다"""
    data = _read(_path("ui.json"))
    return {k: v for k, v in data.items() if k not in _UI_TYPES or isinstance(v, _UI_TYPES[k])}


def save_ui(data):
    try:
        _write(_path("ui.json"), data)
        return True
    except (OSError, TypeError, ValueError):
        return False


def push_recent(ui, key, value, limit):
    lst = [v for v in (ui.get(key) or []) if v != value]
    ui[key] = ([value] + lst)[:limit]
