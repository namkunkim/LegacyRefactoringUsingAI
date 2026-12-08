# 문제 1 뮤테이션 결과 — 고치기 전 코드

명령: `.\.venv\Scripts\python.exe harness\mutate.py 1` (앱의 임시 복사본에 버그를 하나씩 넣고 회귀 테스트를 돌렸다)
결과: **7개 중 7개 잡았다** (7초). 단독 실행한 `ingredients-limit-boundary`도 잡았다(실패: `test_r3_…`의 「재료 3개」 데이터).

| 뮤테이션 | 넣은 버그 | 잡은 테스트 | 지키는 기능 |
|---|---|---|---|
| show-inactive | 판매 중지 상품도 목록에 보인다 | test_c2_category_selection_counts · test_r1_only_active_products | R1 |
| closed-store-stock | 휴업 매장 재고까지 더한다 | test_r4_open_store_stock_and_soldout | R4 |
| python-round | 별점을 짝수 쪽 반올림(4.25 → 4.2) | test_d1_detail_rating_head · test_r5_rating_without_hidden | R5 · D1 |
| inflated-aggregate | 재고와 리뷰를 JOIN해 재고 합계가 부풀려진다 | test_r4_open_store_stock_and_soldout · test_r7_changes_show_on_next_request | R4 |
| page-cache | 목록 화면을 60초 캐시한다 | test_c4_price_format · test_r3_ingredients_top3_sorted 외 8개 | R7 |
| ingredients-unsorted | 재료를 가나다순이 아니라 넣은 순서대로 보인다 | test_r3_ingredients_top3_sorted | R3 |
| ingredients-limit-boundary | 재료 딱 3개에도 「외 0개」를 붙인다(경계 한 칸) | test_r3_ingredients_top3_sorted | R3 |

돌리지 않은 것: `extra-query-per-row`(G1) — 「고친 뒤에만」 쓰는 뮤테이션이라 이 목록에 없다. 4단계 수정 뒤 `mutate.py 1`을 다시 돌려 8개를 확인한다.
