"""Veritabanını kurar, kaynaklı başlangıç verilerini yükler ve yapay zekâ modelini eğitir.

Kullanım (proje klasöründe):
    python scripts/init_db.py
    python scripts/init_db.py --admin admin_adi      # yönetici hesabı da oluşturur (şifreyi sorar)
"""

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ewaste.ai import classifier  # noqa: E402
from ewaste.db import get_session, init_db  # noqa: E402
from ewaste.seed import seed_all  # noqa: E402
from ewaste.services import ServiceError, auth  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Veritabanını kur ve başlangıç verilerini yükle")
    parser.add_argument("--admin", help="Oluşturulacak yönetici kullanıcı adı")
    args = parser.parse_args()

    init_db()
    with get_session() as s:
        counts = seed_all(s)
    print("Başlangıç verileri yüklendi:", counts)

    with get_session() as s:
        res = classifier.train(s)
    print(f"Sınıflandırıcı eğitildi: {res.n_samples} örnek, {res.n_classes} kategori -> {res.path}")

    if args.admin:
        password = getpass.getpass("Yönetici şifresi (en az 8 karakter): ")
        try:
            with get_session() as s:
                auth.create_user(s, args.admin, password, role="admin")
            print(f"Yönetici '{args.admin}' oluşturuldu.")
        except ServiceError as e:
            print("Hata:", e)
            sys.exit(1)
    print("Hazır. Arayüz için: streamlit run app/streamlit_app.py")


if __name__ == "__main__":
    main()
