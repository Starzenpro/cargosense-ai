from app.services.rag_engine import RAGEngine


def test_retrieves_relevant_chunk_for_incoterm_question():
    engine = RAGEngine()
    result = engine.ask("What does FOB mean?")
    assert result["sources"] == ["incoterms_reference.md"]
    assert "board" in result["answer"].lower() or "vessel" in result["answer"].lower()


def test_returns_no_context_message_for_unrelated_question():
    engine = RAGEngine()
    result = engine.ask("What is the capital of France?")
    assert result["sources"] == []
    assert "don't have" in result["answer"].lower()


def test_demurrage_question_hits_customs_playbook():
    engine = RAGEngine()
    result = engine.ask("When do demurrage charges start accruing?")
    assert "customs_playbook.md" in result["sources"]
