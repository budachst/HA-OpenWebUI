#!/bin/sh
# Install the test dependencies into the active Python environment.
set -e
python -m pip install pytest-homeassistant-custom-component
# Home Assistant installs the requirements of its own components at runtime, tests need them
# up front. The constraints keep them at the versions this Home Assistant release expects.
ha=$(python -c "import homeassistant, os; print(os.path.dirname(homeassistant.__file__))")
python -c "import json, sys; print(*json.load(open(sys.argv[1]))['requirements'], sep='\n')" \
    "$ha/components/conversation/manifest.json" |
    python -m pip install -c "$ha/package_constraints.txt" -r /dev/stdin habluetooth
