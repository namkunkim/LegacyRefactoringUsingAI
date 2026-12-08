# 문제 1 코드 리뷰 (review-diff)

결론: 막는 지적 없음. 범위 · 기능 · 요청 모두 통과. 근거: `git diff baseline-1` · `check.py 1 --label after` · 고친 코드에서 돌린 `mutate.py 1`.

| 구분 | 결과 | 근거 |
|---|---|---|
| 범위 | 통과 — 바뀐 앱 파일은 `catalog/models.py` · `catalog/views.py` 두 개뿐 | `[범위] 통과 — baseline-1 뒤 바꿀 파일 2개 중 2개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로` |
| 기능 | 통과 — 영향 범위 기능 8개 포함 회귀 전부 통과, 화면 글자 그대로 | `[회귀 테스트] 13개 중 13개 통과` · `[화면] 표 해시 4곳 중 4곳 같음` |
| 요청 | 통과 — 쿼리 수가 상품 수와 무관, R1~R7 · 제약 1·2 지킴 | `[재현 테스트] 1개 중 1개 통과` · 쿼리 103→7 · 603→7 · 3,002→6 · 전체 목록 1,772.1→121.8ms |

바뀐 줄을 직접 읽은 내용:
- `catalog/models.py:53` `sorted(... ingredients.all())`
- `catalog/models.py:61` `stocks.all()`을 받아 `store.is_open`으로 걸러 더함 (`catalog/views.py:32`가 `stocks__store`를 미리 가져옴)
- `catalog/models.py:65-70` 숨김 리뷰를 빼고 `Decimal` + `ROUND_HALF_UP` 반올림(식은 예전과 같음)
- 테스트 데이터에 맞춘 분기나 상수 없음. 지운 `Count`/`Sum` import는 남은 사용처 없음.

## 지적 표

막는 지적: **없음**. 아래는 모두 참고.

| 구분 | 위치 | 내용 | 고칠 방법 |
|---|---|---|---|
| 참고 | `harness/problems/p1_product_list.py` 뮤테이션 `extra-query-per-row` | 고친 코드에서 이 뮤테이션을 놓친다(5개 중 4개 잡음). `reviews`를 prefetch해서 `count()`가 쿼리를 더 내지 않는 것으로 보인다(추측, 쿼리 수는 재지 않음). G1이 약한 것이 아니라 이 뮤테이션이 고친 코드에서 버그 노릇을 못 하는 것이다. | 앱 코드는 고칠 필요 없음. 테스트는 베이스라인 뒤라 고치지 않음. `notes/mutation-1.md`에 결과와 이유를 적어 두면 된다. |
| 참고 | `harness/problems/p1_product_list.py:121` 뮤테이션 `closed-store-stock` | 찾는 문자열이 예전 `stocks.filter(...).aggregate(...)` 줄이라 「적용할 수 없음」. 새 코드의 휴업 매장 거르기는 뮤테이션으로 확인되지 않았다(R4 회귀 테스트는 통과). | 하네스는 고치지 않는다. 알고 넘어간다. |
| 참고 | `catalog/models.py:61` · `:66` · 상품 상세(`catalog/shop_views.py:15`) | DB 집계 대신 재고 · 리뷰 행을 메모리에 올려 센다. 리뷰가 상품당 수천 건이면 메모리가 늘어난다. 방법 A에서 받아들인 위험이다. | 지금은 할 일 없음. |
| 참고 | `catalog/models.py:53` | 재료 정렬이 SQLite 바이트 순에서 Python 코드포인트 순으로 바뀜. UTF-8에서는 같을 것(추측). R3 테스트와 표 해시가 같아 뒷받침한다. | 할 일 없음. |

## 직접 확인하지 못한 것 (추측)

- `extra-query-per-row`를 놓친 이유가 prefetch 캐시라는 것은 Django 동작으로 추론했다.
