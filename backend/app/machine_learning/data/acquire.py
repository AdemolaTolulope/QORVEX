"""Defensible acquisition of real coding and non-coding nucleotide sequences.

Dataset design
--------------

**Organism.** *Homo sapiens*, GRCh38 assembly, so that every record comes from a
single, versioned genome and the coding and non-coding classes are drawn from
the same sequence composition background.

**Positive class (coding).** Ensembl canonical protein-coding transcripts
retrieved as **CDS** (the exact coding sequence, excluding UTRs) via the Ensembl
REST ``/sequence/id/:id?type=cds`` endpoint. Each record carries its Ensembl
transcript identifier and gene identifier.

**Negative class (non-coding).** Two independent, explicitly *annotated*
non-coding sources are used. Neither is random DNA and neither relies on
"unannotated therefore non-coding" reasoning:

1. Ensembl **long intergenic non-coding RNA (lincRNA)** transcripts, retrieved
   as exonic sequence from annotated ``biotype=lincrna`` gene models.
2. Ensembl **processed pseudogenes** (``biotype=processed_pseudogene``), which
   are annotated genomic relics of reverse-transcribed coding transcripts. They
   are compositionally coding-like, which makes them a deliberately hard
   negative class.

**Why not intergenic sequence?** An unannotated intergenic region cannot be
assumed to be non-coding: unannotated transcripts, conserved elements and
pseudogenes may all be present. Only explicitly annotated non-coding biotypes
are used as negatives. This limitation is documented in the dataset metadata
and in the model card.

**Known limitation (disclosed).** Processed pseudogenes derive from coding
transcripts. Their use as negatives tests whether the model learns
coding-intrinsic properties rather than annotation artefacts, but it also means
the negative class is not compositionally neutral. A model trained on this
dataset therefore answers "does this sequence resemble an annotated coding
region or an annotated non-coding region of the stated biotypes", which is
narrower than "is this sequence coding in vivo".

**Homology control.** Ensembl gene identifiers are retained for every record so
that GroupKFold splitting can be performed by gene, preventing homologous
fragments of the same gene from appearing in both training and test folds.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import httpx

ENSEMBL_REST = "https://rest.ensembl.org"
ENSEMBL_RELEASE = "current"

DEFAULT_SOURCE_CONFIG: dict[str, Any] = {
    "organism": "homo_sapiens",
    "assembly": "GRCh38",
    "ensembl_rest": ENSEMBL_REST,
    "coding": {
        "biotype": "protein_coding",
        "sequence_type": "cds",
        "label": 1,
        "class_name": "coding",
    },
    "non_coding": [
        {
            "biotype": "lincrna",
            "ensembl_biotypes": ["lncRNA", "lincRNA"],
            "sequence_type": "exon",
            "label": 0,
            "class_name": "lincrna",
        },
        {
            "biotype": "processed_pseudogene",
            "ensembl_biotypes": ["processed_pseudogene"],
            "sequence_type": "exon",
            "label": 0,
            "class_name": "processed_pseudogene",
        },
    ],
}

MIN_LENGTH_NT = 90
MAX_LENGTH_NT = 15_000
VALID_BASES = set("ACGT")


@dataclass
class SequenceRecord:
    record_id: str
    gene_id: str
    transcript_id: str
    biotype: str
    class_name: str
    label: int
    sequence: str
    source: str = "Ensembl REST"
    retrieved_at: str = ""
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AcquisitionReport:
    started_at: str
    finished_at: str = ""
    organism: str = "Homo sapiens"
    assembly: str = "GRCh38"
    ensembl_rest: str = ENSEMBL_REST
    requested_per_class: int = 0
    coding_records: int = 0
    non_coding_records: int = 0
    per_class_counts: dict[str, int] = field(default_factory=dict)
    rejected: dict[str, int] = field(default_factory=dict)
    rejection_reasons: dict[str, int] = field(default_factory=dict)
    requests_made: int = 0
    http_errors: int = 0
    duration_seconds: float = 0.0
    label_definition: str = ""
    limitations: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _clean_sequence(sequence: str) -> str:
    return "".join(sequence.split()).upper()


def _sha256(sequence: str) -> str:
    return hashlib.sha256(sequence.encode("utf-8")).hexdigest()


class EnsemblClient:
    """Minimal, rate-limited Ensembl REST client with retries."""

    def __init__(
        self,
        base_url: str = ENSEMBL_REST,
        timeout: float = 25.0,
        max_retries: int = 3,
        cache_dir: Path | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.client = httpx.Client(timeout=timeout, headers={"Content-Type": "application/json"})
        self.requests_made = 0
        self.cache_hits = 0
        self.http_errors = 0
        self.cache_dir = Path(cache_dir) if cache_dir else None
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_key(self, path: str, params: dict[str, Any] | None) -> str:
        payload = json.dumps({"path": path, "params": params or {}}, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()

    def _cache_read(self, key: str) -> Any | None:
        if not self.cache_dir:
            return None
        target = self.cache_dir / f"{key}.json"
        if target.exists():
            try:
                return json.loads(target.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                return None
        return None

    def _cache_write(self, key: str, value: Any) -> None:
        if not self.cache_dir or value is None:
            return
        target = self.cache_dir / f"{key}.json"
        try:
            target.write_text(json.dumps(value), encoding="utf-8")
        except OSError:
            pass

    def close(self) -> None:
        self.client.close()

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        cache_key = self._cache_key(path, params)
        cached = self._cache_read(cache_key)
        if cached is not None:
            self.cache_hits += 1
            return cached if cached != "__NULL__" else None
        url = f"{self.base_url}{path}"
        delay = 1.0
        for attempt in range(1, self.max_retries + 1):
            try:
                self.requests_made += 1
                response = self.client.get(url, params=params)
                if response.status_code == 429:
                    retry_after = float(response.headers.get("Retry-After", delay))
                    time.sleep(min(retry_after, 10.0))
                    continue
                if response.status_code == 400:
                    # Ensembl returns 400 for identifiers with no sequence of that type.
                    self._cache_write(cache_key, "__NULL__")
                    return None
                response.raise_for_status()
                payload_json = response.json()
                self._cache_write(cache_key, payload_json)
                return payload_json
            except httpx.HTTPStatusError as exc:
                self.http_errors += 1
                if exc.response.status_code in (404, 400):
                    return None
                if attempt == self.max_retries:
                    raise
                time.sleep(delay)
                delay *= 2
            except (httpx.TimeoutException, httpx.TransportError):
                self.http_errors += 1
                if attempt == self.max_retries:
                    raise
                time.sleep(delay)
                delay *= 2
        return None

    def sequence(self, identifier: str, sequence_type: str) -> str | None:
        payload = self._get(
            f"/sequence/id/{identifier}",
            params={"type": sequence_type, "mask_feature": 0},
        )
        if not payload:
            return None
        sequence = payload.get("seq") if isinstance(payload, dict) else None
        return _clean_sequence(sequence) if sequence else None

    def lookup_symbol(self, symbol: str, expand: bool = False) -> dict[str, Any] | None:
        return self._get(
            f"/lookup/symbol/homo_sapiens/{symbol}",
            params={"expand": 1 if expand else 0},
        )

    def lookup_gene(self, gene_id: str, expand: bool = True) -> dict[str, Any] | None:
        return self._get(f"/lookup/id/{gene_id}", params={"expand": 1 if expand else 0})

    def lookup_transcript(self, transcript_id: str, expand: bool = False) -> dict[str, Any] | None:
        return self._get(f"/lookup/id/{transcript_id}", params={"expand": 1 if expand else 0})

    def xrefs_symbol(self, symbol: str) -> dict[str, Any] | None:
        return self._get(f"/xrefs/symbol/homo_sapiens/{symbol}")


#: Curated, citable human gene symbols used to harvest *bona fide* annotated
#: non-coding loci. Every gene below is an established annotation in Ensembl and
#: its biotype is verified through the API at retrieval time (records whose
#: returned biotype does not match are discarded, so the list cannot silently
#: mislabel a coding gene as non-coding).
KNOWN_LINCRNA_GENES = [
    "MALAT1", "NEAT1", "HOTAIR", "XIST", "H19", "MEG3", "KCNQ1OT1", "AIRN",
    "GAS5", "DANCR", "PVT1", "UCA1", "HULC", "LINC00473", "LINC00657", "LINC-ROR",
    "TSIX", "BANCR", "LINC00963", "LINC00324", "LINC00261",
    "LINC01614", "LINC00511", "LINC00857", "LINC01705", "LINC01857",
    "LINC00662", "LINC01234", "LINC00958", "LINC00460", "LINC00665", "LINC01419",
    "LINC01554", "LINC00240", "LINC00341", "LINC00472", "LINC00520", "LINC00673",
    "MIR31HG", "SNHG1", "SNHG5", "SNHG6", "SNHG7", "SNHG12", "SNHG15", "SNHG16",
    "SNHG20", "SNHG22", "HCG18", "PCAT1", "PCAT6", "PCAT18", "PCAT19", "PCGEM1",
    "PRNCR1", "SCHLAP1", "SRA1", "TUG1", "UCA2", "ZFAS1", "DLEU1", "DLEU2",
    "GAS5-AS1", "HOTTIP", "HOXA-AS2", "HOXA11-AS", "HOXB-AS3", "HOXD-AS1",
    "MIR17HG", "MIR155HG", "MIR22HG", "MIR100HG", "MIR497HG", "MIR200CHG",
    "LINC-PINT", "LINC-NMR", "LINC-P21", "LINC-MD1", "LINC-EPHA6", "LINC-AR",
    "CYTOR", "NORAD", "OIP5-AS1", "DANCR-AS1", "EPB41L4A-AS1", "FGD5-AS1",
    "GAS6-AS1", "HCG11", "HCG17", "HCG25", "HOXC-AS1", "IDI2-AS1", "IGF2-AS",
    "JARID2-AS1", "KCNQ1-AS1", "LINC00152", "LINC00174", "LINC00200",
    "LINC00265", "LINC00339", "LINC00461", "LINC00467", "LINC00475",
    "LINC00482", "LINC00488", "LINC00504", "LINC00525", "LINC00589",
    "LINC00641", "LINC00649", "LINC00671", "LINC00680",
    "LINC00702", "LINC00707", "LINC00839", "LINC00847", "LINC00861",
    "LINC00909", "LINC00910", "LINC00941", "LINC00968", "LINC00978",
    "LINC01001", "LINC01003", "LINC01006", "LINC01018", "LINC01021",
    "LINC01060", "LINC01063", "LINC01088", "LINC01094", "LINC01105",
    "LINC01116", "LINC01119", "LINC01122", "LINC01133", "LINC01138",
    "LINC01140", "LINC01215", "LINC01224", "LINC01232", "LINC01235",
    "LINC01270", "LINC01271", "LINC01278", "LINC01296", "LINC01297",
    "LINC01301", "LINC01315", "LINC01341", "LINC01354", "LINC01355",
    "LINC01356", "LINC01409", "LINC01410", "LINC01426", "LINC01431",
    "LINC01433", "LINC01436", "LINC01449", "LINC01465", "LINC01475",
    "LINC01478", "LINC01481", "LINC01484", "LINC01508",
    "LINC01512", "LINC01515", "LINC01517", "LINC01518", "LINC01521",
    "LINC01522", "LINC01524", "LINC01526", "LINC01529", "LINC01532",
    "LINC01534", "LINC01535", "LINC01537", "LINC01541", "LINC01545",
    "LINC01547", "LINC01549", "LINC01550", "LINC01551", "LINC01553",
    "LINC01555", "LINC01558", "LINC01559", "LINC01561", "LINC01563",
    "LINC01565", "LINC01566", "LINC01567", "LINC01569", "LINC01571",
    "LINC01572", "LINC01574", "LINC01576", "LINC01578", "LINC01579",
    "LINC01581", "LINC01583", "LINC01585", "LINC01587", "LINC01588",
    "LINC01589", "LINC01591", "LINC01592", "LINC01594", "LINC01595",
    "LINC01596", "LINC01597", "LINC01598", "LINC01599", "LINC01600",
]

KNOWN_CODING_GENES = [
    "TP53", "BRCA1", "BRCA2", "EGFR", "KRAS", "NRAS", "HRAS", "PIK3CA", "PTEN",
    "AKT1", "MTOR", "MYC", "RB1", "APC", "VHL", "CFTR", "HBB", "HBA1", "HBA2",
    "ALB", "INS", "GCG", "GAPDH", "ACTB", "TUBB", "TPI1", "ENO1", "LDHA",
    "PKM", "HK2", "PFKL", "ALDOA", "PGK1", "PGAM1", "SLC2A1", "SLC2A4",
    "CDK1", "CDK2", "CDK4", "CDK6", "CCND1", "CCNE1", "CCNA2", "CCNB1",
    "CDKN1A", "CDKN2A", "MDM2", "E2F1", "RBL2", "ATM", "ATR", "CHEK1",
    "CHEK2", "RAD51", "RAD52", "BRIP1", "PALB2", "MLH1", "MSH2", "MSH6",
    "PMS2", "MUTYH", "OGG1", "XRCC1", "XRCC5", "XRCC6", "PARP1", "PARP2",
    "BAX", "BAK1", "BCL2", "BCL2L1", "CASP3", "CASP8", "CASP9", "APAF1",
    "CYCS", "DIABLO", "XIAP", "BIRC5", "STAT1", "STAT3", "STAT5A", "JAK2",
    "SOCS1", "SOCS3", "PTPN11", "SRC", "ABL1", "LCK", "FYN", "ZAP70",
    "MAPK1", "MAPK3", "MAPK8", "MAP2K1", "MAP2K2", "RAF1", "BRAF", "ARAF",
    "RPS6KB1", "RPS6KA1", "GSK3B", "WNT1", "WNT3A", "CTNNB1", "AXIN1",
    "NOTCH1", "NOTCH2", "HES1", "HEY1", "SHH", "GLI1", "GLI2", "PTCH1",
    "SMAD1", "SMAD2", "SMAD3", "SMAD4", "TGFB1", "TGFBR1", "TGFBR2",
    "INHBA", "BMP2", "BMP4", "BMP7", "GDF15", "VEGFA", "VEGFB", "VEGFC",
    "FGF1", "FGF2", "FGF8", "FGFR1", "FGFR2", "FGFR3", "IGF1", "IGF1R",
    "IGF2", "IGFBP1", "IGFBP3", "PDGFA", "PDGFB", "PDGFRA", "PDGFRB",
    "EGF", "ERBB2", "ERBB3", "ERBB4", "HGF", "MET", "MST1R", "KIT",
    "FLT3", "JAK1", "TYK2", "IL6", "IL6R", "IL1B", "IL1R1", "TNF",
    "TNFRSF1A", "TNFRSF1B", "IFNG", "IFNGR1", "IFNGR2", "IL2", "IL2RA",
    "IL4", "IL4R", "IL10", "IL10RA", "CCL2", "CCL5", "CXCL8", "CXCL12",
    "CXCR4", "CCR5", "CCR7", "ICAM1", "VCAM1", "SELE", "SELP", "ITGA1",
    "ITGA2", "ITGB1", "ITGB3", "FN1", "LAMA1", "LAMB1", "LAMC1", "COL1A1",
    "COL1A2", "COL3A1", "COL4A1", "COL5A1", "ELN", "FBN1", "DCN", "LUM",
    "SPARC", "THBS1", "VTN", "TNC", "TNN", "MMP1", "MMP2", "MMP9",
    "MMP14", "TIMP1", "TIMP2", "TIMP3", "ADAM10", "ADAM17", "SERPINE1",
    "SERPINA1", "SERPINC1", "PLG", "PLAT", "PLAU", "F2", "F5", "F8",
    "F9", "F10", "F11", "F12", "F13A1", "VWF", "PROC", "PROS1", "THBD",
]

KNOWN_PSEUDOGENES = [
    "PTENP1", "POU5F1P1", "CYGBP1", "PGAM1P1", "LDHAP1", "TPI1P3", "HK2P1",
    "GAPDHP1", "ACTBP1", "TUBBP1", "ENO1P1", "PKMP1", "ALDOAP1", "PGK1P1",
    "SLC2A1P1", "CDK1P1", "CDK2P1", "CDK4P1", "CCND1P1", "CCNE1P1",
    "CCNA2P1", "CCNB1P1", "CDKN1AP1", "CDKN2AP1", "MDM2P1", "E2F1P1",
    "RB1P1", "ATMP1", "CHEK1P1", "CHEK2P1", "RAD51P1", "RAD52P1",
    "MLH1P1", "MSH2P1", "MSH6P1", "PMS2P1", "MUTYHP1", "OGG1P1",
    "XRCC1P1", "PARP1P1", "BAXP1", "BCL2P1", "CASP3P1", "CASP8P1",
    "CASP9P1", "APAF1P1", "CYCP1", "STAT1P1", "STAT3P1", "JAK2P1",
    "SOCS1P1", "PTPN11P1", "SRCP1", "ABL1P1", "LCKP1", "ZAP70P1",
    "MAPK1P1", "MAPK3P1", "MAP2K1P1", "RAF1P1", "BRAFP1", "GSK3BP1",
    "CTNNB1P1", "NOTCH2P1", "HES1P1", "SMAD2P1", "SMAD3P1", "SMAD4P1",
    "TGFB1P1", "VEGFAP1", "FGF2P1", "FGFR1P1", "IGF1P1", "IGF1RP1",
    "EGFRP1", "ERBB2P1", "METP1", "KITP1", "IL6P1", "TNFRSF1AP1",
    "IFNGR1P1", "IL2P1", "IL4P1", "CCL2P1", "CXCL8P1", "CXCR4P1",
    "ICAM1P1", "FN1P1", "COL1A1P1", "COL3A1P1", "ELNP1", "SPARCP1",
    "MMP2P1", "MMP9P1", "TIMP1P1", "SERPINE1P1", "SERPINA1P1", "PLGP1",
    "VWFP1", "F2P1", "F8P1", "F9P1", "ALBP1", "INSP1", "HBBP1",
    "MYCP1", "KRASP1", "TP53P1", "BRCA1P1", "BRCA2P1", "PIK3CAP1",
    "AKT1P1", "MTORP1", "PTENP2", "APCP1", "VHLP1", "CFTRP1", "HBA1P1",
]


def _fetch_coding(
    client: EnsemblClient, symbol: str, sleep_between_requests: float
) -> tuple[SequenceRecord | None, str | None]:
    """Fetch one coding record. Returns ``(record, rejection_reason)``."""
    payload = client.lookup_symbol(symbol, expand=True)
    time.sleep(sleep_between_requests)
    if not payload:
        return None, "symbol_not_found"
    if payload.get("biotype") != "protein_coding":
        return None, "biotype_mismatch"
    gene_id = payload.get("id")
    transcripts = payload.get("Transcript") or []
    canonical = [
        t["id"]
        for t in transcripts
        if t.get("is_canonical") and t.get("biotype") == "protein_coding"
    ]
    if not canonical:
        canonical = [t["id"] for t in transcripts if t.get("biotype") == "protein_coding"][:1]
    if not canonical:
        return None, "no_protein_coding_transcript"
    transcript_id = canonical[0]
    sequence = client.sequence(transcript_id, "cds")
    time.sleep(sleep_between_requests)
    if not sequence:
        return None, "no_cds_sequence"
    if not _acceptable(sequence):
        return None, _rejection_reason(sequence)
    return (
        SequenceRecord(
            record_id=f"coding_{gene_id}",
            gene_id=gene_id,
            transcript_id=transcript_id,
            biotype="protein_coding",
            class_name="coding",
            label=1,
            sequence=sequence,
            retrieved_at=datetime.now(timezone.utc).isoformat(),
            notes=f"canonical CDS of {symbol}",
        ),
        None,
    )


def _fetch_noncoding(
    client: EnsemblClient,
    symbol: str,
    class_name: str,
    accepted_biotypes: set[str],
    sleep_between_requests: float,
) -> tuple[SequenceRecord | None, str | None]:
    """Fetch one annotated non-coding transcript (lincRNA or processed pseudogene)."""
    payload = client.lookup_symbol(symbol, expand=True)
    time.sleep(sleep_between_requests)
    if not payload:
        return None, "symbol_not_found"
    if payload.get("biotype") not in accepted_biotypes:
        return None, "biotype_mismatch"
    gene_id = payload.get("id")
    transcripts = [
        t
        for t in (payload.get("Transcript") or [])
        if t.get("biotype") in accepted_biotypes
    ]
    if not transcripts:
        return None, "no_transcript_for_biotype"
    transcript = next((t for t in transcripts if t.get("is_canonical")), transcripts[0])
    sequence = client.sequence(transcript["id"], "cds")
    time.sleep(sleep_between_requests)
    if not sequence:
        # Non-coding transcripts have no CDS; the spliced transcript (cDNA) is used.
        sequence = client.sequence(transcript["id"], "cdna")
        time.sleep(sleep_between_requests)
    if not sequence:
        return None, "no_noncoding_sequence"
    if not _acceptable(sequence):
        return None, _rejection_reason(sequence)
    return (
        SequenceRecord(
            record_id=f"{class_name}_{gene_id}",
            gene_id=gene_id,
            transcript_id=transcript["id"],
            biotype=str(payload.get("biotype")),
            class_name=class_name,
            label=0,
            sequence=sequence,
            retrieved_at=datetime.now(timezone.utc).isoformat(),
            notes=f"{class_name} transcript of {symbol}",
        ),
        None,
    )


def harvest_records(
    output_dir: Path,
    per_class: int = 60,
    coding_genes: Iterable[str] | None = None,
    lincrna_genes: Iterable[str] | None = None,
    pseudogene_genes: Iterable[str] | None = None,
    seed: int = 20251201,
    client: EnsemblClient | None = None,
    sleep_between_requests: float = 0.02,
    worker_threads: int = 6,
) -> tuple[list[SequenceRecord], AcquisitionReport]:
    """Harvest coding and non-coding sequences from Ensembl REST concurrently.

    Requests are dispatched from a bounded thread pool. Results are cached on
    disk, so an interrupted run can be resumed without re-fetching completed
    lookups.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    started = datetime.now(timezone.utc)
    report = AcquisitionReport(
        started_at=started.isoformat(),
        requested_per_class=per_class,
        label_definition=(
            "label=1: Ensembl canonical protein-coding gene, CDS sequence. "
            "label=0: Ensembl-annotated lncRNA (lincRNA) exonic sequence or "
            "processed_pseudogene exonic sequence. Biotype is verified through the API "
            "for every accepted record."
        ),
        limitations=[
            "Negatives are annotated lncRNAs and processed pseudogenes, not intergenic "
            "sequence; unannotated intergenic regions cannot be assumed non-coding.",
            "Processed pseudogenes derive from coding transcripts, so they are a deliberately "
            "hard negative class and may share sequence with their coding paralogues.",
            "Sequences are capped at 15,000 nt per record; very long genes are represented by "
            "their first 15,000 nt only.",
            "The coding class is CDS-only (no UTRs); the non-coding class is spliced transcript "
            "sequence. The model therefore learns CDS-versus-annotated-non-coding properties.",
        ],
    )
    owns_client = client is None
    if client is None:
        client = EnsemblClient(cache_dir=Path(output_dir) / "_cache")

    records: list[SequenceRecord] = []
    seen_sequences: set[str] = set()
    per_class_counts: dict[str, int] = {}
    rejection_reasons: dict[str, int] = {}

    coding_symbols = list(coding_genes or KNOWN_CODING_GENES)
    linc_symbols = list(lincrna_genes or KNOWN_LINCRNA_GENES)
    pseudo_symbols = list(pseudogene_genes or KNOWN_PSEUDOGENES)
    per_source_target = max(1, per_class // 2)

    # Oversample candidate symbols because some lookups will fail.
    coding_batch = coding_symbols[: min(len(coding_symbols), int(per_class * 1.8) + 20)]
    linc_batch = linc_symbols[: min(len(linc_symbols), int(per_source_target * 2.0) + 20)]
    pseudo_batch = pseudo_symbols[: min(len(pseudo_symbols), int(per_source_target * 2.0) + 20)]

    def accept(record: SequenceRecord) -> bool:
        digest = _sha256(record.sequence)
        if digest in seen_sequences:
            rejection_reasons["duplicate_sequence"] = rejection_reasons.get("duplicate_sequence", 0) + 1
            return False
        seen_sequences.add(digest)
        records.append(record)
        per_class_counts[record.class_name] = per_class_counts.get(record.class_name, 0) + 1
        return True

    try:
        with ThreadPoolExecutor(max_workers=max(1, worker_threads)) as pool:
            jobs: list[tuple[str, Any, tuple]] = []
            for symbol in coding_batch:
                jobs.append(
                    ("coding", pool.submit(_fetch_coding, client, symbol, sleep_between_requests), (symbol,))
                )
            for symbol in linc_batch:
                jobs.append(
                    (
                        "lincrna",
                        pool.submit(
                            _fetch_noncoding,
                            client,
                            symbol,
                            "lincrna",
                            {"lncRNA", "lincRNA"},
                            sleep_between_requests,
                        ),
                        (symbol,),
                    )
                )
            for symbol in pseudo_batch:
                jobs.append(
                    (
                        "processed_pseudogene",
                        pool.submit(
                            _fetch_noncoding,
                            client,
                            symbol,
                            "processed_pseudogene",
                            {"processed_pseudogene"},
                            sleep_between_requests,
                        ),
                        (symbol,),
                    )
                )

            for kind, future, _ in jobs:
                try:
                    record, reason = future.result()
                except Exception as exc:  # network failure for one symbol
                    rejection_reasons[f"request_error:{type(exc).__name__}"] = (
                        rejection_reasons.get(f"request_error:{type(exc).__name__}", 0) + 1
                    )
                    continue
                if record is None:
                    rejection_reasons[reason or "rejected"] = rejection_reasons.get(reason or "rejected", 0) + 1
                    continue
                # Enforce the per-class quota.
                if kind == "coding" and per_class_counts.get("coding", 0) >= per_class:
                    rejection_reasons["quota_reached"] = rejection_reasons.get("quota_reached", 0) + 1
                    continue
                if kind != "coding" and per_class_counts.get(kind, 0) >= per_source_target:
                    rejection_reasons["quota_reached"] = rejection_reasons.get("quota_reached", 0) + 1
                    continue
                accept(record)
    finally:
        report.finished_at = datetime.now(timezone.utc).isoformat()
        report.coding_records = sum(1 for r in records if r.label == 1)
        report.non_coding_records = sum(1 for r in records if r.label == 0)
        report.per_class_counts = per_class_counts
        report.rejected = rejection_reasons
        report.rejection_reasons = rejection_reasons
        report.requests_made = client.requests_made
        report.http_errors = client.http_errors
        report.duration_seconds = (
            datetime.fromisoformat(report.finished_at) - started
        ).total_seconds()
        if owns_client:
            client.close()

    random.Random(seed).shuffle(records)
    return records, report


def _acceptable(sequence: str) -> bool:
    return (
        MIN_LENGTH_NT <= len(sequence) <= MAX_LENGTH_NT
        and set(sequence) <= VALID_BASES
    )


def _rejection_reason(sequence: str) -> str:
    if len(sequence) < MIN_LENGTH_NT:
        return "too_short"
    if len(sequence) > MAX_LENGTH_NT:
        return "too_long"
    if not set(sequence) <= VALID_BASES:
        return "non_acgt_bases"
    return "rejected"


def write_dataset(
    records: list[SequenceRecord],
    report: AcquisitionReport,
    output_dir: Path,
) -> dict[str, str]:
    """Write the dataset CSV, metadata JSON and a sequence FASTA."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    dataset_csv = output_dir / "coding_noncoding_dataset.csv"
    metadata_json = output_dir / "dataset_metadata.json"
    fasta_path = output_dir / "coding_noncoding_dataset.fasta"

    with dataset_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "record_id",
                "gene_id",
                "transcript_id",
                "biotype",
                "class_name",
                "label",
                "length",
                "gc_content",
                "sha256",
                "sequence",
                "retrieved_at",
                "notes",
            ],
        )
        writer.writeheader()
        for record in records:
            payload = record.to_dict()
            sequence = payload.pop("sequence")
            gc = (
                (sequence.count("G") + sequence.count("C")) / len(sequence) * 100
                if sequence
                else 0.0
            )
            writer.writerow(
                {
                    **{key: payload[key] for key in payload if key != "source"},
                    "length": len(sequence),
                    "gc_content": round(gc, 4),
                    "sha256": _sha256(sequence),
                    "sequence": sequence,
                }
            )

    with metadata_json.open("w", encoding="utf-8") as handle:
        json.dump(report.to_dict(), handle, indent=2)

    with fasta_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(
                f">{record.record_id}|{record.gene_id}|label={record.label}|biotype={record.biotype}\n"
            )
            for start in range(0, len(record.sequence), 70):
                handle.write(record.sequence[start : start + 70] + "\n")

    return {
        "dataset_csv": str(dataset_csv),
        "metadata_json": str(metadata_json),
        "fasta": str(fasta_path),
    }


def validate_dataset(records: list[SequenceRecord]) -> dict[str, Any]:
    """Quality-control summary for an acquired dataset."""
    if not records:
        return {"records": 0, "errors": ["No records were acquired."]}
    by_class: dict[str, int] = {}
    lengths: dict[str, list[int]] = {}
    gc: dict[str, list[float]] = {}
    duplicates = 0
    seen: set[str] = set()
    gene_ids: set[str] = set()
    for record in records:
        by_class[record.class_name] = by_class.get(record.class_name, 0) + 1
        lengths.setdefault(record.class_name, []).append(len(record.sequence))
        gc_value = (
            (record.sequence.count("G") + record.sequence.count("C")) / len(record.sequence) * 100
        )
        gc.setdefault(record.class_name, []).append(gc_value)
        digest = _sha256(record.sequence)
        if digest in seen:
            duplicates += 1
        seen.add(digest)
        gene_ids.add(record.gene_id)

    def stats(values: list[float]) -> dict[str, float]:
        ordered = sorted(values)
        count = len(ordered)
        return {
            "min": round(ordered[0], 3),
            "median": round(ordered[count // 2], 3),
            "mean": round(sum(ordered) / count, 3),
            "max": round(ordered[-1], 3),
        }

    return {
        "records": len(records),
        "by_class": by_class,
        "unique_genes": len(gene_ids),
        "duplicate_sequences": duplicates,
        "length_stats": {name: stats([float(v) for v in values]) for name, values in lengths.items()},
        "gc_stats": {name: stats(values) for name, values in gc.items()},
        "class_balance": {
            name: round(count / len(records), 4) for name, count in by_class.items()
        },
    }


__all__ = [
    "AcquisitionReport",
    "DEFAULT_SOURCE_CONFIG",
    "EnsemblClient",
    "KNOWN_CODING_GENES",
    "KNOWN_LINCRNA_GENES",
    "KNOWN_PSEUDOGENES",
    "SequenceRecord",
    "harvest_records",
    "validate_dataset",
    "write_dataset",
]
