"""Print the requirements of the given integrations and all they depend on.

They are taken from the Home Assistant that is installed right now.
"""

import json
import sys
from pathlib import Path

import homeassistant.components as komponenten

WURZEL = Path(komponenten.__file__).parent
offen, gesehen, bedarf = list(sys.argv[1:]), set(), set()
while offen:
    name = offen.pop()
    if name in gesehen:
        continue
    gesehen.add(name)
    manifest = json.loads((WURZEL / name / "manifest.json").read_text())
    bedarf.update(manifest.get("requirements", []))
    offen += manifest.get("dependencies", [])
print("\n".join(sorted(bedarf)))
