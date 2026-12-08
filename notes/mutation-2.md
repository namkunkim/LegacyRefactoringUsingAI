# 문제 2 뮤테이션 결과 — 고치기 전 코드

명령: `.\.venv\Scripts\python.exe harness\mutate.py 2` (앱의 임시 복사본에 버그를 하나씩 넣고 회귀 테스트를 돌렸다)
결과: **4개 중 4개 잡았다** (4초).

| 뮤테이션 | 넣은 버그 | 잡은 테스트 | 지키는 기능 |
|---|---|---|---|
| round-not-floor | 목록·상세 회원가를 10원 단위 반올림으로 계산한다(3,915 → 3,920) | test_p2_gold_member_price_floors_below_10won | P2 |
| basic-gets-discount | 장바구니·주문에서 일반 등급에도 골드 할인을 적용한다 | test_p1_basic_sees_list_price_everywhere | P1 |
| cart-ignores-quantity | 장바구니 줄 금액에 수량을 곱하지 않는다 | test_p3_line_total_and_total | P3 |
| banner-wrong-rate | 헤더 배너에 실제와 다른 할인율(5%)을 적는다 | test_p4_banner_shows_applied_rate_on_every_screen | P4 |

돌리지 않은 것: `extra-literal` · `second-setting-read`(G2) — 「고친 뒤에만」 쓰는 뮤테이션이라 이 목록에 없다. 4단계 수정 뒤 `mutate.py 2`를 다시 돌려 6개를 확인한다.

참고: 지킬 기능 O1(주문 저장과 장바구니 비우기) · H1(헤더 등급 선택)을 잡는 뮤테이션은 제공 목록에 없다. 이 두 기능은 위 4개로 검증하지 않았다.
