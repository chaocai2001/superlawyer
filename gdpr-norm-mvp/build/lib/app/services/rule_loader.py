from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import yaml


class RulePackLoader:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def load(self) -> Dict[str, Any]:
        data = yaml.safe_load(self.path.read_text())
        if not isinstance(data, dict) or "rules" not in data:
            raise ValueError("Rule pack must contain a top-level 'rules' key.")
        return data

    def list_rules(self) -> List[Dict[str, Any]]:
        return list(self.load()["rules"])
