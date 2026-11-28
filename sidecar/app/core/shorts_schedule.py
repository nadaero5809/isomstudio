"""Local drafts reserve a random minute. Only an explicit upload sends media."""
import secrets
from datetime import datetime, timedelta, timezone


def random_time(start,end,taken,now=None):
    try:
        start=datetime.fromisoformat(start)
        end=datetime.fromisoformat(end)
        if start.utcoffset() is None or end.utcoffset() is None:
            raise ValueError()
        start=start.astimezone(timezone.utc)
        end=end.astimezone(timezone.utc)
    except (ValueError,TypeError,OverflowError):
        raise ValueError("예약 시작과 끝의 날짜 및 시각을 입력하세요.") from None
    now=now or datetime.now(timezone.utc)
    if start<now+timedelta(minutes=20) or end<=start or end-start>timedelta(days=31):
        raise ValueError("시작은 20분 이후로, 예약 구간은 31일 이내로 지정하세요.")
    rounded=start.replace(second=0,microsecond=0)
    start=rounded if rounded==start else rounded+timedelta(minutes=1)
    slots=[]
    while start<=end:
        slot=start.isoformat(timespec="seconds")
        if slot not in taken:slots.append(slot)
        start+=timedelta(minutes=1)
    if not slots:raise ValueError("이 구간에 사용 가능한 예약 시각이 없습니다.")
    return secrets.choice(slots)
