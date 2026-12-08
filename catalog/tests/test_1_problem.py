"""문제 1 상품 목록 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과). 번호는 harness/CONTRACT-1.md 「재현 테스트」 표."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_products

LIMIT = 8


class ProductListQueryTest(TestCase):
    def count_queries(self):
        with CaptureQueriesContext(connection) as captured:
            self.assertEqual(self.client.get("/products/").status_code, 200)
        return len(captured.captured_queries)

    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_independent_of_products(self):
        make_products(5)
        small = self.count_queries()
        make_products(20)
        large = self.count_queries()
        self.assertTrue(
            small == large and large <= LIMIT,
            f"쿼리 수 : 상품 5개 → 쿼리 {small}개, 상품 25개 → 쿼리 {large}개({large - small}개 증가), 기준 증가 0개 · {LIMIT}개 이하",
        )
