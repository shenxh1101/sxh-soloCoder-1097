from __future__ import annotations

import os
from abc import ABC, abstractmethod
from typing import List, Optional, Type

from ..models import Package


class BaseParser(ABC):
    @abstractmethod
    def detect(self, file_path: str) -> bool:
        pass

    @abstractmethod
    def parse(self, file_path: str) -> List[Package]:
        pass

    @staticmethod
    def get_parser_for_file(file_path: str) -> Optional[BaseParser]:
        from .npm import NpmParser
        from .poetry import PoetryParser
        from .gomod import GoModParser
        from .pip import PipParser

        parsers: List[Type[BaseParser]] = [
            NpmParser,
            PoetryParser,
            GoModParser,
            PipParser,
        ]

        for parser_class in parsers:
            parser = parser_class()
            if parser.detect(file_path):
                return parser

        return None

    def _get_package_manager(self) -> str:
        return self.__class__.__name__.replace("Parser", "").lower()

    def _read_file(self, file_path: str) -> str:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
