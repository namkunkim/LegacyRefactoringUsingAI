"""문제 3 픽업 예약 — 회귀 테스트(고치기 전후 모두 통과). 번호는 harness/CONTRACT-3.md 「지킬 기능」 표.

공통 조건: 지금 = 2026-12-01(화) 14:00 서울, 본점 08:00~20:00 월요일 휴무, 호두 깜빠뉴 하루 한도 12개.
픽업 날짜는 화~토요일만 쓴다(월 · 일은 재현 테스트 C1이 본다). 맞는 결과는 docs/rules-3.md로 정했다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
DONE = "예약 완료: 확인 번호 P"
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QTY = "한 번에 1~10개까지 예약할 수 있습니다."


def msg_over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


class PickupFeatureTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        product = make_product("호두 깜빠뉴", make_category("식빵·하드빵", "bread"), slug=SLUG)
        DailyCapacity.objects.create(store=self.store, product=product, daily_limit=12)

    def go(self, quantity, date, time, slug=SLUG):
        with frozen_now(NOW):
            return reserve(self.client, self.store, slug, quantity, date, time)

    def assertDone(self, result, what):
        self.assertTrue(result["message"].startswith(DONE), f"{what}: 예약 완료여야 한다 — 화면 「{result['message']}」")

    def assertRejected(self, result, expected, what):
        self.assertEqual(result["message"], expected, f"{what}: 안내 「{expected}」여야 한다")

    # 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다
    def test_ok_accepts_and_saves_reservation_and_notification(self):
        result = self.go(2, "2026-12-02", "11:00")
        self.assertEqual(result["message"], "예약 완료: 확인 번호 P00001", "12-02(수) 11:00 2개")
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1}, "성공하면 예약 1건 · 알림 1건")
        self.assertRejected(self.go(11, "2026-12-02", "11:00"), MSG_QTY, "거절되는 예약")
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1}, "거절하면 아무것도 저장하지 않는다")

    # 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다
    def test_rp2_last_pickup_boundary(self):
        self.assertDone(self.go(1, "2026-12-02", "19:30"), "마감 30분 전 19:30")
        self.assertRejected(self.go(1, "2026-12-02", "19:31"), MSG_HOURS, "19:31")
        self.assertEqual(saved_counts()["reservations"], 1, "19:31은 저장하지 않는다")

    # 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다
    def test_rp2_opening_boundary(self):
        self.assertDone(self.go(1, "2026-12-02", "08:00"), "여는 시각 08:00")
        self.assertRejected(self.go(1, "2026-12-02", "07:59"), MSG_HOURS, "07:59")
        self.assertEqual(saved_counts()["reservations"], 1, "07:59는 저장하지 않는다")

    # 픽업은 지금부터 2시간 뒤부터 받는다
    def test_rp3_lead_time_boundary(self):
        self.assertDone(self.go(1, "2026-12-01", "16:00"), "정확히 2시간 뒤 16:00")
        self.assertRejected(self.go(1, "2026-12-01", "15:59"), MSG_LEAD, "1분 모자란 15:59")
        self.assertEqual(saved_counts()["reservations"], 1, "15:59는 저장하지 않는다")

    # 픽업 날짜는 오늘부터 7일 이내만 받는다
    def test_rp4_max_days_boundary(self):
        self.assertDone(self.go(1, "2026-12-08", "11:00"), "7일째 12-08(화)")
        self.assertRejected(self.go(1, "2026-12-09", "11:00"), MSG_DAYS, "8일째 12-09(수)")
        self.assertRejected(self.go(1, "2026-11-28", "11:00"), MSG_DAYS, "지난 날 11-28(토)")
        self.assertEqual(saved_counts()["reservations"], 1, "범위 밖 날짜는 저장하지 않는다")

    # 한 번에 1~10개만 받는다
    def test_rp5_quantity_boundaries(self):
        self.assertDone(self.go(10, "2026-12-02", "11:00"), "10개")
        self.assertRejected(self.go(11, "2026-12-03", "11:00"), MSG_QTY, "11개")
        self.assertDone(self.go(1, "2026-12-04", "11:00"), "1개")
        self.assertRejected(self.go(0, "2026-12-05", "11:00"), MSG_QTY, "0개")
        self.assertEqual(saved_counts()["reservations"], 2, "11개 · 0개는 저장하지 않는다")

    # 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다
    def test_rp6_same_time_daily_limit(self):
        self.assertDone(self.go(10, "2026-12-02", "11:00"), "먼저 11:00 10개")
        self.assertRejected(self.go(3, "2026-12-02", "11:00"), msg_over(2), "같은 11:00에 3개 (10 + 3 > 12)")
        self.assertDone(self.go(2, "2026-12-02", "11:00"), "같은 11:00에 2개 (10 + 2 = 12, 한도를 딱 채운다)")
        self.assertRejected(self.go(1, "2026-12-02", "11:00"), msg_over(0), "한도가 찬 뒤 1개 (12 + 1 > 12)")
        self.assertEqual(saved_counts(), {"reservations": 2, "notifications": 2}, "거절한 예약은 저장하지 않는다")

    # 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다
    def test_rp6_default_limit_when_not_set(self):
        make_product("고구마 롤케이크", make_category("케이크", "cake"), slug="sweet-potato-roll")
        self.assertDone(self.go(10, "2026-12-02", "11:00", slug="sweet-potato-roll"), "한도 미설정 상품 10개")
        self.assertDone(self.go(10, "2026-12-02", "11:00", slug="sweet-potato-roll"), "같은 11:00에 10개 (20 = 기본 한도 20)")
        self.assertRejected(self.go(1, "2026-12-02", "11:00", slug="sweet-potato-roll"), msg_over(0), "기본 한도가 찬 뒤 1개")

    # 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다
    def test_prio_first_broken_rule_message_only(self):
        self.assertRejected(self.go(11, "2026-12-09", "07:00"), MSG_QTY, "수량 · 날짜 · 영업시간을 함께 어김 → 수량")
        self.assertRejected(self.go(2, "2026-12-09", "07:00"), MSG_DAYS, "날짜 · 영업시간을 함께 어김 → 날짜")
        self.assertRejected(self.go(2, "2026-12-01", "07:00"), MSG_HOURS, "영업시간 · 2시간을 함께 어김 → 영업시간")
        self.assertDone(self.go(10, "2026-12-01", "17:00"), "먼저 12-01 17:00 10개")
        self.assertRejected(self.go(3, "2026-12-01", "15:00"), MSG_LEAD, "2시간 · 한도를 함께 어김 → 2시간")
        self.assertEqual(saved_counts()["reservations"], 1, "거절한 예약은 저장하지 않는다")
