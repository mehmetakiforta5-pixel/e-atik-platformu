"""Excel ve PDF rapor üretimi."""

import io
import os
from datetime import datetime

import pandas as pd
from fpdf import FPDF
from sqlalchemy.orm import Session

from ewaste import config
from ewaste.services import stats


def simulation_note(summ: dict) -> str | None:
    """Rapor simüle veri içeriyorsa gösterilecek uyarı satırı."""
    k, n = summ["simule_kayit_sayisi"], summ["kayit_sayisi"]
    if not k:
        return None
    return (f"UYARI: BU RAPOR SİMÜLE VERİ İÇERİR. {n} kaydın {k} tanesi toplama makinesi simülasyonundan veya örnek "
            "veriden gelir; gerçek atık değildir ve gerçek veri gibi paylaşılmamalıdır.")


def excel_report(session: Session, user_id: int | None = None, data: str = "hepsi") -> bytes:
    """Kayıtlar, materyaller, materyal toplamları ve özetten oluşan çok sayfalı Excel dosyası."""
    buf = io.BytesIO()
    summ = stats.summary(session, user_id, data)
    warn = simulation_note(summ)
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame(list(summ.items()), columns=["gosterge", "deger"]).to_excel(xw, sheet_name="Ozet", index=False)
        stats.records_df(session, user_id, data).to_excel(xw, sheet_name="Kayitlar", index=False)
        stats.materials_df(session, user_id, data).to_excel(xw, sheet_name="Materyaller", index=False)
        stats.material_totals(session, user_id, data).to_excel(xw, sheet_name="Materyal_Toplamlari", index=False)
        if user_id is None:
            stats.transactions_df(session, data=data).to_excel(xw, sheet_name="Materyal_Hareketleri", index=False)
        pd.DataFrame({"not": ([warn] if warn else []) + [
            f"Veri kapsamı: {summ['veri_kapsami']}.",
            "Tahmin değerleri literatür ortalamalarına dayanır; cihaza özel ölçüm değildir.",
            "Ölçüm satırları 'deger_turu = Ölçüm' olarak işaretlidir.",
            "Brüt değer geri dönüşüm kârı değildir; işleme, toplama ve taşıma maliyetleri dahil değildir.",
            f"Para birimi: {config.CURRENCY}. Fiyat tarihleri Materyal_Toplamlari sayfasındadır.",
        ]}).to_excel(xw, sheet_name="Aciklamalar", index=False)
        if warn:  # her sayfanın en üstüne kırmızı uyarı satırı
            from openpyxl.styles import Font

            for ws in xw.book.worksheets:
                ws.insert_rows(1)
                ws["A1"] = warn
                ws["A1"].font = Font(bold=True, color="C00000")
    return buf.getvalue()


def _find_font() -> tuple[str | None, str | None]:
    """Türkçe karakterler için DejaVu fontunu matplotlib paketinden bulur."""
    try:
        import matplotlib

        base = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
        regular, bold = os.path.join(base, "DejaVuSans.ttf"), os.path.join(base, "DejaVuSans-Bold.ttf")
        if os.path.exists(regular) and os.path.exists(bold):
            return regular, bold
    except ImportError:
        pass
    return None, None


def _fmt(x, digits=2) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{x:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pdf_report(session: Session, user_id: int | None = None, data: str = "hepsi") -> bytes:
    regular, bold = _find_font()
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    if regular:
        pdf.add_font("DejaVu", "", regular)
        pdf.add_font("DejaVu", "B", bold)
        font = "DejaVu"
    else:  # Türkçe karakter desteklenmez; yine de rapor üretilir
        font = "Helvetica"
    pdf.add_page()

    def text(s: str) -> str:
        if font == "DejaVu":
            return s
        tr = str.maketrans("çğıöşüÇĞİÖŞÜ—", "cgiosuCGIOSU-")
        return s.translate(tr)

    pdf.set_font(font, "B", 15)
    pdf.cell(0, 10, text("E-Atık Geri Kazanım Analiz Raporu"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(font, "", 9)
    pdf.cell(0, 6, text(f"Oluşturulma: {datetime.now():%d.%m.%Y %H:%M}   Para birimi: {config.CURRENCY}"),
             new_x="LMARGIN", new_y="NEXT")
    s = stats.summary(session, user_id, data)
    pdf.cell(0, 6, text(f"Veri kapsamı: {s['veri_kapsami']}"), new_x="LMARGIN", new_y="NEXT")
    warn = simulation_note(s)
    if warn:
        pdf.ln(1)
        pdf.set_font(font, "B", 9)
        pdf.set_text_color(192, 0, 0)
        pdf.multi_cell(0, 5, text(warn), border=1, new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)
    pdf.ln(3)

    pdf.set_font(font, "B", 11)
    pdf.cell(0, 8, text("Özet"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(font, "", 10)
    lines = [
        ("Kayıt sayısı", str(s["kayit_sayisi"])),
        ("Toplam adet", str(s["toplam_adet"])),
        ("Toplam ağırlık (kg)", _fmt(s["toplam_agirlik_kg"])),
        ("  - tartılmış (kg)", _fmt(s["tartilmis_agirlik_kg"])),
        ("Brüt materyal değeri", f"{_fmt(s['brut_deger'])} {config.CURRENCY}"),
        ("Tehlikeli madde (g)", _fmt(s["tehlikeli_madde_g"])),
        ("Kritik hammadde (g)", _fmt(s["kritik_hammadde_g"])),
        ("Analiz edilen kayıt oranı", f"%{s['analiz_orani'] * 100:.0f}"),
        ("Tartılmış ağırlık oranı", f"%{s['tartilmis_agirlik_orani'] * 100:.0f}"),
        ("Ölçüm satırı oranı", f"%{s['olcum_orani'] * 100:.0f}"),
    ]
    for k, v in lines:
        pdf.cell(80, 6, text(k))
        pdf.cell(0, 6, text(v), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    totals = stats.material_totals(session, user_id, data)
    pdf.set_font(font, "B", 11)
    pdf.cell(0, 8, text("Materyal bazında toplamlar"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(font, "B", 9)
    widths = [45, 30, 30, 30, 45]
    headers = ["Materyal", "Tahmin (g)", "Ölçüm (g)", "Toplam (g)", f"Brüt değer ({config.CURRENCY})"]
    for w, h in zip(widths, headers):
        pdf.cell(w, 7, text(h), border=1)
    pdf.ln()
    pdf.set_font(font, "", 9)
    if totals.empty:
        pdf.cell(sum(widths), 7, text("Henüz analiz edilmiş kayıt yok."), border=1, new_x="LMARGIN", new_y="NEXT")
    for _, row in totals.iterrows():
        vals = [row["materyal"], _fmt(row["tahmin_g"]), _fmt(row["olcum_g"]), _fmt(row["toplam_g"]),
                _fmt(row["brut_deger"])]
        for w, v in zip(widths, vals):
            pdf.cell(w, 6, text(str(v)), border=1)
        pdf.ln()
    pdf.ln(4)

    pdf.set_font(font, "", 8)
    pdf.multi_cell(0, 4, text(
        "Notlar: Tahmin değerleri literatürdeki ortalama bileşimlere dayanır ve cihaza özel ölçüm değildir. "
        "Brüt değer, toplama, taşıma, işleme ve enerji maliyetleri düşülmeden hesaplanmıştır; geri dönüşüm "
        "kârı anlamına gelmez. Fiyatı tanımlı olmayan materyaller değere dahil edilmemiştir."
    ))
    return bytes(pdf.output())
