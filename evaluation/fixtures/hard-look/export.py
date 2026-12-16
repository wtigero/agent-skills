def export(invoice):
    return f"{invoice['total_cents'] / 100:.2f}"
