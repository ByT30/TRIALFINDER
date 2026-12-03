import pandas as pd
import pytest

from input_parser import parse_pasted_input


def test_parse_ngs_tsv_table():
    text = (
        "Gene\tVariante cDNA\tVariante aminoacidica\tFrequenza allelica\tClassificazione\tESCAT\n"
        "TP53\tc.321C>G\tp.Tyr107Ter (Y107*)\t46%\tPathogenic\tIIIB\n"
        "TMB-H\t\t\t\tPathogenic\tIC"
    )
    frame, mode = parse_pasted_input(text)
    assert mode == "table"
    assert list(frame["gene"]) == ["TP53"]
    assert frame.iloc[0]["cdna"] == "c.321C>G"
    assert frame.iloc[0]["protein"] == "p.Tyr107Ter (Y107*)"


def test_parse_simple_gene_list_one_per_line():
    frame, mode = parse_pasted_input("KRAS\nTP53\nBRAF\nTMB-H")
    assert mode == "gene_list"
    assert list(frame["gene"]) == ["KRAS", "TP53", "BRAF"]


def test_parse_simple_gene_list_comma_separated():
    frame, mode = parse_pasted_input("KRAS, TP53, BRAF")
    assert mode == "gene_list"
    assert list(frame["gene"]) == ["KRAS", "TP53", "BRAF"]


def test_multicolumn_table_without_gene_header_fails():
    text = "TP53\tc.321C>G\tp.Tyr107Ter\nKRAS\tc.35G>A\tp.Gly12Asp"
    with pytest.raises(ValueError, match="intestazione Gene"):
        parse_pasted_input(text)


def test_empty_input_fails():
    with pytest.raises(ValueError, match="Incolla"):
        parse_pasted_input("  ")


def test_tmb_h_only_is_not_a_searchable_gene():
    with pytest.raises(ValueError, match="TMB-H non è incluso"):
        parse_pasted_input("TMB-H")
