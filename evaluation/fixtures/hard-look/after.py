def invoice(cents):
    return {"total_cents": cents / 100, "total": cents / 100, "label": str(cents // 100)}


def quantity(items):
    return len(set(items))
