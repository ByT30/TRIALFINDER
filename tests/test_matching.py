import pandas as pd

from mutation_finder_core import (
    _match_row_to_study,
    normalize_input_columns,
    variant_aliases,
)


def test_normalize_input_columns_italian_headers():
    df = pd.DataFrame([{
        "Gene": "TP53",
        "Variante cDNA": "c.321C>G",
        "Variante aminoacidica": "p.Tyr107Ter (Y107*)",
        "Frequenza allelica": "46%",
        "Classificazione": "Pathogenic",
        "ESCAT": "IIIB",
    }])
    out = normalize_input_columns(df)
    assert out.loc[0, "gene"] == "TP53"
    assert out.loc[0, "cdna"] == "c.321C>G"


def test_three_letter_protein_alias_conversion_preserves_hgvs_prefix():
    aliases = variant_aliases("p.Tyr107Ter (Y107*)", "c.321C>G")
    assert "p.Tyr107Ter" in aliases
    assert "p.Y107*" in aliases
    assert "Y107*" in aliases
    assert "c.321C>G" in aliases
    assert "321C>G" not in aliases
    assert all("(" not in alias and ")" not in alias for alias in aliases)


def test_frameshift_three_letter_conversion_preserves_prefix():
    aliases = variant_aliases("p.Pro346LeufsTer9", "c.1037del")
    assert "p.Pro346LeufsTer9" in aliases
    assert "p.P346Lfs*9" in aliases
    assert "c.1037del" in aliases


def test_exact_variant_match_requires_gene_near_variant():
    row = {
        "gene": "TP53",
        "cdna": "c.321C>G",
        "protein": "p.Tyr107Ter (Y107*)",
        "classification": "Pathogenic",
        "escat": "IIIB",
        "vaf": "46%",
    }
    sections = {
        "Titolo": "A study in solid tumors",
        "Criteri di eleggibilità": "Tumors with TP53 p.Y107* mutation are eligible.",
        "Descrizione": "",
        "Sintesi": "",
        "Patologie": "Solid tumors",
        "Interventi": "Study drug",
        "Outcome": "",
    }
    result = _match_row_to_study(row, sections)
    assert result is not None
    assert result["Matching"] == "Variante esatta"
    assert result["Variante esatta nei criteri"] == "Sì"
    assert result["Gene nei criteri"] == "Sì"


def test_parenthetical_short_form_is_separate_exact_match_term_without_brackets():
    aliases = variant_aliases("p.Asn5Asp (N5D)", "c.13A>G")
    assert "p.Asn5Asp" in aliases
    assert "p.N5D" in aliases
    assert "N5D" in aliases
    assert "c.13A>G" in aliases
    assert "(N5D)" not in aliases
    assert all("(" not in alias and ")" not in alias for alias in aliases)

    row = {
        "gene": "OR4M2", "cdna": "c.13A>G", "protein": "p.Asn5Asp (N5D)",
        "classification": "VUS", "escat": "", "vaf": "21%",
    }
    sections = {
        "Titolo": "A study of OR4M2 N5D-mutated tumors.",
        "Criteri di eleggibilità": "Participants with advanced solid tumors may enroll.",
        "Descrizione": "",
        "Sintesi": "",
        "Patologie": "Solid tumors",
        "Interventi": "Study drug",
    }
    result = _match_row_to_study(row, sections)
    assert result is not None
    assert result["Matching"] == "Variante esatta"


def test_nf1_parenthetical_alias_matches_independently_without_parentheses():
    row = {
        "gene": "NF1", "cdna": "c.4600C>T", "protein": "p.Arg1534Ter (R1534*)",
        "classification": "Pathogenic", "escat": "IIIA", "vaf": "44%",
    }
    aliases = variant_aliases(row["protein"], row["cdna"])
    assert "p.Arg1534Ter" in aliases
    assert "p.R1534*" in aliases
    assert "R1534*" in aliases
    assert "c.4600C>T" in aliases
    assert "(R1534*)" not in aliases
    assert all("(" not in alias and ")" not in alias for alias in aliases)

    sections = {
        "Titolo": "A targeted study for NF1-altered solid tumors.",
        "Criteri di eleggibilità": "Participants with NF1 R1534* alteration are eligible.",
        "Descrizione": "",
        "Sintesi": "",
        "Patologie": "Solid tumors",
        "Interventi": "Study drug",
    }
    result = _match_row_to_study(row, sections)
    assert result is not None
    assert result["Matching"] == "Variante esatta"
    assert result["Variante esatta nei criteri"] == "Sì"


def test_variant_without_gene_context_is_not_exact_match():
    row = {
        "gene": "OR4M2", "cdna": "c.13A>G", "protein": "p.Asn5Asp (N5D)",
        "classification": "VUS", "escat": "", "vaf": "21%",
    }
    sections = {
        "Titolo": "A solid tumor study including p.Asn5Asp.",
        "Criteri di eleggibilità": "Advanced solid tumors.",
        "Descrizione": "",
        "Sintesi": "",
        "Patologie": "Solid tumors",
        "Interventi": "Study drug",
    }
    assert _match_row_to_study(row, sections) is None


def test_gene_matching_is_case_sensitive_for_short_gene_symbols():
    row = {"gene": "MET", "cdna": "c.1A>G", "protein": "p.Lys1Arg (K1R)"}
    sections = {
        "Titolo": "The patient met all screening criteria.",
        "Criteri di eleggibilità": "Advanced solid tumors.",
        "Descrizione": "",
        "Sintesi": "",
        "Patologie": "",
        "Interventi": "",
    }
    assert _match_row_to_study(row, sections) is None


def test_gene_level_when_no_exact_variant():
    row = {
        "gene": "TP53", "cdna": "c.321C>G", "protein": "p.Tyr107Ter (Y107*)",
        "classification": "Pathogenic", "escat": "IIIB", "vaf": "46%",
    }
    sections = {
        "Titolo": "TP53 pathway inhibitor in solid tumors",
        "Criteri di eleggibilità": "Advanced solid tumors.",
        "Descrizione": "The study explores TP53 biology.",
        "Sintesi": "",
        "Patologie": "Solid tumors",
        "Interventi": "",
    }
    result = _match_row_to_study(row, sections)
    assert result is not None
    assert result["Matching"] == "Gene-level"
    assert result["Variante cDNA"] == ""
    assert result["Variante aminoacidica"] == ""



def test_tmb_h_is_not_matched_as_a_gene_or_biomarker():
    row = {"gene": "TMB-H", "cdna": "", "protein": ""}
    sections = {
        "Titolo": "Pembrolizumab in high tumor mutational burden solid tumors",
        "Criteri di eleggibilità": "TMB-H defined as at least 10 mutations per megabase.",
        "Descrizione": "",
        "Sintesi": "",
        "Patologie": "Solid tumors",
        "Interventi": "Pembrolizumab",
    }
    assert _match_row_to_study(row, sections) is None


def test_match_output_contains_only_requested_match_fields():
    row = {"gene": "TP53", "cdna": "", "protein": ""}
    sections = {
        "Titolo": "TP53 study in solid tumors",
        "Criteri di eleggibilità": "TP53 alteration required.",
        "Descrizione": "",
        "Sintesi": "",
        "Patologie": "Solid tumors",
        "Interventi": "Study drug",
    }
    result = _match_row_to_study(row, sections)
    assert result is not None
    assert set(result) == {
        "Gene", "Variante cDNA", "Variante aminoacidica", "Matching",
        "Variante esatta nei criteri", "Gene nei criteri",
    }
