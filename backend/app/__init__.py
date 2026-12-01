"""QORVEX — Quality-aware Open Reading Frame and Variant Exploration Engine.

QORVEX is an independent computational biology platform. It is not a
university-led initiative, a laboratory project or an institutionally
sponsored research product.

The package is organised as follows:

* ``app.core``             configuration, logging and error handling
* ``app.bioinformatics``    deterministic sequence, translation, ORF, protein,
                           variant and structure analysis
* ``app.machine_learning`` dataset construction, feature engineering, model
                           training, evaluation and explainability
* ``app.reporting``        IMRaD PDF reports, figures and CSV/ZIP exports
* ``app.api``              FastAPI routers
* ``app.database``         SQLite persistence
"""

__version__ = "1.0.0"
__all__ = ["__version__"]
