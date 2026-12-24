"""Judges the items of generate `case` constructs against the combinations of their module.

A generate `case` is judged like a case statement: each item is resolved to the value it has in each combination, and two items
with the same value are a duplicate. The judgment covers every item, including one of a block the instance does not elaborate.
It reuses the judgment of the case items of a case statement (`conditional_and_case_statements/case_items_stage2`).
"""
from __future__ import annotations

from collections.abc import Iterable

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.case_coverage.case_items import CaseItemsSite
from ..conditional_and_case_statements.case_items_stage2 import judge_case_items_sites


def case_generate_sites_of_payloads(payloads: Iterable[dict]) -> list[CaseItemsSite]:
    return [CaseItemsSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.CASE_GENERATE_ITEMS]


judge_case_generate_sites = judge_case_items_sites
