# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

코드는 고치지 않았다. 아래 근거는 직접 열어 본 코드(파일:줄)와 참여자가 브라우저에서 본 금액(`notes/problems.md` 「요청 2」)이다.

## 1. 왜 화면마다 다른가

같은 「골드 회원가」를 **네 곳이 각자 계산**하고, 배너는 할인율을 **글자로 박아 두었다**. 규칙(P2: 할인율은 설정에서, 10원 미만 버림)을 지키는 곳은 둘뿐이다.

| 화면 | 요청 길 | 계산하는 코드 | 할인율 출처 | 끝자리 처리 |
|---|---|---|---|---|
| 상품 목록 회원가 칸 | `urls.py:9` → `views.py:27` → `product_list.html:22` | `templatetags/member.py:14-19` `member_price` 필터 | 설정 `MEMBER_DISCOUNT_RATES` (`member.py:16`) | 10원 미만 버림 ✔ |
| 상품 상세 회원가 | `urls.py:10` → `shop_views.py:14` → `product_detail.html:9` | `shop_views.py:17-19` (필터와 같은 식을 한 번 더 씀) | 설정 (`shop_views.py:17`) | 10원 미만 버림 ✔ |
| 장바구니 단가 | `urls.py:12` → `shop_views.py:59` → `cart.html:13` | `shop_views.py:70` `Decimal(price * 0.9).quantize(1E1, ROUND_HALF_UP)` | **숫자 `0.9` 하드코딩** | **10원 단위 반올림** ✘ |
| 주문 단가 · 금액 | `urls.py:15` → `shop_views.py:79` → `order_complete.html:12,14,19` | `shop_views.py:92` `int(price * 0.9) // 10 * 10` | **숫자 `0.9` 하드코딩** | 10원 미만 버림 ✔ |
| 헤더 배너 | `base.html:57` → `partials/header_extra.html:11` | 없음 | **문구 「골드 회원 10% 할인」 하드코딩** | — |

원인 둘:
1. 장바구니(`shop_views.py:70`)가 규칙과 다른 끝자리 처리(반올림)를 쓴다 → 지금 설정에서도 장바구니만 금액이 틀린다(고객 문의의 3,920원).
2. 할인 계산이 네 곳에 흩어져 있고, 그중 장바구니 · 주문 · 배너는 설정을 읽지 않는다 → 설정을 15%로 바꾸면 세 화면이 따라가지 않는다(요청서 완료 조건 2, 제약 1 · 2 위반).

### 코드대로 계산한 값 vs 본 값 (호두 깜빠뉴 정가 4,350원, 골드, 2개)

| 화면 | 코드대로 계산 | 계산값 | 브라우저에서 본 값 |
|---|---|---|---|
| 목록 · 상세 | 4,350 × 90 // 100 = 3,915 → 3,915 − 5 | 3,910원 | 3,910원 ✔ (목록인지 상세인지 기록에 없음) |
| 장바구니 단가 | 4,350 × 0.9 = 3,915 → 10원 단위 반올림(HALF_UP) | 3,920원 | 3,920원 ✔ |
| 장바구니 줄 · 합계 | 3,920 × 2 | 7,840원 | 7,840원 ✔ |
| 주문 단가 · 금액 | int(3,915) // 10 × 10 = 3,910 / × 2 | 3,910원 · 7,820원 | 3,910원 · 7,820원 ✔ |
| 헤더 배너 | 고정 문구 | 「골드 회원 10% 할인」 | 아직 보지 않음 |

본 값이 모두 계산값과 맞으므로 위 두 가지를 원인으로 본다.

### 할인율을 15%로 바꾸면 (규칙: 4,350 × 85 ÷ 100 = 3,697.5 → 3,690원, 배너 「15%」)

| 화면 | 코드대로 계산 | 따라가나 |
|---|---|---|
| 목록 | 4,350 × 85 // 100 = 3,697 → 3,690원 | O |
| 상세 | 같은 식 → 3,690원 | O |
| 장바구니 | `0.9` 고정 → 3,920원 | X |
| 주문 | `0.9` 고정 → 3,910원 | X |
| 헤더 배너 | 「골드 회원 10% 할인」 고정 | X |

→ 2/5만 따라간다. 이 값은 코드에서 계산한 것이며 측정 전이라 「추측」이다(3단계 `check.py 2 --label before`가 확인한다).

### 검증 도구가 세는 숫자 (`harness/problems/p2_member_price.py:40-77`의 규칙으로 코드에서 셈)

- 설정 참조 2곳: `shop_views.py:17` · `templatetags/member.py:16` (G2 통과 조건은 1곳)
- 하드코딩 3곳: `shop_views.py:70`(0.9) · `shop_views.py:92`(0.9) · `partials/header_extra.html:11`(10%) (G2 통과 조건은 0곳). 파이썬 주석(`shop_views.py:69`, `:92` 뒤 주석)은 세지 않는다.

## 2. 어떻게 고칠까 — 두 방법 비교

공통 조건: 화면에 보이는 금액 형식과 구성은 그대로(제약 4), 할인율 값은 바꾸지 않는다(제약 3), 설정을 읽고 끝자리를 버리는 곳은 한 곳(제약 1 · 2).

| | 방법 A (추천): 이미 규칙대로 계산하는 `member_price` 필터를 유일한 계산 장소로 쓴다 | 방법 B: 새 파일 `catalog/pricing.py`에 계산을 모으고 모두가 그것을 쓴다 |
|---|---|---|
| 하는 일 | `templatetags/member.py`: 할인율을 돌려주는 함수(필터)를 더하고, `member_price`가 그것을 쓰게 한다(설정 참조는 이 파일 한 곳). `shop_views.py`: 상세 · 장바구니 · 주문이 `member_price`를 불러 쓰고, `0.9` · 반올림 식 · 상세의 중복 식을 지운다(설정 참조 0곳). `header_extra.html`: `{% load member %}` 후 배너의 숫자를 할인율 필터로 바꾼다. | `pricing.py`(새 파일): 할인율 · 회원가 함수. `member.py` 필터는 그 함수를 부르기만 한다. `shop_views.py`는 A와 같이 고친다. 배너용 할인율은 `context_processors.py`가 넘기고 `header_extra.html`이 읽는다. |
| 바꾸는 파일 | 3개 (`templatetags/member.py` · `shop_views.py` · `partials/header_extra.html`) | 5개 (`pricing.py` 새 파일 · `member.py` · `shop_views.py` · `context_processors.py` · `header_extra.html`) |
| 규칙이 한 곳에 남나 | 남는다 — 설정 읽기와 10원 미만 버림이 `member.py` 한 곳 | 남는다 — `pricing.py` 한 곳 |
| 위험 | 뷰(`shop_views.py`)가 템플릿 필터 모듈을 불러 쓰는 모양이 된다(동작에는 문제 없음, 구조상 어색함). 배너 템플릿이 `{% load member %}`를 빠뜨리면 모든 화면이 오류가 난다 — `base.html`을 쓰는 7개 화면 모두에 닿는다. | 파일이 많아 `[범위]`에 적을 파일이 늘고, 바꾸는 곳마다 깨질 기회가 늘어난다. 구조는 더 깔끔하다(뷰 · 필터 · 배너가 모두 계산 모듈을 본다). |

**추천: 방법 A.** 바꿀 파일이 3개로 가장 적고, 이미 규칙대로 계산하던 코드(`member.py:14-19`)를 그대로 정답 계산으로 쓰므로 목록 금액이 바뀔 위험이 없다. 구조를 더 중시하면 방법 B를 고른다(사람이 판단).

주의(고칠 때 지킬 것):
- 일반 등급(P1)은 정가를 그대로 써야 한다. `member_price`는 할인율 0이어도 10원 미만을 버리므로, 정가에 일의 자리가 있으면 일반 등급 금액이 바뀐다. 장바구니 · 주문에서 일반 등급은 지금처럼 정가를 쓰게 둔다(지금 seed 정가는 50원 단위라 화면 차이는 없을 것 — `catalog/seeding.py:92`, 특별 상품 정가는 확인하지 않음, 「추측」).
- 배너는 골드일 때만 보이는 조건(`header_extra.html:11`)과 문구 형식(「골드 회원 N% 할인」)을 그대로 둔다(제약 4).
- `from decimal import ...`(`shop_views.py:3`)는 장바구니 식을 지우면 쓰는 곳이 없어진다.

## 3. 영향 범위

바꿀 코드를 쓰는 곳을 검색했다(`member_price` · `MEMBER_DISCOUNT_RATES` · `product_detail` · `cart_view` · `order_create` · `header_extra`).

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `templatetags/member.py` `member_price` | `product_list.html:22` (방법 A면 `shop_views.py`의 상세 · 장바구니 · 주문도) | 상품 목록의 골드 회원가 칸 (P2) |
| `templatetags/member.py` 할인율 필터(새로 더함) | `header_extra.html:11` | 헤더 배너의 할인율 (P4) |
| `shop_views.py` `product_detail` | `urls.py:10` → `product_detail.html:9` | 상품 상세의 회원가 (P2) · 일반 등급에는 회원가를 숨김 (P1) |
| `shop_views.py` `cart_view` | `urls.py:12` → `cart.html:13,15,20` | 장바구니 단가 · 줄 금액 · 합계 (P1 · P2 · P3, C1) |
| `shop_views.py` `order_create` | `urls.py:15` → `order_complete.html:12,14,19`, 저장 `models.py:101` `OrderLine.unit_price` · `Order.total` | 주문 완료 단가 · 금액 · 주문 금액 (P1 · P2 · P3) · 주문에 저장되는 단가와 합계 (새 기능) · 주문 뒤 장바구니 비우기 (새 기능) |
| `partials/header_extra.html` | `base.html:57` → `base.html`을 쓰는 7개 화면(홈 · 목록 · 상세 · 장바구니 · 주문 완료 · 픽업 예약 · 예약 완료) | 모든 화면의 헤더 배너 (P4) · 회원 등급 선택 폼 (새 기능) |

「고친 코드가 닿는 화면」: 상품 목록 · 상품 상세 · 장바구니 · 주문 완료, 그리고 헤더를 함께 쓰는 **홈과 픽업 예약 · 예약 완료 화면**(`templates/reservations/new.html` · `done.html`이 `base.html`을 쓴다).

`notes/keep-2.md`에 없는 기능(지금은 P1 한 줄뿐):
- 골드 회원가 계산(P2), 줄 금액 · 합계(P3), 배너 할인율(P4)
- 주문에 저장되는 단가와 합계, 주문 뒤 장바구니 비우기
- 회원 등급 선택 폼(헤더 — 모든 화면)
- 문제 1의 테스트 `test_1_features.py:194` `test_c5_gold_shows_member_price_column`도 목록 회원가 칸을 읽는다 — 이 테스트도 계속 통과해야 한다.

## 4. 건드리지 않을 파일

- `bakery/settings.py` — 할인율 설정값은 운영팀이 바꾼다(제약 3)
- `catalog/views.py` · `catalog/urls.py` · `catalog/models.py` · `catalog/context_processors.py`(방법 A) · `catalog/templatetags/bakery_format.py`(금액 형식, 제약 4)
- 템플릿 `catalog/product_list.html` · `product_detail.html` · `cart.html` · `order_complete.html` · `base.html`
- 문제 1 · 3의 파일(`reservations/` 포함), 모델 필드와 마이그레이션
- `docs/` · `harness/` · 테스트 · 제공 테스트 도구 · seed · `bakery/diagnostics.py`

## 5. 확인하지 못한 것 (추측)

- 할인율 15%일 때의 화면 값(2/5)은 코드에서 계산했다. 3단계 측정으로 확인한다.
- 헤더 배너 문구와 서버 창 `[디버그]` 뷰 이름은 참여자가 아직 보지 않았다.
- `4,350 × 0.9`의 부동소수 결과가 정확히 3,915.0이라는 것은 본 금액(장바구니 3,920원, 주문 3,910원)과 맞는다는 데서 온 추측이다. 다른 정가에서는 `int(price * 0.9)`가 1원 아래로 떨어질 수 있다(고치면 정수 계산만 남아 사라진다).
- 특별 상품 정가가 모두 10원 단위인지는 확인하지 않았다(일반 등급 주의 사항과 관련).
