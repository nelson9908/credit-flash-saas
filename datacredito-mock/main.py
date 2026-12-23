import hashlib
import uuid
from datetime import datetime, timezone
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(
    title="Datacrédito Mock API",
    description="Microservicio simulado de buró crediticio para evaluación determinista de riesgo.",
    version="1.0.0",
)


class CreditCheckRequest(BaseModel):
    document_id: str = Field(..., min_length=5, max_length=20, examples=["1020304050"])
    monthly_income: float = Field(..., gt=0, examples=[4500000])
    requested_amount: float | None = Field(default=None, ge=0, examples=[8000000])


class CreditCheckResponse(BaseModel):
    reference_id: str
    consulted_at: str
    document_id: str
    credit_score: int
    has_active_mora: bool
    mora_days: int
    risk_tier: str
    max_borrowing_capacity: float
    debt_to_income_ratio: float
    bureau_notes: str


def evaluate_profile(document_id: str, monthly_income: float) -> dict:
    clean_doc = document_id.strip()

    if clean_doc.endswith("99"):
        score = 380
        has_mora = True
        mora_days = 95
        dti = 0.78
        notes = "Reporte negativo activo en sector financiero (>90 días de mora)."
    elif clean_doc.endswith("50"):
        score = 610
        has_mora = False
        mora_days = 0
        dti = 0.45
        notes = "Historial moderado sin mora actual. Endeudamiento cercano al límite sugerido."
    elif clean_doc.endswith("10"):
        score = 820
        has_mora = False
        mora_days = 0
        dti = 0.18
        notes = "Comportamiento de pago excelente. Sin alertas ni reportes negativos."
    else:
        digest = int(hashlib.sha256(clean_doc.encode()).hexdigest(), 16)
        score = 420 + (digest % 441)
        has_mora = score < 500
        mora_days = 45 if has_mora else 0
        dti = round(0.15 + ((digest % 60) / 100), 2)
        notes = (
            "Alerta de mora reciente detectada."
            if has_mora
            else "Consulta estándar procesada sin novedades críticas."
        )

    if score >= 750 and not has_mora:
        tier = "LOW_RISK"
        multiplier = 4.5
    elif score >= 580 and not has_mora:
        tier = "MEDIUM_RISK"
        multiplier = 2.5
    else:
        tier = "HIGH_RISK"
        multiplier = 0.5

    max_capacity = round(monthly_income * multiplier * (1 - dti), 2)
    max_capacity = max(max_capacity, 0.0)

    return {
        "credit_score": score,
        "has_active_mora": has_mora,
        "mora_days": mora_days,
        "risk_tier": tier,
        "max_borrowing_capacity": max_capacity,
        "debt_to_income_ratio": dti,
        "bureau_notes": notes,
    }


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "datacredito-mock"}


@app.post("/api/v1/credit-score", response_model=CreditCheckResponse)
def get_credit_score(payload: CreditCheckRequest):
    profile = evaluate_profile(payload.document_id, payload.monthly_income)
    return CreditCheckResponse(
        reference_id=f"DC-{uuid.uuid4().hex[:12].upper()}",
        consulted_at=datetime.now(timezone.utc).isoformat(),
        document_id=payload.document_id.strip(),
        **profile,
    )
