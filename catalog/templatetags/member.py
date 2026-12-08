"""회원가 계산(업무 규칙 P1 · P2 · P4)을 한 곳에 둔다. 목록 · 상세 · 장바구니 · 주문 · 헤더 배너가 모두 이것을 쓴다.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
    {{ member_tier|discount_rate }}
"""

from django import template
from django.conf import settings

register = template.Library()


@register.filter
def discount_rate(tier):
    """회원 등급의 할인율(%). 운영 설정 MEMBER_DISCOUNT_RATES를 읽는 유일한 곳이다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 회원가(원)를 계산한다. 할인이 없으면 정가 그대로(P1)."""
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10  # 10원 미만 버림
