"""AgriFlight AI - decision support for agricultural drone-operation planning.

Provides loading, validation and summary services for the public synthetic
demonstration schema (``agriflight.data``); read-only integration of the
private operational dataset package located at run time
(``agriflight.operational``); utilisation and plan-vs-actual analysis
(``agriflight.utilisation``); late-flight prediction (``agriflight.prediction``)
and the rule-based and CP-SAT schedulers (``agriflight.scheduling``). The package
contains no company data; the anonymised shareable dataset lives in
``data/shareable/``.
"""

__version__ = "1.0.0"
