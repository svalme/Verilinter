"""The two limits of the generate-loop expansion, named so that the code that applies them and the report that states them agree."""
from __future__ import annotations

ITERATION_LIMIT = 256  # a generate loop that runs more times than this is not expanded
COMBINATION_LIMIT = 1024  # the loops around one statement that together take more values than this are not expanded
