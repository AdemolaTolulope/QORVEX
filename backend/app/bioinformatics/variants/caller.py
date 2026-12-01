"""Variant calling and coding-consequence classification.

Variants are called from a global alignment of a reference and an alternate
nucleotide sequence, normalised by left-alignment, and classified against a
coding sequence (CDS) context.

Consequence classes
-------------------
``synonymous``, ``missense``, ``nonsense``, ``start_loss``, ``stop_loss``,
``frameshift``, ``in_frame_insertion``, ``in_frame_deletion``,
``in_frame_delins``, ``5_prime_UTR``, ``3_prime_UTR``, ``non_coding``,
``ambiguous``.

A sequence consequence describes the *molecular* effect on the encoded
protein. It is not a clinical classification and does not establish
pathogenicity.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from app.bioinformatics.sequence.iupac import reverse_complement
from app.bioinformatics.translation.engine import translate
from app.bioinformatics.translation.genetic_code import get_genetic_code
from app.bioinformatics.variants.aligner import AlignmentResult, align_sequences, identity
from app.bioinformatics.variants.grantham import grantham_distance

VARIANT_TYPES = ("snv", "mnv", "insertion", "deletion", "delins")

THREE_LETTER = {
    "A": "Ala", "C": "Cys", "D": "Asp", "E": "Glu", "F": "Phe", "G": "Gly",
    "H": "His", "I": "Ile", "K": "Lys", "L": "Leu", "M": "Met", "N": "Asn",
    "P": "Pro", "Q": "Gln", "R": "Arg", "S": "Ser", "T": "Thr", "V": "Val",
    "W": "Trp", "Y": "Tyr", "*": "Ter", "X": "Xaa",
}

SEVERITY_ORDER = [
    "start_loss",
    "frameshift",
    "nonsense",
    "stop_loss",
    "in_frame_insertion",
    "in_frame_deletion",
    "in_frame_delins",
    "missense",
    "synonymous",
    "ambiguous",
]


@dataclass
class Variant:
    variant_id: str
    variant_type: str
    position: int  # 0-based reference coordinate
    ref: str  # reference allele; "-" for insertions
    alt: str  # alternate allele; "-" for deletions
    length: int  # length of the reference allele (0 for insertions)

    @property
    def display_position(self) -> int:
        """1-based position for display (insertion: base preceding the insertion)."""
        return self.position if self.variant_type == "insertion" else self.position + 1

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["display_position"] = self.display_position
        return payload


@dataclass
class CodingContext:
    """Coding-sequence coordinates on the forward strand of the reference."""

    start: int
    end: int
    strand: str = "+"
    table_id: int = 1
    frame_offset: int = 0
    source: str = "user"
    orf_id: str | None = None
    description: str = ""

    def validate(self, reference_length: int) -> None:
        if self.strand not in ("+", "-"):
            raise ValueError("CodingContext.strand must be '+' or '-'")
        if not (0 <= self.start < self.end <= reference_length):
            raise ValueError(
                f"CDS coordinates [{self.start}, {self.end}) are outside the reference "
                f"sequence of length {reference_length}."
            )
        if self.frame_offset not in (0, 1, 2):
            raise ValueError("frame_offset must be 0, 1 or 2")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def call_variants(ref: str, alt: str, alignment: AlignmentResult) -> list[Variant]:
    """Call variants from an alignment and normalise indels.

    Indels are shifted to their 3'-most equivalent position, following the
    HGVS recommendation, so that reported positions and HGVS expressions are
    stable and reproducible.
    """
    ref_aligned = alignment.ref_aligned
    alt_aligned = alignment.alt_aligned
    n = len(ref_aligned)
    variants: list[Variant] = []
    ref_pos = 0
    index = 0
    while index < n:
        if ref_aligned[index] == alt_aligned[index]:
            ref_pos += 1
            index += 1
            continue
        end = index
        ref_count = 0
        while end < n and ref_aligned[end] != alt_aligned[end]:
            if ref_aligned[end] != "-":
                ref_count += 1
            end += 1
        ref_allele = ref_aligned[index:end].replace("-", "")
        alt_allele = alt_aligned[index:end].replace("-", "")
        start = ref_pos
        ref_pos += ref_count

        if ref_allele and alt_allele:
            if len(ref_allele) == len(alt_allele) == 1:
                variants.append(Variant("", "snv", start, ref_allele, alt_allele, 1))
            elif len(ref_allele) == len(alt_allele):
                variants.append(
                    Variant("", "mnv", start, ref_allele, alt_allele, len(ref_allele))
                )
            else:
                variants.append(
                    Variant("", "delins", start, ref_allele, alt_allele, len(ref_allele))
                )
        elif ref_allele and not alt_allele:
            # HGVS 3' rule: shift the deletion to its 3'-most equivalent position.
            while start + len(ref_allele) < len(ref) and ref[start] == ref[start + len(ref_allele)]:
                start += 1
            variants.append(Variant("", "deletion", start, ref_allele, "-", len(ref_allele)))
        elif alt_allele and not ref_allele:
            # HGVS 3' rule: rotate the inserted sequence while shifting 3'.
            while start < len(ref) and ref[start] == alt_allele[0]:
                alt_allele = alt_allele[1:] + alt_allele[0]
                start += 1
            variants.append(Variant("", "insertion", start, "-", alt_allele, 0))
        index = end

    variants.sort(key=lambda v: (v.position, v.variant_type, v.ref))
    for order, variant in enumerate(variants, start=1):
        variant.variant_id = f"V{order:04d}"
    return variants


def apply_variant(ref: str, variant: Variant) -> str:
    """Return the reference sequence with a single variant applied."""
    if variant.variant_type == "insertion":
        return ref[: variant.position] + variant.alt + ref[variant.position :]
    return (
        ref[: variant.position]
        + ("" if variant.alt == "-" else variant.alt)
        + ref[variant.position + variant.length :]
    )


def _hgvs_genomic(variant: Variant) -> str:
    pos = variant.position + 1
    if variant.variant_type == "snv":
        return f"g.{pos}{variant.ref}>{variant.alt}"
    if variant.variant_type == "mnv":
        end = pos + variant.length - 1
        return f"g.{pos}_{end}delins{variant.alt}"
    if variant.variant_type == "deletion":
        if variant.length == 1:
            return f"g.{pos}del"
        return f"g.{pos}_{pos + variant.length - 1}del"
    if variant.variant_type == "insertion":
        return f"g.{variant.position}_{variant.position + 1}ins{variant.alt}"
    end = pos + variant.length - 1
    return f"g.{pos}_{end}delins{variant.alt}"


def _hgvs_coding(variant: Variant, cds_pos: int) -> str:
    pos = cds_pos + 1
    if variant.variant_type == "snv":
        ref = variant.ref
        alt = variant.alt
        return f"c.{pos}{ref}>{alt}"
    if variant.variant_type == "mnv":
        return f"c.{pos}_{pos + variant.length - 1}delins{variant.alt}"
    if variant.variant_type == "deletion":
        if variant.length == 1:
            return f"c.{pos}del"
        return f"c.{pos}_{pos + variant.length - 1}del"
    if variant.variant_type == "insertion":
        return f"c.{cds_pos}_{cds_pos + 1}ins{variant.alt}"
    return f"c.{pos}_{pos + variant.length - 1}delins{variant.alt}"


def _protein_notation(ref_aa: str, alt_aa: str, position: int) -> str:
    ref3 = THREE_LETTER.get(ref_aa, "Xaa")
    alt3 = THREE_LETTER.get(alt_aa, "Xaa")
    if ref_aa == alt_aa:
        return f"p.{ref3}{position}="
    if alt_aa == "*":
        return f"p.{ref3}{position}Ter"
    if ref_aa == "*":
        return f"p.Ter{position}{alt3}ext*?"
    return f"p.{ref3}{position}{alt3}"


def _to_cds_coords(variant: Variant, context: CodingContext) -> tuple[int, str, str]:
    """Map a variant to coding-strand coordinates.

    Returns ``(cds_pos, ref_allele, alt_allele)`` where ``cds_pos`` is the
    0-based index in the coding-orientation CDS at which the reference allele
    begins (for insertions: the index before which the sequence is inserted).
    """
    ref_allele = "" if variant.ref == "-" else variant.ref
    alt_allele = "" if variant.alt == "-" else variant.alt
    if context.strand == "+":
        return variant.position - context.start, ref_allele, alt_allele
    if variant.variant_type == "insertion":
        cds_pos = context.end - variant.position
    else:
        cds_pos = context.end - (variant.position + variant.length)
    return cds_pos, reverse_complement(ref_allele), reverse_complement(alt_allele)


def _classify_coding(
    variant: Variant,
    ref_cds: str,
    alt_cds: str,
    cds_pos: int,
    ref_allele: str,
    alt_allele: str,
    table_id: int,
) -> dict[str, Any]:
    """Classify a variant that lies inside (or at the boundary of) a CDS."""
    code = get_genetic_code(table_id)
    ref_raw = translate(ref_cds, frame=1, table_id=table_id, trim_stop=False).raw_protein
    alt_raw = translate(alt_cds, frame=1, table_id=table_id, trim_stop=False).raw_protein
    ref_protein = ref_raw[:-1] if ref_raw.endswith("*") else ref_raw
    alt_protein = alt_raw[:-1] if alt_raw.endswith("*") else alt_raw

    result: dict[str, Any] = {
        "ref_protein": ref_protein,
        "alt_protein": alt_protein,
        "ref_protein_length": len(ref_protein),
        "alt_protein_length": len(alt_protein),
        "codon_changes": [],
        "protein_position": None,
        "ref_aa": None,
        "alt_aa": None,
        "ref_codon": None,
        "alt_codon": None,
        "grantham_distance": None,
        "premature_stop": False,
        "premature_stop_position": None,
    }

    delta = len(alt_cds) - len(ref_cds)
    start_codon_ref = ref_cds[:3]
    start_codon_alt = alt_cds[:3]
    ref_is_start = start_codon_ref in code.start_codons
    alt_is_start = start_codon_alt in code.start_codons

    # First differing residue between the two proteins.
    first_diff = None
    limit = min(len(ref_protein), len(alt_protein))
    for index in range(limit):
        if ref_protein[index] != alt_protein[index]:
            first_diff = index
            break
    if first_diff is None and len(ref_protein) != len(alt_protein):
        first_diff = limit
    result["first_changed_protein_position"] = (
        first_diff + 1 if first_diff is not None else None
    )

    # Codon-level details for length-preserving variants.
    if delta == 0:
        for codon_index in range(len(ref_cds) // 3):
            ref_codon = ref_cds[codon_index * 3 : codon_index * 3 + 3]
            alt_codon = alt_cds[codon_index * 3 : codon_index * 3 + 3]
            if ref_codon == alt_codon:
                continue
            ref_aa = code.translate_codon(ref_codon)
            alt_aa = code.translate_codon(alt_codon)
            result["codon_changes"].append(
                {
                    "codon_index": codon_index,
                    "protein_position": codon_index + 1,
                    "ref_codon": ref_codon,
                    "alt_codon": alt_codon,
                    "ref_aa": ref_aa,
                    "alt_aa": alt_aa,
                    "grantham_distance": grantham_distance(ref_aa, alt_aa)
                    if ref_aa not in ("*", "X") and alt_aa not in ("*", "X")
                    else None,
                }
            )

    # Premature stop detection in the alternate translation.
    alt_internal_stop = alt_raw.find("*")
    if alt_internal_stop != -1 and alt_internal_stop < len(alt_raw) - 1:
        result["premature_stop"] = True
        result["premature_stop_position"] = alt_internal_stop + 1

    if ref_is_start and not alt_is_start:
        consequence = "start_loss"
    elif delta == 0:
        changes = result["codon_changes"]
        if not changes:
            consequence = "synonymous"
        else:
            aas = [(c["ref_aa"], c["alt_aa"]) for c in changes]
            if any(r != "*" and a == "*" for r, a in aas):
                consequence = "nonsense"
            elif any(r == "*" and a != "*" for r, a in aas):
                consequence = "stop_loss"
            elif any("X" in (r, a) for r, a in aas):
                consequence = "ambiguous"
            elif all(r == a for r, a in aas):
                consequence = "synonymous"
            else:
                consequence = "missense"
    else:
        ref_terminates = ref_raw.endswith("*")
        alt_terminates = alt_raw.endswith("*")
        if ref_terminates and not alt_terminates and cds_pos + len(ref_allele) >= len(ref_cds) - 3:
            consequence = "stop_loss"
        elif delta % 3 != 0:
            consequence = "frameshift"
        elif delta > 0:
            consequence = "in_frame_insertion"
        elif delta < 0:
            consequence = "in_frame_deletion"
        else:  # pragma: no cover - delta == 0 handled above
            consequence = "in_frame_delins"

    result["consequence"] = consequence

    # Representative codon / residue for display.
    if result["codon_changes"]:
        primary = result["codon_changes"][0]
        result["ref_codon"] = primary["ref_codon"]
        result["alt_codon"] = primary["alt_codon"]
        result["ref_aa"] = primary["ref_aa"]
        result["alt_aa"] = primary["alt_aa"]
        result["protein_position"] = primary["protein_position"]
        result["grantham_distance"] = primary["grantham_distance"]
        result["protein_notation"] = _protein_notation(
            primary["ref_aa"], primary["alt_aa"], primary["protein_position"]
        )
    elif delta != 0 and first_diff is not None:
        result["protein_position"] = first_diff + 1
        ref_aa = ref_protein[first_diff] if first_diff < len(ref_protein) else "-"
        alt_aa = alt_protein[first_diff] if first_diff < len(alt_protein) else "-"
        result["ref_aa"] = ref_aa
        result["alt_aa"] = alt_aa
        pos = first_diff + 1
        if consequence == "frameshift":
            if result["premature_stop_position"] is not None:
                stop_distance = result["premature_stop_position"] - pos + 1
                notation = f"p.{THREE_LETTER.get(ref_aa, 'Xaa')}{pos}fsTer{stop_distance}"
            else:
                notation = f"p.{THREE_LETTER.get(ref_aa, 'Xaa')}{pos}fsTer?"
            result["protein_notation"] = notation
        elif consequence == "in_frame_insertion":
            inserted = alt_protein[first_diff : first_diff + max(0, delta // 3)]
            if inserted:
                left_flank = THREE_LETTER.get(ref_aa, "Xaa") if ref_aa != "-" else ""
                right_flank = (
                    THREE_LETTER.get(ref_protein[first_diff], "Xaa")
                    if first_diff < len(ref_protein)
                    else ""
                )
                if left_flank and right_flank:
                    result["protein_notation"] = (
                        f"p.{left_flank}{pos}_{right_flank}{pos + 1}ins{inserted}"
                    )
                else:
                    result["protein_notation"] = f"p.{pos}_{pos + 1}ins{inserted}"
            else:
                result["protein_notation"] = None
        elif consequence == "in_frame_deletion":
            deleted = ref_protein[first_diff : first_diff + max(0, -delta // 3)]
            if len(deleted) == 1:
                result["protein_notation"] = f"p.{THREE_LETTER.get(deleted[0], 'Xaa')}{pos}del"
            else:
                result["protein_notation"] = f"p.{pos}_{pos + len(deleted) - 1}del"
        elif consequence == "stop_loss":
            result["protein_notation"] = f"p.Ter{pos}{THREE_LETTER.get(alt_aa, 'Xaa')}ext*?"
        else:
            result["protein_notation"] = None
    else:
        result["protein_notation"] = None

    return result


def annotate_variants(
    variants: list[Variant], ref: str, context: CodingContext | None
) -> list[dict[str, Any]]:
    """Attach coding consequences and notations to called variants."""
    annotated: list[dict[str, Any]] = []
    for variant in variants:
        payload = variant.to_dict()
        payload["hgvs_genomic"] = _hgvs_genomic(variant)
        payload["ref_protein"] = None
        payload["alt_protein"] = None
        payload["consequence"] = "non_coding"
        payload["location"] = "non_coding"

        if context is None:
            payload["notes"] = ["No coding-sequence context was supplied; consequence not classified."]
            annotated.append(payload)
            continue

        variant_end = variant.position + variant.length
        if variant.variant_type == "insertion":
            inside = context.start < variant.position < context.end
            overlaps = inside
        else:
            overlaps = variant.position < context.end and variant_end > context.start

        if not overlaps:
            if variant.position < context.start:
                payload["location"] = "5_prime_UTR" if context.strand == "+" else "3_prime_UTR"
            else:
                payload["location"] = "3_prime_UTR" if context.strand == "+" else "5_prime_UTR"
            payload["consequence"] = payload["location"]
            payload["notes"] = ["Variant lies outside the annotated coding sequence."]
            annotated.append(payload)
            continue

        payload["location"] = "cds"
        cds_pos, ref_allele, alt_allele = _to_cds_coords(variant, context)
        payload["cds_position"] = cds_pos + 1
        payload["hgvs_coding"] = _hgvs_coding(variant, cds_pos)

        ref_cds = ref[context.start : context.end]
        if context.strand == "-":
            ref_cds = reverse_complement(ref_cds)
        ref_cds = ref_cds[context.frame_offset :]

        alt_full = apply_variant(ref, variant)
        delta = len(alt_full) - len(ref)
        new_start = context.start + (delta if variant.position < context.start else 0)
        new_end = context.end + (delta if variant.position < context.end else 0)
        alt_cds = alt_full[new_start:new_end]
        if context.strand == "-":
            alt_cds = reverse_complement(alt_cds)
        alt_cds = alt_cds[context.frame_offset :]

        classification = _classify_coding(
            variant, ref_cds, alt_cds, cds_pos, ref_allele, alt_allele, context.table_id
        )
        payload.update(classification)
        payload["boundary_spanning"] = not (
            variant.position >= context.start and variant_end <= context.end
        )
        notes: list[str] = []
        if payload["boundary_spanning"]:
            notes.append(
                "The variant spans a coding-sequence boundary; the classification is "
                "based on the resulting coding region and should be reviewed."
            )
        if classification.get("premature_stop"):
            notes.append(
                f"A premature stop codon appears at alternate protein position "
                f"{classification['premature_stop_position']}."
            )
        payload["notes"] = notes
        annotated.append(payload)
    return annotated


def _auto_context(ref: str, table_id: int) -> CodingContext | None:
    """Select the highest-scoring complete ORF as a candidate coding context."""
    from app.bioinformatics.orf.detector import ORFConfig, detect_orfs

    config = ORFConfig(
        min_length_nt=90,
        table_id=table_id,
        start_codons="atg",
        include_partial=False,
        include_nested=False,
        max_orfs=200,
    )
    result = detect_orfs(ref, config)
    complete = [orf for orf in result.orfs if orf["is_complete"]]
    if not complete:
        return None
    best = complete[0]
    return CodingContext(
        start=best["start"],
        end=best["end"],
        strand=best["strand"],
        table_id=table_id,
        frame_offset=0,
        source="auto",
        orf_id=best["orf_id"],
        description=(
            "Automatically selected candidate CDS (highest QORVEX ORF score among complete "
            "ORFs). Verify the gene model before interpreting consequences."
        ),
    )


def analyze_variants(
    ref: str,
    alt: str,
    context: CodingContext | None = None,
    auto_detect_cds: bool = True,
    table_id: int = 1,
    display_columns: int = 4000,
) -> dict[str, Any]:
    """Full variant analysis: alignment, calling, normalisation and consequences."""
    ref = ref.upper().replace("U", "T")
    alt = alt.upper().replace("U", "T")
    notes: list[str] = []
    if len(ref) == 0 or len(alt) == 0:
        raise ValueError("Reference and alternate sequences must be non-empty.")

    alignment = align_sequences(ref, alt)
    variants = call_variants(ref, alt, alignment)
    notes.extend(alignment.warnings)

    if context is None and auto_detect_cds:
        context = _auto_context(ref, table_id)
        if context is None:
            notes.append(
                "No complete open reading frame was detected in the reference sequence; "
                "coding consequences were not classified."
            )
    if context is not None:
        context.validate(len(ref))

    annotated = annotate_variants(variants, ref, context)

    by_type: dict[str, int] = {}
    by_consequence: dict[str, int] = {}
    for variant in annotated:
        by_type[variant["variant_type"]] = by_type.get(variant["variant_type"], 0) + 1
        by_consequence[variant["consequence"]] = by_consequence.get(variant["consequence"], 0) + 1

    ref_protein = next((v["ref_protein"] for v in annotated if v.get("ref_protein")), None)
    alt_protein = next((v["alt_protein"] for v in annotated if v.get("alt_protein")), None)

    return {
        "reference_length": len(ref),
        "alternate_length": len(alt),
        "alignment": alignment.to_dict(include_sequences=True),
        "identity": identity(alignment),
        "variants": annotated,
        "summary": {
            "total_variants": len(annotated),
            "by_type": by_type,
            "by_consequence": by_consequence,
            "snv_count": by_type.get("snv", 0),
            "insertion_count": by_type.get("insertion", 0),
            "deletion_count": by_type.get("deletion", 0),
            "mnv_count": by_type.get("mnv", 0),
            "delins_count": by_type.get("delins", 0),
        },
        "coding_context": context.to_dict() if context else None,
        "protein": {
            "reference": ref_protein,
            "alternate": alt_protein,
            "reference_length": len(ref_protein) if ref_protein else 0,
            "alternate_length": len(alt_protein) if alt_protein else 0,
        },
        "notes": notes,
        "disclaimer": (
            "Consequences describe the molecular effect on the encoded protein sequence. "
            "They do not establish pathogenicity, clinical significance or gene expression."
        ),
        "display_columns": display_columns,
    }


__all__ = [
    "CodingContext",
    "SEVERITY_ORDER",
    "VARIANT_TYPES",
    "Variant",
    "analyze_variants",
    "annotate_variants",
    "apply_variant",
    "call_variants",
]
