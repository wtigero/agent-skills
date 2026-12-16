def invoice(cents):
    return {"total_cents": cents, "label": str(cents // 100)}


def quantity(items):
    return len(set(items))
