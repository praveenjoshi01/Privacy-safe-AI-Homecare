from app.core.placeholders import Masker


def test_round_trip():
    masker = Masker(["Hilde Musterfrau", "Hilde", "Musterfrau", "ana"])
    text = "Frau Musterfrau (Hilde) wurde von Ana besucht. Hilde Musterfrau schlief."
    masked = masker.mask(text)
    assert "Hilde" not in masked and "Musterfrau" not in masked and "Ana" not in masked
    assert not masker.leaks(masked)
    # Case of the original is not kept; the stored spelling is restored.
    assert masker.unmask(masked) == text.replace("Ana", "ana")


def test_same_name_gets_same_placeholder_across_calls():
    masker = Masker(["Hilde"])
    assert masker.mask("Hilde isst.") == masker.mask("Hilde isst.")
    assert masker.mask("Hilde") in masker.mask("Heute kam Hilde.")


def test_names_inside_other_words_are_left_alone():
    masker = Masker(["Franz"])
    assert masker.mask("Franzbranntwein") == "Franzbranntwein"
    assert masker.mask("Franz.") != "Franz."


def test_no_names_is_a_no_op():
    masker = Masker([])
    assert masker.mask("Hallo") == "Hallo"
    assert masker.unmask("Hallo") == "Hallo"
    assert not masker.leaks("Hallo")
