"""Pure UTC idle-timeout comparison, separate from Streamlit session state."""
from datetime import datetime, timedelta, timezone


def is_expired(last_activity, now, minutes):
    """Return True only when idle time strictly exceeds `minutes`. Naive times mean UTC."""
    if last_activity is None:
        return False
    if isinstance(last_activity, str):
        last_activity = datetime.fromisoformat(last_activity)
    if last_activity.tzinfo is None:
        last_activity = last_activity.replace(tzinfo=timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc) - last_activity.astimezone(timezone.utc) > timedelta(minutes=minutes)
