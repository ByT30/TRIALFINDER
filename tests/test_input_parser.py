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


def test_parse_alternative_english_ngs_headers_with_blank_column():
    text = (
        "Gene\tVariant.cDNA\tMutation.AA\tAllele frequency\t\tPathogenicity\tESCAT class\n"
        "NF1\tc.4600C>T\tp.Arg1534Ter (R1534*)\t44%\t\tPathogenic\tIIIA-Cancer repurposing\n"
        "TP53\tc.321C>G\tp.Tyr107Ter (Y107*)\t46%\t\tPathogenic\tIIIB-Mutation repurposing"
    )
    frame, mode = parse_pasted_input(text)

    assert mode == "table"
    assert list(frame["gene"]) == ["NF1", "TP53"]
    assert list(frame["cdna"]) == ["c.4600C>T", "c.321C>G"]
    assert list(frame["protein"]) == ["p.Arg1534Ter (R1534*)", "p.Tyr107Ter (Y107*)"]
    assert list(frame["vaf"]) == ["44%", "46%"]
    assert list(frame["classification"]) == ["Pathogenic", "Pathogenic"]
    assert list(frame["escat"]) == ["IIIA-Cancer repurposing", "IIIB-Mutation repurposing"]


def test_parse_alternative_headers_case_and_punctuation_insensitive():
    text = (
        "GENE\tVARIANT.CDNA\tMUTATION.AA\tALLELE FREQUENCY\tPATHOGENICITY\tESCAT CLASS\n"
        "KRAS\tc.35G>T\tp.Gly12Val\t28%\tPathogenic\tIIA"
    )
    frame, mode = parse_pasted_input(text)

    assert mode == "table"
    assert frame.iloc[0]["gene"] == "KRAS"
    assert frame.iloc[0]["cdna"] == "c.35G>T"
    assert frame.iloc[0]["protein"] == "p.Gly12Val"
    assert frame.iloc[0]["vaf"] == "28%"
    assert frame.iloc[0]["classification"] == "Pathogenic"
    assert frame.iloc[0]["escat"] == "IIA"
