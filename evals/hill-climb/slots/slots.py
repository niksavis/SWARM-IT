def free_slots(opening, closing, bookings, minutes):
    """Return the free gaps of at least `minutes` between opening and closing.

    Times are minutes since midnight. Each booking is a (start, end) pair.
    """
    free = []
    cursor = opening
    for start, end in bookings:
        if start - cursor > minutes:
            free.append((cursor, start))
        cursor = end
    if cursor < closing:
        free.append((cursor, closing))
    return free
