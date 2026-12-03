"""Parse text pasted from spreadsheets or simple gene lists."""
from __future__ import annotations

import re
from io import StringIO

import pandas as pd

from mutation_finder_core import HEADER_ALIASES, canonical_header, normalize_input_columns


def _has_gene_header(cells: list[str]) -> bool:
    accepted = {canonical_header(x) for x in HEADER_ALIASES["gene"] | {"gene"}}
    return any(canonical_header(cell) in accepted for cell in cells)


def parse_pasted_input(text: str) -> tuple[pd.DataFrame, str]:
    """Return normalized variants and input mode ("table" or "gene_list").

    Accepted formats:
    - TSV copied from Excel, with a header row (recommended for full NGS profiles)
    - comma/semicolon-delimited table with a header row
    - gene symbols, one per line or separated by commas/semicolons
    """
    content = str(text or "").strip()
    if not content:
        raise ValueError("Incolla una tabella NGS o una lista di geni.")

    # Preserve the spreadsheet-friendly tab-separated format whenever tabs exist.
    if "\t" in content:
        delimiter = "\t"
    else:
        # A plain one-gene-per-line list should not be parsed as a table.
        first_lines = "\n".join(content.splitlines()[:5])
        if ";" in first_lines:
            delimiter = ";"
        elif "," in first_lines:
            delimiter = ","
        else:
            delimiter = None

    if delimiter is None:
        tokens = [x for x in re.split(r"[\s,;]+", content) if x]
        if tokens and _has_gene_header([tokens[0]]):
            tokens = tokens[1:]
        genes = [x.strip().upper() for x in tokens if x.strip()]
        if not genes:
            raise ValueError("Non ho trovato simboli genici.")
        frame = pd.DataFrame({"gene": genes})
        return normalize_input_columns(frame), "gene_list"

    # Read as a raw matrix first, so a plain list such as 'KRAS,TP53' does not
    # accidentally lose its first item by being interpreted as a header.
    raw = pd.read_csv(
        StringIO(content),
        sep=delimiter,
        header=None,
        dtype=str,
        keep_default_na=False,
        engine="python",
        skip_blank_lines=True,
    )
    if raw.empty:
        raise ValueError("Non ho trovato righe da elaborare.")

    first_row = [str(x).strip() for x in raw.iloc[0].tolist()]
    if _has_gene_header(first_row):
        headers = first_row
        table = raw.iloc[1:].copy()
        table.columns = headers
        if table.empty:
            raise ValueError("La tabella contiene le intestazioni ma nessuna variante.")
        normalized = normalize_input_columns(table)
        return normalized, "table"

    # Without a recognized header, treat input as a simple list only when it is
    # effectively one-column data. Multi-column NGS rows need explicit headers.
    nonempty_counts = (raw.astype(str).apply(lambda col: col.str.strip().ne("")).sum(axis=1))
    if (nonempty_counts > 1).any() and len(raw.index) > 1:
        raise ValueError(
            "La tabella contiene più colonne ma non riconosco l'intestazione Gene. "
            "Incolla anche la riga delle intestazioni (Gene, Variante cDNA, ecc.)."
        )

    # A single comma/semicolon-separated row is a valid plain gene list.
    raw_cells = [str(value).strip() for value in raw.to_numpy().ravel() if str(value).strip()]
    genes = [token.upper() for cell in raw_cells for token in re.split(r"[\s,;]+", cell) if token]
    # If the user pasted a single comma/semicolon-separated row, split its cells.
    genes = [token for cell in genes for token in re.split(r"[\s,;]+", cell) if token]
    if not genes:
        raise ValueError("Non ho trovato simboli genici.")
    frame = pd.DataFrame({"gene": genes})
    return normalize_input_columns(frame), "gene_list"
