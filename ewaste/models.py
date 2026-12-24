"""Veritabanı tabloları.

Temel ilke: TAHMİN ile GERÇEK ÖLÇÜM asla karışmaz.
- RecordMaterial.value_type: "tahmin" veya "olcum"
- WasteRecord.weight_is_measured: ağırlık tartıldı mı, yoksa yaklaşık mı girildi?
- Her bileşim ve fiyat verisi bir kaynağa (Source) bağlıdır.
"""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ewaste.db import Base


def _now() -> datetime:
    return datetime.now()


class Source(Base):
    """Veri kaynağı (makale, rapor, ölçüm, manuel giriş)."""

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    short_name: Mapped[str] = mapped_column(String(120))
    citation: Mapped[str] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(300))
    source_type: Mapped[str] = mapped_column(String(40))
    note: Mapped[str | None] = mapped_column(Text)


class Material(Base):
    """Materyal veritabanı (bakır, altın, lityum ...)."""

    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name_tr: Mapped[str] = mapped_column(String(80))
    symbol: Mapped[str | None] = mapped_column(String(10))
    aliases: Mapped[str] = mapped_column(Text, default="")  # noktalı virgülle ayrılmış
    unit: Mapped[str] = mapped_column(String(10), default="g")  # sistemde saklama birimi
    is_hazardous: Mapped[bool] = mapped_column(Boolean, default=False)
    is_critical_raw_material: Mapped[bool] = mapped_column(Boolean, default=False)
    used_in: Mapped[str | None] = mapped_column(Text)
    recovery_method: Mapped[str | None] = mapped_column(Text)
    environmental_note: Mapped[str | None] = mapped_column(Text)
    # Geri kazanım oranı (0-1). Kaynaklı bir değer girilene kadar BOŞ kalır.
    recovery_rate: Mapped[float | None] = mapped_column(Float)
    recovery_rate_source_id: Mapped[int | None] = mapped_column(ForeignKey("sources.id"))
    recovery_rate_note: Mapped[str | None] = mapped_column(Text)

    prices: Mapped[list["MaterialPrice"]] = relationship(back_populates="material")
    recovery_rate_source: Mapped[Source | None] = relationship()

    def alias_list(self) -> list[str]:
        return [a.strip() for a in (self.aliases or "").split(";") if a.strip()]


class MaterialPrice(Base):
    """Fiyat geçmişi. Yeni fiyat eskisinin üzerine yazılmaz, yeni satır eklenir."""

    __tablename__ = "material_prices"

    id: Mapped[int] = mapped_column(primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"))
    price_per_kg: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(5))
    price_date: Mapped[date] = mapped_column(Date)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("sources.id"))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    material: Mapped[Material] = relationship(back_populates="prices")
    source: Mapped[Source | None] = relationship()


class Category(Base):
    """Atık kategorisi (cep telefonu, batarya ...)."""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name_tr: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(Text)
    typical_weight_kg: Mapped[float | None] = mapped_column(Float)
    weight_source_id: Mapped[int | None] = mapped_column(ForeignKey("sources.id"))
    contains_battery_risk: Mapped[bool] = mapped_column(Boolean, default=False)
    kind: Mapped[str] = mapped_column(String(10), default="cihaz")  # "cihaz" veya "parca"
    # Toplama noktasının kabul edeceği ağırlık aralığı (İŞLETME KURALI, bilimsel veri değil)
    min_weight_kg: Mapped[float | None] = mapped_column(Float)
    max_weight_kg: Mapped[float | None] = mapped_column(Float)
    review_weight_kg: Mapped[float | None] = mapped_column(Float)  # bunun üstü operatör incelemesine gider
    max_payout_tl: Mapped[float | None] = mapped_column(Float)  # tek teslimde ödenebilecek en yüksek tutar

    weight_source: Mapped[Source | None] = relationship()
    profiles: Mapped[list["CompositionProfile"]] = relationship(back_populates="category")


class CompositionProfile(Base):
    """Bir kategorideki cihazın 1 kg'ında bulunan materyal miktarı (g/kg), kaynağıyla birlikte."""

    __tablename__ = "composition_profiles"
    __table_args__ = (UniqueConstraint("category_id", "material_id", "source_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"))
    typical_g_per_kg: Mapped[float] = mapped_column(Float)
    min_g_per_kg: Mapped[float | None] = mapped_column(Float)
    max_g_per_kg: Mapped[float | None] = mapped_column(Float)
    data_type: Mapped[str] = mapped_column(String(40))  # olcum_literatur / derleme_literatur / manuel
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    note: Mapped[str | None] = mapped_column(Text)

    category: Mapped[Category] = relationship(back_populates="profiles")
    material: Mapped[Material] = relationship()
    source: Mapped[Source] = relationship()


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(10), default="user")  # "user" veya "admin"
    theme: Mapped[str] = mapped_column(String(10), default="acik")  # "acik" veya "koyu"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


RECORD_STATUSES = {
    "kayit": "Kaydedildi",
    "analiz_edildi": "Analiz edildi",
    "toplama_bekliyor": "Toplama bekliyor",
    "geri_donusume_gonderildi": "Geri dönüşüme gönderildi",
    "islendi": "İşlendi",
}


class WasteRecord(Base):
    """Kullanıcının girdiği tek bir e-atık kaydı."""

    __tablename__ = "waste_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(200))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    # Kategori nasıl belirlendi? "kullanici", "yapay_zeka" (onaysız) veya "yapay_zeka_onayli"
    category_method: Mapped[str] = mapped_column(String(30), default="kullanici")
    category_confidence: Mapped[float | None] = mapped_column(Float)
    brand: Mapped[str | None] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(80))
    quantity: Mapped[int] = mapped_column(Integer, default=1)  # aynı üründen kaç adet
    weight_kg: Mapped[float | None] = mapped_column(Float)  # TOPLAM ağırlık (tüm adetler)
    weight_is_measured: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(40), default="kayit")
    notes: Mapped[str | None] = mapped_column(Text)
    # Ne girildi? "cihaz" (telefon...), "parca" (kablo, kart...) veya "materyal" (doğrudan bakır...)
    item_type: Mapped[str] = mapped_column(String(10), default="cihaz")
    # Nereden geldi? "manuel" (form) veya "toplama_noktasi" (makine simülasyonu)
    origin: Mapped[str] = mapped_column(String(20), default="manuel")
    # Kayıt simülasyondan / örnek veriden mi geldi? Analiz ve raporlarda ayrı tutulabilir.
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    category: Mapped[Category | None] = relationship()
    user: Mapped[User | None] = relationship()
    materials: Mapped[list["RecordMaterial"]] = relationship(
        back_populates="record", cascade="all, delete-orphan"
    )


class RecordMaterial(Base):
    """Bir kayıttaki materyal miktarı: TAHMİN veya ÖLÇÜM."""

    __tablename__ = "record_materials"

    id: Mapped[int] = mapped_column(primary_key=True)
    record_id: Mapped[int] = mapped_column(ForeignKey("waste_records.id", ondelete="CASCADE"))
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"))
    value_type: Mapped[str] = mapped_column(String(10))  # "tahmin" veya "olcum"
    quantity_g: Mapped[float] = mapped_column(Float)
    min_g: Mapped[float | None] = mapped_column(Float)
    max_g: Mapped[float | None] = mapped_column(Float)
    recoverable_g: Mapped[float | None] = mapped_column(Float)  # geri kazanım oranı tanımlıysa
    confidence: Mapped[float | None] = mapped_column(Float)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("sources.id"))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    record: Mapped[WasteRecord] = relationship(back_populates="materials")
    material: Mapped[Material] = relationship()
    source: Mapped[Source | None] = relationship()


class MaterialTransaction(Base):
    """Materyal giriş/çıkış hareketi.

    İkinci proje (doğal dil ile materyal girişi) BU TABLOYU kullanacak.
    Örn. "100 gram bakır girişi yap" -> material=bakır, quantity_g=100, channel="nlp".
    """

    __tablename__ = "material_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"))
    direction: Mapped[str] = mapped_column(String(10), default="giris")  # "giris" / "cikis"
    quantity_g: Mapped[float] = mapped_column(Float)  # her zaman grama çevrilmiş miktar
    original_quantity: Mapped[float] = mapped_column(Float)
    original_unit: Mapped[str] = mapped_column(String(20))
    value_type: Mapped[str] = mapped_column(String(10), default="olcum")  # "olcum" / "tahmin"
    channel: Mapped[str] = mapped_column(String(10), default="web")  # "web" / "api" / "nlp"
    raw_text: Mapped[str | None] = mapped_column(Text)  # NLP komutunun ham metni
    record_id: Mapped[int | None] = mapped_column(ForeignKey("waste_records.id", ondelete="SET NULL"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    note: Mapped[str | None] = mapped_column(Text)
    # Kayıt simülasyondan / örnek veriden mi geldi? Analiz ve raporlarda ayrı tutulabilir.
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    material: Mapped[Material] = relationship()


class TrainingSample(Base):
    """Yapay zekâ sınıflandırıcısının eğitim verisi.

    origin="seed": ekibin hazırladığı başlangıç verisi
    origin="kullanici_onayi": kullanıcının onayladığı/düzelttiği gerçek kayıt
    """

    __tablename__ = "training_samples"

    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(String(200))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    origin: Mapped[str] = mapped_column(String(30), default="seed")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    category: Mapped[Category] = relationship()


class Setting(Base):
    """Yöneticinin değiştirebildiği ayarlar (kâr payı, işlem maliyeti...)."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))


DEPOSIT_DECISIONS = {
    "kabul": "Kabul edildi",
    "guvenli_bolme": "Kabul edildi (güvenli bölme, ödemesiz)",
    "red": "Reddedildi, geri verildi",
    "inceleme": "İncelemede, operatör onayı bekliyor (henüz ödeme yok)",
}


class MachineDeposit(Base):
    """Akıllı toplama noktası SİMÜLASYONUNDA makineye atılan bir atık.

    Sensör değerleri simülasyondur (kullanıcı girer veya senaryo üreticisi üretir); gerçek ölçüm değildir.
    """

    __tablename__ = "machine_deposits"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    citizen_name: Mapped[str | None] = mapped_column(String(80))  # simülasyondaki uydurma ziyaretçi
    declared_category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    weight_g: Mapped[float] = mapped_column(Float)  # sanal terazi
    camera_label: Mapped[str] = mapped_column(String(40))  # sanal kamera: kategori kodu veya "elektronik_degil"
    camera_confidence: Mapped[float] = mapped_column(Float)
    metal_detected: Mapped[bool] = mapped_column(Boolean)  # sanal metal sensörü
    scenario: Mapped[str | None] = mapped_column(String(30))  # senaryo üreticisinin etiketi (varsa)
    decision: Mapped[str] = mapped_column(String(20))  # kabul / guvenli_bolme / red / inceleme
    reasons: Mapped[str] = mapped_column(Text, default="")  # satır satır gerekçeler
    value_low: Mapped[float | None] = mapped_column(Float)  # tahmini değerin alt sınırı (brüt)
    net_value: Mapped[float | None] = mapped_column(Float)  # geri kazanım ve maliyet sonrası
    payout: Mapped[float] = mapped_column(Float, default=0.0)  # kullanıcıya ödenen (sanal bakiye)
    operator_profit: Mapped[float] = mapped_column(Float, default=0.0)
    reject_code: Mapped[str | None] = mapped_column(String(20))  # ret nedeni kodu (kabul ise boş)
    machine_code: Mapped[str | None] = mapped_column(String(10))  # hangi makine (data/machines.csv)
    record_id: Mapped[int | None] = mapped_column(ForeignKey("waste_records.id", ondelete="SET NULL"))
    # İnceleme: karar operatöre kaldıysa önerilen tutarlar burada bekler; onaylanınca payout'a geçer
    review_code: Mapped[str | None] = mapped_column(String(60))
    proposed_payout: Mapped[float | None] = mapped_column(Float)
    proposed_profit: Mapped[float | None] = mapped_column(Float)
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    review_note: Mapped[str | None] = mapped_column(Text)
    shipment_id: Mapped[int | None] = mapped_column(ForeignKey("shipments.id", ondelete="SET NULL"))
    # Makine gerçek olmadığı için bütün makine işlemleri simülasyondur; alan ileride gerçek makine için ayrılmıştır
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    declared_category: Mapped[Category] = relationship()
    user: Mapped[User | None] = relationship(foreign_keys=[user_id])
    reviewed_by: Mapped[User | None] = relationship(foreign_keys=[reviewed_by_id])


SHIPMENT_STATUSES = {
    "onerildi": "Önerildi, yönetici onayı bekliyor",
    "reddedildi": "Yönetici reddetti",
    "yolda": "Onaylandı, fabrikaya gidiyor",
    "tartim_farki": "Fabrikada tartım farkı var, yönetici onayı bekliyor",
    "isleniyor": "Fabrikada işleniyor",
    "tamamlandi": "İşlendi, rapor hazır",
}


class Shipment(Base):
    """Bir makine bölmesinden fabrikaya giden sevkiyat (SİMÜLASYON). Yönetici onayı olmadan yola çıkmaz."""

    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(primary_key=True)
    machine_code: Mapped[str] = mapped_column(String(10))
    bin_key: Mapped[str] = mapped_column(String(10))  # "degerli" / "pil"
    status: Mapped[str] = mapped_column(String(20), default="onerildi")
    proposed_by: Mapped[str] = mapped_column(String(30), default="planlama_ajani")
    reason: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[float | None] = mapped_column(Float)
    item_count: Mapped[int] = mapped_column(Integer, default=0)
    sent_kg: Mapped[float] = mapped_column(Float, default=0.0)
    received_kg: Mapped[float | None] = mapped_column(Float)
    step: Mapped[int] = mapped_column(Integer, default=0)  # fabrikada tamamlanan adım sayısı
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    decided_by_name: Mapped[str | None] = mapped_column(String(60))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    note: Mapped[str | None] = mapped_column(Text)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    outputs: Mapped[list["ShipmentOutput"]] = relationship(back_populates="shipment", cascade="all, delete-orphan")


class ShipmentOutput(Base):
    """Fabrikada bir sevkiyattan geri kazanılan materyal ve adım adım fire (TAHMİN)."""

    __tablename__ = "shipment_outputs"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipments.id", ondelete="CASCADE"))
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"))
    route: Mapped[str] = mapped_column(String(10))
    input_g: Mapped[float] = mapped_column(Float)
    pre_loss_g: Mapped[float] = mapped_column(Float)
    end_loss_g: Mapped[float] = mapped_column(Float)
    recovered_g: Mapped[float] = mapped_column(Float)
    rate_source: Mapped[str] = mapped_column(String(60))
    is_assumption: Mapped[bool] = mapped_column(Boolean, default=False)

    shipment: Mapped[Shipment] = relationship(back_populates="outputs")
    material: Mapped[Material] = relationship()


class AgentRun(Base):
    """Ajanların yaptığı her çalışmanın günlüğü: hangi araçları çağırdı, ne önerdi?"""

    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    agent: Mapped[str] = mapped_column(String(30))
    target: Mapped[str | None] = mapped_column(String(60))
    brain: Mapped[str] = mapped_column(String(20))  # "kural" / "gemini"
    steps: Mapped[str] = mapped_column(Text, default="[]")  # JSON
    output: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
