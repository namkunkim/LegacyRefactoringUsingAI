"""문제 1 상품 목록 — 회귀 테스트(지킬 기능: 고치기 전후 모두 통과).

맞다고 볼 값은 업무 규칙(docs/rules-1.md)으로 계산한 값이다. 번호는 harness/CONTRACT-1.md 「지킬 기능」 표.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

LIST = "/products/"


def row_html(html, slug):
    """목록 HTML에서 그 상품의 <tr> 한 줄."""
    found = re.search(rf'<tr data-product="{re.escape(slug)}">(.*?)</tr>', html, re.S)
    return found.group(1) if found else ""


def filter_labels(html):
    """종류 필터 링크의 글자 목록."""
    box = re.search(r'class="filters"[^>]*>(.*?)</div>', html, re.S).group(1)
    return [" ".join(text.split()) for text in re.findall(r"<a [^>]*>(.*?)</a>", box, re.S)]


def header_cells(html):
    head = re.search(r"<thead>(.*?)</thead>", html, re.S).group(1)
    return [" ".join(text.split()) for text in re.findall(r"<th[^>]*>(.*?)</th>", head, re.S)]


def row_count(html):
    return re.search(r'id="row-count">(.*?)<', html).group(1)


def detail_rating(html):
    found = re.search(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", html, re.S)
    return " ".join(found.group(1).split()) if found else None


class ProductListFeatureTest(TestCase):
    def get_html(self, url=LIST):
        return self.client.get(url).content.decode("utf-8")

    def rows(self, url=LIST):
        return by_name(read_rows(self.get_html(url)))

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products(self):
        cake = make_category("케이크", "cake", display_order=1)
        make_product("녹차 롤", cake)
        make_product("단종 롤", cake, is_active=False)
        shown = names(read_rows(self.get_html()))
        self.assertEqual(shown, ["녹차 롤"], f"판매 중 1개 + 판매 중지 1개 → 1줄이어야 한다 : 보인 상품 {len(shown)}개 {shown}")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("호두 롤", cake)
        make_product("우유 식빵", bread)
        make_product("녹차 롤", cake)
        shown = names(read_rows(self.get_html()))
        self.assertEqual(shown, ["녹차 롤", "호두 롤", "우유 식빵"], f"종류 순서 → 가나다순이어야 한다 : 보인 순서 {shown}")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_top3_sorted(self):
        cake = make_category("케이크", "cake")
        # 넣는 순서를 가나다순과 다르게 둔다(정렬을 빠뜨리면 드러나게)
        make_product("재료 3개", cake, ingredients=["설탕", "버터", "밀가루"])
        make_product("재료 4개", cake, ingredients=["설탕", "버터", "밀가루", "달걀"])
        make_product("재료 5개", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        make_product("재료 0개", cake)
        rows = self.rows()
        expected = {
            "재료 3개": "밀가루, 버터, 설탕",  # 딱 3개 → 줄이지 않는다
            "재료 4개": "달걀, 밀가루, 버터 외 1개",  # 한 칸 넘음 → 외 1개
            "재료 5개": "달걀, 밀가루, 버터 외 2개",
            "재료 0개": "",
        }
        for name, value in expected.items():
            with self.subTest(product=name):
                self.assertEqual(rows[name]["ingredients"], value, f"{name} : 주요 재료 「{rows[name]['ingredients']}」, 규칙 값 「{value}」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_open_store_stock_and_soldout(self):
        cake = make_category("케이크", "cake")
        main, gangnam = make_store("본점"), make_store("강남점")
        suwon = make_store("수원점", is_open=False)
        # 리뷰가 여러 개 있어도 재고 합계가 부풀지 않아야 한다
        make_product("영업 3+4 휴업 10", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)], reviews=[4, 5, 3])
        make_product("영업 1", cake, stocks=[(main, 1)])
        make_product("영업 0", cake, stocks=[(main, 0)])
        soldout_closed = make_product("영업 0 휴업 5", cake, stocks=[(main, 0), (suwon, 5)])
        make_product("재고 없음", cake)
        html = self.get_html()
        rows = by_name(read_rows(html))
        expected = {"영업 3+4 휴업 10": "7개", "영업 1": "1개", "영업 0": "품절", "영업 0 휴업 5": "품절", "재고 없음": "품절"}
        for name, value in expected.items():
            with self.subTest(product=name):
                self.assertEqual(rows[name]["stock"], value, f"{name} : 재고 칸 「{rows[name]['stock']}」, 규칙 값 「{value}」")
        self.assertIn('<span class="soldout">품절</span>', row_html(html, soldout_closed.slug),
                      "휴업 매장에만 재고가 있으면 빨간 굵은 글씨(soldout) 「품절」이어야 한다")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_without_hidden(self):
        cake = make_category("케이크", "cake")
        make_product("반올림 경계", cake, reviews=[4, 4, 5, 4, (1, True)])  # 17 / 4 = 4.25 → 4.3
        make_product("보이는 1개", cake, reviews=[5])
        make_product("숨김만", cake, reviews=[(3, True)])
        make_product("리뷰 0개", cake)
        rows = self.rows()
        expected = {"반올림 경계": "4.3 (4)", "보이는 1개": "5.0 (1)", "숨김만": "리뷰 없음", "리뷰 0개": "리뷰 없음"}
        for name, value in expected.items():
            with self.subTest(product=name):
                self.assertEqual(rows[name]["rating"], value, f"{name} : 별점 칸 「{rows[name]['rating']}」, 규칙 값 「{value}」")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake")
        make_product("녹차 롤", cake, slug="cake-001")
        row = self.rows()["녹차 롤"]
        self.assertEqual(row["href"], "/products/cake-001/", f"상품명 링크 : {row['href']}")
        detail = self.get_html(row["href"])
        self.assertIn('<h1 id="product-name">녹차 롤</h1>', detail, "링크를 따라간 상세 화면의 상품명이 「녹차 롤」이어야 한다")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_changes_show_on_next_request(self):
        cake = make_category("케이크", "cake")
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("녹차 롤", cake, stocks=[(main, 3), (gangnam, 4)], reviews=[4, 5])
        before = self.rows()["녹차 롤"]
        self.assertEqual((before["stock"], before["rating"]), ("7개", "4.5 (2)"))
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        Review.objects.filter(product=product, rating=5).update(is_hidden=True)
        after = self.rows()["녹차 롤"]
        self.assertEqual((after["stock"], after["rating"]), ("12개", "4.0 (1)"),
                         f"바꾼 다음 요청 : 재고 「{after['stock']}」 별점 「{after['rating']}」, 규칙 값 「12개」 「4.0 (1)」")

    # 상품 상세의 리뷰 머리에 보이는 별점은 목록과 같은 규칙으로 보인다
    def test_d1_detail_rating_head(self):
        cake = make_category("케이크", "cake")
        boundary = make_product("반올림 경계", cake, reviews=[4, 4, 5, 4, (1, True)])
        hidden = make_product("숨김만", cake, reviews=[(3, True)])
        for product, value in [(boundary, "4.3 (4)"), (hidden, "리뷰 없음")]:
            with self.subTest(product=product.name):
                shown = detail_rating(self.get_html(f"/products/{product.slug}/"))
                self.assertEqual(shown, value, f"{product.name} 상세 리뷰 머리 : 「{shown}」, 규칙 값 「{value}」")

    # 종류 필터는 「전체」와 종류를 표시 순서대로 보인다
    def test_c1_category_filter(self):
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_category("쿠키", "cookie", display_order=3)
        make_product("녹차 롤", cake)
        make_product("우유 식빵", bread)
        labels = filter_labels(self.get_html())
        self.assertEqual(labels, ["전체", "케이크 (1)", "식빵 (1)", "쿠키 (0)"], f"종류 필터 : {labels}")

    # 종류를 고르면 그 종류의 판매 중 상품만 보이고, 필터의 개수와 목록 개수가 같다
    def test_c2_category_selection_counts(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("녹차 롤", cake)
        make_product("호두 롤", cake)
        make_product("단종 롤", cake, is_active=False)
        make_product("우유 식빵", bread)
        html = self.get_html(f"{LIST}?category=cake")
        self.assertEqual(names(read_rows(html)), ["녹차 롤", "호두 롤"])
        self.assertEqual(row_count(html), "2개", f"케이크 선택 목록 개수 : {row_count(html)}")
        self.assertIn("케이크 (2)", filter_labels(html))
        whole = self.get_html()
        self.assertEqual(len(read_rows(whole)), 3, "전체 목록은 판매 중 3줄이어야 한다")
        self.assertEqual(row_count(whole), "3개", f"전체 목록 개수 : {row_count(whole)}")

    # 목록 표의 칸은 상품명 · 종류 · 정가 · 주요 재료 · 재고(영업 매장) · 평균 별점(리뷰 수) 순서다
    def test_c3_table_columns(self):
        make_product("녹차 롤", make_category("케이크", "cake"))
        cells = header_cells(self.get_html())
        self.assertEqual(cells, ["상품명", "종류", "정가", "주요 재료", "재고(영업 매장)", "평균 별점 (리뷰 수)"], f"머리 칸 : {cells}")

    # 정가는 세 자리마다 쉼표를 찍은 원 단위로 보인다
    def test_c4_price_format(self):
        cake = make_category("케이크", "cake")
        make_product("가", cake, price=4350)
        make_product("나", cake, price=12000)
        make_product("다", cake, price=900)
        rows = self.rows()
        self.assertEqual([rows[n]["price"] for n in "가나다"], ["4,350원", "12,000원", "900원"])

    # 골드 등급이면 목록에 정가와 골드 회원가 칸이 함께 보인다
    def test_c5_gold_shows_member_price_column(self):
        make_product("녹차 롤", make_category("케이크", "cake"), price=4350)
        basic = self.rows()["녹차 롤"]
        self.assertNotIn("member_price", basic, "일반 등급에는 회원가 칸이 없어야 한다")
        self.client.post("/member/tier/", {"tier": "gold", "next": LIST})
        html = self.get_html()
        self.assertIn("골드 회원가", header_cells(html))
        gold = by_name(read_rows(html))["녹차 롤"]
        self.assertEqual(gold["price"], "4,350원", f"골드에서도 정가는 그대로 : {gold['price']}")
        # 회원가 금액의 정답은 문제 2 범위라 칸이 있고 금액 형식인지만 본다
        self.assertRegex(gold.get("member_price", ""), r"^[\d,]+원$", "골드 회원가 칸에 금액이 보여야 한다")
