from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.shipments import router as shipment_router

from app.schemas import (
    AnomalyCheckRequest,
    AnomalyCheckResponse,
    AskRequest,
    AskResponse,
    DelayPredictionRequest,
    DelayPredictionResponse,
    DocumentExtractionRequest,
    DocumentExtractionResponse,
)
from app.services.anomaly_detector import AnomalyDetector
from app.services.delay_predictor import DelayPredictor
from app.services.document_extraction import DocumentExtractionService
from app.services.rag_engine import RAGEngine

app = FastAPI(
    title="CargoSense AI",
    description=(
        "Freight document intelligence, RAG operations copilot, and "
        "predictive delay/anomaly detection for logistics operations."
    ),
    version="0.1.0",
)

app.include_router(shipment_router)

_doc_service = DocumentExtractionService()
_rag_engine = RAGEngine()
_delay_predictor = DelayPredictor()
_anomaly_detector = AnomalyDetector()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "delay_model_loaded": _delay_predictor.is_loaded,
        "knowledge_base_chunks": len(_rag_engine._chunks),
    }


@app.post("/extract-document", response_model=DocumentExtractionResponse)
def extract_document(req: DocumentExtractionRequest) -> DocumentExtractionResponse:
    result = _doc_service.extract_from_text(req.raw_text)
    return DocumentExtractionResponse(**result.to_dict())


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    return AskResponse(**_rag_engine.ask(req.question))


@app.post("/predict-delay", response_model=DelayPredictionResponse)
def predict_delay(req: DelayPredictionRequest) -> DelayPredictionResponse:
    try:
        result = _delay_predictor.predict(**req.model_dump())
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return DelayPredictionResponse(**result)


@app.post("/detect-anomaly", response_model=AnomalyCheckResponse)
def detect_anomaly(req: AnomalyCheckRequest) -> AnomalyCheckResponse:
    return AnomalyCheckResponse(**_anomaly_detector.check(**req.model_dump()))

web_directory = Path(__file__).with_name("web")
app.mount("/workspace-assets", StaticFiles(directory=web_directory), name="workspace_assets")


@app.get("/", include_in_schema=False)
def freight_desk() -> FileResponse:
    return FileResponse(web_directory / "index.html")
