# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

코드는 고치지 않았다. 아래 근거는 직접 열어 본 코드(파일:줄)와 `measure.py 1 --label before` 출력이다.

## 1. 왜 느린가

요청을 따라간 길: `/products/` → `catalog/urls.py:9` → `catalog/views.py:27 product_list` → `templates/catalog/product_list.html` → `catalog/models.py`의 `Product` 속성.

뷰는 상품을 한 번 가져온다(`views.py:29`). 그런데 `select_related`/`prefetch_related`가 없고, 템플릿이 상품 한 줄마다 관계 데이터를 다시 DB에서 읽는다(N+1).

| 줄마다 읽는 것 | 코드 | 쿼리 |
|---|---|---|
| 종류 이름 | `product_list.html:20` `product.category.name` (지연 로딩) | 1 |
| 주요 재료 | `product_list.html:23` → `models.py:54` `self.ingredients.order_by("name")` | 1 |
| 재고 | `product_list.html:24` → `models.py:62` `self.stocks.filter(...).aggregate(...)` | 1 |
| 별점 | `product_list.html:27`에서 `rating_summary`를 **두 번** 부른다(비교 한 번 + 출력 한 번). → `models.py:68` `self.reviews.filter(...).aggregate(...)` | 2 |

줄마다 5개다. 속성이 `.order_by` · `.filter`를 새로 걸어서, 미리 가져온 데이터가 있어도 쓰지 못하고 매번 새 쿼리가 나간다.

고정 쿼리: 상품 목록 1(`views.py:29`, 템플릿 `products|length`가 한 번 실행해 캐시) + 종류 필터 개수 `category_nav` 1(`views.py:9`). `?category=`가 붙으면 `get_object_or_404` 1개가 더 든다(`views.py:33`). 세션은 서명 쿠키라 DB 쿼리가 없다(`bakery/settings.py:31`).

### 계산한 쿼리 수 vs 잰 숫자

| 화면 | 상품 수 | 계산 | 계산값 | 잰 값 |
|---|---|---|---|---|
| `?category=cake` | 20 | 20×5 + (목록 1 + 종류 개수 1 + 종류 조회 1) | 103 | 103 ✔ |
| `?category=bread` | 120 | 120×5 + 3 | 603 | 603 ✔ |
| `/products/` | 600 | 600×5 + (목록 1 + 종류 개수 1) | 3,002 | 3,002 ✔ |

세 줄 모두 맞으므로 원인으로 본다. 시간(54 → 289 → 1,475ms)도 쿼리 수와 같은 비율로 늘었다.

## 2. 어떻게 고칠까 — 두 방법 비교

공통 조건: 화면 값은 R1~R7 그대로, 제약 1(한 화면에 모두 · 페이지 나누기 없음), 제약 2(화면 결과 저장 금지 — R7).

| | 방법 A (추천): 한 번에 미리 가져오고, 속성은 가져온 것을 읽는다 | 방법 B: 뷰에서 DB 집계로 값을 미리 계산하고 템플릿이 그 값을 읽는다 |
|---|---|---|
| 하는 일 | `views.py`: `select_related("category")` + `prefetch_related("ingredients", "stocks__store", "reviews")`. `models.py`: 세 속성이 `.all()`로 가져온 데이터를 파이썬에서 거르고 정렬해 계산(속성의 쿼리 호출 제거). | `views.py`: `annotate`(합계 · 개수 · 재료 목록)로 값을 만든다. `product_list.html`: 속성 대신 그 값을 읽고, 재료 줄이기와 별점 반올림을 템플릿/뷰에 다시 쓴다. |
| 바꾸는 파일 | 2개 (`catalog/views.py` · `catalog/models.py`) | 3개 (`views.py` · `product_list.html` · 규칙을 옮기려면 `models.py`/`templatetags`) |
| 쿼리 수 | 고정 6개(상품 1 + 재료 1 + 재고 1 + 매장 1 + 리뷰 1 + 종류 개수 1, `?category=`이면 종류 조회 1 더해 7개), 상품 수와 무관. 코드에서 센 값이며 「추측」 — 4단계에 측정으로 확인 | 비슷하게 고정이지만, 재고 합계와 별점 합계를 한 쿼리에서 같이 집계하면 조인 곱으로 값이 틀어질 수 있어(재고 × 리뷰) 서브쿼리 설계가 필요하다 |
| 규칙 보존 | R3 · R4 · R5의 규칙이 `Product` 속성 한 곳에 그대로 있다(상품 상세도 같은 `rating_summary`를 쓴다 — `product_detail.html:21`) | R3 · R5 규칙이 뷰/템플릿과 모델 두 곳에 갈라진다 → 목록과 상세가 어긋날 위험 |
| 위험 | 리뷰를 모두 가져와서 파이썬에서 거른다(리뷰 수가 매우 많으면 메모리를 더 씀). 이름 정렬이 DB 정렬과 같은지 확인 필요(한글은 같다고 보지만 「추측」) | 반올림 방식을 DB 집계에서 다시 구현해야 한다(R5: 4.25 → 4.3) |

**추천: 방법 A.** 파일이 2개로 적고 업무 규칙이 한 곳에 남는다. 템플릿은 바꾸지 않는다.

주의(고칠 때 지킬 것):
- 속성 안에서 `.order_by()` · `.filter()`를 다시 걸면 미리 가져온 데이터를 버리고 쿼리가 또 나간다. `.all()`을 쓴다.
- `prefetch_related`는 요청마다 새로 가져오므로 R7(바뀐 값이 다음 요청에 바로 보임)과 제약 2(결과 저장 금지)를 어기지 않는다. 캐시는 쓰지 않는다.
- 상품 상세(`shop_views.py:15`)는 미리 가져오지 않고 `product.rating_summary`만 쓴다. 속성이 `.all()`로 바뀌어도 쿼리 1개로 값이 같아야 한다.

## 3. 영향 범위

바꿀 코드를 쓰는 곳을 검색했다(`ingredient_names` · `stock_total` · `rating_summary` · `product_list`).

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `models.py` `Product.ingredient_names` | `product_list.html:23` (그 밖에 없음) | 상품 목록의 「주요 재료」 칸 (R3) |
| `models.py` `Product.stock_total` | `product_list.html:24` (그 밖에 없음) | 상품 목록의 「재고(영업 매장)」 칸 · 품절 표시 (R4) |
| `models.py` `Product.rating_summary` | `product_list.html:27`(두 번) · `product_detail.html:21` | 상품 목록의 「평균 별점」 칸 (R5) · **상품 상세의 리뷰 머리 별점** (새 기능) |
| `views.py` `product_list` | `urls.py:9`, 링크: `base.html:54` · `home.html:11,13` · `order_complete.html:20` · `product_detail.html:5` | 목록 표시 · 판매 중지 숨김(R1) · 종류 순서와 가나다순(R2) · 종류 선택 · 상품명 링크(R6) · 바뀐 재고/리뷰 즉시 반영(R7) |

「고친 코드가 닿는 화면」: 상품 목록(전체 · 종류 선택)과 **상품 상세**(공용 `rating_summary`). 홈 · 주문 · 예약 화면은 바꿀 코드를 쓰지 않는다(`reservations/views.py:21`은 `Product`를 쓰지만 세 속성은 쓰지 않는다).

`notes/keep-1.md`에 없는 기능: **상품 상세의 리뷰 머리 별점**(`product_detail.html:21`). 이 기능도 테스트로 지켜야 한다.

## 4. 건드리지 않을 파일

- `templates/catalog/product_list.html`, `catalog/urls.py`, `catalog/shop_views.py`, `templates/catalog/product_detail.html`
- 모델 필드와 마이그레이션(`catalog/migrations/`)
- `docs/` · `harness/` · 테스트 · seed · `bakery/diagnostics.py`(고치지 않는 폴더)

## 5. 확인하지 못한 것 (추측)

- 한글 이름의 DB 정렬과 파이썬 `sorted`가 같다는 것은 SQLite 기본 정렬(바이트 순)과 UTF-8 특성에서 온 추측이다. 테스트로 확인한다.
- 방법 A 적용 뒤 실제 쿼리 수는 고치기 전에 측정하지 않았다. 4단계에서 `check.py 1 --label after`로 확인한다.
