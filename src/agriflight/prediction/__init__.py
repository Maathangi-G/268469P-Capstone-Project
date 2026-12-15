"""Late-flight prediction (development stage 7).

Predicts whether a planned flight will be completed after its planned date,
from information available on the planned date, with a time-ordered split.
Requires the optional ``ml`` extra (scikit-learn).
"""

from agriflight.prediction.features import FEATURES, TARGET, build_table, previous_rain

__all__ = ["FEATURES", "TARGET", "build_table", "previous_rain"]
