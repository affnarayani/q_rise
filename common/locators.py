import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from common.config import get_path


def _parse_locator_file(path: Path) -> Tuple[List[str], Dict[str, List[Dict[str, str]]]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    order: List[str] = []
    groups: Dict[str, List[Dict[str, str]]] = {}
    pending_comments: List[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            pending_comments.append(stripped.lstrip("#").strip())
            continue
        m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$', stripped)
        if not m:
            pending_comments = []
            continue
        name, expr = m.group(1), m.group(2).strip()
        if name not in groups:
            groups[name] = []
            order.append(name)
        groups[name].append({"expression": expr, "comment": " ".join(pending_comments).strip()})
        pending_comments = []
    return order, groups


def load_locator_groups(config: Dict[str, Any], platform: str) -> Tuple[List[str], Dict[str, List[Dict[str, str]]]]:
    path = get_path(config, "locators_dir") / f"{platform}_locators.txt"
    return _parse_locator_file(path)


def apply_auto_correct_if_enabled(config: Dict[str, Any]) -> None:
    # Locator auto-correction (changed_locators.json) has been removed.
    # Kept as a no-op guard so call sites remain valid.
    return
