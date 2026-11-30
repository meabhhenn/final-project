from drift.stats import median, mad


def detect_change(weekly_values):
    """(keep the docstring Copilot wrote)"""

    # --- Step 3.1: split into periods ---
    current = weekly_values[-4:]  # the last 4 weeks
    reference = weekly_values[-10:-4]  # the 6 weeks before that

    # --- Step 3.2: rule 4, enough data ---
    for i in range(3, -1, -1):
        if current[i] is None:
            current.pop(i)
    for i in range(5, -1, -1):
        if reference[i] is None:
            reference.pop(i)
    if len(current) < 3 or len(reference) < 3:
        return None
    # --- Step 3.3: the change ---
    ref_mid = median(reference) #reference is now
    change = median(current) - ref_mid

    # --- Step 3.4: rule 1, at least 20 minutes ---
    if abs(change) < 20:
        return None
    # --- Step 3.5: rule 2, bigger than usual wobble ---
    if abs(change) < 2.5 * mad(reference):
        return None

    # --- Step 3.6: rule 3, it lasted ---
    if change > 0:
        count = sum(1 for x in current if x > ref_mid)
    else:
        count = sum(1 for x in current if x < ref_mid)
    if count < 3:
        return None
    # --- Step 3.7: all rules passed ---
    return {"reference": reference, "current": current, "change": change}