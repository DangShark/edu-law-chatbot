from capability_fixture import N_2010, N_2022, N_A, N_C3, load_bank, node_text
from edu_law_eval.capability.evidence_coverage import coverage, quote_fragments
from edu_law_eval.capability.run_contract import ContextUnit, UnitKind


def unit(text, *documents, kind=UnitKind.SOURCE):
    return ContextUnit(text=text, kind=kind, document_ids=documents or ("vnu_qd_5115_2014",))


def test_found_despite_whitespace_punctuation_and_markdown(tmp_path):
    gold = load_bank(tmp_path).by_id()["cap-003"]
    noisy = "### Điều 20\n**" + node_text(N_C3).replace(" ", "  \n").replace(".", " .") + "**"
    result = coverage(gold, [unit(noisy)])["FINAL"]
    assert result.required_found == ("ev-2",) and result.recall == 1.0 and result.all_found


def test_same_rule_in_another_regulation_is_not_credited(tmp_path):
    gold = load_bank(tmp_path).by_id()["cap-006"]
    result = coverage(gold, [unit(node_text(N_2010), "vnu_qd_3626_2022")])["FINAL"]
    assert result.required_found == ()
    result = coverage(gold, [unit(node_text(N_2010), "vnu_qd_3079_2010"),
                             unit(node_text(N_2022), "vnu_qd_3626_2022")])["FINAL"]
    assert result.required_found == ("ev-1", "ev-2")


def test_derived_units_never_count(tmp_path):
    gold = load_bank(tmp_path).by_id()["cap-003"]
    derived = ContextUnit(text=node_text(N_C3), kind=UnitKind.DERIVED, document_ids=())
    assert coverage(gold, [derived])["FINAL"].required_found == ()


def test_quote_split_across_consecutive_chunks_is_found(tmp_path):
    gold = load_bank(tmp_path).by_id()["cap-001"]
    text = node_text(N_A)
    half = len(text) // 2
    assert coverage(gold, [unit(text[:half]), unit(text[half:])])["FINAL"].required_found == (
        "ev-1",)


def test_byte_cutoffs_stop_at_first_unit_that_does_not_fit(tmp_path):
    gold = load_bank(tmp_path).by_id()["cap-003"]
    units = [unit("x" * 5_900), unit("y" * 7_000), unit(node_text(N_C3)), unit(node_text(N_A))]
    result = coverage(gold, units)
    assert result["6KB"].required_found == () and result["12KB"].required_found == ()
    assert result["FINAL"].required_found == ("ev-2",)
    assert result["FINAL"].acceptable_found == ("ev-1",)  # F08: T4 ANCHOR is acceptable only


def test_quote_fragments():
    assert quote_fragments("1. Đầu đoạn … cuối đoạn.") == ("1đầuđoạn", "cuốiđoạn")
    assert quote_fragments("a) Một; b) Hai") == ("amột", "bhai")
    assert quote_fragments("12. Mục mười hai. Câu sau.") == ("12mụcmườihai", "câusau")
