"""때와 날짜를 페이지에 보낼 글자로 바꾼다. 모두 한국 시간이다."""

from datetime import date, datetime

from api import settings


def when(moment):
    """2027-01-05T10:12:00+09:00 꼴. 없으면 None이다."""
    if moment is None:
        return None
    return moment.astimezone(settings.KST).isoformat(timespec="seconds")


def day(moment):
    """2027-01-05 꼴. 없으면 None이다."""
    if moment is None:
        return None
    if isinstance(moment, datetime):
        moment = moment.astimezone(settings.KST).date()
    if isinstance(moment, date):
        return moment.isoformat()
    return None
