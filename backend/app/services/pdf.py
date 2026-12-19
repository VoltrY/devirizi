"""Devir paketi PDF raporu (İ-20, İ-21, A-05).

Türkçe karakterler için Noto Sans gömülür. Rapor veritabanındaki paket durumundan üretilir.
"""
from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
TZ = ZoneInfo("Europe/Istanbul")

INK = colors.HexColor("#202421")
INK2 = colors.HexColor("#727871")
LINE = colors.HexColor("#E0E3DD")
BRAND = colors.HexColor("#244B3B")
DANGER = colors.HexColor("#A1301F")
MUTED = colors.HexColor("#FAFAF7")

_registered = False


def _fonts() -> None:
    global _registered
    if _registered:
        return
    pdfmetrics.registerFont(TTFont("Noto", str(FONT_DIR / "NotoSans-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("Noto-Medium", str(FONT_DIR / "NotoSans-Medium.ttf")))
    pdfmetrics.registerFont(TTFont("Noto-Bold", str(FONT_DIR / "NotoSans-SemiBold.ttf")))
    pdfmetrics.registerFont(TTFont("NotoMono", str(FONT_DIR / "NotoSansMono-Regular.ttf")))
    pdfmetrics.registerFontFamily("Noto", normal="Noto", bold="Noto-Bold", italic="Noto", boldItalic="Noto-Bold")
    _registered = True


def fmt_dt(value: str | None) -> str:
    if not value:
        return "—"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo:
        dt = dt.astimezone(TZ)
        return dt.strftime("%d.%m.%Y %H:%M")
    return dt.strftime("%d.%m.%Y")


def fmt_d(value: str | None) -> str:
    return datetime.fromisoformat(value).strftime("%d.%m.%Y") if value else "—"


def _esc(text: str) -> str:
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render(org_name: str, detail: dict, timeline: list[dict], generated_by: str) -> bytes:
    _fonts()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
        title=f"{detail['code']} Devir Raporu", author="Devirİzi", subject=detail["title"],
    )
    base = ParagraphStyle("base", fontName="Noto", fontSize=9, leading=12.5, textColor=INK, alignment=TA_LEFT)
    small = ParagraphStyle("small", parent=base, fontSize=8, leading=11, textColor=INK2)
    h1 = ParagraphStyle("h1", parent=base, fontName="Noto-Bold", fontSize=15, leading=19)
    h2 = ParagraphStyle("h2", parent=base, fontName="Noto-Bold", fontSize=10.5, leading=14, spaceBefore=10, spaceAfter=4)
    mono = ParagraphStyle("mono", parent=base, fontName="NotoMono", fontSize=8, leading=11)
    warn = ParagraphStyle("warn", parent=base, fontSize=8.5, leading=12, textColor=INK, backColor=MUTED,
                          borderColor=LINE, borderWidth=0.6, borderPadding=6)

    story: list = []
    story.append(Paragraph(f"<font name='Noto-Bold' color='#244B3B'>Devirİzi</font> · {_esc(org_name)}", small))
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"{_esc(detail['code'])} · {_esc(detail['title'])}", h1))
    story.append(Spacer(1, 6))

    status = "Kapalı" if detail["status"] == "closed" else ("Açık · Gecikmiş" if detail["overdue"] else "Açık")
    meta = [
        ["Kurum", org_name, "Paket numarası", detail["code"]],
        ["Devreden", detail["from_user"]["name"], "Devralan", detail["to_user"]["name"]],
        ["Oluşturulma", fmt_dt(detail["created_at"]), "Son tarih", fmt_d(detail["due_date"])],
        ["Kapanış durumu", status, "Kapanış zamanı", fmt_dt(detail["closed_at"])],
        ["Oluşturan", detail["created_by"]["name"] if detail.get("created_by") else "—",
         "Kapatan", detail["closed_by"]["name"] if detail.get("closed_by") else "—"],
    ]
    t = Table([[Paragraph(_esc(c), small if i % 2 == 0 else base) for i, c in enumerate(row)] for row in meta],
              colWidths=[28 * mm, 58 * mm, 28 * mm, 60 * mm])
    t.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "<b>İnsan beyanı:</b> Devirİzi üçüncü taraf platformlarda (Instagram, Google, GitHub vb.) erişim kaldırmaz "
        "ve kaldırıldığını doğrulamaz. Teslim, doğrulama, BT ve denetçi kayıtları ilgili kişilerin beyanıdır. "
        "BT onayı, eski erişimin platformun kendi panelinden elle kaldırıldığının beyanıdır.", warn))

    asset_items = [i for i in detail["items"] if i["type"] == "asset"]
    project_items = [i for i in detail["items"] if i["type"] == "project"]

    def check_cell(item: dict, kind: str) -> Paragraph:
        c = next((c for c in item["checks"] if c["kind"] == kind), None)
        if c is None:
            return Paragraph("Gerekmiyor", small)
        if not c["done"]:
            return Paragraph("<font color='#A1301F'>Bekleniyor</font>", small)
        return Paragraph(f"{_esc(c['actor']['name'])}<br/><font name='NotoMono' size='7'>{fmt_dt(c['at'])}</font>", small)

    def status_cell(item: dict) -> Paragraph:
        text = item["status_label"]
        return Paragraph(f"<font color='#A1301F'>{text}</font>" if item["status"] == "missing" else text, base)

    table_style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), MUTED), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ])

    story.append(Paragraph("Varlıklar ve kontrol durumu", h2))
    head = ["Varlık", "Durum", "Rev.", "Teslim", "Doğrulama", "BT (manuel beyan)", "Denetçi"]
    rows = [[Paragraph(f"<b>{h}</b>", small) for h in head]]
    for item in asset_items:
        a = item["asset"]
        rows.append([
            Paragraph(f"<font name='NotoMono' size='7.5'>{_esc(a['code'])}</font><br/>{_esc(a['name'])}", base),
            status_cell(item), Paragraph(str(item["revision"]), base),
            check_cell(item, "delivery"), check_cell(item, "acceptance"),
            check_cell(item, "it_removal"), check_cell(item, "auditor"),
        ])
    t = Table(rows, colWidths=[42 * mm, 21 * mm, 9 * mm, 26 * mm, 26 * mm, 26 * mm, 24 * mm], repeatRows=1)
    t.setStyle(table_style)
    story.append(t)

    for item in project_items:
        p = item["project"]
        story.append(Paragraph(f"Proje bilgisi: {_esc(p['code'])} · {_esc(p['name'])}", h2))
        t = Table([
            [Paragraph(f"<b>{h}</b>", small) for h in ("Durum", "Rev.", "Teslim", "Devralan kabulü")],
            [status_cell(item), Paragraph(str(item["revision"]), base),
             check_cell(item, "delivery"), check_cell(item, "acceptance")],
        ], colWidths=[30 * mm, 12 * mm, 66 * mm, 66 * mm])
        t.setStyle(table_style)
        story.append(t)
        snap = item.get("snapshot")
        if not snap:
            story.append(Paragraph("Proje bilgisi henüz teslim edilmedi.", small))
            continue
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"Teslim edilen bilgi · Aşama: {_esc(snap['phase_label'])} · "
                               f"Teslim anındaki sorumlu: {_esc(snap['lead'] or '—')}", small))
        rows = [[Paragraph(f"<b>{h}</b>", small) for h in ("Tür", "Başlık", "Tarih / bağlantı", "Durum")]]
        for e in snap["entries"]:
            extra = fmt_d(e["due_date"]) if e["due_date"] else _esc(e["url"])
            state = ("Tamamlandı" if e["done"] else "Açık") if e["kind"] == "task" else ""
            title = _esc(e["title"]) + (f"<br/><font color='#727871'>{_esc(e['body'])}</font>" if e["body"] else "")
            rows.append([Paragraph(_esc(e["kind_label"]), small), Paragraph(title, base),
                         Paragraph(extra, small), Paragraph(state, small)])
        t = Table(rows, colWidths=[28 * mm, 84 * mm, 44 * mm, 18 * mm], repeatRows=1)
        t.setStyle(table_style)
        story.append(t)

    # Denetçi gereksinimi
    req = [i for i in detail["items"] if i["requires_auditor"]]
    if req:
        story.append(Paragraph("Ek denetçi onayı gerektiren varlıklar", h2))
        for i in req:
            story.append(Paragraph(f"• {_esc(i['label'])}: {_esc(i['requires_auditor_reason'])} "
                                   f"(zorunluluk kapanışa kadar korunur)", base))

    # Eksiklikler
    story.append(Paragraph("Eksiklikler ve düzeltme geçmişi", h2))
    any_issue = False
    for item in detail["items"]:
        events = [h for h in item["history"] if h["kind"] in ("objection",) or (h["kind"] == "delivery" and h["revision"] > 1)]
        if not events:
            continue
        any_issue = True
        lines = []
        for e in events:
            label = "Eksik bildirimi" if e["kind"] == "objection" else f"Düzeltme beyanı (revizyon {e['revision']})"
            lines.append(Paragraph(
                f"<font name='NotoMono' size='7.5'>{fmt_dt(e['created_at'])}</font> · {label} · {_esc(e['actor']['name'])}: "
                f"“{_esc(e['note'])}”", base))
        story.append(KeepTogether([Paragraph(f"<b>{_esc(item['label'])}</b>", base), *lines, Spacer(1, 4)]))
    if not any_issue:
        story.append(Paragraph("Bu pakette eksik bildirimi yapılmadı.", small))

    blockers = detail.get("blockers") or []
    if detail["status"] == "open":
        story.append(Paragraph("Kapanışı engelleyen koşullar", h2))
        if blockers:
            for b in blockers:
                story.append(Paragraph(f"• <font color='#A1301F'>{_esc(b['asset'] or 'Paket')}</font>: {_esc(b['message'])}", base))
        else:
            story.append(Paragraph("Tüm zorunlu kontroller tamamlandı; paket yönetici tarafından kapatılabilir.", base))

    # Kontrol ve onay geçmişi
    story.append(Paragraph("Kontrol ve onay geçmişi", h2))
    rows = [[Paragraph(f"<b>{h}</b>", small) for h in ("Zaman", "Kişi", "İşlem", "Nesne / açıklama")]]
    for e in timeline:
        rows.append([
            Paragraph(f"<font name='NotoMono' size='7.5'>{fmt_dt(e['at'])}</font>", base),
            Paragraph(_esc(e["actor"]["name"]), base),
            Paragraph(_esc(e["action_label"]) + ("" if e["outcome"] == "success" else f" ({e['outcome_label']})"), base),
            Paragraph(_esc(e["target_label"]) + (f"<br/><font color='#727871'>{_esc(e['detail'])}</font>" if e["detail"] else ""), base),
        ])
    t = Table(rows, colWidths=[27 * mm, 30 * mm, 42 * mm, 75 * mm], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), MUTED), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t)

    generated = datetime.now(TZ).strftime("%d.%m.%Y %H:%M")

    def footer(canvas, _doc):
        canvas.saveState()
        canvas.setFont("Noto", 7.5)
        canvas.setFillColor(INK2)
        canvas.drawString(18 * mm, 10 * mm, f"Devirİzi · {detail['code']} · Oluşturan: {generated_by} · {generated}")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Sayfa {canvas.getPageNumber()}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
