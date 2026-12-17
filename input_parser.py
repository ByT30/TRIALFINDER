"""Parse text pasted from spreadsheets or simple gene lists."""
from __future__ import annotations

import re
import unicodedata
from io import StringIO

import pandas as pd

from mutation_finder_core import normalize_input_columns


# Keep header aliases in the parser itself. This avoids coupling pasted-table
# recognition to whichever mutation_finder_core.py version happens to be deployed.
# canonical_header removes punctuation, spaces, accents and case differences.
_LOCAL_HEADER_ALIASES = {
    "gene": {"gene", "genesymbol", "symbol", "genename"},
    "cdna": {
        "cdna", "variantecdna", "variantacdna", "variantcdna", "cdnavariant",
        "hgvs_c", "hgvscoding", "codingvariant", "variantcoding",
    },
    "protein": {
        "protein", "varianteaminoacidica", "mutationaa", "proteinvariant",
        "aminoacidvariant", "hgvs_p", "hgvsprotein",
    },
    "vaf": {"vaf", "frequenzaallelica", "allelefrequency", "variantallelefrequency"},
    "classification": {"classificazione", "classification", "clinicalsignificance", "pathogenicity"},
    "escat": {"escat", "escatclassification", "escatlevel", "escatclass"},
}


def _canonical_header(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _has_gene_header(cells: list[str]) -> bool:
    accepted = _LOCAL_HEADER_ALIASES["gene"]
    return any(_canonical_header(cell) in accepted for cell in cells)


def _normalize_table_headers(table: pd.DataFrame) -> pd.DataFrame:
    """Map known Italian/English headers to canonical names before core normalization.

    This is deliberately self-contained so a mixed deployment (new parser with an
    older core module) still recognizes Variant.cDNA, Mutation.AA, etc.
    Empty separator columns are ignored. If duplicate aliases for a field exist,
    non-empty values are coalesced from left to right.
    """
    result = pd.DataFrame(index=table.index)
    for canonical, aliases in _LOCAL_HEADER_ALIASES.items():
        matches = [
            col for col in table.columns
            if _canonical_header(col) in aliases | {canonical}
        ]
        if not matches:
            continue
        values = table[matches[0]].fillna("").astype(str)
        for col in matches[1:]:
            extra = table[col].fillna("").astype(str)
            values = values.where(values.str.strip().ne(""), extra)
        result[canonical] = values
    return normalize_input_columns(result)


def _strip_cell_markup(value: str) -> str:
    """Remove common Markdown wrappers without changing HGVS asterisks."""
    value = str(value or "").strip()
    if len(value) >= 4 and value.startswith("**") and value.endswith("**"):
        value = value[2:-2].strip()
    elif len(value) >= 2 and value.startswith("`") and value.endswith("`"):
        value = value[1:-1].strip()
    return value


def _split_pipe_table(content: str) -> list[list[str]]:
    """Read Markdown/pipe tables, including optional outer pipes and separator rows."""
    rows: list[list[str]] = []
    for line in content.splitlines():
        if "|" not in line:
            continue
        stripped = line.strip()
        if stripped.startswith("|"):
            stripped = stripped[1:]
        if stripped.endswith("|"):
            stripped = stripped[:-1]
        cells = [_strip_cell_markup(cell) for cell in stripped.split("|")]
        # Markdown alignment row, e.g. | :--- | ---: | :---: |
        nonempty = [re.sub(r"\s+", "", cell) for cell in cells if cell.strip()]
        if nonempty and all(re.fullmatch(r":?-{3,}:?", cell) for cell in nonempty):
            continue
        rows.append(cells)

    if not rows:
        return []

    width = max(len(row) for row in rows)
    return [row + [""] * (width - len(row)) for row in rows]


def parse_pasted_input(text: str) -> tuple[pd.DataFrame, str]:
    """Return normalized variants and input mode (``table`` or ``gene_list``).

    Accepted formats:
    - TSV copied from Excel, with a header row (recommended for full NGS profiles)
    - comma/semicolon-delimited table with a header row
    - Markdown/pipe-delimited tables copied from documents or chat
    - gene symbols, one per line or separated by commas/semicolons
    """
    content = str(text or "").strip()
    if not content:
        raise ValueError("Incolla una tabella NGS o una lista di geni.")

    lines = [line for line in content.splitlines() if line.strip()]
    first_line = lines[0] if lines else ""

    # Markdown tables are often copied with pipes and separator rows rather than
    # actual tab characters. Detect them before the ordinary delimiter handling.
    pipe_cells = [cell.strip() for cell in first_line.strip().strip("|").split("|")]
    looks_like_pipe_table = first_line.count("|") >= 2 and _has_gene_header(pipe_cells)
    if looks_like_pipe_table:
        rows = _split_pipe_table(content)
        if not rows or not _has_gene_header(rows[0]):
            raise ValueError("Non riconosco la colonna Gene nella tabella incollata.")
        headers = rows[0]
        data_rows = rows[1:]
        if not data_rows:
            raise ValueError("La tabella contiene le intestazioni ma nessuna variante.")
        table = pd.DataFrame(data_rows, columns=headers)
        normalized = _normalize_table_headers(table)
        return normalized, "table"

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
        normalized = _normalize_table_headers(table)
        return normalized, "table"

    # Without a recognized header, treat input as a simple list only when it is
    # effectively one-column data. Multi-column NGS rows need explicit headers.
    nonempty_counts = (raw.astype(str).apply(lambda col: col.str.strip().ne("")).sum(axis=1))
    if (nonempty_counts > 1).any() and len(raw.index) > 1:
        raise ValueError(
            "La tabella contiene più colonne ma non riconosco l'intestazione Gene. "
            "Incolla anche la riga delle intestazioni (Gene, Variant.cDNA, ecc.)."
        )

    # A single comma/semicolon-separated row is a valid plain gene list.
    raw_cells = [str(value).strip() for value in raw.to_numpy().ravel() if str(value).strip()]
    genes = [token.upper() for cell in raw_cells for token in re.split(r"[\s,;]+", cell) if token]
    if not genes:
        raise ValueError("Non ho trovato simboli genici.")
    frame = pd.DataFrame({"gene": genes})
    return normalize_input_columns(frame), "gene_list"
