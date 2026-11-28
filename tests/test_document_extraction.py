import os

from app.services.document_extraction import DocumentExtractionService

FIXTURE_PATH = os.path.join(os.path.dirname(__file__), "fixtures", "sample_bill_of_lading.txt")


def test_extracts_bol_fields_from_sample_document():
    with open(FIXTURE_PATH) as f:
        raw_text = f.read()

    service = DocumentExtractionService()
    result = service.extract_from_text(raw_text)

    assert result.document_type == "bill_of_lading"
    assert result.fields["bol_number"] == "MAEU-2026-778812"
    assert result.fields["container_number"] == "MSCU1234567"
    assert result.fields["incoterm"] == "FOB"
    assert result.confidence > 0.7


def test_low_confidence_on_sparse_text():
    service = DocumentExtractionService()
    result = service.extract_from_text("Just a random note with no structured fields.")
    assert result.confidence < 0.3
