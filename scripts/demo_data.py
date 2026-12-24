"""Gösterim için ÖRNEK veri üretir (son 5 aya yayılmış kayıtlar + toplama noktası işlemleri).

Kullanım:
    python scripts/demo_data.py                 # demo / demo12345 kullanıcısıyla
    python scripts/demo_data.py --user ad --password sifre

Üretilen kayıtlar "örnek veri" notu taşır; gerçek ölçüm değildir.
"""

import argparse
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from ewaste.db import get_session, init_db  # noqa: E402
from ewaste.models import MachineDeposit, User, WasteRecord  # noqa: E402
from ewaste.seed import seed_all  # noqa: E402
from ewaste.services import auth, estimation, machine, records  # noqa: E402

ITEMS = [  # (ad, kategori, ağırlık kg | None, tartıldı mı)
    ("Samsung Galaxy A52", "cep_telefonu", 0.189, True),
    ("iPhone 8", "cep_telefonu", 0.148, True),
    ("Nokia 3310", "cep_telefonu", None, False),
    ("Xiaomi Redmi Note 8", "cep_telefonu", 0.19, False),
    ("iPhone anakartı", "telefon_devre_karti", 0.012, True),
    ("ASUS B450 anakart", "bilgisayar_anakarti", 0.85, True),
    ("Laptop bataryası", "batarya_li_ion", 0.31, True),
    ("Telefon bataryası", "batarya_li_ion", 0.045, False),
    ("USB Type-C kablo", "kablo", 0.06, True),
    ("Uzatma kablosu", "kablo", 0.42, True),
    ("Laptop şarj adaptörü", "sarj_cihazi", 0.25, True),
    ("Lenovo ThinkPad T480", "dizustu_bilgisayar", None, False),
    ("Philips saç kurutma makinesi", "kucuk_ev_aleti", 0.55, True),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default="demo")
    ap.add_argument("--password", default="demo12345")
    args = ap.parse_args()

    init_db()
    with get_session() as s:
        seed_all(s)
        user = s.scalar(select(User).where(User.username == args.user))
        if user is None:
            user = auth.create_user(s, args.user, args.password, role="admin")
        uid = user.id
        if s.scalar(select(WasteRecord).where(WasteRecord.user_id == uid).limit(1)):
            print("Bu kullanıcının zaten kayıtları var; örnek veri eklenmedi.")
            return

    rng = random.Random(7)
    now = datetime.now()
    with get_session() as s:
        for i, (name, cat, w, measured) in enumerate(ITEMS):
            rec = records.create_record(s, name, cat, user_id=uid, weight_kg=w, weight_is_measured=measured,
                                        notes="Örnek veri")
            rec.item_type = records.get_category(s, cat).kind
            rec.is_simulated = True
            rec.created_at = now - timedelta(days=150 - i * 11)
            estimation.estimate_record(s, rec.id)
        for name, grams in [("bakır", 520), ("alüminyum", 310)]:
            rec = records.create_material_record(s, name, grams, "g", user_id=uid, notes="Örnek veri")
            rec.is_simulated = True
            rec.created_at = now - timedelta(days=rng.randint(5, 40))

        for j in range(14):  # toplama noktası işlemleri (sentetik senaryolar)
            sc = rng.choice(["durust", "durust", "durust", "kamera_emin_degil", "tas", "yanlis_beyan", "agirlik_hilesi"])
            res = machine.deposit(s, machine.generate(s, sc, rng=rng), uid)
            dep = s.get(MachineDeposit, res.deposit_id)
            dep.created_at = now - timedelta(days=60 - j * 4, hours=rng.randint(0, 8))
            if res.record_id:
                s.get(WasteRecord, res.record_id).created_at = dep.created_at
    print(f"Örnek veri eklendi. Giriş: {args.user} / {args.password}")


if __name__ == "__main__":
    main()
