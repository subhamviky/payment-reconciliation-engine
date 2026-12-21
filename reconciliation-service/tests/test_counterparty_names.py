from reconciliation_service.services.counterparty_names import name_similarity


def test_case_punctuation_and_word_order_do_not_matter():
    assert name_similarity("ACME Corp.", "corp acme") == 1.0


def test_different_names_score_low():
    assert name_similarity("ACME Corp", "Globex Ltd") < 0.5
