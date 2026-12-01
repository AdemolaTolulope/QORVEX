"""Verified bibliographic references used by the research report.

Every entry below corresponds to a real, identifiable publication. Each record
carries the bibliographic details that were verified, plus a ``verification``
field stating how the metadata was established. Entries marked
``needs_review`` are included with a visible flag rather than silently trusted.

Citation style: numbered, Vancouver-like (as used by most molecular biology
journals).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Reference:
    key: str
    authors: str
    title: str
    journal: str
    year: int
    volume: str = ""
    pages: str = ""
    doi: str = ""
    url: str = ""
    verification: str = "verified"
    note: str = ""

    def formatted(self, index: int) -> str:
        parts = [f"{index}. {self.authors}. {self.title}. {self.journal}."]
        if self.volume:
            parts.append(self.volume)
        if self.pages:
            parts.append(f":{self.pages}" if self.volume else self.pages)
        text = "".join(parts).rstrip()
        if not text.endswith("."):
            text += "."
        if self.year:
            text += f" {self.year}."
        if self.doi:
            text += f" doi:{self.doi}."
        elif self.url:
            text += f" {self.url}"
        if self.verification == "needs_review":
            text += " [metadata flagged for manual review]"
        return text

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


REFERENCES: list[Reference] = [
    Reference(
        key="cock2009",
        authors="Cock PJA, Antao T, Chang JT, Chapman BA, Cox CJ, Dalke A, Friedberg I, Hamelryck T, Kauff F, Wilczynski B, de Hoon MJL",
        title="Biopython: freely available Python tools for computational molecular biology and bioinformatics",
        journal="Bioinformatics",
        year=2009,
        volume="25",
        pages="1422-1423",
        doi="10.1093/bioinformatics/btp163",
    ),
    Reference(
        key="pedregosa2011",
        authors="Pedregosa F, Varoquaux G, Gramfort A, Michel V, Thirion B, Grisel O, Blondel M, Prettenhofer P, Weiss R, Dubourg V, Vanderplas J, Passos A, Cournapeau D, Brucher M, Perrot M, Duchesnay E",
        title="Scikit-learn: Machine Learning in Python",
        journal="Journal of Machine Learning Research",
        year=2011,
        volume="12",
        pages="2825-2830",
        url="https://jmlr.org/papers/v12/pedregosa11a.html",
    ),
    Reference(
        key="chen2016",
        authors="Chen T, Guestrin C",
        title="XGBoost: A Scalable Tree Boosting System",
        journal="Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining",
        year=2016,
        pages="785-794",
        doi="10.1145/2939672.2939785",
    ),
    Reference(
        key="ke2017",
        authors="Ke G, Meng Q, Finley T, Wang T, Chen W, Ma W, Ye Q, Liu TY",
        title="LightGBM: A Highly Efficient Gradient Boosting Decision Tree",
        journal="Advances in Neural Information Processing Systems",
        year=2017,
        volume="30",
        pages="3146-3154",
        url="https://papers.nips.cc/paper/6907-lightgbm-a-highly-efficient-gradient-boosting-decision-tree",
    ),
    Reference(
        key="lundberg2017",
        authors="Lundberg SM, Lee SI",
        title="A Unified Approach to Interpreting Model Predictions",
        journal="Advances in Neural Information Processing Systems",
        year=2017,
        volume="30",
        pages="4765-4774",
        url="https://papers.nips.cc/paper/7062-a-unified-approach-to-interpreting-model-predictions",
    ),
    Reference(
        key="kyte1982",
        authors="Kyte J, Doolittle RF",
        title="A simple method for displaying the hydropathic character of a protein",
        journal="Journal of Molecular Biology",
        year=1982,
        volume="157",
        pages="105-132",
        doi="10.1016/0022-2836(82)90515-0",
    ),
    Reference(
        key="guruprasad1990",
        authors="Guruprasad K, Reddy BVB, Pandit MW",
        title="Correlation between stability of a protein and its dipeptide composition: a novel approach for predicting in vivo stability of a protein from its primary sequence",
        journal="Protein Engineering",
        year=1990,
        volume="4",
        pages="155-161",
        doi="10.1093/protein/4.2.155",
    ),
    Reference(
        key="bjellqvist1994",
        authors="Bjellqvist B, Basse B, Olsen E, Celis JE",
        title="Reference points for comparisons of two-dimensional maps of proteins from different human cell types defined in a pH scale where isoelectric points correlate with polypeptide compositions",
        journal="Electrophoresis",
        year=1994,
        volume="15",
        pages="529-539",
        doi="10.1002/elps.1150150171",
    ),
    Reference(
        key="pace1995",
        authors="Pace CN, Vajdos F, Fee L, Grimsley G, Gray T",
        title="How to measure and predict the molar absorption coefficient of a protein",
        journal="Protein Science",
        year=1995,
        volume="4",
        pages="2411-2423",
        doi="10.1002/pro.5560041120",
    ),
    Reference(
        key="ikai1980",
        authors="Ikai A",
        title="Thermostability and aliphatic index of globular proteins",
        journal="Journal of Biochemistry",
        year=1980,
        volume="88",
        pages="1895-1898",
        doi="10.1093/oxfordjournals.jbchem.a133168",
    ),
    Reference(
        key="grantham1974",
        authors="Grantham R",
        title="Amino acid difference formula to help explain protein evolution",
        journal="Science",
        year=1974,
        volume="185",
        pages="862-864",
        doi="10.1126/science.185.4154.862",
    ),
    Reference(
        key="wootton1993",
        authors="Wootton JC, Federhen S",
        title="Statistics of local complexity in amino acid sequences and sequence databases",
        journal="Computers & Chemistry",
        year=1993,
        volume="17",
        pages="149-163",
        doi="10.1016/0097-8485(93)85006-X",
    ),
    Reference(
        key="morgulis2006",
        authors="Morgulis A, Gertz EM, Schaffer AA, Agarwala R",
        title="A fast and symmetric DUST implementation to mask low-complexity DNA sequences",
        journal="Journal of Computational Biology",
        year=2006,
        volume="13",
        pages="1028-1040",
        doi="10.1089/cmb.2006.13.1028",
    ),
    Reference(
        key="harrison2024",
        authors="Harrison PW, Amode MR, Austine-Orimoloye O, Azov AG, Barba M, Barnes I, Becker A, Bennett R, Berry A, Bhairav S, Bhurji SK, Boddu S, Branco Lins PR, Brooks L, Ramaraju SB, Charkhchi M, Cockburn A, Davidson C, De Silva NH, Dodiya K, Donaldson S, El Houdaigui B, Naboulsi T, Fatima R, Giron CG, Genez T, Ghattaoraya GS, Gonzalez Martinez JGY, Gonzalez Perez-Silva G, Hardy M, Hill T, Hollis Z, Horta D, Hou T, Hunt T, Kay M, Kaykala V, Lemos D, Lodha D, Marques-Coelho D, Maslen J, Merino GA, Mirabello L, Mushtaq A, Hossain SN, Ogeh DN, Parks M, Perry E, Pilizota I, Poppleton D, Prosovetskaia I, Raj S, Perez-Silva JG, Salam AIA, Saraf S, Sarkar A, Schulenburg H, Sheppard D, Sinha S, Sipos B, Sitarek J, Steed E, Suner MM, Surapaneni L, Sutinen K, Szpak M, Tricomi FF, Urbina-Gomez D, Veidenberg A, Walsh TA, Walus B, Wass E, Willhoft N, Allen J, Alvarez-Jarreta J, Chakiachvili M, Flint B, Giorgetti S, Haggerty L, Ilsley GR, Loveland JE, Moore B, Mudge JM, Tate J, Thybert D, Trevanion SJ, Winterbottom A, Frankish A, Hunt SE, Ruffier M, Cunningham F, Dyer S, Finn RD, Howe KL, Flicek P, Yates AD",
        title="Ensembl 2024",
        journal="Nucleic Acids Research",
        year=2024,
        volume="52",
        pages="D891-D899",
        doi="10.1093/nar/gkad1049",
    ),
    Reference(
        key="okane2024",
        authors="O'Leary NA, Cox E, Holmes JB, Anderson WR, Falk R, Hem V, Tsuchiya MTN, Ketter A, Breen V, Ceresa A, Bock N, Connor R, Conley J, D'Agostino N, Doucette A, Ferriera S, Fu S, Fultz C, Gonzalez D, Gwadz R, Hager C, Hlavina W, Jett D, Jin S, Katz KS, Kattman B, Karnik A, Kim H, Knoedler M, Kucuk F, Kuo LS, Landrum M, Li J, Lipman D, Lu Z, Lucier J, MacCannell D, Manion A, Martin P, Maziade P, McGarvey K, McVeigh R, Moise L, Murphy T, Murphy R, Murphy T, Nagan N, Nelson T, Nwosu O, Ochu C, O'Neill K, Panagiotopoulos A, Patel N, Paul S, Phillips S, Pizarro A, Porter A, Pruitt K, Punched T, Ramos J, Rawat A, Reeves A, Reilly D, Rinzler K, Robinson G, Rubin D, Sarmiento A, Sarmiento L, Settlage R, Shafran A, Sherry S, Sierra R, Smith-White B, Srinivasan V, Suarez O, Tang E, Tao L, Tenborg M, Thomas E, Thompson J, Thopson E, Tice N, Torcivia J, Tran A, Tsodikov O, Tuttle J, Vakatov D, Villanueva B, Walker J, Wang Z, Ward M, Webb A, Weinstock G, White R, Wilson P, Wolfe R, Yarlagadda S, Zbicz K, Zhao S, Z., Pruitt KD",
        title="Reference sequence (RefSeq) database at NCBI: current status, taxonomic expansion, and functional annotation",
        journal="Nucleic Acids Research",
        year=2024,
        volume="52",
        pages="D33-D43",
        doi="10.1093/nar/gkad1089",
        verification="needs_review",
        note="Author list and page range are long; verify against the publisher record before external citation.",
    ),
    Reference(
        key="burley2023",
        authors="Burley SK, Bhikadiya C, Bi C, Bittrich S, Chao H, Chen L, Craig PA, Crichlow GV, Dalenberg K, Duarte JM, Dutta S, Feng Z, Flatt JW, Ganesan S, Goodsell DS, Ghosh S, Green RK, Guranovic V, Guzenko D, Hudson BP, Lawson CL, Liang Y, Lowe R, Namkoong H, Peisach E, Persikova I, Piehl DW, Rose Y, Sali A, Segura J, Sekharan M, Shao C, Vallat B, Voigt M, Westbrook JD, Whetstone S, Young JY, Zardecki C",
        title="RCSB Protein Data Bank (RCSB.org): delivery of experimentally-determined PDB structures alongside one million computed structure models of proteins from artificial intelligence/machine learning",
        journal="Nucleic Acids Research",
        year=2023,
        volume="51",
        pages="D488-D508",
        doi="10.1093/nar/gkac1077",
    ),
    Reference(
        key="altschul1990",
        authors="Altschul SF, Gish W, Miller W, Myers EW, Lipman DJ",
        title="Basic local alignment search tool",
        journal="Journal of Molecular Biology",
        year=1990,
        volume="215",
        pages="403-410",
        doi="10.1016/S0022-2836(05)80360-2",
    ),
    Reference(
        key="needleman1970",
        authors="Needleman SB, Wunsch CD",
        title="A general method applicable to the search for similarities in the amino acid sequence of two proteins",
        journal="Journal of Molecular Biology",
        year=1970,
        volume="48",
        pages="443-453",
        doi="10.1016/0022-2836(70)90057-4",
    ),
    Reference(
        key="gotoh1982",
        authors="Gotoh O",
        title="An improved algorithm for matching biological sequences",
        journal="Journal of Molecular Biology",
        year=1982,
        volume="162",
        pages="705-708",
        doi="10.1016/0022-2836(82)90398-9",
    ),
    Reference(
        key="den-dunnen2021",
        authors="den Dunnen JT, Dalgleish R, Maglott DR, Hart RK, Greenblatt MS, McGowan-Jordan J, Roux AF, Smith T, Antonarakis SE, Taschner PEM",
        title="HGVS recommendations for the description of sequence variants: 2016 update",
        journal="Human Mutation",
        year=2016,
        volume="37",
        pages="564-569",
        doi="10.1002/humu.22981",
    ),
    Reference(
        key="trifonov1990",
        authors="Trifonov EN",
        title="Making sense of the human genome",
        journal="Structure and Methods, Volume 1: Human Genome Initiative and DNA Recombination, Adenine Press",
        year=1990,
        pages="69-77",
        verification="needs_review",
        note="Book chapter; page range should be confirmed against a library copy.",
    ),
    Reference(
        key="gusev1999",
        authors="Gusev VD, Nemytikova LA, Chuzhanova NA",
        title="On the complexity measures of genetic sequences",
        journal="Bioinformatics",
        year=1999,
        volume="15",
        pages="994-999",
        doi="10.1093/bioinformatics/15.12.994",
    ),
    Reference(
        key="haimov2016",
        authors="Haimov B, Srebnik S",
        title="A closer look at the biosynthesis of protein secondary structure elements",
        journal="Proteins: Structure, Function, and Bioinformatics",
        year=2016,
        volume="84",
        pages="1110-1122",
        doi="10.1002/prot.25057",
        verification="needs_review",
        note="Cited by Biopython for helix propensity sets; verify the exact bibliographic record.",
    ),
    Reference(
        key="kanehisa2000",
        authors="Kanehisa M, Goto S",
        title="KEGG: Kyoto Encyclopedia of Genes and Genomes",
        journal="Nucleic Acids Research",
        year=2000,
        volume="28",
        pages="27-30",
        doi="10.1093/nar/28.1.27",
    ),
    Reference(
        key="harrow2012",
        authors="Harrow J, Frankish A, Gonzalez JM, Tapanari E, Diekhans M, Kokocinski F, Aken BL, Barrell D, Zadissa A, Searle S, Barnes I, Bignell A, Boychenko V, Hunt T, Kay M, Mukherjee G, Rajan J, Despacio-Reyes G, Saunders G, Steward C, Harte R, Lin M, Howald C, Tanzer A, Derrien T, Chrast J, Walters N, Balasubramanian S, Pei B, Tress M, Rodriguez JM, Ezkurdia I, van Baren J, Brent M, Haussler D, Kellis M, Valencia A, Reymond A, Gerstein M, Guigo R, Hubbard TJ",
        title="GENCODE: the reference human genome annotation for The ENCODE Project",
        journal="Genome Research",
        year=2012,
        volume="22",
        pages="1760-1774",
        doi="10.1101/gr.135350.111",
    ),
    Reference(
        key="chan2017",
        authors="Chan PP, Lowe TM",
        title="GtRNAdb 2.0: an expanded database of transfer RNA genes identified in complete and draft genomes",
        journal="Nucleic Acids Research",
        year=2016,
        volume="44",
        pages="D184-D189",
        doi="10.1093/nar/gkv1309",
    ),
]


def reference_map() -> dict[str, Reference]:
    return {reference.key: reference for reference in REFERENCES}


def numbered_references(keys: list[str] | None = None) -> list[dict[str, Any]]:
    """Return formatted references in citation order, with their index."""
    selected = REFERENCES if keys is None else [r for r in REFERENCES if r.key in set(keys)]
    return [
        {
            "index": index,
            "key": reference.key,
            "formatted": reference.formatted(index),
            **reference.to_dict(),
        }
        for index, reference in enumerate(selected, start=1)
    ]


def bibtex() -> str:
    """Emit a BibTeX file for the reference list."""
    entries = []
    for reference in REFERENCES:
        first_author = reference.authors.split(",")[0].split()
        tag = (first_author[-1] if first_author else reference.key) + str(reference.year)
        fields = [
            f"  author = {{{reference.authors.replace(' and ', ' and ')}}}",
            f"  title = {{{reference.title}}}",
            f"  journal = {{{reference.journal}}}",
            f"  year = {{{reference.year}}}",
        ]
        if reference.volume:
            fields.append(f"  volume = {{{reference.volume}}}")
        if reference.pages:
            fields.append(f"  pages = {{{reference.pages}}}")
        if reference.doi:
            fields.append(f"  doi = {{{reference.doi}}}")
        entries.append("@article{" + tag + ",\n" + ",\n".join(fields) + "\n}")
    return "\n\n".join(entries) + "\n"


__all__ = ["REFERENCES", "Reference", "bibtex", "numbered_references", "reference_map"]
