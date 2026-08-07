from datetime import date


def includes(start: date, end: date, candidate: date) -> bool:
    return start <= candidate <= end
