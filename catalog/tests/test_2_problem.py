"""문제 2 회원가 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과). 번호는 harness/CONTRACT-2.md 「재현 테스트」 표."""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import follow_report, source_report

SLUG = "walnut-campagne"


class MemberPriceProblemTest(TestCase):
    def setUp(self):
        make_product("호두 깜빠뉴", make_category("식빵·하드빵", "bread"), price=4350, slug=SLUG)

    # 장바구니 단가도 상세 화면의 회원가와 같다
    def test_c1_cart_unit_matches_detail_member_price(self):
        seen = screen_prices(self.client, SLUG, quantity=2, tier="gold")
        self.assertTrue(
            seen["cart_unit"] == seen["detail"] and seen["cart_total"] == seen["order_total"],
            f"골드 호두 깜빠뉴 2개 : 장바구니 단가 {seen['cart_unit']} · 상세 회원가 {seen['detail']}, "
            f"장바구니 합계 {seen['cart_total']} · 주문 금액 {seen['order_total']} — 기준 두 쌍이 각각 같음",
        )

    # 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다
    def test_g1_all_screens_follow_rate_setting(self):
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            report = follow_report(screen_prices(self.client, SLUG, quantity=2, tier="gold"))
        missed = {name: value for name, (ok, value) in report.items() if not ok}
        self.assertFalse(missed, f"할인율 15%로 바꾸면 다섯 화면이 3,690원 · 「골드 회원 15% 할인」을 따라야 한다 : "
                                 f"{len(report) - len(missed)}/{len(report)} 따름, 따르지 않은 화면 {missed}")

    # 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다
    def test_g2_rate_read_once_no_literals(self):
        found = source_report()
        self.assertTrue(
            len(found["setting_reads"]) == 1 and not found["literals"],
            f"설정 참조 {len(found['setting_reads'])}곳 {found['setting_reads']} · 하드코딩 {len(found['literals'])}곳 "
            f"{found['literals']} — 기준 설정 참조 1곳 · 하드코딩 0곳",
        )
