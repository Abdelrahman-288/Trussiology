"""Every feature names tests that exist, so docs/verification.md cannot go stale."""

import ast
from pathlib import Path

from tests.feature_map import FEATURES

HERE = Path(__file__).parent


def test_every_feature_points_at_real_tests() -> None:
    names: dict[str, set[str]] = {}
    for _area, feature, ids in FEATURES:
        for test_id in ids:
            file, func = test_id.split("::")
            if file not in names:
                tree = ast.parse((HERE / file).read_text(encoding="utf-8"))
                names[file] = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
            assert func in names[file], f"{feature}: {test_id} does not exist"
    assert len({f for _a, f, _i in FEATURES}) == len(FEATURES) == 156
