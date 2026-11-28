from app.providers.doc_intelligence import ExtractedDocument, get_document_extractor


class DocumentExtractionService:
    """
    Maps to job-spec bullet: "intelligent document processing" and
    "computer vision pipelines ... where applicable" — for text-native
    docs (the common case for freight paperwork received as PDF/EDI/
    email) this service extracts structured fields without needing an
    image pipeline; scanned/photographed docs would route through the
    same interface once Azure Document Intelligence's OCR layer is
    enabled by supplying AZURE_DOCINTELLIGENCE_* credentials.
    """

    def __init__(self) -> None:
        self._extractor = get_document_extractor()

    def extract_from_text(self, raw_text: str) -> ExtractedDocument:
        # The regex fallback operates on text; the Azure path accepts raw
        # bytes. Both are normalised behind `.extract()` for the caller.
        if hasattr(self._extractor, "extract") and self._extractor.engine_name.startswith("regex"):
            return self._extractor.extract(raw_text)
        return self._extractor.extract(raw_text.encode("utf-8"))
