from pydantic import BaseModel, Field


class DocumentExtractionRequest(BaseModel):
    raw_text: str = Field(..., description="Raw text content of the freight document")


class DocumentExtractionResponse(BaseModel):
    document_type: str
    fields: dict
    confidence: float
    engine: str


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str
    sources: list[str]
    engine: str


class DelayPredictionRequest(BaseModel):
    route_distance_km: float
    carrier_on_time_rate: float = Field(..., ge=0, le=1)
    customs_flagged: bool
    port_congestion_index: float = Field(..., ge=0, le=1)
    weather_risk_index: float = Field(..., ge=0, le=1)


class DelayPredictionResponse(BaseModel):
    delay_probability: float
    risk_tier: str
    model_version: str


class AnomalyCheckRequest(BaseModel):
    invoice_amount: float
    route_avg_amount: float
    route_std_amount: float


class AnomalyCheckResponse(BaseModel):
    is_anomalous: bool
    z_score: float
    reason: str
