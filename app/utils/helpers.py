from datetime import datetime

def get_time_ago(timestamp: datetime) -> str:
    now = datetime.utcnow()
    diff = int((now - timestamp).total_seconds())
    if diff < 60:
        return f"{diff}s ago"
    elif diff < 3600:
        return f"{diff // 60}m ago"
    elif diff < 86400:
        return f"{diff // 3600}h ago"
    return f"{diff // 86400}d ago"

def format_duration(minutes: int) -> str:
    hours = minutes // 60
    mins = minutes % 60
    return f"{hours}h {mins}m"