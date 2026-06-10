import os
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from license_checker.license_db import LicenseDatabase


DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "license_checker",
    "data",
    "spdx_licenses.json"
)


class TestLicenseDatabase:
    @pytest.fixture
    def license_db(self):
        return LicenseDatabase(DB_PATH)

    def test_load_from_json(self, license_db):
        assert len(license_db) > 0
        assert "MIT" in license_db
        assert "Apache-2.0" in license_db
        assert "GPL-2.0" in license_db

    def test_load_from_json_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            LicenseDatabase("/nonexistent/path.json")

    def test_get_license_mit(self, license_db):
        lic = license_db.get_license("MIT")
        assert lic is not None
        assert lic.spdx_id == "MIT"
        assert lic.name == "MIT License"
        assert lic.is_osi_approved is True
        assert lic.is_permissive is True
        assert lic.is_copyleft is False
        assert lic.category == "permissive"

    def test_get_license_apache2(self, license_db):
        lic = license_db.get_license("Apache-2.0")
        assert lic is not None
        assert lic.spdx_id == "Apache-2.0"
        assert lic.name == "Apache License 2.0"
        assert lic.is_osi_approved is True
        assert lic.is_permissive is True
        assert lic.is_copyleft is False
        assert lic.category == "permissive"

    def test_get_license_gpl2(self, license_db):
        lic = license_db.get_license("GPL-2.0")
        assert lic is not None
        assert lic.spdx_id == "GPL-2.0"
        assert lic.name == "GNU General Public License v2.0 only"
        assert lic.is_osi_approved is True
        assert lic.is_permissive is False
        assert lic.is_copyleft is True
        assert lic.category == "copyleft"

    def test_get_license_not_found(self, license_db):
        lic = license_db.get_license("NONEXISTENT-LICENSE")
        assert lic is None

    def test_get_license_empty_string(self, license_db):
        lic = license_db.get_license("")
        assert lic is None

    def test_search_license_exact(self, license_db):
        results = license_db.search_license("MIT")
        assert len(results) >= 1
        spdx_ids = [r.spdx_id for r in results]
        assert "MIT" in spdx_ids

    def test_search_license_partial(self, license_db):
        results = license_db.search_license("GNU General Public License")
        assert len(results) > 1
        spdx_ids = [r.spdx_id for r in results]
        assert "GPL-2.0" in spdx_ids
        assert "GPL-3.0" in spdx_ids

    def test_search_license_case_insensitive(self, license_db):
        results = license_db.search_license("mit")
        assert len(results) >= 1
        spdx_ids = [r.spdx_id for r in results]
        assert "MIT" in spdx_ids

    def test_search_license_by_spdx_id_partial(self, license_db):
        results = license_db.search_license("GPL")
        assert len(results) > 1
        categories = set(r.category for r in results)
        assert "copyleft" in categories

    def test_search_license_no_results(self, license_db):
        results = license_db.search_license("NONEXISTENT-LICENSE-12345")
        assert len(results) == 0

    def test_search_license_empty_string(self, license_db):
        results = license_db.search_license("")
        assert len(results) == 0

    def test_get_licenses_by_category_permissive(self, license_db):
        results = license_db.get_licenses_by_category("permissive")
        assert len(results) > 0
        for lic in results:
            assert lic.category == "permissive"
            assert lic.is_permissive is True

        spdx_ids = [r.spdx_id for r in results]
        assert "MIT" in spdx_ids
        assert "Apache-2.0" in spdx_ids
        assert "BSD-3-Clause" in spdx_ids

    def test_get_licenses_by_category_copyleft(self, license_db):
        results = license_db.get_licenses_by_category("copyleft")
        assert len(results) > 0
        for lic in results:
            assert lic.category == "copyleft"
            assert lic.is_copyleft is True

        spdx_ids = [r.spdx_id for r in results]
        assert "GPL-2.0" in spdx_ids
        assert "GPL-3.0" in spdx_ids
        assert "LGPL-2.1" in spdx_ids

    def test_get_licenses_by_category_case_insensitive(self, license_db):
        results = license_db.get_licenses_by_category("PERMISSIVE")
        assert len(results) > 0
        for lic in results:
            assert lic.category == "permissive"

    def test_get_licenses_by_category_not_found(self, license_db):
        results = license_db.get_licenses_by_category("nonexistent-category")
        assert len(results) == 0

    def test_get_licenses_by_category_empty_string(self, license_db):
        results = license_db.get_licenses_by_category("")
        assert len(results) == 0

    def test_get_all_licenses(self, license_db):
        all_licenses = license_db.get_all_licenses()
        assert len(all_licenses) == len(license_db)
        assert len(all_licenses) > 0

    def test_contains_operator(self, license_db):
        assert "MIT" in license_db
        assert "Apache-2.0" in license_db
        assert "NONEXISTENT" not in license_db

    def test_len_operator(self, license_db):
        count = len(license_db)
        assert count > 0
        all_licenses = license_db.get_all_licenses()
        assert count == len(all_licenses)
