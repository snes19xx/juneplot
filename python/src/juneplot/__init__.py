"""juneplot: palettes, typography, legends and a layout check for publication-quality maps and charts."""

from .core import *  # noqa: F401,F403
from .core import PALETTES  # noqa: F401
from .charts import (  # noqa: F401
    Figure, JuneError, bar, box, colours, dot, dumbbell, heatmap, histogram, line, plot, raincloud, ridgeline, save,
    scatter, use,
)
from .charts import list  # noqa: A004,F401
from .maps import hexmap, map, overlay  # noqa: A004,F401
from .multipanel import MultiPanel, multipanel  # noqa: F401

__version__ = "0.2.2"

# list would shadow the builtin under `from juneplot import *`
__all__ = [n for n in dir() if not n.startswith("_") and n not in ("list", "map")
           and not isinstance(globals()[n], type(__import__("sys")))]
