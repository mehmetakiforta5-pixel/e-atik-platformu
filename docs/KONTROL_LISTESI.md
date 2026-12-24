# Kontrol listesi: istenen, yapılan, nasıl denenir?

Durum: ✅ tamam · 🟡 kısmen, ayrıntısı satırda

| İstenen | Durum | Nerede? | Nasıl denenir? |
|---|---|---|---|
| Final raporu, kapsam gerekçesiyle | ✅ | `docs/FINAL_RAPORU.docx` | Bölüm 2 |
| Kaynaklı tipik ağırlık ve dar aralık | ✅ | `data/categories.csv`, `docs/VERI_KAYNAKLARI.md` | `pytest -k limits_and_source` |
| Tek teslimde ödeme üst sınırı | ✅ | `ewaste/services/machine.py` | `pytest -k random_inputs` |
| Kamera emin değilse "incelemede", operatör onayı | ✅ | `machine.review`, Onay merkezi | `pytest -k review` |
| Kart ve kablo 3–15 kat, kamera emin değilken taş + metal | ✅ | `tests/test_v06_kurallar.py` | `pytest -k "3_to_15 or stone"` |
| Toplu testin öncesi ve sonrası | ✅ | `docs/MAKINE_DEGERLENDIRME.md` | `python scripts/evaluate_machine.py` |
| Kaynaklı geri kazanım oranı, alış fiyatı | ✅ | `data/recovery_rates.csv`, `data/prices.csv` | `pytest -k "recovery_rates or buying"` |
| Simüle verinin işaretlenmesi ve ayrılması | ✅ | `is_simulated`, Analiz ve Raporlar | `pytest -k simulated` |
| Excel ve PDF uyarısı | ✅ | `ewaste/services/export.py` | `pytest -k reports_warn` |
| Senaryo varsayımlarının yazılması | ✅ | `docs/VERI_KAYNAKLARI.md` son bölüm | — |
| Elle yazılmış ek senaryolar | 🟡 | `data/degerlendirme/` (40 + 35 senaryo) | `python scripts/evaluate_machine.py`. Yapay zekâ yazdı, bağımsız kişi değil |
| RAG belge havuzu, kaynaklı cevap, 20 soru | ✅ | `bilgi/`, `ewaste/ai/rag.py` | `python scripts/evaluate_agents.py` |
| Öneri üreten, yönetici onaylı ajan | ✅ | `ewaste/ai/agents.py`, Onay merkezi | `pytest -k "plan or agent"` |
| 20 karar açıklaması, sayı uyumu | ✅ | `docs/RAG_AJAN_DEGERLENDIRME.md` | `python scripts/evaluate_agents.py` |
| Kilitli, tekrarsız test seti | 🟡 | `data/degerlendirme/ara_test_seti.csv` | `python scripts/evaluate_testset.py`. Tekrarsız ve kilitli; adları yapay zekâ yazdı, gerçek kullanıcı değil |
| Sayıların güncel kodla üretilmesi | ✅ | README'deki komut tablosu | Komutları çalıştırın |
| README: telefon yok, clone adresi doğru | ✅ | `README.md` | `pytest -k readme` |
| API yazma varsayılan kapalı | ✅ | `api/main.py` | `pytest -k writes_are_closed` |
| Gemini'ye giden verinin belirtilmesi | ✅ | README, ana ekran | `pytest -k never_receives` |
| Tek proje adı | 🟡 | README ve rapor aynı | Öneri raporundaki adla fark final raporunda açıklandı |
| Yapay zekâ beyanı ve görev dağılımı | ✅ | `docs/FINAL_RAPORU.docx` | Bölüm 7 ve 8 |
| Fabrika kabulü, işleme, fire raporu | ✅ | `ewaste/services/factory.py`, Sevkiyat ve fabrika | `pytest -k mass_balance` |
| Görüntüden atık tanıma | Kapsam dışı | Final raporu, bölüm 2 | — |
