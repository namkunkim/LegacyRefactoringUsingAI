"""문제 3 픽업 예약 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과). 번호는 harness/CONTRACT-3.md 「재현 테스트」 표.

지금 = 2026-12-01(화) 14:00 서울. 맞는 결과는 docs/rules-3.md(RP1 · RP6, 결정 테이블 E2 · E3 · E8 · E9)로 정했다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
DONE = "예약 완료: 확인 번호 P"


def msg_over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


class PickupProblemTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("식빵·하드빵", "bread"), slug=SLUG)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    def go(self, quantity, date, time, store=None):
        with frozen_now(NOW):
            return reserve(self.client, store or self.store, SLUG, quantity, date, time)["message"]

    # 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다
    def test_c1_closed_weekday_rejected_open_day_accepted(self):
        monday = self.go(2, "2026-12-07", "11:00")
        self.assertEqual(monday, "선택한 날(월요일)은 본점 휴무일입니다.", "본점 12-07(월) 11:00 2개 — 휴무 안내")
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0}, "휴무일 예약은 저장하지 않는다")
        sunday = self.go(2, "2026-12-06", "11:00")
        self.assertTrue(sunday.startswith(DONE), f"본점 12-06(일) 11:00 2개 — 예약 완료여야 한다, 화면 「{sunday}」")

    # 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다
    def test_c1_other_store_closed_weekday(self):
        gangnam = make_pickup_store("강남점", opens=9, closes=21, closed_weekday=6)  # 일요일 휴무
        sunday = self.go(2, "2026-12-06", "11:00", store=gangnam)
        self.assertEqual(sunday, "선택한 날(일요일)은 강남점 휴무일입니다.", "강남점 12-06(일) 11:00 2개 — 휴무 안내")
        saturday = self.go(2, "2026-12-05", "11:00", store=gangnam)
        self.assertTrue(saturday.startswith(DONE), f"강남점 12-05(토) 11:00 2개 — 예약 완료여야 한다, 화면 「{saturday}」")

    # 하루 한도는 시각이 달라도 그날 합계로 센다
    def test_c2_different_times_summed_per_day(self):
        self.go(10, "2026-12-02", "11:00")
        over = self.go(3, "2026-12-02", "12:00")
        self.assertEqual(over, msg_over(2), "11:00 10개가 있을 때 12:00 3개 (10 + 3 > 12)")
        exact = self.go(2, "2026-12-02", "12:00")
        self.assertTrue(exact.startswith(DONE), f"12:00 2개 (10 + 2 = 12) — 예약 완료여야 한다, 화면 「{exact}」")
        self.assertEqual(saved_counts()["reservations"], 2, "거절한 예약은 저장하지 않는다")

    # 하루 한도는 시각이 달라도 그날 합계로 센다
    def test_c2_early_pickup_counted_in_seoul_date(self):
        self.go(10, "2026-12-03", "08:00")  # 서울 08:00 = UTC 전날 23:00
        same_day = self.go(3, "2026-12-03", "11:00")
        self.assertEqual(same_day, msg_over(2), "12-03 08:00 10개가 있을 때 12-03 11:00 3개 (서울 날짜로 같은 날)")
        other_day = self.go(10, "2026-12-02", "12:00")
        self.assertTrue(other_day.startswith(DONE),
                        f"12-03 08:00 예약은 12-02 합계에 들지 않는다 — 12-02 12:00 10개는 예약 완료, 화면 「{other_day}」")
