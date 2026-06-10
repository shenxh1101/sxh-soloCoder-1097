import os
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from license_checker.compliance_engine import CompliancePolicy, ComplianceEngine
from license_checker.license_compatibility import LicenseCompatibilityChecker
from license_checker.license_db import LicenseDatabase
from license_checker.models import Package


EXAMPLES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples")
DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "license_checker",
    "data",
    "spdx_licenses.json"
)


class TestCompliancePolicy:
    def test_from_yaml(self):
        yaml_path = os.path.join(EXAMPLES_DIR, "policy.yaml")
        with open(yaml_path, "r", encoding="utf-8") as f:
            import yaml
            data = yaml.safe_load(f)

        policy = CompliancePolicy.from_dict(data)

        assert "MIT" in policy.allowed_licenses
        assert "Apache-2.0" in policy.allowed_licenses
        assert "BSD-2-Clause" in policy.allowed_licenses
        assert "BSD-3-Clause" in policy.allowed_licenses
        assert "ISC" in policy.allowed_licenses
        assert "Python-2.0" in policy.allowed_licenses
        assert "Zlib" in policy.allowed_licenses
        assert "BSL-1.0" in policy.allowed_licenses
        assert len(policy.allowed_licenses) == 8

        assert "GPL-2.0" in policy.require_approval
        assert "GPL-3.0" in policy.require_approval
        assert "LGPL-2.1" in policy.require_approval
        assert "LGPL-3.0" in policy.require_approval
        assert "MPL-2.0" in policy.require_approval
        assert "EPL-2.0" in policy.require_approval
        assert len(policy.require_approval) == 6

        assert "AGPL-3.0" in policy.denied_licenses
        assert "PROPRIETARY" in policy.denied_licenses
        assert "COMMERCIAL" in policy.denied_licenses
        assert "UNLICENSED" in policy.denied_licenses
        assert len(policy.denied_licenses) == 4

        assert policy.check_dev_dependencies is False

        assert "MIT" in policy.license_compatibility_rules
        assert "Apache-2.0" in policy.license_compatibility_rules["MIT"]


class TestComplianceEngine:
    @pytest.fixture
    def license_db(self):
        return LicenseDatabase(DB_PATH)

    @pytest.fixture
    def policy(self):
        yaml_path = os.path.join(EXAMPLES_DIR, "policy.yaml")
        with open(yaml_path, "r", encoding="utf-8") as f:
            import yaml
            data = yaml.safe_load(f)
        return CompliancePolicy.from_dict(data)

    @pytest.fixture
    def engine(self, policy, license_db):
        return ComplianceEngine(policy, license_db)

    def test_load_policy_from_yaml(self, engine):
        yaml_path = os.path.join(EXAMPLES_DIR, "policy.yaml")
        engine.load_policy_from_yaml(yaml_path)
        assert "MIT" in engine._policy.allowed_licenses
        assert engine._policy.check_dev_dependencies is False

    def test_check_package_allowed(self, engine):
        pkg = Package(
            name="lodash",
            version="4.17.21",
            license="MIT",
            is_dev=False,
        )
        result = engine.check_package(pkg)

        assert result.status == "allowed"
        assert "MIT" in result.reason
        assert result.package.name == "lodash"
        assert result.license_info.spdx_id == "MIT"

    def test_check_package_needs_approval(self, engine):
        pkg = Package(
            name="some-gpl-pkg",
            version="1.0.0",
            license="GPL-2.0",
            is_dev=False,
        )
        result = engine.check_package(pkg)

        assert result.status == "needs_approval"
        assert "GPL-2.0" in result.reason
        assert "requires explicit approval" in result.reason

    def test_check_package_denied(self, engine):
        pkg = Package(
            name="some-proprietary-pkg",
            version="1.0.0",
            license="AGPL-3.0",
            is_dev=False,
        )
        result = engine.check_package(pkg)

        assert result.status == "denied"
        assert "AGPL-3.0" in result.reason
        assert "denied list" in result.reason

    def test_check_package_dev_skipped(self, engine):
        pkg = Package(
            name="jest",
            version="29.7.0",
            license="MIT",
            is_dev=True,
        )
        result = engine.check_package(pkg)

        assert result.status == "skipped"
        assert "Development dependencies are not checked" in result.reason

    def test_check_package_not_allowed(self, engine):
        pkg = Package(
            name="unknown-pkg",
            version="1.0.0",
            license="UNKNOWN-LICENSE",
            is_dev=False,
        )
        result = engine.check_package(pkg)

        assert result.status == "not_allowed"
        assert "not in the allowed list" in result.reason

    def test_get_license_status_allowed(self, engine):
        status, reason = engine.get_license_status("MIT")
        assert status == "allowed"
        assert "allowed list" in reason

    def test_get_license_status_needs_approval(self, engine):
        status, reason = engine.get_license_status("GPL-2.0")
        assert status == "needs_approval"
        assert "requires explicit approval" in reason

    def test_get_license_status_denied(self, engine):
        status, reason = engine.get_license_status("AGPL-3.0")
        assert status == "denied"
        assert "denied list" in reason

    def test_is_compatible_identical(self, engine):
        assert engine.is_compatible("MIT", "MIT") is True

    def test_is_compatible_by_rules(self, engine):
        assert engine.is_compatible("MIT", "Apache-2.0") is True

    def test_is_compatible_both_permissive(self, engine):
        assert engine.is_compatible("BSD-3-Clause", "ISC") is True

    def test_check_all_packages(self, engine):
        packages = [
            Package(name="pkg1", version="1.0.0", license="MIT", is_dev=False),
            Package(name="pkg2", version="2.0.0", license="GPL-2.0", is_dev=False),
            Package(name="pkg3", version="3.0.0", license="AGPL-3.0", is_dev=False),
        ]
        results = engine.check_all_packages(packages)

        assert len(results) == 3
        assert results[0].status == "allowed"
        assert results[1].status == "needs_approval"
        assert results[2].status == "denied"


class TestLicenseCompatibilityChecker:
    @pytest.fixture
    def license_db(self):
        return LicenseDatabase(DB_PATH)

    @pytest.fixture
    def checker(self, license_db):
        return LicenseCompatibilityChecker(license_db)

    def test_gpl2_only_incompatible_with_apache2(self, checker):
        result = checker.can_combine("GPL-2.0-only", "Apache-2.0")
        assert result is False

    def test_gpl2_only_incompatible_with_apache2_reason(self, checker):
        reason = checker.explain_incompatibility("GPL-2.0-only", "Apache-2.0")
        assert "incompatible" in reason
        assert "patent" in reason.lower()

    def test_apache2_incompatible_with_gpl2_only(self, checker):
        result = checker.can_combine("Apache-2.0", "GPL-2.0-only")
        assert result is False

    def test_compatible_combinations_mit_apache(self, checker):
        result = checker.can_combine("MIT", "Apache-2.0")
        assert result is True

    def test_compatible_combinations_mit_bsd(self, checker):
        result = checker.can_combine("MIT", "BSD-3-Clause")
        assert result is True

    def test_compatible_combinations_apache_bsd(self, checker):
        result = checker.can_combine("Apache-2.0", "BSD-3-Clause")
        assert result is True

    def test_compatible_combinations_identical(self, checker):
        result = checker.can_combine("MIT", "MIT")
        assert result is True

    def test_compatible_combinations_permissive_copyleft(self, checker):
        result = checker.can_combine("MIT", "GPL-3.0-only")
        assert result is True

    def test_incompatible_combinations_agpl3_mit(self, checker):
        result = checker.can_combine("AGPL-3.0-only", "MIT")
        assert result is False

    def test_check_compatibility_no_conflicts(self, checker):
        licenses = ["MIT", "Apache-2.0", "BSD-3-Clause"]
        compatible, conflicts = checker.check_compatibility(licenses)
        assert compatible is True
        assert len(conflicts) == 0

    def test_check_compatibility_with_conflicts(self, checker):
        licenses = ["GPL-2.0-only", "Apache-2.0", "MIT"]
        compatible, conflicts = checker.check_compatibility(licenses)
        assert compatible is False
        assert len(conflicts) > 0
        assert any("GPL-2.0-only" in c and "Apache-2.0" in c for c in conflicts)

    def test_check_compatibility_single_license(self, checker):
        licenses = ["MIT"]
        compatible, conflicts = checker.check_compatibility(licenses)
        assert compatible is True
        assert len(conflicts) == 0

    def test_check_compatibility_empty(self, checker):
        licenses = []
        compatible, conflicts = checker.check_compatibility(licenses)
        assert compatible is True
        assert len(conflicts) == 0

    def test_explain_incompatibility_compatible_licenses(self, checker):
        reason = checker.explain_incompatibility("MIT", "BSD-3-Clause")
        assert "compatible" in reason

    def test_explain_incompatibility_identical(self, checker):
        reason = checker.explain_incompatibility("MIT", "MIT")
        assert "identical" in reason
