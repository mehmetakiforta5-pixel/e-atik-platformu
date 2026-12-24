"""Ana ekrandaki asistan (sohbet).

ÜÇ KATMAN
1. Veri soruları ("en değerli materyal hangisi?"): cevap DOĞRUDAN veritabanından hesaplanır.
2. Kural, mevzuat ve süreç soruları ("pil çöpe atılır mı?"): bilgi/ klasöründeki belgelerden KAYNAK
   GÖSTEREREK cevaplanır (ewaste/ai/rag.py). Belgede yoksa "bulamadım" der.
3. Gemini (isteğe bağlı): anahtar tanımlıysa VE kullanıcı ekranda açtıysa kullanılır.

SINIR: Asistan KAYIT YAPMAZ. "500 g bakır ekle" gibi komutlar ikinci projenin
(doğal dil ile materyal girişi) konusudur; asistan kullanıcıyı Ekle ekranına yönlendirir.
"""

import json
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from ewaste import config
from ewaste.ai import guard, llm, rag
from ewaste.models import MachineDeposit, Source, WasteRecord
from ewaste.services import machine, stats
from ewaste.services.materials import latest_price, normalize_text, resolve_material

gemini_key = llm.gemini_key


@dataclass
class Answer:
    text: str
    source: str  # "yerlesik" / "belge" / "belge+gemini" / "gemini" / "yardim"


HELP = (
    "Şunları sorabilirsin:\n"
    "- Kaç kayıt var? / Toplam ağırlık ne?\n"
    "- En çok hangi materyal var? / En değerli materyal hangisi?\n"
    "- Toplam değer ne kadar?\n"
    "- Bakır fiyatı ne? / Kobalt nerede kullanılır?\n"
    "- Bakiyem ne kadar? / Atığım neden reddedildi?\n"
    "- Dikkat etmem gereken bir şey var mı?\n"
    "- Pili çöpe atabilir miyim? / Mağaza eski cihazımı almak zorunda mı?\n"
    "- Ödeme nasıl hesaplanıyor? / İnceleme ne demek?\n"
    "- Veriler nereden geliyor?"
)


def _money(x: float) -> str:
    return f"{x:,.2f} {config.CURRENCY}".replace(",", "X").replace(".", ",").replace("X", ".")


def _grams(g: float) -> str:
    if g >= 1000:
        return f"{g / 1000:,.2f} kg".replace(",", "X").replace(".", ",").replace("X", ".")
    if g >= 1:
        return f"{g:,.1f} g".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{g * 1000:,.0f} mg".replace(",", "X").replace(".", ",").replace("X", ".")


def _has(q: str, *words: str) -> bool:
    return any(w in q for w in words)


_SUFFIXES = ("nin", "nun", "dan", "den", "tan", "ten", "yla", "yle", "lar", "ler", "in", "un", "da", "de",
             "ta", "te", "la", "le", "i", "u", "a", "e")


def _find_material(session: Session, text: str):
    """Metindeki materyal adını bulur ('altının', 'bakırdan' gibi ekli hâller dahil).

    2 harfli semboller (Cu, Au) yalnızca sembol gibi yazılmışsa sayılır; böylece 'al' (almak) gibi
    Türkçe kelimeler alüminyum sanılmaz.
    """
    for i, raw in enumerate(re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü]+", text)):
        # 2 harfli sembol büyük harfle başlamalı (Cu, Au). Cümle başındaki "Al" Türkçe fiil olabilir: sayılmaz.
        if len(raw) <= 2 and (not (raw[0].isupper() and raw[1:].islower()) or (i == 0 and raw == "Al")):
            continue
        base = normalize_text(raw)
        candidates = [base] + [base[: -len(s)] for s in _SUFFIXES if base.endswith(s) and len(base) - len(s) >= 3]
        for cand in candidates:
            mat = resolve_material(session, cand)
            if mat:
                return mat
    return None


def builtin_answer(session: Session, question: str, user_id: int | None, is_admin: bool) -> Answer | None:
    q = normalize_text(question)
    scope = None if is_admin else user_id
    who = "Sistemde" if is_admin else "Senin kayıtlarında"

    if not q:
        return Answer(HELP, "yardim")

    # Kayıt yapma isteği -> ikinci projenin işi
    if _has(q, "ekle", "girisi yap", "giris yap", "kaydet", "kayit yap") and re.search(r"\d", q):
        return Answer("Ben kayıt yapmıyorum; yalnızca soruları cevaplıyorum. Materyal veya atık eklemek için "
                      "ana ekrandaki **Ekle** kutucuğunu kullan. (Komutla kayıt, projenin ayrı bir parçası olarak "
                      "ileride eklenecek.)", "yerlesik")

    if _has(q, "merhaba", "selam", "naber") and len(q) < 25:
        return Answer("Merhaba! Ben platformun asistanıyım. " + HELP, "yardim")
    if _has(q, "yardim", "ne yapabilirsin", "neler sorabilirim", "ne sorabilirim"):
        return Answer(HELP, "yardim")

    if _has(q, "bakiye", "param", "kazandim", "ne kadar kazan"):
        if user_id is None:
            return Answer("Bakiye için giriş yapmış olman gerekir.", "yerlesik")
        st_ = machine.stats(session, user_id)
        return Answer(f"Toplama noktasından kazandığın sanal bakiye: **{_money(machine.balance(session, user_id))}**. "
                      f"Toplam {st_['islem']} atık attın; {st_['kabul']} kabul, {st_['red']} red.", "yerlesik")

    if _has(q, "reddedil", "neden red", "niye red", "kabul edilmedi", "geri verildi"):
        dq = select(MachineDeposit).where(MachineDeposit.decision == "red").order_by(MachineDeposit.created_at.desc())
        if scope is not None:
            dq = dq.where(MachineDeposit.user_id == scope)
        d = session.scalars(dq.limit(1)).first()
        if d is None:
            return Answer("Reddedilen bir atığın yok.", "yerlesik")
        return Answer(f"Son reddedilen atık: **{d.declared_category.name_tr}** ({d.created_at:%d.%m %H:%M}).\n"
                      f"Gerekçe: {d.reasons}", "yerlesik")

    if _has(q, "dikkat", "uyari", "sorun", "eksik"):
        al = stats.alerts(session, scope)
        if not al:
            return Answer("Şu an dikkat gerektiren bir durum görünmüyor.", "yerlesik")
        return Answer("Dikkat gerektirenler:\n" + "\n".join(f"- **{a['title']}**: {a['text']}" for a in al), "yerlesik")

    if _has(q, "kaynak", "nereden geliyor", "veriler nereden", "hangi makale"):
        srcs = list(session.scalars(select(Source).where(Source.code != "MANUEL").order_by(Source.code)))
        return Answer("Bileşim, ağırlık ve fiyat verileri şu kaynaklardan geliyor:\n"
                      + "\n".join(f"- {s.short_name}" for s in srcs)
                      + "\nAyrıntılar: Materyal veritabanı sayfası.", "yerlesik")

    mat = _find_material(session, question)
    if mat is not None:
        if _has(q, "fiyat", "kac para", "kac euro", "kilosu"):
            p = latest_price(session, mat)
            if p is None:
                return Answer(f"**{mat.name_tr}** için sistemde fiyat tanımlı değil. Yönetici Yönetim › Fiyatlar "
                              "bölümünden ekleyebilir.", "yerlesik")
            warn = f" Bu fiyat {p.price_date.year} yılına ait ve **eski**; güncellenmeli." if p.is_stale else ""
            unit = (f"**{_money(p.price_per_kg / 1000)}/gram**" if p.price_per_kg >= 100_000
                    else f"**{_money(p.price_per_kg)}/kg**")
            return Answer(f"**{mat.name_tr}** fiyatı: {unit} (tarih {p.price_date:%d.%m.%Y}, kaynak: {p.source}). "
                          f"Bu yaklaşık bir değerdir.{warn}", "yerlesik")
        totals = stats.material_totals(session, scope)
        row = totals[totals["materyal_kodu"] == mat.code]
        amount = f" {who} toplam **{_grams(float(row['toplam_g'].iloc[0]))}** {mat.name_tr.lower()} var." if not row.empty else ""
        parts = [f"**{mat.name_tr}**" + (f" ({mat.symbol})" if mat.symbol else "") + "."]
        if mat.used_in:
            parts.append(f"Kullanıldığı yerler: {mat.used_in}.")
        if mat.recovery_method:
            parts.append(f"Geri kazanım: {mat.recovery_method}.")
        if mat.is_hazardous:
            parts.append("Tehlikeli madde olarak işaretli.")
        if mat.is_critical_raw_material:
            parts.append("AB kritik hammadde listesinde.")
        return Answer(" ".join(parts) + amount, "yerlesik")

    s = stats.summary(session, scope)
    if _has(q, "kac kayit", "kayit sayisi", "kac atik", "kac tane"):
        return Answer(f"{who} **{s['kayit_sayisi']}** kayıt ({s['toplam_adet']} adet) var.", "yerlesik")
    if _has(q, "agirlik", "kac kilo", "kac kg"):
        return Answer(f"{who} toplam **{_grams(s['toplam_agirlik_kg'] * 1000)}** atık var; bunun "
                      f"{_grams(s['tartilmis_agirlik_kg'] * 1000)} kısmı tartılmış.", "yerlesik")

    totals = stats.material_totals(session, scope)
    if _has(q, "en degerli", "en cok para", "en pahali"):
        priced = totals.dropna(subset=["brut_deger"]).sort_values("brut_deger", ascending=False)
        if priced.empty:
            return Answer("Henüz değeri hesaplanmış materyal yok.", "yerlesik")
        top = priced.head(3)
        return Answer("Değerce en büyük materyaller (brüt, maliyetler düşülmeden):\n" + "\n".join(
            f"- {r.materyal}: {_money(r.brut_deger)} ({_grams(r.toplam_g)})" for r in top.itertuples()), "yerlesik")
    if _has(q, "en cok", "en fazla", "hangi materyal"):
        if totals.empty:
            return Answer("Henüz analiz edilmiş kayıt yok.", "yerlesik")
        top = totals.head(3)
        return Answer("Miktarca en çok bulunan materyaller:\n" + "\n".join(
            f"- {r.materyal}: {_grams(r.toplam_g)}" for r in top.itertuples()), "yerlesik")
    if _has(q, "deger", "kac para", "ne kadar eder", "toplam deger"):
        return Answer(f"{who} materyallerin brüt değeri yaklaşık **{_money(s['brut_deger'])}**. Bu kâr değildir; "
                      "toplama, taşıma ve işleme maliyetleri düşülmemiştir.", "yerlesik")
    if _has(q, "son kayit", "en son"):
        rq = select(WasteRecord).order_by(WasteRecord.created_at.desc())
        if scope is not None:
            rq = rq.where(WasteRecord.user_id == scope)
        r = session.scalars(rq.limit(1)).first()
        if r is None:
            return Answer("Henüz kayıt yok.", "yerlesik")
        return Answer(f"Son kayıt: **{r.name}** ({r.created_at:%d.%m.%Y %H:%M}).", "yerlesik")
    return None


# Kişinin kendi verisini veya sistemdeki sayıları soran kalıplar: bunlar belgeye değil veritabanına gider
_DATA_Q = re.compile(
    r"\bbakiyem (ne|kac)|\bparam\b|kazandim|atig\w* (neden|niye|nicin)|(neden|niye) (reddedildi|red)\b|kac kayit|kayit sayisi"
    r"|kac atik (var|kayit)|en degerli|en cok hangi|toplam (deger|agirlik)|\bfiyati?\b( ne| kac|\s*$)|fiyati ne|kac para eder"
    r"|dikkat etmem|son kayit|veriler nereden|nerede kullanilir")


def policy_answer(session: Session, question: str, use_llm: bool = False) -> Answer | None:
    """Politika ajanı: kural, mevzuat ve süreç sorularını belgelerden kaynak göstererek cevaplar."""
    q = normalize_text(question).strip(" ?.!")
    if _DATA_Q.search(q) or (_has(q, "ekle", "kaydet", "girisi yap") and re.search(r"\d", q)):
        return None
    r = rag.answer(session, question, use_llm)
    return Answer(r.text, "belge+gemini" if r.brain == "gemini" else "belge") if r.found else None


def _context(session: Session, user_id: int | None, is_admin: bool) -> str:
    """Gemini'ye giden sistem özeti. Kullanıcı adı, bakiye ve ziyaretçi adları BİLEREK eklenmez."""
    scope = None if is_admin else user_id
    totals = stats.material_totals(session, scope).head(10)
    ctx = {
        "para_birimi": config.CURRENCY,
        "ozet": stats.summary(session, scope),
        "materyal_toplamlari": totals.astype(object).where(totals.notna(), None).to_dict(orient="records"),
        "uyarilar": stats.alerts(session, scope),
    }
    return json.dumps(ctx, ensure_ascii=False, default=str)


def gemini_answer(session: Session, question: str, user_id: int | None, is_admin: bool) -> Answer:
    system = (
        "Sen bir e-atık geri kazanım platformunun Türkçe asistanısın. Kısa ve net cevap ver. "
        "Sayısal bilgileri YALNIZCA verilen sistem verisinden al; veride yoksa 'bu bilgi sistemde yok' de. "
        "Tahminleri kesin bilgi gibi sunma. Kayıt yapamazsın; kayıt isteklerinde kullanıcıyı 'Ekle' ekranına yönlendir. "
        "Verinin çoğu simülasyondur; bunu gizleme."
    )
    data = _context(session, user_id, is_admin)
    try:
        text = llm.ask(f"SİSTEM VERİSİ (JSON):\n{data}\n\nKULLANICI SORUSU: {question}", system)
    except llm.LLMError as exc:
        return Answer(f"Gemini'ye ulaşılamadı ({exc}). Yerleşik asistanın cevaplayabildikleri:\n\n" + HELP, "yardim")
    if guard.unsupported_numbers(text, guard.numbers_of(json.loads(data)), question):
        text += "\n\n_Uyarı: Bu cevapta sistem verisinde bulunmayan bir sayı var; doğrulamadan kullanmayın._"
    return Answer(text, "gemini")


def answer(session: Session, question: str, user_id: int | None = None, is_admin: bool = False,
           use_llm: bool = False) -> Answer:
    """Sıra: kural/mevzuat sorusu -> belgeler (RAG); veri sorusu -> yerleşik cevap; diğerleri -> Gemini (açıksa).

    use_llm yalnızca kullanıcı ekranda Gemini'yi açtıysa doğru gönderilir; aksi hâlde dışarı veri çıkmaz.
    """
    policy = policy_answer(session, question, use_llm)
    if policy is not None:
        return policy
    built = builtin_answer(session, question, user_id, is_admin)
    if built is not None:
        return built
    if use_llm and gemini_key():
        return gemini_answer(session, question, user_id, is_admin)
    return Answer("Bu sorunun cevabını sistem verisinde de belgelerimde de bulamadım. " + HELP, "yardim")
