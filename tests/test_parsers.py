import os
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from license_checker.parsers.base import BaseParser
from license_checker.parsers.npm import NpmParser
from license_checker.parsers.pip import PipParser


EXAMPLES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples")


class TestBaseParser:
    def test_get_parser_for_file_npm(self):
        file_path = os.path.join(EXAMPLES_DIR, "package-lock.json")
        parser = BaseParser.get_parser_for_file(file_path)
        assert parser is not None
        assert isinstance(parser, NpmParser)

    def test_get_parser_for_file_pip(self):
        file_path = os.path.join(EXAMPLES_DIR, "requirements.txt")
        parser = BaseParser.get_parser_for_file(file_path)
        assert parser is not None
        assert isinstance(parser, PipParser)

    def test_get_parser_for_file_unknown(self):
        file_path = os.path.join(EXAMPLES_DIR, "policy.yaml")
        parser = BaseParser.get_parser_for_file(file_path)
        assert parser is None


class TestNpmParser:
    @pytest.fixture
    def npm_parser(self):
        return NpmParser()

    @pytest.fixture
    def package_lock_path(self):
        return os.path.join(EXAMPLES_DIR, "package-lock.json")

    def test_detect(self, npm_parser, package_lock_path):
        assert npm_parser.detect(package_lock_path) is True
        assert npm_parser.detect("requirements.txt") is False

    def test_parse_package_count(self, npm_parser, package_lock_path):
        packages = npm_parser.parse(package_lock_path)
        assert len(packages) == 17

    def test_parse_versions(self, npm_parser, package_lock_path):
        packages = npm_parser.parse(package_lock_path)
        package_map = {p.name: p for p in packages}

        assert package_map["lodash"].version == "4.17.21"
        assert package_map["react"].version == "18.2.0"
        assert package_map["axios"].version == "1.6.2"
        assert package_map["typescript"].version == "5.3.3"
        assert package_map["some-gpl-pkg"].version == "1.0.0"

    def test_parse_licenses(self, npm_parser, package_lock_path):
        packages = npm_parser.parse(package_lock_path)
        package_map = {p.name: p for p in packages}

        assert package_map["lodash"].license == "MIT"
        assert package_map["react"].license == "MIT"
        assert package_map["axios"].license == "MIT"
        assert package_map["typescript"].license == "Apache-2.0"
        assert package_map["some-gpl-pkg"].license == "GPL-2.0"

    def test_parse_dev_dependencies(self, npm_parser, package_lock_path):
        packages = npm_parser.parse(package_lock_path)
        package_map = {p.name: p for p in packages}

        assert package_map["jest"].is_dev is True
        assert package_map["lodash"].is_dev is False
        assert package_map["react"].is_dev is False
        assert package_map["some-gpl-pkg"].is_dev is False

    def test_parse_transitive_dependencies(self, npm_parser, package_lock_path):
        packages = npm_parser.parse(package_lock_path)
        package_map = {p.name: p for p in packages}

        assert len(package_map["axios"].dependencies) > 0
        dep_names = [dep.name for dep in package_map["axios"].dependencies]
        assert "follow-redirects" in dep_names
        assert "form-data" in dep_names

        assert len(package_map["react"].dependencies) > 0
        react_dep_names = [dep.name for dep in package_map["react"].dependencies]
        assert "loose-envify" in react_dep_names

        assert len(package_map["some-gpl-pkg"].dependencies) > 0
        gpl_dep_names = [dep.name for dep in package_map["some-gpl-pkg"].dependencies]
        assert "some-gpl-dep" in gpl_dep_names

    def test_parse_package_manager(self, npm_parser, package_lock_path):
        packages = npm_parser.parse(package_lock_path)
        for pkg in packages:
            assert pkg.package_manager == "npm"


class TestPipParser:
    @pytest.fixture
    def pip_parser(self):
        return PipParser()

    @pytest.fixture
    def requirements_path(self):
        return os.path.join(EXAMPLES_DIR, "requirements.txt")

    def test_detect(self, pip_parser, requirements_path):
        assert pip_parser.detect(requirements_path) is True
        assert pip_parser.detect("package-lock.json") is False

    def test_detect_named_requirements(self, pip_parser):
        assert pip_parser.detect("requirements-dev.txt") is True
        assert pip_parser.detect("requirements-test.txt") is True

    def test_parse_package_count(self, pip_parser, requirements_path):
        packages = pip_parser.parse(requirements_path)
        assert len(packages) == 5

    def test_parse_versions(self, pip_parser, requirements_path):
        packages = pip_parser.parse(requirements_path)
        package_map = {p.name: p for p in packages}

        assert package_map["requests"].version == "2.31.0"
        assert package_map["flask"].version == "2.3.0"
        assert package_map["numpy"].version == "1.24.0"
        assert package_map["pandas"].version == "2.0.0"
        assert package_map["some-gpl-lib"].version == "1.0.0"

    def test_parse_license_is_none(self, pip_parser, requirements_path):
        packages = pip_parser.parse(requirements_path)
        for pkg in packages:
            assert pkg.license is None

    def test_parse_is_dev_is_false(self, pip_parser, requirements_path):
        packages = pip_parser.parse(requirements_path)
        for pkg in packages:
            assert pkg.is_dev is False

    def test_parse_package_manager(self, pip_parser, requirements_path):
        packages = pip_parser.parse(requirements_path)
        for pkg in packages:
            assert pkg.package_manager == "pip"

    def test_parse_line_with_comments(self, pip_parser):
        result = pip_parser._parse_line("requests==2.31.0  # HTTP library")
        assert result == ("requests", "2.31.0")

    def test_parse_line_without_version(self, pip_parser):
        result = pip_parser._parse_line("requests")
        assert result == ("requests", "")

    def test_parse_line_with_version_specifier(self, pip_parser):
        result = pip_parser._parse_line("requests>=2.0.0")
        assert result == ("requests", ">=2.0.0")
