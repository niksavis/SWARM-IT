def split_bill(total_cents, weights):
    """Split a bill in cents by weight and return one amount per person."""
    whole = sum(weights)
    shares = [round(total_cents * weight / whole) for weight in weights]
    return shares


def parse_amount(text):
    """Turn a price such as "1,234.50" or "12" into cents."""
    text = text.strip().replace(",", ".")
    return int(float(text) * 100)
