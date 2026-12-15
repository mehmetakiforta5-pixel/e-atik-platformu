"""Atık adından kategori tahmini yapan makine öğrenmesi modeli.

NASIL ÇALIŞIR?
1. Metin, harf grupları (karakter n-gram, 2-5 harf) olarak sayısallaştırılır (TF-IDF).
   Böylece "iphon", "anakart", "şarj" gibi parçalar yazım hatalarında bile yakalanır.
2. Lojistik regresyon her kategori için bir olasılık üretir.
3. En yüksek olasılık eşik değerinin altındaysa sistem kullanıcıdan onay ister.

Model, kullanıcıların onayladığı kayıtlarla yeniden eğitilerek gelişir (insan geri bildirimi).
Başarı ölçütleri: doğruluk (accuracy), makro F1 ve karışıklık matrisi (evaluate fonksiyonu).
"""

from dataclasses import dataclass
from datetime import datetime

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sqlalchemy import select
from sqlalchemy.orm import Session

from ewaste import config
from ewaste.models import Category, TrainingSample
from ewaste.services import ServiceError
from ewaste.services.materials import normalize_text


def _preprocess(text: str) -> str:
    return normalize_text(text)


def build_pipeline() -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), preprocessor=_preprocess,
                                  sublinear_tf=True, min_df=1)),
        ("clf", LogisticRegression(max_iter=3000, C=10.0, class_weight="balanced")),
    ])


def load_training_data(session: Session) -> tuple[list[str], list[str], list[str]]:
    """(metinler, kategori kodları, köken) döndürür."""
    texts, labels, origins = [], [], []
    for s in session.scalars(select(TrainingSample)):
        texts.append(s.text)
        labels.append(s.category.code)
        origins.append(s.origin)
    return texts, labels, origins


@dataclass
class TrainResult:
    n_samples: int
    n_classes: int
    n_user_confirmed: int
    path: str


def train(session: Session, save: bool = True) -> TrainResult:
    texts, labels, origins = load_training_data(session)
    if len(set(labels)) < 2:
        raise ServiceError("Eğitim için en az iki kategoride örnek gerekir.")
    model = build_pipeline()
    model.fit(texts, labels)
    if save:
        config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": model, "trained_at": datetime.now().isoformat(timespec="seconds"),
                     "n_samples": len(texts)}, config.CLASSIFIER_PATH)
        _cache.clear()
    return TrainResult(len(texts), len(set(labels)), origins.count("kullanici_onayi"), str(config.CLASSIFIER_PATH))


_cache: dict = {}


def _load():
    if "bundle" not in _cache:
        if not config.CLASSIFIER_PATH.exists():
            return None
        _cache["bundle"] = joblib.load(config.CLASSIFIER_PATH)
    return _cache["bundle"]


def model_info() -> dict | None:
    b = _load()
    if b is None:
        return None
    return {"trained_at": b["trained_at"], "n_samples": b["n_samples"]}


@dataclass
class Prediction:
    category_code: str
    category_name: str
    probability: float


@dataclass
class ClassificationResult:
    predictions: list[Prediction]  # en olası 3 kategori
    is_confident: bool
    message: str

    @property
    def best(self) -> Prediction:
        return self.predictions[0]


def classify(session: Session, text: str, top_k: int = 3) -> ClassificationResult:
    """Atık adından kategori önerir. Model yoksa açıklayıcı hata verir."""
    if not (text or "").strip():
        raise ServiceError("Sınıflandırma için atık adı gerekir.")
    bundle = _load()
    if bundle is None:
        raise ServiceError("Sınıflandırma modeli henüz eğitilmedi. 'python scripts/train_classifier.py' çalıştırın.")
    model: Pipeline = bundle["model"]
    proba = model.predict_proba([text])[0]
    order = np.argsort(proba)[::-1][:top_k]
    names = {c.code: c.name_tr for c in session.scalars(select(Category))}
    preds = [Prediction(model.classes_[i], names.get(model.classes_[i], model.classes_[i]), float(proba[i]))
             for i in order]
    margin = preds[0].probability - (preds[1].probability if len(preds) > 1 else 0.0)
    confident = preds[0].probability >= config.CLASSIFIER_MIN_CONFIDENCE and margin >= config.CLASSIFIER_MIN_MARGIN
    msg = (f"Yapay zekâ önerisi: {preds[0].category_name} (%{preds[0].probability * 100:.0f})."
           if confident else
           f"Model emin değil (en yüksek olasılık %{preds[0].probability * 100:.0f}). Lütfen kategoriyi seçin.")
    return ClassificationResult(preds, confident, msg)


@dataclass
class EvaluationResult:
    n_samples: int
    n_folds: int
    accuracy: float
    macro_f1: float
    report: str
    labels: list[str]
    confusion: list[list[int]]
    baseline_accuracy: float  # her zaman en sık sınıfı tahmin eden basit model
    warning: str


def evaluate(session: Session, n_folds: int = 5, seed: int = 42) -> EvaluationResult:
    """Tabakalı k-katlı çapraz doğrulama ile modelin başarısını ölçer.

    Her örnek, kendisini görmemiş bir modelle tahmin edilir; bu yüzden sonuç ezber değildir.
    """
    texts, labels, origins = load_training_data(session)
    counts = {lab: labels.count(lab) for lab in set(labels)}
    k = min(n_folds, min(counts.values()))
    if k < 2:
        raise ServiceError("Her kategoride en az 2 örnek olmalıdır.")
    cv = StratifiedKFold(n_splits=k, shuffle=True, random_state=seed)
    pred = cross_val_predict(build_pipeline(), texts, labels, cv=cv)
    label_order = sorted(set(labels))
    baseline = max(counts.values()) / len(labels)
    warning = (
        "Değerlendirme ekibin hazırladığı başlangıç verisiyle yapıldı "
        f"({origins.count('seed')} örnek). Bu veri gerçek kullanıcı girdilerini tam temsil etmez; "
        "bilimsel raporda gerçek kullanıcı kayıtlarından oluşan AYRI bir test seti kullanılmalıdır."
        if origins.count("kullanici_onayi") < 50 else
        f"Değerlendirmede {origins.count('kullanici_onayi')} kullanıcı onaylı örnek kullanıldı."
    )
    return EvaluationResult(
        n_samples=len(texts),
        n_folds=k,
        accuracy=accuracy_score(labels, pred),
        macro_f1=f1_score(labels, pred, average="macro"),
        report=classification_report(labels, pred, zero_division=0),
        labels=label_order,
        confusion=confusion_matrix(labels, pred, labels=label_order).tolist(),
        baseline_accuracy=baseline,
        warning=warning,
    )
