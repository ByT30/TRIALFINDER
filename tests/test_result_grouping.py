from mutation_finder_core import collapse_results_by_study_gene_matching


def _row(nct, gene, matching, cdna="", protein="", exact_criteria="No", gene_criteria="No"):
    return {
        "NCT ID": nct,
        "Gene": gene,
        "Matching": matching,
        "Variante cDNA": cdna,
        "Variante aminoacidica": protein,
        "Variante esatta nei criteri": exact_criteria,
        "Gene nei criteri": gene_criteria,
        "Titolo": f"Study {nct}",
    }


def test_exact_variants_same_study_gene_are_aggregated_in_one_row():
    rows = [
        _row("NCT1", "TP53", "Variante esatta", "c.215C>G", "p.Pro72Arg"),
        _row("NCT1", "TP53", "Variante esatta", "c.743G>A", "p.Arg248Gln", "Sì"),
        _row("NCT1", "TP53", "Variante esatta", "c.818G>A", "p.Arg273His"),
    ]
    result = collapse_results_by_study_gene_matching(rows)
    assert len(result) == 1
    assert result[0]["Variante cDNA"] == "c.215C>G; c.743G>A; c.818G>A"
    assert result[0]["Variante aminoacidica"] == "p.Pro72Arg; p.Arg248Gln; p.Arg273His"
    assert result[0]["Variante esatta nei criteri"] == "Sì"


def test_gene_level_rows_same_study_gene_collapse_and_hide_variants():
    rows = [
        _row("NCT1", "TP53", "Gene-level", "c.215C>G", "p.Pro72Arg"),
        _row("NCT1", "TP53", "Gene-level", "c.743G>A", "p.Arg248Gln"),
    ]
    result = collapse_results_by_study_gene_matching(rows)
    assert len(result) == 1
    assert result[0]["Matching"] == "Gene-level"
    assert result[0]["Variante cDNA"] == ""
    assert result[0]["Variante aminoacidica"] == ""


def test_exact_and_gene_level_for_same_study_gene_remain_separate():
    rows = [
        _row("NCT1", "TP53", "Variante esatta", "c.215C>G", "p.Pro72Arg"),
        _row("NCT1", "TP53", "Gene-level", "c.743G>A", "p.Arg248Gln"),
    ]
    result = collapse_results_by_study_gene_matching(rows)
    assert len(result) == 2
    exact = next(row for row in result if row["Matching"] == "Variante esatta")
    gene = next(row for row in result if row["Matching"] == "Gene-level")
    assert exact["Variante cDNA"] == "c.215C>G"
    assert gene["Variante cDNA"] == ""


def test_different_genes_for_same_trial_remain_separate():
    rows = [
        _row("NCT1", "TP53", "Variante esatta", "c.215C>G", "p.Pro72Arg"),
        _row("NCT1", "AKT1", "Gene-level", "c.968A>G", "p.Asp323Gly"),
    ]
    result = collapse_results_by_study_gene_matching(rows)
    assert len(result) == 2
    assert {row["Gene"] for row in result} == {"TP53", "AKT1"}
