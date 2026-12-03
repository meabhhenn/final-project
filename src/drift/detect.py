from drift.stats import median, mad


def detect_change(weekly_values):
    current = weekly_values[-4:]  # the last 4 weeks
    reference = weekly_values[-10:-4]  # the 6 weeks before that

    # rule 4, enough data ---
    current = [value for value in current if value is not None]
    reference = [value for value in reference if value is not None]
    if len(current) < 3 or len(reference) < 3:
        return None
    #  change ---
    ref_mid = median(reference) #reference is now
    change = median(current) - ref_mid

    # rule 1, at least 20 minutes ---
    if abs(change) < 20:
        return None
    # rule 2, bigger than usual wobble ---
    if abs(change) < 2.5 * mad(reference):
        return None

    # rule 3
    if change > 0:
        count = sum(1 for x in current if x > ref_mid)
    else:
        count = sum(1 for x in current if x < ref_mid)
    if count < 3:
        return None
    # all rules passed
    return {"reference": reference, "current": current, "change": change}