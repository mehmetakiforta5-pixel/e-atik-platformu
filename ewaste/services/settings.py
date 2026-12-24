"""Yöneticinin değiştirebildiği sistem ayarları.

Bu değerler İŞLETME VARSAYIMLARIDIR (bilimsel ölçüm değil); arayüzde böyle gösterilir.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from ewaste.models import Setting
from ewaste.services import ServiceError


@dataclass(frozen=True)
class SettingDef:
    key: str
    label: str
    default: float
    min: float
    max: float
    help: str


DEFS = {d.key: d for d in [
    SettingDef("kar_payi", "İşletme kâr payı", 0.30, 0.0, 0.95,
               "Net değerin işletmeye kalan oranı. 0,30 = %30 işletmede kalır, %70 kullanıcıya ödenir."),
    SettingDef("islem_maliyeti_kg_tl", "İşleme + taşıma maliyeti (TL/kg)", 30.0, 0.0, 100000.0,
               "Atığın toplanması, taşınması ve işlenmesinin kilogram başına tahmini maliyeti (varsayım)."),
    SettingDef("varsayilan_geri_kazanim", "Varsayılan geri kazanım oranı", 0.25, 0.0, 1.0,
               "Yalnızca data/recovery_rates.csv içinde oranı bulunmayan materyal için kullanılır (varsayım)."),
    SettingDef("odeme_agirlik_payi", "Ödemede sayılan en yüksek ağırlık (× tipik ağırlık)", 1.25, 1.0, 3.0,
               "Atık tipik ağırlığından ağır gelse bile ödeme en fazla bu kata kadar hesaplanır; "
               "böylece ağırlık eklemek kazanç getirmez."),
    SettingDef("genel_odeme_siniri_tl", "Kategori sınırı yoksa tek teslim ödeme üst sınırı (TL)", 15.0, 0.0, 100000.0,
               "Kategorinin kendi üst sınırı (data/categories.csv) yoksa uygulanır."),
    SettingDef("gunluk_odeme_siniri_tl", "Kişi başı günlük ödeme sınırı (TL)", 750.0, 0.0, 1000000.0,
               "Bir kişinin son 24 saatteki ödemesi bunu aşacaksa atık operatör incelemesine alınır."),
    SettingDef("simule_yonetici", "Simülasyon yöneticisi (1 = açık, 0 = kapalı)", 1, 0, 1,
               "Açıksa bölme tamamen dolunca sevkiyatı ve dört günden eski incelemeleri uydurma bir yönetici karara bağlar; "
               "kapalıysa her şey gerçek yöneticiyi bekler ve dolu makine atık kabul etmez."),
    SettingDef("min_odeme_tl", "En düşük ödeme (TL)", 1.0, 0.0, 10000.0,
               "Ödenecek tutar bunun altındaysa atık 'değersiz' sayılır ve geri verilir."),
    SettingDef("saatlik_limit", "Kişi başı saatlik atık sınırı", 20, 1, 1000,
               "Bir kullanıcı bir saatte bundan fazla atık atarsa kötüye kullanım şüphesiyle reddedilir."),
    SettingDef("bekleme_dk", "Ziyaretçi bekleme süresi (dakika)", 2, 0, 1440,
               "Aynı ziyaretçi bu süre dolmadan tekrar atık atarsa kötüye kullanım şüphesiyle reddedilir."),
    SettingDef("ortalama_gunluk_ziyaretci", "Günlük ortalama ziyaretçi (simülasyon)", 20, 1, 500,
               "Otomatik simülasyonda bir günde gelen ortalama kişi sayısı. Her gün bu sayının çevresinde "
               "değişir (bazı günler yarısı, bazı günler iki katı); hafta sonları biraz daha kalabalıktır."),
    SettingDef("kapasite_degerli_kg", "Değerli atık bölmesi kapasitesi (kg)", 50, 1, 10000,
               "Her makinenin değerli atık bölmesi bu ağırlığa ulaşınca dolu sayılır; %80'i geçince boşaltma uyarısı verilir."),
    SettingDef("kapasite_pil_kg", "Pil bölmesi kapasitesi (kg)", 3, 0.5, 1000,
               "Güvenli pil bölmesinin kapasitesi."),
    SettingDef("kamera_esigi", "Kamera güven eşiği", 0.60, 0.0, 1.0,
               "Kamera bu güvenin üstünde farklı bir şey görürse beyan ile uyuşmazlık sayılır."),
]}


def ensure_defaults(session: Session) -> int:
    n = 0
    for d in DEFS.values():
        if session.get(Setting, d.key) is None:
            session.add(Setting(key=d.key, value=str(d.default)))
            n += 1
    session.flush()
    return n


def get(session: Session, key: str) -> float:
    if key not in DEFS:
        raise ServiceError(f"Bilinmeyen ayar: {key}")
    row = session.get(Setting, key)
    try:
        return float(row.value) if row else DEFS[key].default
    except ValueError:
        return DEFS[key].default


def set_value(session: Session, key: str, value: float) -> None:
    if key not in DEFS:
        raise ServiceError(f"Bilinmeyen ayar: {key}")
    d = DEFS[key]
    if value is None or not (d.min <= float(value) <= d.max):
        raise ServiceError(f"{d.label} {d.min} ile {d.max} arasında olmalıdır.")
    row = session.get(Setting, key) or Setting(key=key, value="")
    row.value = str(float(value))
    session.add(row)
    session.flush()


def all_values(session: Session) -> dict[str, float]:
    return {k: get(session, k) for k in DEFS}
