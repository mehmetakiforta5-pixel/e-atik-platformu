"""Toplama noktası istatistikleri: kâr-zarar, hile, çevresel etki, tahmin, yoğunluk, canlı akış.

Tüm değerler SİMÜLASYON verisinden hesaplanır ve tahminidir.
"""

import csv
from datetime import date, datetime, time, timedelta

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from ewaste import config
from ewaste.models import Material, MachineDeposit, RecordMaterial
from ewaste.services import machine as msvc

WEEKDAYS_TR = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
DECISION_TR = {"kabul": "Kabul", "guvenli_bolme": "Güvenli bölme", "red": "Red", "inceleme": "İnceleme"}


def _f(x: float) -> str:
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def deposits_df(session: Session, since: datetime | None = None, machine: str | None = None) -> pd.DataFrame:
    q = select(MachineDeposit)
    if since is not None:
        q = q.where(MachineDeposit.created_at >= since)
    if machine:
        q = q.where(MachineDeposit.machine_code == machine)
    rows = [{
        "id": d.id, "zaman": d.created_at, "kisi": d.citizen_name or (d.user.username if d.user else "—"),
        "otomatik": d.user_id is None and d.citizen_name is not None,
        "tur_kodu": d.declared_category.code, "tur": d.declared_category.name_tr, "agirlik_g": d.weight_g,
        "senaryo": d.scenario, "karar": d.decision, "ret_kodu": d.reject_code or (None if d.decision != "red" else "diger"),
        "brut_deger": d.value_low or 0.0, "net_deger": d.net_value or 0.0, "odeme": d.payout or 0.0,
        "kar": d.operator_profit or 0.0, "record_id": d.record_id, "makine": d.machine_code,
    } for d in session.scalars(q)]
    df = pd.DataFrame(rows, columns=["id", "zaman", "kisi", "otomatik", "tur_kodu", "tur", "agirlik_g", "senaryo",
                                     "karar", "ret_kodu", "brut_deger", "net_deger", "odeme", "kar", "record_id", "makine"])
    if not df.empty:
        df["zaman"] = pd.to_datetime(df["zaman"])
        df["gun"] = df["zaman"].dt.date
    else:
        df["gun"] = []
    return df


# ------------------------------------------------------------------ kâr-zarar
def profit_summary(session: Session, today: date | None = None, machine: str | None = None) -> dict:
    """Bugün / son 7 gün / son 30 gün için işletme hesabı."""
    today = today or date.today()
    df = deposits_df(session, datetime.combine(today - timedelta(days=29), time()), machine)
    out = {}
    for key, days in (("bugun", 1), ("hafta", 7), ("ay", 30)):
        start = today - timedelta(days=days - 1)
        sub = df[df["gun"] >= start] if not df.empty else df
        acc = sub[sub["karar"] == "kabul"] if not sub.empty else sub
        out[key] = {
            "islem": int(len(sub)), "kabul": int(len(acc)),
            "brut_deger": float(acc["brut_deger"].sum()) if not acc.empty else 0.0,
            "net_deger": float(acc["net_deger"].sum()) if not acc.empty else 0.0,
            "odeme": float(acc["odeme"].sum()) if not acc.empty else 0.0,
            "kar": float(acc["kar"].sum()) if not acc.empty else 0.0,
            "kg": float(acc["agirlik_g"].sum() / 1000) if not acc.empty else 0.0,
        }
    return out


def daily_series(session: Session, days: int = 30, today: date | None = None, machine: str | None = None) -> pd.DataFrame:
    """Günlük: ziyaret, kabul, red, ödeme, kâr, kabul edilen kg (boş günler 0)."""
    today = today or date.today()
    start = today - timedelta(days=days - 1)
    df = deposits_df(session, datetime.combine(start, time()), machine)
    if not df.empty:  # veri, istenen dönemden sonra başladıysa boş günleri gösterme
        start = max(start, df["gun"].min())
    idx = pd.date_range(start, today, freq="D").date
    out = pd.DataFrame({"gun": idx})
    if df.empty:
        for c in ("islem", "kabul", "red", "inceleme", "odeme", "kar", "kg"):
            out[c] = 0.0
        return out
    ok = df["karar"].isin(["kabul", "guvenli_bolme"])
    df = df.assign(_kabul=ok.astype(int), _red=(df["karar"] == "red").astype(int),
                   _inceleme=(df["karar"] == "inceleme").astype(int))
    df["_kg"] = df["agirlik_g"].where(ok, 0.0) / 1000
    g = df.groupby("gun")
    agg = pd.DataFrame({"islem": g.size(), "kabul": g["_kabul"].sum(), "red": g["_red"].sum(), "inceleme": g["_inceleme"].sum(),
                        "odeme": g["odeme"].sum(), "kar": g["kar"].sum(), "kg": g["_kg"].sum()})
    return out.merge(agg, left_on="gun", right_index=True, how="left").fillna(0)


# ------------------------------------------------------------------ hile ve güvenlik
def fraud_stats(session: Session, days: int = 30, today: date | None = None, machine: str | None = None) -> dict:
    today = today or date.today()
    df = deposits_df(session, datetime.combine(today - timedelta(days=days - 1), time()), machine)
    if df.empty:
        return {"islem": 0, "red": 0, "red_orani": 0.0, "suphe": 0, "suphe_orani": 0.0, "onlenen_odeme": 0.0,
                "nedenler": pd.DataFrame(columns=["neden", "adet", "tur"])}
    red = df[df["karar"] == "red"]
    fraud = red[red["ret_kodu"].isin(msvc.FRAUD_CODES)]
    # Önlenen ödeme: hileli atık kabul edilseydi, o türün ortalama ödemesi kadar para çıkacaktı (yaklaşık)
    acc = df[df["karar"] == "kabul"]
    avg_by_type = acc.groupby("tur_kodu")["odeme"].mean() if not acc.empty else pd.Series(dtype=float)
    overall = float(acc["odeme"].mean()) if not acc.empty else 0.0
    prevented = float(sum(avg_by_type.get(t, overall) for t in fraud["tur_kodu"]))
    reasons = (red.groupby("ret_kodu").size().rename("adet").reset_index()
               .assign(neden=lambda x: x["ret_kodu"].map(lambda c: msvc.REJECT_LABELS.get(c, "Diğer")),
                       tur=lambda x: x["ret_kodu"].map(lambda c: "Hile şüphesi" if c in msvc.FRAUD_CODES
                                                       else "Değersiz / veri yok"))
               .sort_values("adet", ascending=False)[["neden", "adet", "tur"]])
    return {"islem": int(len(df)), "red": int(len(red)), "red_orani": len(red) / len(df),
            "suphe": int(len(fraud)), "suphe_orani": len(fraud) / len(df), "onlenen_odeme": prevented,
            "nedenler": reasons}


# ------------------------------------------------------------------ çevresel etki
def _factors() -> dict[str, float]:
    path = config.DATA_DIR / "environment_factors.csv"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return {r["material_code"]: float(r["kg_co2e_per_kg"]) for r in csv.DictReader(f)}


def environment(session: Session, days: int = 30, today: date | None = None, machine: str | None = None) -> dict:
    """Kabul edilen atıklardaki geri kazanılabilir metal miktarı ve kaçınılan birincil üretim emisyonu (yaklaşık)."""
    today = today or date.today()
    since = datetime.combine(today - timedelta(days=days - 1), time())
    dq = select(MachineDeposit).where(MachineDeposit.created_at >= since, MachineDeposit.decision == "kabul",
                                      MachineDeposit.record_id.is_not(None))
    if machine:
        dq = dq.where(MachineDeposit.machine_code == machine)
    rec_ids = [d.record_id for d in session.scalars(dq)]
    factors = _factors()
    by_mat: dict[str, dict] = {}
    if rec_ids:
        q = (select(RecordMaterial, Material).join(Material, Material.id == RecordMaterial.material_id)
             .where(RecordMaterial.record_id.in_(rec_ids), RecordMaterial.value_type == "tahmin"))
        for rm, mat in session.execute(q):
            g = rm.recoverable_g if rm.recoverable_g is not None else rm.quantity_g
            row = by_mat.setdefault(mat.code, {"materyal": mat.name_tr, "gram": 0.0, "katsayi": factors.get(mat.code)})
            row["gram"] += g or 0.0
    rows = []
    for code, r in by_mat.items():
        co2 = r["gram"] / 1000 * r["katsayi"] if r["katsayi"] is not None else None
        rows.append({**r, "co2_kg": co2})
    df = pd.DataFrame(rows, columns=["materyal", "gram", "katsayi", "co2_kg"]).sort_values("gram", ascending=False)
    total = float(df["co2_kg"].dropna().sum()) if not df.empty else 0.0
    return {"tablo": df, "co2_kg": total, "agac_esdegeri": total / 21.0,  # bir ağaç yılda ~21 kg CO2 (yaklaşık)
            "araba_km": total / 0.12}  # binek araç ~0,12 kg CO2/km (yaklaşık)


# ------------------------------------------------------------------ tahmin
def forecast(session: Session, days_ahead: int = 7, history: int = 28, today: date | None = None,
             machine: str | None = None) -> dict:
    """Gelecek günler için basit istatistiksel tahmin.

    Yöntem: son 14 günün ortalaması (seviye) × haftanın gününe göre katsayı (son 4 haftadan).
    Belirsizlik bandı: günlük değerlerin standart sapması. Bugün yarım olduğundan hesaba katılmaz.
    """
    today = today or date.today()
    hist = daily_series(session, history + 1, today, machine)
    hist = hist[hist["gun"] < today].copy()
    future_days = [today + timedelta(days=i) for i in range(days_ahead)]
    if hist.empty or hist["islem"].sum() == 0:
        return {"gecmis": hist, "tahmin": pd.DataFrame(), "hafta_islem": 0.0, "hafta_kg": 0.0, "hafta_odeme": 0.0}
    hist["hg"] = pd.to_datetime(hist["gun"]).dt.weekday
    out = []
    for col in ("islem", "kg", "odeme"):
        level = hist[col].tail(14).mean()
        overall = hist[col].mean() or 1.0
        wf = (hist.groupby("hg")[col].mean() / overall).to_dict()
        sd = hist[col].tail(14).std() if len(hist) > 2 else 0.0
        for d in future_days:
            val = level * wf.get(d.weekday(), 1.0)
            out.append({"gun": d, "olcu": col, "tahmin": max(val, 0.0),
                        "alt": max(val - sd, 0.0), "ust": val + sd})
    fc = pd.DataFrame(out)
    tot = fc.groupby("olcu")["tahmin"].sum()
    return {"gecmis": hist.drop(columns="hg"), "tahmin": fc, "hafta_islem": float(tot.get("islem", 0)),
            "hafta_kg": float(tot.get("kg", 0)), "hafta_odeme": float(tot.get("odeme", 0))}


# ------------------------------------------------------------------ yoğunluk
def heatmap(session: Session, days: int = 28, today: date | None = None, machine: str | None = None) -> pd.DataFrame:
    """Haftanın günü × saat: ortalama ziyaret (o gün sayısına bölünmüş)."""
    today = today or date.today()
    df = deposits_df(session, datetime.combine(today - timedelta(days=days - 1), time()), machine)
    hours = list(range(0, 24))
    table = pd.DataFrame(0.0, index=WEEKDAYS_TR, columns=hours)
    if df.empty:
        return table
    df["hg"] = df["zaman"].dt.weekday
    df["saat"] = df["zaman"].dt.hour
    n_days = pd.Series(pd.date_range(today - timedelta(days=days - 1), today).weekday).value_counts()
    counts = df.groupby(["hg", "saat"]).size()
    for (wd, h), c in counts.items():
        table.loc[WEEKDAYS_TR[wd], h] = c / max(int(n_days.get(wd, 1)), 1)
    return table


# ------------------------------------------------------------------ canlı akış
def feed(session: Session, limit: int = 8, machine: str | None = None) -> list[dict]:
    q = select(MachineDeposit).order_by(MachineDeposit.created_at.desc(), MachineDeposit.id.desc()).limit(limit)
    if machine:
        q = q.where(MachineDeposit.machine_code == machine)
    out = []
    for d in session.scalars(q):
        who = d.citizen_name or (d.user.username if d.user else "Bir kullanıcı")
        parts = who.split()
        short = f"{parts[0]} {parts[-1][0]}." if len(parts) > 1 else who
        w = d.weight_g
        wtxt = f"{_f(w / 1000)} kg" if w >= 1000 else f"{w:.0f} g"
        item = d.declared_category.name_tr.lower()
        if d.decision == "kabul":
            text, kind = f"{short} {wtxt} {item} bıraktı, {_f(d.payout)} {config.CURRENCY} aldı", "ok"
        elif d.decision == "guvenli_bolme":
            text, kind = f"{short} {item} bıraktı, güvenli bölmeye alındı (ödemesiz)", "pil"
        elif d.decision == "inceleme":
            text, kind = f"{short} {wtxt} {item} bıraktı, operatör incelemesine alındı (henüz ödeme yok)", "inceleme"
        else:
            reason = msvc.REJECT_LABELS.get(d.reject_code, "reddedildi").lower()
            text, kind = f"{short} {item} beyan etti, reddedildi: {reason}", "red"
        out.append({"zaman": d.created_at, "metin": text, "tur": kind, "id": d.id, "makine": d.machine_code})
    return out
