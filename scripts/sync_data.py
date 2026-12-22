"""Copy data/palettes.json into each package."""

import shutil
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = root / "data" / "palettes.json"
for target in (root / "python/src/juneplot/data/palettes.json", root / "js/src/palettes.json"):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    print("copied to", target.relative_to(root))

# a module too, as browsers can't all import JSON
module = root / "js/src/palettes.mjs"
module.write_text("export default " + source.read_text().strip() + ";\n")
print("copied to", module.relative_to(root))
