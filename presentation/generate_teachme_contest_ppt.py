"""Generate a self-contained PowerPoint deck for the TeachMe software contest demo.

The project intentionally uses only Python's standard library so the deck can be
regenerated in the current development environment without adding dependencies.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile


OUT = Path(__file__).with_name("TeachMe_교내_소프트웨어_경진대회_발표자료.pptx")

# 16:9 widescreen, in EMU.
W, H = 13_333_333, 7_500_000
FONT = "Apple SD Gothic Neo"
COLORS = {
    "navy": "171D3A",
    "blue": "4058D6",
    "blue_soft": "EEF1FF",
    "ink": "1D2433",
    "muted": "657086",
    "line": "E5E9F1",
    "surface": "FFFFFF",
    "background": "F6F8FC",
    "green": "23784C",
    "orange": "B66B12",
    "red": "B23D48",
    "purple": "7950F2",
    "mint": "E8F8F0",
}


def emu(inches: float) -> int:
    return int(inches * 914400)


def xml(tag: str, attrs: dict[str, object] | None = None, body: str = "") -> str:
    attributes = "".join(f' {key}="{escape(str(value))}"' for key, value in (attrs or {}).items())
    return f"<{tag}{attributes}>{body}</{tag}>"


def run(text: str, size: int, color: str, bold: bool = False) -> str:
    bold_attr = ' b="1"' if bold else ""
    properties = (
        f'<a:rPr lang="ko-KR" sz="{size}"{bold_attr} dirty="0">'
        f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
        f'<a:latin typeface="{FONT}"/><a:ea typeface="{FONT}"/></a:rPr>'
    )
    return f"<a:r>{properties}<a:t>{escape(text)}</a:t></a:r>"


def paragraph(text: str, size: int, color: str, bold: bool = False, *, level: int = 0, bullet: bool = False) -> str:
    bullet_xml = '<a:buChar char="•"/>' if bullet else '<a:buNone/>'
    return f'<a:p><a:pPr lvl="{level}" marL="0" indent="0">{bullet_xml}</a:pPr>{run(text, size, color, bold)}<a:endParaRPr lang="ko-KR"/></a:p>'


def text_box(
    ident: int,
    x: float,
    y: float,
    width: float,
    height: float,
    paragraphs: list[str],
    *,
    name: str = "Text",
    valign: str = "t",
    margin: int = 0,
) -> str:
    body = (
        f'<p:txBody><a:bodyPr wrap="square" lIns="{margin}" tIns="{margin}" rIns="{margin}" bIns="{margin}" '
        f'anchor="{valign}"/><a:lstStyle/>{"".join(paragraphs)}</p:txBody>'
    )
    return (
        '<p:sp><p:nvSpPr>'
        f'<p:cNvPr id="{ident}" name="{escape(name)}"/><p:cNvSpPr txBox="1"/><p:nvPr/>'
        '</p:nvSpPr><p:spPr><a:xfrm>'
        f'<a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(width)}" cy="{emu(height)}"/>'
        '</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln>'
        f'</p:spPr>{body}</p:sp>'
    )


def rect(
    ident: int,
    x: float,
    y: float,
    width: float,
    height: float,
    fill: str,
    *,
    radius: bool = False,
    line: str | None = None,
    name: str = "Shape",
) -> str:
    geometry = "roundRect" if radius else "rect"
    line_xml = f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill></a:ln>' if line else '<a:ln><a:noFill/></a:ln>'
    return (
        '<p:sp><p:nvSpPr>'
        f'<p:cNvPr id="{ident}" name="{escape(name)}"/><p:cNvSpPr/><p:nvPr/>'
        '</p:nvSpPr><p:spPr><a:xfrm>'
        f'<a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(width)}" cy="{emu(height)}"/>'
        f'</a:xfrm><a:prstGeom prst="{geometry}"><a:avLst/></a:prstGeom>'
        f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>{line_xml}</p:spPr></p:sp>'
    )


def line(ident: int, x1: float, y1: float, x2: float, y2: float, color: str, width: int = 18_000) -> str:
    return (
        '<p:cxnSp><p:nvCxnSpPr>'
        f'<p:cNvPr id="{ident}" name="Line"/><p:cNvCxnSpPr/><p:nvPr/>'
        '</p:nvCxnSpPr><p:spPr><a:xfrm>'
        f'<a:off x="{emu(x1)}" y="{emu(y1)}"/><a:ext cx="{emu(x2-x1)}" cy="{emu(y2-y1)}"/>'
        '</a:xfrm><a:prstGeom prst="line"><a:avLst/></a:prstGeom>'
        f'<a:ln w="{width}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:ln>'
        '</p:spPr></p:cxnSp>'
    )


def circle(ident: int, x: float, y: float, diameter: float, fill: str) -> str:
    return (
        '<p:sp><p:nvSpPr>'
        f'<p:cNvPr id="{ident}" name="Circle"/><p:cNvSpPr/><p:nvPr/>'
        '</p:nvSpPr><p:spPr><a:xfrm>'
        f'<a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(diameter)}" cy="{emu(diameter)}"/>'
        '</a:xfrm><a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom>'
        f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill><a:ln><a:noFill/></a:ln>'
        '</p:spPr></p:sp>'
    )


def slide_xml(shapes: list[str], background: str = COLORS["background"]) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="'
        f'{background}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg><p:spTree>'
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        f'{"".join(shapes)}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/>'
        '</p:clrMapOvr></p:sld>'
    )


def header(title: str, subtitle: str, number: int, ident: int = 2) -> list[str]:
    return [
        text_box(ident, 0.65, 0.38, 10.8, 0.45, [paragraph(title, 2400, COLORS["navy"], True)], name="Title"),
        text_box(ident + 1, 0.67, 0.92, 10.8, 0.35, [paragraph(subtitle, 1050, COLORS["muted"])], name="Subtitle"),
        text_box(ident + 2, 12.05, 0.48, 0.6, 0.3, [paragraph(f"{number:02d}", 950, COLORS["blue"], True)], name="Slide number"),
        rect(ident + 3, 0.66, 1.36, 12.0, 0.025, COLORS["line"]),
    ]


def card(ident: int, x: float, y: float, width: float, height: float, title: str, body: list[str], accent: str = COLORS["blue"]) -> list[str]:
    return [
        rect(ident, x, y, width, height, COLORS["surface"], radius=True, line=COLORS["line"], name="Card"),
        rect(ident + 1, x, y, 0.08, height, accent, radius=True, name="Accent"),
        text_box(ident + 2, x + 0.3, y + 0.28, width - 0.5, 0.35, [paragraph(title, 1300, COLORS["ink"], True)], name="Card title"),
        text_box(ident + 3, x + 0.3, y + 0.82, width - 0.55, height - 1.0, body, name="Card body"),
    ]


def slides() -> list[str]:
    deck: list[str] = []

    # 1 Cover
    s = [
        rect(2, 0, 0, 13.34, 7.5, COLORS["navy"]),
        circle(3, 10.5, -1.65, 4.9, COLORS["blue"]),
        circle(4, 11.45, 5.1, 1.65, COLORS["purple"]),
        rect(5, 8.04, 1.08, 4.0, 5.2, "FFFFFF", radius=True, name="Product preview"),
        rect(6, 8.04, 1.08, 4.0, 0.52, COLORS["blue"], radius=True, name="Preview top bar"),
        circle(7, 8.32, 1.28, 0.1, "FFFFFF"),
        circle(8, 8.5, 1.28, 0.1, "FFFFFF"),
        text_box(9, 8.38, 1.9, 2.5, 0.28, [paragraph("AI 학생  ·  스택", 980, COLORS["ink"], True)], name="Preview topic"),
        rect(10, 8.38, 2.48, 2.58, 0.74, COLORS["background"], radius=True, line=COLORS["line"]),
        text_box(11, 8.6, 2.67, 2.1, 0.34, [paragraph("스택을 쉽게 설명해 주세요!", 720, COLORS["ink"])], name="Preview AI message"),
        rect(12, 9.28, 3.45, 2.38, 0.92, COLORS["blue"], radius=True),
        text_box(13, 9.48, 3.64, 1.95, 0.48, [paragraph("나중에 들어온 데이터가\n먼저 나오는 구조예요.", 680, "FFFFFF")], name="Preview user message"),
        rect(14, 8.38, 4.68, 2.58, 0.74, COLORS["background"], radius=True, line=COLORS["line"]),
        text_box(15, 8.6, 4.87, 2.1, 0.34, [paragraph("좋아요. 예시도 들어볼까요?", 700, COLORS["ink"])], name="Preview follow-up"),
        rect(16, 8.38, 5.58, 3.25, 0.34, COLORS["blue_soft"], radius=True),
        text_box(17, 8.65, 5.65, 2.8, 0.16, [paragraph("AI가 질문으로 이해의 빈틈을 찾습니다", 600, COLORS["blue"], True)], name="Preview caption"),
        rect(20, 0.78, 1.06, 1.35, 0.38, COLORS["blue"], radius=True),
        text_box(21, 0.96, 1.13, 1.0, 0.2, [paragraph("SOFTWARE", 740, "FFFFFF", True)], name="Label"),
        text_box(22, 0.8, 2.0, 7.2, 0.75, [paragraph("티치미", 4400, "FFFFFF", True)], name="Title"),
        text_box(23, 0.84, 2.95, 7.2, 0.55, [paragraph("내가 가르치며 배우는 AI 학생", 1950, "DDE5FF", True)], name="Subtitle"),
        text_box(24, 0.84, 3.75, 6.6, 0.9, [paragraph("설명 기반 학습으로 이해도를 확인하고\n개인화된 복습 방향을 제안하는 웹 서비스", 1250, "FFFFFF")], name="Description"),
        line(25, 0.84, 5.5, 3.2, 5.5, "7791FF", 25_000),
        text_box(26, 0.84, 5.78, 5.5, 0.4, [paragraph("교내 소프트웨어 경진대회", 1050, "DDE5FF")], name="Event"),
        text_box(27, 0.84, 6.35, 6.5, 0.35, [paragraph(str(date.today().year), 900, "AAB7F8")], name="Date"),
    ]
    deck.append(slide_xml(s, COLORS["navy"]))

    # 2 Problem
    s = header("학습의 빈틈은 ‘설명해 보기’에서 드러납니다", "문제를 푸는 것만으로는 내가 정말 이해했는지 확인하기 어렵습니다.", 2)
    s += [
        text_box(6, 0.7, 1.85, 5.4, 0.55, [paragraph("기존 학습의 한계", 1800, COLORS["navy"], True)]),
        *card(10, 0.72, 2.62, 3.8, 2.65, "수동적 학습", [paragraph("읽고 · 듣고 · 외우는 과정에서는", 1050, COLORS["muted"]), paragraph("이해의 착각이 남기 쉽습니다.", 1050, COLORS["ink"], True)], COLORS["orange"]),
        *card(20, 4.75, 2.62, 3.8, 2.65, "즉시 피드백 부재", [paragraph("설명 중 빠진 개념이나", 1050, COLORS["muted"]), paragraph("논리 오류를 바로 짚어줄 상대가 없습니다.", 1050, COLORS["ink"], True)], COLORS["red"]),
        *card(30, 8.78, 2.62, 3.8, 2.65, "복습 방향의 모호함", [paragraph("학습 후에도 무엇을", 1050, COLORS["muted"]), paragraph("어디서부터 다시 볼지 판단하기 어렵습니다.", 1050, COLORS["ink"], True)], COLORS["purple"]),
        text_box(40, 0.74, 5.9, 11.4, 0.5, [paragraph("핵심 질문  ·  “내가 다른 사람에게 제대로 설명할 수 있는가?”", 1500, COLORS["blue"], True)], name="Question"),
    ]
    deck.append(slide_xml(s))

    # 3 Insight
    s = header("해법: AI를 ‘정답 제공자’가 아닌 ‘학생’으로 설계", "사용자는 설명하고, AI 학생은 질문합니다. 이 역할 전환이 능동적 학습을 만듭니다.", 3)
    s += [
        circle(6, 1.15, 2.1, 1.15, COLORS["blue"]),
        text_box(7, 1.39, 2.5, 0.7, 0.26, [paragraph("나", 1050, "FFFFFF", True)], name="Learner"),
        text_box(8, 0.75, 3.48, 1.95, 0.4, [paragraph("개념을 자신의 말로 설명", 900, COLORS["ink"], True)], name="Learner label"),
        line(9, 3.0, 2.67, 5.2, 2.67, COLORS["blue"], 36_000),
        text_box(10, 3.45, 2.15, 1.35, 0.35, [paragraph("설명", 900, COLORS["blue"], True)], name="Explain"),
        line(11, 5.2, 3.43, 3.0, 3.43, COLORS["purple"], 36_000),
        text_box(12, 3.45, 3.58, 1.35, 0.35, [paragraph("질문", 900, COLORS["purple"], True)], name="Question"),
        circle(13, 5.25, 2.85, 1.15, COLORS["purple"]),
        text_box(14, 5.42, 3.24, 0.8, 0.26, [paragraph("AI 학생", 780, "FFFFFF", True)], name="AI student"),
        text_box(15, 5.0, 4.15, 1.7, 0.6, [paragraph("더 깊은 설명을 요청", 900, COLORS["ink"], True)], name="AI label"),
        *card(20, 7.5, 1.9, 4.8, 1.2, "01. 능동적 회상", [paragraph("기억한 내용을 꺼내며 이해도를 스스로 검증", 980, COLORS["muted"])], COLORS["blue"]),
        *card(30, 7.5, 3.3, 4.8, 1.2, "02. 설명의 구조화", [paragraph("정확한 용어 · 논리 · 예시를 갖춰 설명", 980, COLORS["muted"])], COLORS["purple"]),
        *card(40, 7.5, 4.7, 4.8, 1.2, "03. 피드백 기반 복습", [paragraph("부족한 개념을 구체적으로 확인하고 보완", 980, COLORS["muted"])], COLORS["green"]),
    ]
    deck.append(slide_xml(s))

    # 4 Solution
    s = header("티치미는 설명형 학습을 하나의 흐름으로 만듭니다", "과목 선택부터 대화, 진단 리포트까지 한 번에 연결했습니다.", 4)
    flow = [
        ("01", "과목 · 단원 선택", "이산수학 · Java · 자료구조", COLORS["blue"]),
        ("02", "AI 학생에게 설명", "내 언어로 핵심을 전달", COLORS["purple"]),
        ("03", "심화 질문에 답변", "빈틈을 발견하고 보완", COLORS["orange"]),
        ("04", "진단 리포트 확인", "점수 · 오개념 · 복습 추천", COLORS["green"]),
    ]
    for index, (num, title, body, color) in enumerate(flow):
        x = 0.75 + index * 3.1
        s += [circle(8 + index * 5, x + 0.05, 2.05, 0.62, color), text_box(9 + index * 5, x + 0.19, 2.25, 0.35, 0.25, [paragraph(num, 850, "FFFFFF", True)]), *card(10 + index * 5, x, 2.95, 2.65, 2.18, title, [paragraph(body, 950, COLORS["muted"])], color)]
        if index < 3:
            s += [line(70 + index, x + 2.7, 4.0, x + 3.0, 4.0, COLORS["line"], 24_000)]
    s += [text_box(90, 1.0, 5.85, 11.2, 0.5, [paragraph("MVP 시연 모드에서는 외부 API 없이 Mock AI로 전체 학습 흐름을 안정적으로 재현할 수 있습니다.", 1050, COLORS["blue"], True)], name="Demo note")]
    deck.append(slide_xml(s))

    # 5 Front page and usage guide, styled after the actual home template.
    s = header("현재 프런트 화면과 사용 방법", "티치미의 첫 화면을 기준으로, 사용자가 학습을 시작하는 흐름을 한 페이지에 정리했습니다.", 5)
    s += [
        rect(10, 0.68, 1.75, 7.45, 4.9, COLORS["surface"], radius=True, line=COLORS["line"], name="Home page browser"),
        rect(11, 0.68, 1.75, 7.45, 0.42, COLORS["blue"], radius=True, name="Browser top"),
        circle(12, 0.93, 1.91, 0.09, "FFFFFF"), circle(13, 1.09, 1.91, 0.09, "FFFFFF"),
        rect(14, 0.69, 2.17, 7.43, 4.47, COLORS["background"], radius=True, name="Page background"),
        text_box(15, 1.1, 2.48, 1.6, 0.35, [paragraph("티치미", 1200, COLORS["blue"], True)], name="Brand"),
        text_box(16, 5.28, 2.53, 1.15, 0.24, [paragraph("지난 학습", 640, COLORS["muted"])], name="Nav history"),
        text_box(17, 6.35, 2.53, 1.05, 0.24, [paragraph("학습 시작", 640, COLORS["muted"])], name="Nav start"),
        rect(18, 7.28, 2.46, 0.38, 0.34, COLORS["surface"], radius=True, line=COLORS["line"]),
        rect(19, 1.2, 3.08, 6.35, 2.7, COLORS["surface"], radius=True, line=COLORS["line"], name="Hero card"),
        text_box(20, 3.1, 3.5, 2.55, 0.26, [paragraph("TeachMe", 720, COLORS["blue"], True)], name="Hero eyebrow"),
        text_box(21, 3.15, 3.86, 2.45, 0.48, [paragraph("티치미", 2200, COLORS["ink"], True)], name="Hero title"),
        text_box(22, 2.15, 4.48, 4.45, 0.3, [paragraph("내가 가르치며 배우는 AI 학생", 1020, COLORS["blue"], True)], name="Hero lead"),
        text_box(23, 1.78, 4.92, 5.2, 0.28, [paragraph("AI 학생에게 개념을 설명하고, 질문에 답하며 나의 이해도를 점검해 보세요.", 700, COLORS["muted"])], name="Hero description"),
        rect(24, 2.06, 5.34, 1.68, 0.42, COLORS["blue"], radius=True),
        text_box(25, 2.44, 5.45, 1.05, 0.18, [paragraph("학습 시작하기", 660, "FFFFFF", True)], name="Primary action"),
        rect(26, 3.94, 5.34, 1.72, 0.42, COLORS["blue_soft"], radius=True),
        text_box(27, 4.2, 5.45, 1.28, 0.18, [paragraph("지난 학습 기록", 620, COLORS["blue"], True)], name="Secondary action"),
        text_box(30, 8.72, 1.95, 3.0, 0.38, [paragraph("이렇게 사용합니다", 1450, COLORS["navy"], True)], name="Guide title"),
        rect(34, 8.72, 2.65, 3.75, 0.95, COLORS["surface"], radius=True, line=COLORS["line"]),
        rect(35, 8.72, 2.65, 0.07, 0.95, COLORS["blue"], radius=True),
        text_box(36, 9.0, 2.83, 3.0, 0.24, [paragraph("01  학습 시작하기", 950, COLORS["ink"], True)]),
        text_box(37, 9.0, 3.19, 3.0, 0.2, [paragraph("과목과 단원을 선택합니다.", 720, COLORS["muted"])]),
        rect(44, 8.72, 3.82, 3.75, 0.95, COLORS["surface"], radius=True, line=COLORS["line"]),
        rect(45, 8.72, 3.82, 0.07, 0.95, COLORS["purple"], radius=True),
        text_box(46, 9.0, 4.0, 3.0, 0.24, [paragraph("02  내 말로 설명하기", 950, COLORS["ink"], True)]),
        text_box(47, 9.0, 4.36, 3.1, 0.2, [paragraph("AI 학생의 질문에 답하며 설명을 다듬습니다.", 680, COLORS["muted"])]),
        rect(54, 8.72, 4.99, 3.75, 0.95, COLORS["surface"], radius=True, line=COLORS["line"]),
        rect(55, 8.72, 4.99, 0.07, 0.95, COLORS["green"], radius=True),
        text_box(56, 9.0, 5.17, 3.0, 0.24, [paragraph("03  리포트로 복습하기", 950, COLORS["ink"], True)]),
        text_box(57, 9.0, 5.53, 3.0, 0.2, [paragraph("점수와 보완할 개념을 확인합니다.", 720, COLORS["muted"])]),
        text_box(66, 0.85, 6.92, 11.7, 0.32, [paragraph("발표 시에는 이 첫 화면에서 ‘학습 시작하기’를 누른 뒤 자료구조 > 스택으로 바로 진입하면 됩니다.", 880, COLORS["blue"], True)], name="Demo guidance"),
    ]
    deck.append(slide_xml(s))

    # 6 Report
    s = header("학습 결과를 ‘다음 행동’으로 바꾸는 진단 리포트", "단순 점수 제공을 넘어 강점·부족한 부분·오개념 위험·복습 질문을 제공합니다.", 6)
    metrics = [("개념 정확도", "정의와 핵심 요소를 정확히 설명했는가", COLORS["blue"]), ("설명 명확성", "상대가 이해할 수 있게 전달했는가", COLORS["purple"]), ("논리성", "설명의 흐름이 일관적인가", COLORS["orange"]), ("예시 활용도", "구체적인 사례로 연결했는가", COLORS["green"]), ("질문 대응력", "추가 질문에 근거를 들어 답했는가", COLORS["red"])]
    for i, (title, body, color) in enumerate(metrics):
        x = 0.72 + (i % 3) * 4.1
        y = 1.86 + (i // 3) * 1.6
        s += card(10 + i * 8, x, y, 3.7, 1.25, title, [paragraph(body, 800, COLORS["muted"])], color)
    s += [
        rect(60, 0.72, 5.18, 11.9, 0.86, COLORS["navy"], radius=True),
        text_box(61, 1.0, 5.42, 11.2, 0.35, [paragraph("리포트의 목적은 평가가 아니라, 다음 복습에서 무엇을 보완할지 명확하게 만드는 것입니다.", 1150, "FFFFFF", True)], name="Outcome"),
    ]
    deck.append(slide_xml(s))

    # 7 Architecture
    s = header("구현 구조: 경진대회 시연에 필요한 안정성과 확장성", "Django 기반 웹 서비스와 교체 가능한 LLM Provider 구조로 구현했습니다.", 7)
    columns = [
        ("사용자 화면", ["과목·단원 선택", "실시간 대화 UI", "학습 리포트"], COLORS["blue"]),
        ("Django 서비스", ["세션·메시지 관리", "리포트 생성·검증", "SQLite 데이터 모델"], COLORS["purple"]),
        ("AI Provider", ["Mock 모드", "Ollama 연동", "향후 Provider 확장"], COLORS["green"]),
    ]
    for i, (title, entries, color) in enumerate(columns):
        x = 0.82 + i * 4.18
        s += [rect(10 + i * 12, x, 1.92, 3.45, 3.62, COLORS["surface"], radius=True, line=COLORS["line"]), rect(11 + i * 12, x, 1.92, 3.45, 0.62, color, radius=True), text_box(12 + i * 12, x + 0.32, 2.1, 2.8, 0.3, [paragraph(title, 1050, "FFFFFF", True)])]
        for j, entry in enumerate(entries):
            s += [circle(13 + i * 12 + j * 2, x + 0.35, 2.96 + j * 0.65, 0.16, color), text_box(14 + i * 12 + j * 2, x + 0.67, 2.88 + j * 0.65, 2.4, 0.3, [paragraph(entry, 900, COLORS["ink"], j == 0)])]
        if i < 2:
            s += [line(70 + i, x + 3.5, 3.72, x + 4.05, 3.72, COLORS["line"], 28_000)]
    s += [text_box(90, 0.9, 6.05, 11.8, 0.38, [paragraph("시연 안정성: 기본 Mock 모드는 API 키나 로컬 모델 없이도 대화와 리포트까지 전 과정을 재현합니다.", 1050, COLORS["blue"], True)])]
    deck.append(slide_xml(s))

    # 8 Differentiation
    s = header("차별점: 답을 대신 주기보다, 설명을 끌어냅니다", "학습자에게 필요한 것은 더 많은 정답이 아니라 이해의 빈틈을 발견할 기회입니다.", 8)
    s += [
        *card(10, 0.78, 1.95, 3.8, 3.35, "일반적인 AI 튜터", [paragraph("AI가 설명하고", 1050, COLORS["muted"]), paragraph("학습자는 답을 받는다", 1200, COLORS["ink"], True), paragraph("→ 수동적 소비에 머물 수 있음", 900, COLORS["orange"])], COLORS["orange"]),
        *card(30, 4.78, 1.95, 3.8, 3.35, "티치미", [paragraph("학습자가 설명하고", 1050, COLORS["muted"]), paragraph("AI가 질문한다", 1200, COLORS["ink"], True), paragraph("→ 능동적 회상과 자기 점검", 900, COLORS["blue"])], COLORS["blue"]),
        *card(50, 8.78, 1.95, 3.8, 3.35, "결과", [paragraph("설명의 질을 분석해", 1050, COLORS["muted"]), paragraph("다음 복습 방향을 제안", 1200, COLORS["ink"], True), paragraph("→ 학습 행동으로 연결", 900, COLORS["green"])], COLORS["green"]),
        text_box(70, 0.9, 5.95, 11.5, 0.43, [paragraph("TeachMe = Learning by Teaching + AI 질문 + 구조화된 학습 진단", 1300, COLORS["navy"], True)], name="Formula"),
    ]
    deck.append(slide_xml(s))

    # 9 Status / roadmap
    s = header("현재 MVP와 다음 확장 방향", "핵심 학습 경험을 먼저 구현했고, 향후 개인화와 실제 강의자료 연동으로 확장할 수 있습니다.", 9)
    s += [
        text_box(6, 0.8, 1.88, 5.4, 0.4, [paragraph("현재 구현", 1650, COLORS["navy"], True)]),
        text_box(7, 7.0, 1.88, 5.4, 0.4, [paragraph("다음 단계", 1650, COLORS["navy"], True)]),
        *card(10, 0.8, 2.55, 5.25, 2.75, "완성된 MVP", [paragraph("• 과목·단원 기반 학습 세션", 980, COLORS["ink"]), paragraph("• AI 학생과의 설명형 대화", 980, COLORS["ink"]), paragraph("• 5개 기준의 진단 리포트", 980, COLORS["ink"]), paragraph("• Mock / Ollama 전환 구조", 980, COLORS["ink"])], COLORS["blue"]),
        *card(30, 7.0, 2.55, 5.25, 2.75, "확장 가능성", [paragraph("• 강의록 기반 RAG", 980, COLORS["ink"]), paragraph("• 취약 개념 자동 복습", 980, COLORS["ink"]), paragraph("• 학습 이력·주간 리포트", 980, COLORS["ink"]), paragraph("• 음성 입력·모바일 최적화", 980, COLORS["ink"])], COLORS["purple"]),
        text_box(50, 0.84, 5.98, 11.8, 0.36, [paragraph("우선순위: 학생이 ‘설명하고 피드백받는’ 핵심 루프를 신뢰할 수 있게 만드는 것", 1100, COLORS["blue"], True)], name="Priority"),
    ]
    deck.append(slide_xml(s))

    # 10 Close
    s = [
        rect(2, 0, 0, 13.34, 7.5, COLORS["navy"]),
        circle(3, -0.85, 4.8, 2.6, COLORS["purple"]),
        circle(4, 11.4, -0.85, 2.6, COLORS["blue"]),
        text_box(5, 0.9, 1.52, 11.4, 0.45, [paragraph("티치미는 학생이 스스로 설명하며", 1850, "DDE5FF", True)], name="Closing first"),
        text_box(6, 0.9, 2.18, 11.4, 0.85, [paragraph("‘안다’를 증명하게 합니다.", 3100, "FFFFFF", True)], name="Closing main"),
        line(7, 0.92, 3.65, 3.65, 3.65, "7791FF", 25_000),
        text_box(8, 0.92, 4.05, 9.8, 0.55, [paragraph("내가 가르치며 배우는 AI 학생, TeachMe", 1500, "FFFFFF")], name="Tagline"),
        text_box(9, 0.92, 5.7, 6.5, 0.35, [paragraph("감사합니다", 1200, "AAB7F8", True)], name="Thanks"),
        text_box(10, 0.92, 6.26, 6.5, 0.3, [paragraph("DEMO  ·  자료구조 > 스택", 850, "DDE5FF")], name="Demo"),
    ]
    deck.append(slide_xml(s, COLORS["navy"]))
    return deck


def content_types(slide_count: int) -> str:
    overrides = "".join(
        f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for i in range(1, slide_count + 1)
    )
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
<Override PartName="/ppt/presProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presProps+xml"/>
<Override PartName="/ppt/viewProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml"/>
<Override PartName="/ppt/tableStyles.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml"/>
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>{overrides}
</Types>'''


def presentation(slide_count: int) -> str:
    slide_ids = "".join(f'<p:sldId id="{255+i}" r:id="rId{i+1}"/>' for i in range(slide_count))
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId{slide_count+1}"/></p:sldMasterIdLst>
<p:sldIdLst>{slide_ids}</p:sldIdLst>
<p:sldSz cx="{W}" cy="{H}" type="screen16x9"/><p:notesSz cx="6858000" cy="9144000"/><p:defaultTextStyle/>
</p:presentation>'''


def relationships(slide_count: int) -> str:
    items = "".join(
        f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
        for i in range(1, slide_count + 1)
    )
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{items}
<Relationship Id="rId{slide_count+1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>
<Relationship Id="rId{slide_count+2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/presProps" Target="presProps.xml"/>
<Relationship Id="rId{slide_count+3}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/viewProps" Target="viewProps.xml"/>
<Relationship Id="rId{slide_count+4}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/tableStyles" Target="tableStyles.xml"/>
</Relationships>'''


MASTER = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
<p:cSld name="TeachMe Master"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld>
<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>'''

LAYOUT = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1"><p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'''

THEME = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="TeachMe"><a:themeElements><a:clrScheme name="TeachMe"><a:dk1><a:srgbClr val="1D2433"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1><a:dk2><a:srgbClr val="171D3A"/></a:dk2><a:lt2><a:srgbClr val="F6F8FC"/></a:lt2><a:accent1><a:srgbClr val="4058D6"/></a:accent1><a:accent2><a:srgbClr val="7950F2"/></a:accent2><a:accent3><a:srgbClr val="23784C"/></a:accent3><a:accent4><a:srgbClr val="B66B12"/></a:accent4><a:accent5><a:srgbClr val="B23D48"/></a:accent5><a:accent6><a:srgbClr val="657086"/></a:accent6><a:hlink><a:srgbClr val="4058D6"/></a:hlink><a:folHlink><a:srgbClr val="7950F2"/></a:folHlink></a:clrScheme><a:fontScheme name="TeachMe"><a:majorFont><a:latin typeface="Aptos Display"/><a:ea typeface="Apple SD Gothic Neo"/><a:cs typeface="Aptos Display"/></a:majorFont><a:minorFont><a:latin typeface="Aptos"/><a:ea typeface="Apple SD Gothic Neo"/><a:cs typeface="Aptos"/></a:minorFont></a:fontScheme><a:fmtScheme name="TeachMe"><a:fillStyleLst/><a:lnStyleLst/><a:effectStyleLst/><a:bgFillStyleLst/></a:fmtScheme></a:themeElements></a:theme>'''


def generate() -> None:
    all_slides = slides()
    OUT.parent.mkdir(exist_ok=True)
    with ZipFile(OUT, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types(len(all_slides)))
        archive.writestr("_rels/.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/></Relationships>''')
        archive.writestr("docProps/core.xml", f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>티치미 교내 소프트웨어 경진대회 발표자료</dc:title><dc:creator>TeachMe Team</dc:creator><dcterms:created xsi:type="dcterms:W3CDTF">{date.today()}T00:00:00Z</dcterms:created></cp:coreProperties>''')
        archive.writestr("docProps/app.xml", f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"><Application>TeachMe presentation generator</Application><Slides>{len(all_slides)}</Slides><PresentationFormat>와이드스크린</PresentationFormat></Properties>''')
        archive.writestr("ppt/presentation.xml", presentation(len(all_slides)))
        archive.writestr("ppt/_rels/presentation.xml.rels", relationships(len(all_slides)))
        archive.writestr("ppt/slideMasters/slideMaster1.xml", MASTER)
        archive.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/></Relationships>''')
        archive.writestr("ppt/slideLayouts/slideLayout1.xml", LAYOUT)
        archive.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/></Relationships>''')
        archive.writestr("ppt/theme/theme1.xml", THEME)
        archive.writestr("ppt/presProps.xml", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:presentationPr xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:showPr/></p:presentationPr>''')
        archive.writestr("ppt/viewProps.xml", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:viewPr xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:normalViewPr/><p:slideViewPr><p:cSldViewPr><p:cViewPr varScale="1"><p:scale><a:sx n="100" d="100"/><a:sy n="100" d="100"/></p:scale><p:origin x="0" y="0"/></p:cViewPr><p:guideLst/></p:cSldViewPr></p:slideViewPr><p:notesTextViewPr><p:cViewPr><p:scale><a:sx n="100" d="100"/><a:sy n="100" d="100"/></p:scale><p:origin x="0" y="0"/></p:cViewPr></p:notesTextViewPr></p:viewPr>''')
        archive.writestr("ppt/tableStyles.xml", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" def=""/>''')
        for i, item in enumerate(all_slides, start=1):
            archive.writestr(f"ppt/slides/slide{i}.xml", item)
            archive.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/></Relationships>''')
    print(f"Generated {OUT} ({len(all_slides)} slides)")


if __name__ == "__main__":
    generate()
