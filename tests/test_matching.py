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
    assert "c.321C>G" in aliases
    assert "Y107*" not in aliases
    assert "321C>G" not in aliases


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


def test_short_parenthetical_variant_tokens_are_not_exact_matches():
    row = {
        "gene": "OR4M2", "cdna": "c.13A>G", "protein": "p.Asn5Asp (N5D)",
        "classification": "VUS", "escat": "", "vaf": "21%",
    }
    # This resembles the false-positive pattern in the previous output: short
    # tokens can occur in unrelated protocol text. They must not be enough.
    sections = {
        "Titolo": "A study of CMV infection; variant notation N5D and 13A>G appears in a reference.",
        "Criteri di eleggibilità": "Participants with documented CMV infection may enroll.",
        "Descrizione": "",
        "Sintesi": "",
        "Patologie": "Cytomegalovirus Infection",
        "Interventi": "Letermovir; valganciclovir",
    }
    result = _match_row_to_study(row, sections)
    assert result is None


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
