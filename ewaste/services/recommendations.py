"""Karar destek: kayda özel, kural tabanlı öneriler.

Her öneri bir gerekçe ile birlikte verilir; kullanıcı neden bu öneriyi aldığını görür.
(Kurallar şeffaf tutulmuştur; ileride LLM ile açıklama metni zenginleştirilebilir.)
"""

from dataclasses import dataclass

from ewaste.models import WasteRecord

PRECIOUS = {"gold", "silver", "palladium", "platinum"}


@dataclass
class Recommendation:
    priority: str  # "yuksek" / "orta" / "bilgi"
    title: str
    reason: str


def recommend(record: WasteRecord) -> list[Recommendation]:
    recs: list[Recommendation] = []
    cat = record.category
    mats = {rm.material.code: rm for rm in record.materials}

    if record.item_type == "materyal":
        rm = record.materials[0] if record.materials else None
        if rm and rm.material.is_hazardous:
            recs.append(Recommendation("yuksek", "Tehlikeli materyal: lisanslı tesise gönderin",
                                       f"{rm.material.name_tr} tehlikeli olarak işaretli; ayrı ve etiketli saklanmalıdır."))
        if rm and rm.value_type != "olcum":
            recs.append(Recommendation("orta", "Miktarı tartarak doğrulayın",
                                       "Girilen miktar beyan olarak kaydedildi; tartım değeri kesinleştirir."))
        if rm and rm.material.recovery_method:
            recs.append(Recommendation("bilgi", "Geri kazanım yöntemi", rm.material.recovery_method))
        return recs

    if cat is None:
        recs.append(Recommendation("yuksek", "Kategori belirleyin",
                                   "Kategori olmadan bileşim tahmini ve değer hesabı yapılamaz."))
        return recs

    if cat.contains_battery_risk or cat.code == "batarya_li_ion":
        recs.append(Recommendation(
            "yuksek", "Bataryayı ayrı toplayın ve kısa devreye karşı koruyun",
            "Lityum-iyon bataryalar ezilme veya kısa devrede yangın riski taşır; diğer atıklarla "
            "birlikte parçalanmamalı, uçları bantlanarak ayrı kapta saklanmalıdır.",
        ))

    hazardous = [rm.material.name_tr for rm in record.materials if rm.material.is_hazardous]
    if hazardous:
        recs.append(Recommendation(
            "yuksek", "Tehlikeli madde içeriği: lisanslı tesise gönderin",
            "Tahmini/ölçülen içerikte tehlikeli olarak işaretli materyaller var: " + ", ".join(sorted(set(hazardous))),
        ))

    if PRECIOUS & set(mats):
        recs.append(Recommendation(
            "orta", "Devre kartlarını ayrı bir akış olarak değerlendirin",
            "Değerli metaller (altın, gümüş, paladyum) büyük ölçüde devre kartlarında bulunur; kartların "
            "cihazdan ayrılıp değerli metal rafinasyonu yapan tesislere gönderilmesi geri kazanımı artırır.",
        ))

    critical = sorted({rm.material.name_tr for rm in record.materials if rm.material.is_critical_raw_material})
    if critical:
        recs.append(Recommendation(
            "bilgi", "Kritik hammadde içeriyor",
            "AB kritik hammadde listesindeki materyaller: " + ", ".join(critical) + ".",
        ))

    if record.weight_kg is None:
        recs.append(Recommendation(
            "orta", "Cihazı tartın",
            "Ağırlık girilmediği için kategori ortalaması kullanılıyor (veya hiç hesap yapılamıyor). "
            "Tartılmış ağırlık tahminin güvenilirliğini artırır.",
        ))
    elif not record.weight_is_measured:
        recs.append(Recommendation(
            "bilgi", "Ağırlığı tartarak doğrulayın",
            "Girilen ağırlık 'tartılmadı' olarak işaretli.",
        ))

    if record.category_method == "yapay_zeka":
        recs.append(Recommendation(
            "orta", "Yapay zekânın önerdiği kategoriyi onaylayın",
            "Onaylanan kategoriler hem tahmin güvenini artırır hem de modelin yeniden eğitimi için veri olur.",
        ))

    if not record.materials:
        recs.append(Recommendation(
            "bilgi", "Analiz yapılmadı veya kaynaklı veri yok",
            "Bu kategori için kaynaklı bileşim profili yoksa ölçüm girerek kayda gerçek veri ekleyebilirsiniz.",
        ))

    if record.status in ("kayit", "analiz_edildi"):
        recs.append(Recommendation(
            "bilgi", "Lisanslı e-atık toplama noktasına teslim edin",
            "Kayıt henüz geri dönüşüme gönderilmedi. Teslim ettikten sonra durumu güncelleyin.",
        ))
    return recs
