"""Geçmiş verilerden aylık atık miktarı tahmini (basit doğrusal eğilim).

Neden basit model? Az veriyle karmaşık modeller (ör. LSTM) ezber yapar.
Doğrusal regresyon yorumlanabilir ve küçük veri için uygundur.
En az 3 aylık veri yoksa tahmin ÜRETİLMEZ.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

MIN_MONTHS = 3


@dataclass
class ForecastResult:
    ok: bool
    message: str
    history: pd.DataFrame
    forecast: pd.DataFrame
    r2: float | None = None
    slope_kg_per_month: float | None = None


def forecast_monthly(monthly: pd.DataFrame, value_col: str = "agirlik_kg", horizon: int = 3) -> ForecastResult:
    empty = pd.DataFrame(columns=["ay", value_col])
    if monthly is None or monthly.empty:
        return ForecastResult(False, "Tahmin için veri yok.", empty, empty)

    df = monthly[["ay", value_col]].copy()
    df["ay"] = pd.to_datetime(df["ay"])
    # Kayıt olmayan ayları 0 ile doldur (ara aylar atlanmasın)
    full = pd.date_range(df["ay"].min(), df["ay"].max(), freq="MS")
    df = df.set_index("ay").reindex(full, fill_value=0.0).rename_axis("ay").reset_index()
    df[value_col] = df[value_col].fillna(0.0)

    if len(df) < MIN_MONTHS:
        return ForecastResult(False, f"Güvenilir tahmin için en az {MIN_MONTHS} aylık veri gerekir "
                                     f"(şu an {len(df)} ay).", df, empty)

    x = np.arange(len(df)).reshape(-1, 1)
    y = df[value_col].to_numpy(dtype=float)
    model = LinearRegression().fit(x, y)
    r2 = float(model.score(x, y))
    future_x = np.arange(len(df), len(df) + horizon).reshape(-1, 1)
    future = pd.DataFrame({
        "ay": pd.date_range(df["ay"].max() + pd.offsets.MonthBegin(1), periods=horizon, freq="MS"),
        value_col: np.clip(model.predict(future_x), 0, None),
    })
    msg = (f"Doğrusal eğilim: ayda {model.coef_[0]:+.2f} kg. Uyum (R²) = {r2:.2f}. "
           "Bu basit bir eğilim tahminidir; mevsimsellik ve dış etkenler dikkate alınmaz.")
    return ForecastResult(True, msg, df, future, r2, float(model.coef_[0]))
