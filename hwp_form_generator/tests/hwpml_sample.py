# -*- coding: utf-8 -*-
"""시험용: hwpx 문서를 한글이 GetTextFile 로 내주는 글("TEXT")과 HWPML("HWPML2X")의 꼴로 바꾼다.
꼴은 한컴이 공개한 '한글문서파일형식 3.0 HWPML'(TABLE > ROW > CELL > PARALIST > P > TEXT > CHAR)을 따른다."""
from xml.sax.saxutils import escape, quoteattr

from hwpgen.package import HH, HP, own_text

_MARKS = {"\t": "<TAB/>", "\n": "<LINEBREAK/>", "\u3000": "<FWSPACE/>", "\u00a0": "<NBSPACE/>"}
_HEAD = ('<?xml version="1.0" encoding="UTF-16" standalone="no" ?><HWPML Style="embed" SubVersion="9.0.1.0" Version="2.9"><HEAD SecCnt="1"><DOCSUMMARY><TITLE>표지 제목</TITLE>'
         '<AUTHOR>만든 이</AUTHOR></DOCSUMMARY><MAPPINGTABLE><FACENAMELIST><FONTFACE Count="1" Lang="Hangul"><FONT Id="0" Name="함초롬바탕" Type="ttf"/></FONTFACE></FACENAMELIST>'
         '%s</MAPPINGTABLE></HEAD><BODY><SECTION Id="0">')
_TAIL = '</SECTION></BODY><TAIL><BINDATASTORAGE><BINDATA Compress="true" Encoding="Base64" Id="1" Size="4">QUJDRA==</BINDATA></BINDATASTORAGE></TAIL></HWPML>'
_SECDEF = ('<SECDEF CharGrid="0"><PAGEDEF Width="59528"/><MASTERPAGE Type="Both"><PARALIST><P><TEXT CharShape="0"><CHAR>바탕쪽 글</CHAR></TEXT></P></PARALIST></MASTERPAGE></SECDEF>'
           '<HEADER ApplyPageType="Both"><PARALIST><P><TEXT CharShape="0"><CHAR>머리말 글</CHAR></TEXT></P></PARALIST></HEADER>')


def _char(s):
    return "<CHAR>%s</CHAR>" % "".join(_MARKS.get(c) or escape(c) for c in s)


def _tables(p):
    return [t for t in p.iter(HP + "tbl") if next(t.iterancestors(HP + "p")) is p]


def _cells(tbl):
    for tr in tbl.findall(HP + "tr"):
        yield [tc for tc in tr.findall(HP + "tc")]


def _paras(tc):
    return tc.find(HP + "subList").findall(HP + "p")


def _table(tbl):
    out = ['<TABLE BorderFill="3" CellSpacing="0" ColCount="%s" PageBreak="Cell" RepeatHeader="true" RowCount="%s"><SHAPEOBJECT InstId="1" Lock="false"><SIZE Height="100" Width="40000"/>'
           '</SHAPEOBJECT><INSIDEMARGIN Bottom="141" Left="510" Right="510" Top="141"/>' % (tbl.get("colCnt"), tbl.get("rowCnt"))]
    for row in _cells(tbl):
        out.append("<ROW>")
        for tc in row:
            a, s, z = tc.find(HP + "cellAddr"), tc.find(HP + "cellSpan"), tc.find(HP + "cellSz")
            out.append('<CELL BorderFill="3" ColAddr=%s ColSpan=%s Dirty="false" Height=%s Protect="false" RowAddr=%s RowSpan=%s Width=%s><PARALIST LineWrap="Break" TextDirection="0" VertAlign="Center">' %
                       tuple(quoteattr(x) for x in (a.get("colAddr"), s.get("colSpan"), z.get("height"), a.get("rowAddr"), s.get("rowSpan"), z.get("width"))))
            out += [_para(q) for q in _paras(tc)]
            out.append("</PARALIST></CELL>")
        out.append("</ROW>")
    return "".join(out + ["</TABLE>"])


def _para(p, first=""):
    return '<P ParaShape=%s Style="0"><TEXT CharShape="7">%s</TEXT><TEXT CharShape="8">%s</TEXT></P>' % (quoteattr(p.get("paraPrIDRef")), first + "".join(map(_table, _tables(p))), _char(own_text(p)))


def _shapes(pkg):
    """문단 모양 목록(맞춤만)"""
    return '<PARASHAPELIST Count="1">%s</PARASHAPELIST>' % "".join(
        '<PARASHAPE Align="%s" Id="%s" VerAlign="Baseline"><PARAMARGIN Indent="0" Left="0"/><PARABORDER/></PARASHAPE>' % (x.find(HH + "align").get("horizontal").capitalize(), x.get("id"))
        for x in pkg.header().iter(HH + "paraPr"))


def hwpml(ps, pkg=None):
    """문단들(hwpx) → 한글이 "HWPML2X" 로 내주는 글"""
    return _HEAD % (_shapes(pkg) if pkg else "") + "".join(_para(p, _SECDEF if i == 0 else "") for i, p in enumerate(ps)) + _TAIL


def text_lines(ps):
    """문단들(hwpx) → 한글이 "TEXT" 로 내주는 글의 줄(표는 칸마다 줄이 바뀐다)"""
    out = []
    for p in ps:
        tbls = _tables(p)
        if own_text(p).strip() or not tbls:
            out += own_text(p).split("\n")
        out += text_lines([q for t in tbls for row in _cells(t) for tc in row for q in _paras(tc)])
    return out


def export(pkg):
    """문서 → (TEXT 로 읽은 글, HWPML2X 로 읽은 글)"""
    ps = pkg.section(0).findall(HP + "p")
    return "\r\n".join(text_lines(ps)), hwpml(ps, pkg)
