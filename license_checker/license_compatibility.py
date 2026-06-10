from __future__ import annotations

from typing import List, Tuple, Dict, Set

from .license_db import LicenseDatabase


class LicenseCompatibilityChecker:
    def __init__(self, license_db: LicenseDatabase):
        if not license_db:
            raise ValueError("License database cannot be None")

        self._license_db = license_db
        self._compatibility_matrix: Dict[str, Dict[str, bool]] = {}
        self._incompatibility_reasons: Dict[str, Dict[str, str]] = {}
        self._init_compatibility_matrix()

    def _init_compatibility_matrix(self) -> None:
        permissive_licenses = [
            "MIT",
            "BSD-2-Clause",
            "BSD-3-Clause",
            "Apache-2.0",
            "ISC",
            "Python-2.0",
            "Zlib",
            "BSL-1.0",
            "Unlicense",
            "CC0-1.0",
        ]

        weak_copyleft = [
            "LGPL-2.1-only",
            "LGPL-2.1-or-later",
            "LGPL-3.0-only",
            "LGPL-3.0-or-later",
            "MPL-1.1",
            "MPL-2.0",
            "CDDL-1.0",
            "EPL-1.0",
            "EPL-2.0",
        ]

        strong_copyleft = [
            "GPL-2.0",
            "GPL-2.0-only",
            "GPL-2.0-or-later",
            "GPL-3.0",
            "GPL-3.0-only",
            "GPL-3.0-or-later",
        ]

        network_copyleft = [
            "AGPL-3.0-only",
            "AGPL-3.0-or-later",
        ]

        all_licenses = permissive_licenses + weak_copyleft + strong_copyleft + network_copyleft

        for lic1 in all_licenses:
            self._compatibility_matrix.setdefault(lic1, {})
            self._incompatibility_reasons.setdefault(lic1, {})
            for lic2 in all_licenses:
                self._compatibility_matrix[lic1][lic2] = True
                self._incompatibility_reasons[lic1][lic2] = ""

        self._set_incompatible(
            "GPL-2.0-only",
            "Apache-2.0",
            "GPL-2.0-only is incompatible with Apache-2.0 due to conflicting patent grant clauses. "
            "Apache-2.0 explicitly grants patent rights, while GPL-2.0 does not allow such additional restrictions.",
        )
        self._set_incompatible(
            "GPL-2.0",
            "Apache-2.0",
            "GPL-2.0 is incompatible with Apache-2.0 due to conflicting patent grant clauses. "
            "Apache-2.0 explicitly grants patent rights, while GPL-2.0 does not allow such additional restrictions.",
        )
        self._set_incompatible(
            "GPL-2.0-or-later",
            "Apache-2.0",
            "GPL-2.0-or-later is incompatible with Apache-2.0 when distributed under GPL-2.0 terms. "
            "The patent grant in Apache-2.0 conflicts with GPL-2.0's requirements.",
        )

        self._set_incompatible(
            "AGPL-3.0-only",
            "Apache-2.0",
            "AGPL-3.0-only is incompatible with Apache-2.0. The network copyleft requirements of AGPL-3.0 "
            "conflict with Apache-2.0's more permissive terms for network-distributed software.",
        )

        self._set_incompatible(
            "AGPL-3.0-only",
            "MIT",
            "AGPL-3.0-only imposes network copyleft requirements that are not present in MIT. "
            "Combining them may require the entire work to be licensed under AGPL-3.0.",
        )

        self._set_incompatible(
            "AGPL-3.0-only",
            "BSD-3-Clause",
            "AGPL-3.0-only's network copyleft requirements conflict with BSD-3-Clause's permissive terms. "
            "BSD components may need to be re-licensed or separated.",
        )

        self._set_incompatible(
            "GPL-3.0-only",
            "MPL-1.1",
            "GPL-3.0-only is incompatible with MPL-1.1 due to different copyleft requirements. "
            "MPL-1.1 has file-level copyleft while GPL-3.0 has project-level copyleft.",
        )

        self._set_incompatible(
            "Apache-2.0",
            "GPL-2.0-only",
            "Apache-2.0's patent grant clause is incompatible with GPL-2.0-only's requirement that no additional restrictions be imposed. "
            "This is a well-known licensing conflict.",
        )
        self._set_incompatible(
            "Apache-2.0",
            "GPL-2.0",
            "Apache-2.0's patent grant clause is incompatible with GPL-2.0's requirement that no additional restrictions be imposed. "
            "This is a well-known licensing conflict.",
        )

        self._set_incompatible(
            "CDDL-1.0",
            "GPL-2.0-only",
            "CDDL-1.0 is incompatible with GPL-2.0-only. The file-level copyleft of CDDL conflicts "
            "with the project-level copyleft of GPL-2.0.",
        )
        self._set_incompatible(
            "CDDL-1.0",
            "GPL-2.0",
            "CDDL-1.0 is incompatible with GPL-2.0. The file-level copyleft of CDDL conflicts "
            "with the project-level copyleft of GPL-2.0.",
        )

        self._set_incompatible(
            "CDDL-1.0",
            "GPL-3.0-only",
            "CDDL-1.0 is incompatible with GPL-3.0-only. The different copyleft scopes (file-level vs project-level) "
            "create a licensing conflict.",
        )

        for lic in permissive_licenses:
            if lic != "Apache-2.0":
                self._set_incompatible(
                    "AGPL-3.0-or-later",
                    lic,
                    f"AGPL-3.0-or-later's network copyleft requirements may conflict with {lic}'s permissive terms. "
                    "Ensure compliance with AGPL's network distribution clauses when combining.",
                )

        for gpl in strong_copyleft:
            for agpl in network_copyleft:
                self._set_incompatible(
                    gpl,
                    agpl,
                    f"{gpl} and {agpl} have different copyleft requirements. AGPL adds network distribution "
                    "obligations that GPL does not cover, creating a potential conflict.",
                )

    def _set_incompatible(self, lic_a: str, lic_b: str, reason: str) -> None:
        self._compatibility_matrix.setdefault(lic_a, {})
        self._compatibility_matrix.setdefault(lic_b, {})
        self._incompatibility_reasons.setdefault(lic_a, {})
        self._incompatibility_reasons.setdefault(lic_b, {})

        self._compatibility_matrix[lic_a][lic_b] = False
        self._compatibility_matrix[lic_b][lic_a] = False
        self._incompatibility_reasons[lic_a][lic_b] = reason
        self._incompatibility_reasons[lic_b][lic_a] = reason

    def check_compatibility(self, licenses: List[str]) -> Tuple[bool, List[str]]:
        if not licenses:
            return (True, [])

        try:
            cleaned_licenses = [lic.strip() for lic in licenses if lic and lic.strip()]
            unique_licenses = list(dict.fromkeys(cleaned_licenses))

            if len(unique_licenses) <= 1:
                return (True, [])

            incompatibilities: List[str] = []
            checked_pairs: Set[str] = set()

            for i, lic1 in enumerate(unique_licenses):
                for lic2 in unique_licenses[i + 1 :]:
                    pair_key = tuple(sorted([lic1, lic2]))
                    if pair_key in checked_pairs:
                        continue
                    checked_pairs.add(pair_key)

                    if not self.can_combine(lic1, lic2):
                        reason = self.explain_incompatibility(lic1, lic2)
                        incompatibilities.append(
                            f"Conflict between {lic1} and {lic2}: {reason}"
                        )

            return (len(incompatibilities) == 0, incompatibilities)

        except Exception as e:
            raise RuntimeError(
                f"Failed to check license compatibility: {e}"
            ) from e

    def can_combine(self, license_a: str, license_b: str) -> bool:
        if not license_a or not license_b:
            return False

        try:
            license_a = license_a.strip()
            license_b = license_b.strip()

            if license_a == license_b:
                return True

            if license_a in self._compatibility_matrix:
                if license_b in self._compatibility_matrix[license_a]:
                    return self._compatibility_matrix[license_a][license_b]

            lic_a_info = self._license_db.get_license(license_a)
            lic_b_info = self._license_db.get_license(license_b)

            if lic_a_info and lic_b_info:
                if lic_a_info.is_permissive and lic_b_info.is_permissive:
                    return True

                if lic_a_info.is_copyleft and lic_b_info.is_copyleft:
                    return self._check_copyleft_compatibility(license_a, license_b)

                if (lic_a_info.is_permissive and lic_b_info.is_copyleft) or (
                    lic_b_info.is_permissive and lic_a_info.is_copyleft
                ):
                    return True

            return True

        except Exception as e:
            raise RuntimeError(
                f"Failed to check if {license_a} can combine with {license_b}: {e}"
            ) from e

    def explain_incompatibility(self, license_a: str, license_b: str) -> str:
        if not license_a or not license_b:
            return "Invalid license(s) provided"

        try:
            license_a = license_a.strip()
            license_b = license_b.strip()

            if license_a == license_b:
                return "Licenses are identical, no compatibility issue"

            if (
                license_a in self._incompatibility_reasons
                and license_b in self._incompatibility_reasons[license_a]
                and self._incompatibility_reasons[license_a][license_b]
            ):
                return self._incompatibility_reasons[license_a][license_b]

            if self.can_combine(license_a, license_b):
                return "The licenses are compatible"

            lic_a_info = self._license_db.get_license(license_a)
            lic_b_info = self._license_db.get_license(license_b)

            if lic_a_info and lic_b_info:
                if lic_a_info.is_copyleft and lic_b_info.is_copyleft:
                    return (
                        f"Both {license_a} and {license_b} are copyleft licenses but from different families. "
                        "Their copyleft requirements may conflict when combined in the same project."
                    )

                if lic_a_info.is_copyleft != lic_b_info.is_copyleft:
                    copyleft_lic = license_a if lic_a_info.is_copyleft else license_b
                    permissive_lic = license_b if lic_a_info.is_copyleft else license_a
                    return (
                        f"{copyleft_lic} is a copyleft license while {permissive_lic} is permissive. "
                        "When combining, the copyleft terms may apply to the entire combined work."
                    )

            return (
                f"Compatibility between {license_a} and {license_b} is uncertain. "
                "Please consult with a legal professional for definitive guidance."
            )

        except Exception as e:
            raise RuntimeError(
                f"Failed to explain incompatibility between {license_a} and {license_b}: {e}"
            ) from e

    def _check_copyleft_compatibility(self, lic1: str, lic2: str) -> bool:
        gpl_v2 = ["GPL-2.0-only", "GPL-2.0-or-later"]
        gpl_v3 = ["GPL-3.0-only", "GPL-3.0-or-later"]
        lgpl = ["LGPL-2.1-only", "LGPL-2.1-or-later", "LGPL-3.0-only", "LGPL-3.0-or-later"]
        agpl = ["AGPL-3.0-only", "AGPL-3.0-or-later"]

        def family(lic: str) -> str:
            if lic in gpl_v2:
                return "gpl_v2"
            if lic in gpl_v3:
                return "gpl_v3"
            if lic in lgpl:
                return "lgpl"
            if lic in agpl:
                return "agpl"
            return "other"

        f1 = family(lic1)
        f2 = family(lic2)

        if f1 == "other" or f2 == "other":
            return True

        if f1 == f2:
            return True

        if (f1 == "gpl_v2" and f2 == "lgpl") or (f1 == "lgpl" and f2 == "gpl_v2"):
            return True

        if (f1 == "gpl_v3" and f2 == "lgpl") or (f1 == "lgpl" and f2 == "gpl_v3"):
            return True

        if (f1 == "gpl_v2" and f2 == "gpl_v3") or (f1 == "gpl_v3" and f2 == "gpl_v2"):
            if "GPL-2.0-or-later" in [lic1, lic2]:
                return True
            return False

        return False
