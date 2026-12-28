"""File storage that keeps each party's data apart.

data/public/            what everyone can read: studio public keys, tester registry, packages,
                        receipts, encrypted deliveries, leaks
data/studio/            the studio's private keys and scene secrets
data/testers/<id>/      one tester's private keys and pick seed: NEVER read by studio code
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path


class Store:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def path(self, *parts) -> Path:
        p = self.root.joinpath(*parts)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def write(self, obj, *parts):
        p = self.path(*parts)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(obj, indent=1))
        os.replace(tmp, p)

    def read(self, *parts, default=None):
        p = self.root.joinpath(*parts)
        return json.loads(p.read_text()) if p.exists() else default

    def exists(self, *parts) -> bool:
        return self.root.joinpath(*parts).exists()

    def write_text(self, text: str, *parts):
        self.path(*parts).write_text(text)

    def read_text(self, *parts) -> str:
        return self.root.joinpath(*parts).read_text()

    def list(self, *parts) -> list[str]:
        p = self.root.joinpath(*parts)
        return sorted(x.name for x in p.iterdir()) if p.exists() else []

    def reset(self):
        if self.root.exists():
            shutil.rmtree(self.root)
