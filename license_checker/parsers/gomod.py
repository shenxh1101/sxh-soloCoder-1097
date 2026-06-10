from __future__ import annotations

import os
import re
from typing import Dict, List

from .base import BaseParser
from ..models import Package


class GoModParser(BaseParser):
    def detect(self, file_path: str) -> bool:
        filename = os.path.basename(file_path)
        return filename == "go.sum"

    def parse(self, file_path: str) -> List[Package]:
        content = self._read_file(file_path)
        lines = content.strip().split("\n")

        packages: Dict[str, Package] = {}
        result: List[Package] = []

        for line in lines:
            line = line.strip()
            if not line:
                continue

            parsed = self._parse_line(line)
            if not parsed:
                continue

            module, version = parsed
            key = f"{module}@{version}"

            if key not in packages:
                pkg = Package(
                    name=module,
                    version=version,
                    license=None,
                    is_dev=False,
                    dependencies=[],
                    path=file_path,
                    package_manager=self._get_package_manager(),
                )
                packages[key] = pkg
                result.append(pkg)

        return result

    def _parse_line(self, line: str):
        parts = re.split(r"\s+", line)
        if len(parts) < 2:
            return None

        module = parts[0]
        version_part = parts[1]

        if "/go.mod" in version_part:
            version = version_part.replace("/go.mod", "")
        else:
            version = version_part

        return module, version
