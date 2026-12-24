"""Sayı denetimi: üretilen bir metindeki her sayı, dayandığı verilerde gerçekten var mı?

LLM metinleri bu denetimden geçmezse KULLANILMAZ, kural tabanlı metne dönülür. Aynı denetim karar
açıklamalarının değerlendirmesinde de kullanılır (scripts/evaluate_agents.py).
"""

import re

_NUM = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*")


def parse_number(token: str) -> float:
    """Türkçe ve İngilizce yazımı tanır: '1.234,5' -> 1234.5, '62,65' -> 62.65, '0.6' -> 0.6."""
    if "," in token:
        return float(token.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", token):  # 1.500 = bin beş yüz
        return float(token.replace(".", ""))
    if token.count(".") > 1:  # tarih gibi
        return float(token.replace(".", ""))
    return float(token)


def numbers_in(text: str) -> list[float]:
    return [parse_number(t) for t in _NUM.findall(text)]


def unsupported_numbers(text: str, facts: list[float], context: str = "") -> list[float]:
    """Metinde olup ne verilerde ne de kaynak metinde bulunan sayılar (yuvarlama payıyla)."""
    allowed = [float(f) for f in facts if f is not None] + numbers_in(context)
    bad = []
    for n in numbers_in(text):
        if not any(abs(n - a) <= 0.0051 or round(a, 0) == n or round(a, 1) == n for a in allowed):
            bad.append(n)
    return bad


def numbers_of(data) -> list[float]:
    """İç içe sözlük/listedeki bütün sayılar (doğru/yanlış değerleri hariç)."""
    if isinstance(data, bool) or data is None:
        return []
    if isinstance(data, (int, float)):
        return [float(data)]
    if isinstance(data, dict):
        data = list(data.values())
    return [n for x in data for n in numbers_of(x)] if isinstance(data, (list, tuple)) else []
