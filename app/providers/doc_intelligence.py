"""
Intelligent Document Processing provider.

Production path: Azure AI Document Intelligence (prebuilt or custom
model) extracts structured fields from freight documents (Bills of
Lading, commercial invoices, customs declarations).

Fallback path (no Azure credentials): a rule-based extractor using
regular expressions tuned to common freight-document layouts. This
keeps the pipeline runnable end-to-end in dev/CI, and gives a concrete
baseline to compare the Azure model's accuracy against once it's wired
up (see docs/model_card.md).
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from app.config import get_settings

settings = get_settings()

FIELD_PATTERNS = {
    # Note: colons are mandatory (":" not "[:\s]+") in front of each value.
    # Freight paperwork often has a bare "BILL OF LADING" title line above
    # the actual "B/L Number: ..." line; requiring a same-line colon stops
    # the title line from being greedily matched as the label instead.
    "bol_number": r"(?:B/?L|Bill of Lading)\s*(?:No\.?|Number)?\s*:\s*([A-Z0-9\-]+)",
    "shipper": r"Shipper\s*:\s*([^\n]+)",
    "consignee": r"Consignee\s*:\s*([^\n]+)",
    "origin_port": r"(?:Port of Loading|Origin)\s*:\s*([^\n]+)",
    "destination_port": r"(?:Port of Discharge|Destination)\s*:\s*([^\n]+)",
    "container_number": r"Container\s*(?:No\.?|Number)?\s*:\s*([A-Z]{4}\d{7})",
    "gross_weight_kg": r"Gross Weight\s*:\s*([\d,.]+)\s*(?:KG|kg)?",
    "invoice_amount": r"(?:Total|Invoice Amount)\s*:\s*(?:USD|ZAR|\$)?\s*([\d,]+\.\d{2})",
    "incoterm": r"Incoterms?\s*(?:2020)?\s*:\s*([A-Z]{3})",
}


@dataclass
class ExtractedDocument:
    document_type: str
    fields: dict
    confidence: float
    engine: str

    def to_dict(self) -> dict:
        return asdict(self)


class RegexDocumentExtractor:
    """Fallback engine — zero external dependencies."""

    engine_name = "regex-fallback-v1"

    def extract(self, raw_text: str) -> ExtractedDocument:
        fields = {}
        hits = 0
        for name, pattern in FIELD_PATTERNS.items():
            match = re.search(pattern, raw_text, re.IGNORECASE)
            if match:
                fields[name] = match.group(1).strip()
                hits += 1
        confidence = round(hits / len(FIELD_PATTERNS), 2)
        doc_type = "bill_of_lading" if "bol_number" in fields else "commercial_invoice"
        return ExtractedDocument(
            document_type=doc_type, fields=fields, confidence=confidence, engine=self.engine_name
        )


class AzureDocumentIntelligenceExtractor:
    """Wraps the Azure AI Document Intelligence prebuilt-document model."""

    engine_name = "azure-document-intelligence"

    def __init__(self) -> None:
        from azure.ai.documentintelligence import DocumentIntelligenceClient
        from azure.core.credentials import AzureKeyCredential

        self._client = DocumentIntelligenceClient(
            endpoint=settings.azure_docint_endpoint,
            credential=AzureKeyCredential(settings.azure_docint_key),
        )

    def extract(self, raw_bytes: bytes) -> ExtractedDocument:
        poller = self._client.begin_analyze_document("prebuilt-document", raw_bytes)
        result = poller.result()
        fields = {kv.key.content: kv.value.content for kv in (result.key_value_pairs or []) if kv.key and kv.value}
        return ExtractedDocument(
            document_type="unclassified",
            fields=fields,
            confidence=0.95,
            engine=self.engine_name,
        )


def get_document_extractor():
    if settings.azure_docint_configured:
        try:
            return AzureDocumentIntelligenceExtractor()
        except Exception:  # noqa: BLE001 - deliberate: any Azure SDK/auth
            # failure should degrade to the regex extractor, not crash the API.
            return RegexDocumentExtractor()
    return RegexDocumentExtractor()
