"""İstatistik ve rapor verileri (pandas tabloları olarak)."""

import pandas as pd
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ewaste import config
from ewaste.models import RECORD_STATUSES, MaterialTransaction, WasteRecord
from ewaste.services import ServiceError
from ewaste.services.materials import latest_price
from ewaste.services.records import visible_to

# Veri kapsamı: simüle kayıtlar (makine simülasyonu, örnek veri) analiz ve raporlarda ayrı tutulabilir
SCOPES = {"hepsi": "Tümü (simüle veri dahil)", "gercek": "Yalnızca elle girilen kayıtlar", "simule": "Yalnızca simüle kayıtlar"}


def _scoped(q, column, data: str):
    if data not in SCOPES:
        raise ServiceError(f"Geçersiz veri kapsamı: {data}. Geçerli değerler: {', '.join(SCOPES)}")
    return q if data == "hepsi" else q.where(column.is_(data == "simule"))


WEIGHT_BASIS_TR = {
    "olculdu": "Tartıldı",
    "kullanici": "Kullanıcı (tartılmadı)",
    "varsayilan": "Kategori ortalaması (tahmin)",
    None: "Bilinmiyor",
}


def _effective_weight(r: WasteRecord) -> tuple[float | None, str | None]:
    if r.weight_kg is not None:
        return r.weight_kg, ("olculdu" if r.weight_is_measured else "kullanici")
    if r.category and r.category.typical_weight_kg:
        return r.category.typical_weight_kg * r.quantity, "varsayilan"
    return None, None


def item_kind_label(r: WasteRecord) -> str:
    if r.item_type == "materyal":
        return "Materyal"
    if r.category is not None:
        return "Parça" if r.category.kind == "parca" else "Cihaz"
    return "Cihaz"


def records_df(session: Session, user_id: int | None = None, data: str = "hepsi") -> pd.DataFrame:
    q = _scoped(select(WasteRecord), WasteRecord.is_simulated, data)
    if user_id is not None:
        q = q.where(visible_to(user_id))
    rows = []
    for r in session.scalars(q):
        w, basis = _effective_weight(r)
        rows.append({
            "kayit_id": r.id,
            "ad": r.name,
            "tur": item_kind_label(r),
            "kaynak": "Toplama noktası" if r.origin == "toplama_noktasi" else "Manuel",
            "veri": "Simüle" if r.is_simulated else "Elle girilen",
            "kategori": r.category.name_tr if r.category else ("Saf materyal" if r.item_type == "materyal" else "Belirlenmedi"),
            "kategori_yontemi": r.category_method,
            "marka": r.brand,
            "model": r.model,
            "adet": r.quantity,
            "agirlik_kg": w,
            "agirlik_kaynagi": WEIGHT_BASIS_TR[basis],
            "durum": RECORD_STATUSES.get(r.status, r.status),
            "kullanici": r.user.username if r.user else None,
            "kayit_tarihi": r.created_at,
        })
    cols = ["kayit_id", "ad", "tur", "kaynak", "veri", "kategori", "kategori_yontemi", "marka", "model", "adet",
            "agirlik_kg", "agirlik_kaynagi", "durum", "kullanici", "kayit_tarihi"]
    return pd.DataFrame(rows, columns=cols)


def materials_df(session: Session, user_id: int | None = None, data: str = "hepsi") -> pd.DataFrame:
    q = _scoped(select(WasteRecord), WasteRecord.is_simulated, data)
    if user_id is not None:
        q = q.where(visible_to(user_id))
    rows = []
    for r in session.scalars(q):
        for rm in r.materials:
            rows.append({
                "kayit_id": r.id,
                "kayit_adi": r.name,
                "veri": "Simüle" if r.is_simulated else "Elle girilen",
                "kategori": r.category.name_tr if r.category else None,
                "materyal": rm.material.name_tr,
                "materyal_kodu": rm.material.code,
                "deger_turu": "Ölçüm" if rm.value_type == "olcum" else "Tahmin",
                "miktar_g": rm.quantity_g,
                "min_g": rm.min_g,
                "max_g": rm.max_g,
                "geri_kazanilabilir_g": rm.recoverable_g,
                "guven": rm.confidence,
                "kaynak": rm.source.short_name if rm.source else rm.note,
                "tehlikeli": rm.material.is_hazardous,
                "kritik_hammadde": rm.material.is_critical_raw_material,
                "kayit_tarihi": r.created_at,
            })
    cols = ["kayit_id", "kayit_adi", "veri", "kategori", "materyal", "materyal_kodu", "deger_turu", "miktar_g", "min_g",
            "max_g", "geri_kazanilabilir_g", "guven", "kaynak", "tehlikeli", "kritik_hammadde", "kayit_tarihi"]
    return pd.DataFrame(rows, columns=cols)


def transactions_df(session: Session, user_id: int | None = None, data: str = "hepsi") -> pd.DataFrame:
    q = _scoped(select(MaterialTransaction), MaterialTransaction.is_simulated, data).order_by(
        MaterialTransaction.created_at.desc())
    if user_id is not None:
        q = q.where(or_(MaterialTransaction.user_id == user_id, MaterialTransaction.channel == "makine"))
    rows = [{
        "islem_id": t.id,
        "materyal": t.material.name_tr,
        "yon": "Giriş" if t.direction == "giris" else "Çıkış",
        "miktar_g": t.quantity_g,
        "girilen_miktar": t.original_quantity,
        "girilen_birim": t.original_unit,
        "deger_turu": t.value_type,
        "kanal": t.channel,
        "veri": "Simüle" if t.is_simulated else "Elle girilen",
        "ham_metin": t.raw_text,
        "not": t.note,
        "tarih": t.created_at,
    } for t in session.scalars(q)]
    cols = ["islem_id", "materyal", "yon", "miktar_g", "girilen_miktar", "girilen_birim", "deger_turu", "kanal", "veri",
            "ham_metin", "not", "tarih"]
    return pd.DataFrame(rows, columns=cols)


def material_totals(session: Session, user_id: int | None = None, data: str = "hepsi") -> pd.DataFrame:
    """Materyal bazında toplam miktar (tahmin ve ölçüm ayrı) + brüt değer."""
    df = materials_df(session, user_id, data)
    cols = ["materyal", "materyal_kodu", "tahmin_g", "olcum_g", "toplam_g", "geri_kazanilabilir_g",
            "birim_fiyat_kg", "fiyat_tarihi", "brut_deger"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    pivot = df.pivot_table(index=["materyal", "materyal_kodu"], columns="deger_turu", values="miktar_g",
                           aggfunc="sum", fill_value=0.0).reset_index()
    pivot["tahmin_g"] = pivot["Tahmin"] if "Tahmin" in pivot else 0.0
    pivot["olcum_g"] = pivot["Ölçüm"] if "Ölçüm" in pivot else 0.0
    pivot["toplam_g"] = pivot["tahmin_g"] + pivot["olcum_g"]
    rec = df.groupby("materyal_kodu")["geri_kazanilabilir_g"].sum(min_count=1)
    pivot["geri_kazanilabilir_g"] = pivot["materyal_kodu"].map(rec)

    from ewaste.services.materials import get_material

    prices, dates = [], []
    for code in pivot["materyal_kodu"]:
        p = latest_price(session, get_material(session, code))
        ok = p is not None and p.currency == config.CURRENCY
        prices.append(p.price_per_kg if ok else None)
        dates.append(p.price_date.isoformat() if ok else None)
    pivot["birim_fiyat_kg"] = prices
    pivot["fiyat_tarihi"] = dates
    pivot["brut_deger"] = pivot["toplam_g"] / 1000 * pd.to_numeric(pivot["birim_fiyat_kg"])
    return pivot[cols].sort_values("toplam_g", ascending=False).reset_index(drop=True)


def _safe_sum(series) -> float:
    """Boş veya tamamen eksik (NaN) sütunda 0 döndürür."""
    total = series.sum(min_count=1)
    return 0.0 if pd.isna(total) else float(total)


def summary(session: Session, user_id: int | None = None, data: str = "hepsi") -> dict:
    """Panelin üst kısmındaki özet göstergeler ve VERİ KALİTESİ ölçütleri."""
    rdf = records_df(session, user_id, data)
    mdf = materials_df(session, user_id, data)
    totals = material_totals(session, user_id, data)
    n = len(rdf)
    analysed = mdf["kayit_id"].nunique() if not mdf.empty else 0
    return {
        "kayit_sayisi": n,
        "veri_kapsami": SCOPES[data],
        "simule_kayit_sayisi": int((rdf["veri"] == "Simüle").sum()) if n else 0,
        "toplam_adet": int(rdf["adet"].sum()) if n else 0,
        "toplam_agirlik_kg": _safe_sum(rdf["agirlik_kg"]) if n else 0.0,
        "tartilmis_agirlik_kg": float(rdf.loc[rdf["agirlik_kaynagi"] == "Tartıldı", "agirlik_kg"].sum()) if n else 0.0,
        "agirligi_bilinmeyen_kayit": int(rdf["agirlik_kg"].isna().sum()) if n else 0,
        "brut_deger": _safe_sum(totals["brut_deger"]) if not totals.empty else 0.0,
        "para_birimi": config.CURRENCY,
        "tehlikeli_madde_g": float(mdf.loc[mdf["tehlikeli"], "miktar_g"].sum()) if not mdf.empty else 0.0,
        "kritik_hammadde_g": float(mdf.loc[mdf["kritik_hammadde"], "miktar_g"].sum()) if not mdf.empty else 0.0,
        # Veri kalitesi göstergeleri (TÜBİTAK raporu için)
        "analiz_orani": analysed / n if n else 0.0,
        "tartilmis_agirlik_orani": float((rdf["agirlik_kaynagi"] == "Tartıldı").mean()) if n else 0.0,
        "kategori_onay_orani": float(rdf["kategori_yontemi"].isin(["kullanici", "yapay_zeka_onayli"]).mean()) if n else 0.0,
        "olcum_orani": float((mdf["deger_turu"] == "Ölçüm").mean()) if not mdf.empty else 0.0,
    }


def monthly_weight(session: Session, user_id: int | None = None, data: str = "hepsi") -> pd.DataFrame:
    """Aylara göre kayıtlı atık miktarı (kg)."""
    rdf = records_df(session, user_id, data)
    if rdf.empty:
        return pd.DataFrame(columns=["ay", "agirlik_kg", "kayit_sayisi"])
    rdf["ay"] = pd.to_datetime(rdf["kayit_tarihi"]).dt.to_period("M").dt.to_timestamp()
    out = rdf.groupby("ay").agg(agirlik_kg=("agirlik_kg", "sum"), kayit_sayisi=("kayit_id", "count")).reset_index()
    return out.sort_values("ay").reset_index(drop=True)


def alerts(session: Session, user_id: int | None = None) -> list[dict]:
    """Ana ekrandaki 'Dikkat gerektirenler' listesi. Her uyarı gerçek veriden hesaplanır."""
    from ewaste.models import Material
    from ewaste.services.materials import latest_price

    out: list[dict] = []
    stale = []
    for m in session.scalars(select(Material)):
        p = latest_price(session, m)
        if p is not None and p.is_stale:
            stale.append((m.name_tr, p.price_date.year))
    if stale:
        years = sorted({y for _, y in stale})
        out.append({"level": "orta", "title": f"{len(stale)} materyalin fiyatı eski",
                    "text": f"En eski fiyat {years[0]} yılına ait. Yönetim › Fiyatlar bölümünden güncelleyin."})

    q = select(WasteRecord)
    if user_id is not None:
        q = q.where(visible_to(user_id))
    recs = list(session.scalars(q))
    battery = [r for r in recs if r.category and r.category.code == "batarya_li_ion" and r.origin != "toplama_noktasi"
               and r.status in ("kayit", "analiz_edildi", "toplama_bekliyor")]
    if battery:
        out.append({"level": "yuksek", "title": f"{len(battery)} batarya teslim bekliyor",
                    "text": "Kısa devreye karşı uçları bantlanarak ayrı saklanmalı."})
    no_weight = [r for r in recs if r.weight_kg is None and r.item_type != "materyal"]
    if no_weight:
        out.append({"level": "bilgi", "title": f"{len(no_weight)} kayıtta ağırlık bilinmiyor",
                    "text": "Tartım, tahminin güvenilirliğini artırır."})
    unconfirmed = [r for r in recs if r.category_method == "yapay_zeka"]
    if unconfirmed:
        out.append({"level": "bilgi", "title": f"{len(unconfirmed)} kategori onay bekliyor",
                    "text": "Yapay zekânın önerdiği kategoriyi Kayıtlar sayfasından onaylayın."})
    no_data = sorted({r.category.name_tr for r in recs if r.category and not r.category.profiles
                      and r.item_type != "materyal"})
    if no_data:
        out.append({"level": "bilgi", "title": "Bileşim verisi olmayan kategoriler",
                    "text": ", ".join(no_data) + " için tahmin yapılamıyor; ölçüm girebilirsiniz."})
    return out
