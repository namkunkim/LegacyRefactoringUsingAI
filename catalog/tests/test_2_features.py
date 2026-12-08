"""문제 2 회원가 — 회귀 테스트(지킬 기능: 고치기 전후 모두 통과).

맞다고 볼 값은 업무 규칙(docs/rules-2.md P1~P4)으로 계산한 값이다. 번호는 harness/CONTRACT-2.md 「지킬 기능」 표.
할인율은 운영 설정 값을 읽어 규칙 식에 넣는다(설정이 바뀌어도 규칙으로 계산한 값이 정답이다).
"""

import re

from django.conf import settings
from django.test import TestCase

from catalog.models import Order
from catalog.tests.factories import make_category, make_product
from catalog.tests.pages import read_rows
from catalog.tests.pricing_flow import screen_prices, set_tier


def gold_rate():
    return settings.MEMBER_DISCOUNT_RATES["gold"]


def rule_member_price(price):
    """P2: 정가 × (100 − 할인율) ÷ 100, 10원 미만 버림."""
    discounted = price * (100 - gold_rate()) // 100
    return discounted // 10 * 10


def won(amount):
    return f"{amount:,}원"


def text_of(html, element_id):
    found = re.search(rf'id="{element_id}"[^>]*>(.*?)</', html, flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", "", found.group(1)).split()) if found else ""


def line_rows(html):
    """장바구니 · 주문 완료 표의 행(data-line)을 {slug: 행}으로."""
    return {row["slug"]: row for row in read_rows(html.replace("<tr data-line=", "<tr data-product="))}


def selected_tier(html):
    found = re.search(r'<option value="(\w+)"\s+selected', html)
    return found.group(1) if found else None


class MemberPriceFeatureTest(TestCase):
    def setUp(self):
        self.bread = make_category("식빵·하드빵", "bread", display_order=1)

    def get_html(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, f"{url} 화면이 열려야 한다")
        return response.content.decode("utf-8")

    def order(self, items):
        """장바구니를 비우고 (slug, 수량)을 담은 뒤 장바구니 화면과 주문 완료 화면 HTML을 돌려준다."""
        self.client.post("/cart/clear/")
        for slug, quantity in items:
            self.client.post(f"/cart/add/{slug}/", {"quantity": quantity})
        cart = self.get_html("/cart/")
        done = self.client.post("/order/", follow=True)
        return cart, done.content.decode("utf-8"), done.redirect_chain[-1][0]

    # 일반 등급에는 모든 화면에서 정가가 보인다
    def test_p1_basic_sees_list_price_everywhere(self):
        make_product("호두 깜빠뉴", self.bread, price=4350, slug="basic-even")
        make_product("통밀 깜빠뉴", self.bread, price=4355, slug="basic-odd")  # 일의 자리가 있는 정가: 버리면 안 된다
        for slug, price in (("basic-even", 4350), ("basic-odd", 4355)):
            seen = screen_prices(self.client, slug, quantity=2, tier="basic")
            shown = {key: seen[key] for key in ("list", "detail", "cart_unit", "order_unit")}
            self.assertEqual(shown, dict.fromkeys(shown, won(price)),
                             f"일반 등급 정가 {won(price)} → 네 화면 모두 {won(price)}이어야 한다 : 보인 값 {shown}")
            self.assertEqual(seen["banner"], "", f"일반 등급에는 배너가 없어야 한다 : 보인 배너 「{seen['banner']}」")
        self.assertNotIn('data-col="member_price"', self.get_html("/products/"), "일반 등급 목록에는 회원가 칸이 없어야 한다")
        self.assertNotIn('id="member-price"', self.get_html("/products/basic-even/"), "일반 등급 상세에는 회원가가 없어야 한다")

    # 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다
    def test_p2_gold_member_price_floors_below_10won(self):
        # 10% 기준 할인가: 3,915(일의 자리 5 — 반올림이면 3,920) · 2,214(일의 자리 4) · 3,960(버릴 것 없음)
        prices = {"gold-a": 4350, "gold-b": 2460, "gold-c": 4400}
        for slug, price in prices.items():
            make_product(f"상품 {slug}", self.bread, price=price, slug=slug)
        for slug, price in prices.items():
            seen = screen_prices(self.client, slug, quantity=2, tier="gold")
            expected = won(rule_member_price(price))
            shown = {key: seen[key] for key in ("list", "detail", "order_unit")}
            self.assertEqual(shown, dict.fromkeys(shown, expected),
                             f"골드 정가 {won(price)} → 회원가 {expected}이어야 한다(할인율 {gold_rate()}%, 10원 미만 버림) : 보인 값 {shown}")

    # 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다
    def test_p3_line_total_and_total(self):
        make_product("버터 바게트", self.bread, price=5000, slug="line-a")
        make_product("우유 식빵", self.bread, price=2990, slug="line-b")
        set_tier(self.client, "gold")
        quantities = {"line-a": 2, "line-b": 3}
        cart, done, _ = self.order(quantities.items())
        units = {"line-a": rule_member_price(5000), "line-b": rule_member_price(2990)}
        lines = {slug: units[slug] * quantity for slug, quantity in quantities.items()}
        for page, html, total_id in (("장바구니", cart, "cart-total"), ("주문 완료", done, "order-total")):
            rows = line_rows(html)
            shown = {slug: rows[slug]["line_total"] for slug in quantities}
            self.assertEqual(shown, {slug: won(amount) for slug, amount in lines.items()},
                             f"{page} 줄 금액 = 단가 × 수량 {lines}이어야 한다 : 보인 값 {shown}")
            self.assertEqual(text_of(html, total_id), won(sum(lines.values())),
                             f"{page} 합계 = 줄 금액의 합 {won(sum(lines.values()))}이어야 한다 : 보인 값 {text_of(html, total_id)}")

    # 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다
    def test_p4_banner_shows_applied_rate_on_every_screen(self):
        make_product("호두 깜빠뉴", self.bread, price=4350, slug="banner")
        expected = f"골드 회원 {gold_rate()}% 할인"
        set_tier(self.client, "gold")
        _, done, order_url = self.order([("banner", 1)])
        screens = {"홈": "/", "목록": "/products/", "상세": "/products/banner/", "장바구니": "/cart/",
                   "주문 완료": order_url, "픽업 예약": "/reservations/new/"}
        shown = {name: text_of(self.get_html(url), "member-banner") for name, url in screens.items()}
        self.assertEqual(shown, dict.fromkeys(screens, expected), f"골드 배너는 모든 화면에서 「{expected}」이어야 한다 : 보인 값 {shown}")
        set_tier(self.client, "basic")
        self.assertNotIn('id="member-banner"', self.get_html("/"), "일반 등급에는 배너가 없어야 한다")

    # 주문하면 주문 금액이 저장되고 장바구니가 비워진다
    def test_o1_order_saves_amounts_and_clears_cart(self):
        product = make_product("호두 깜빠뉴", self.bread, price=4350, slug="order")
        set_tier(self.client, "gold")
        _, done, _ = self.order([("order", 2)])
        unit = rule_member_price(4350)
        order = Order.objects.get()
        line = order.lines.get(product=product)
        saved = {"단가": line.unit_price, "수량": line.quantity, "금액": line.line_total, "주문 합계": order.total}
        self.assertEqual(saved, {"단가": unit, "수량": 2, "금액": unit * 2, "주문 합계": unit * 2},
                         f"저장된 주문은 단가 {unit} × 2 = {unit * 2}이어야 한다 : 저장된 값 {saved}")
        self.assertEqual(text_of(done, "order-total"), won(unit * 2), "주문 완료 화면의 주문 금액은 저장된 합계와 같아야 한다")
        self.assertIn('id="cart-empty"', self.get_html("/cart/"), "주문 뒤 장바구니는 비어 있어야 한다")

    # 모든 화면 헤더에서 회원 등급을 고를 수 있고 고른 등급이 표시된다
    def test_h1_tier_select_on_every_screen(self):
        make_product("호두 깜빠뉴", self.bread, price=4350, slug="header")
        _, _, order_url = self.order([("header", 1)])
        screens = {"홈": "/", "목록": "/products/", "상세": "/products/header/", "장바구니": "/cart/",
                   "주문 완료": order_url, "픽업 예약": "/reservations/new/"}
        for tier in ("gold", "basic"):
            set_tier(self.client, tier)
            shown = {name: selected_tier(self.get_html(url)) for name, url in screens.items()}
            self.assertEqual(shown, dict.fromkeys(screens, tier), f"등급 {tier}을 고르면 모든 화면 헤더에 {tier}이 선택되어야 한다 : {shown}")
