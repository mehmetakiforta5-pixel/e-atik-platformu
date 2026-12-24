"""Geri kazanım oranları: her oran bir ROTA ve bir KAYNAK ile tanımlıdır (data/recovery_rates.csv).

Aynı metalin geri kazanım oranı, atığın hangi yoldan geçtiğine göre değişir:
    cihaz : bütün cihaz parçalanır, manyetik ve girdap akımıyla ayrılır, sonra izabeye gider
    kart  : sökülmüş devre kartı parçalanmadan doğrudan izabeye gider
    kablo : kablo soyma / granül ayırma + izabe
    pil   : ayrı toplanan Li-iyon pil
Toplam oran = ön işleme oranı × son işlem oranı.

ÖNCELİK: 1) yöneticinin girdiği kaynaklı oran  2) rota tablosu  3) varsayılan ayar ("varsayım").
"""

import csv
from dataclasses import dataclass
from functools import lru_cache

from sqlalchemy.orm import Session

from ewaste import config
from ewaste.services import settings as cfg

ROUTES = {"cihaz": "Bütün cihaz: parçalama ve ayırma", "kart": "Devre kartı: doğrudan izabe",
          "kablo": "Kablo: soyma ve granül ayırma", "pil": "Li-iyon pil: ayrı işleme"}
_ROUTE_OF = {"telefon_devre_karti": "kart", "bilgisayar_anakarti": "kart", "elektronik_devre_karti": "kart",
             "kablo": "kablo", "batarya_li_ion": "pil"}
ASSUMPTION = "VARSAYIM"


@dataclass(frozen=True)
class Rate:
    pre: float  # ön işlemeden sonra doğru fraksiyona ulaşan pay
    end: float  # izabe / rafinasyonda geri kazanılan pay
    source: str  # gösterilecek kaynak kodu(ları)
    is_assumption: bool  # oranın herhangi bir parçası proje varsayımı mı?

    @property
    def total(self) -> float:
        return self.pre * self.end


def route_of(category_code: str | None) -> str:
    return _ROUTE_OF.get(category_code or "", "cihaz")


@lru_cache(maxsize=4)
def _table(path: str) -> dict[tuple[str, str], Rate]:
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            pre, end = float(r["pre_rate"]), float(r["end_rate"])
            if not (0 <= pre <= 1 and 0 <= end <= 1):
                raise ValueError(f"Geçersiz geri kazanım oranı: {r}")
            codes = sorted({r["pre_source"], r["end_source"]})
            out[(r["route"], r["material_code"])] = Rate(pre, end, " + ".join(codes), ASSUMPTION in codes)
    return out


def table() -> dict[tuple[str, str], Rate]:
    return _table(str(config.DATA_DIR / "recovery_rates.csv"))


def known_rate(material, category_code: str | None) -> Rate | None:
    """Tanımlı oran (yönetici veya tablo); yoksa None."""
    if material.recovery_rate is not None:
        return Rate(1.0, material.recovery_rate, "Yönetici girişi", False)
    return table().get((route_of(category_code), material.code))


def rate_for(session: Session, material, category_code: str | None) -> Rate:
    """Her zaman bir oran döndürür; tabloda yoksa varsayılan ayarı VARSAYIM olarak kullanır."""
    return known_rate(material, category_code) or Rate(
        1.0, cfg.get(session, "varsayilan_geri_kazanim"), "varsayılan ayar", True)
