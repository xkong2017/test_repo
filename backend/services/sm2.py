from datetime import date, timedelta


def calculate_next_review(
    ease_factor: float,
    interval: int,
    repetitions: int,
    quality: int,
) -> tuple[float, int, int, date]:
    """
    SM-2 spaced repetition algorithm.
    quality: 1–5  (1=complete blackout, 3=correct with difficulty, 5=perfect)
    Returns: (new_ease_factor, new_interval, new_repetitions, next_review_date)
    """
    if quality < 3:
        new_repetitions = 0
        new_interval = 1
        new_ease_factor = max(1.3, ease_factor - 0.2)
    else:
        if repetitions == 0:
            new_interval = 1
        elif repetitions == 1:
            new_interval = 6
        else:
            new_interval = round(interval * ease_factor)
        new_repetitions = repetitions + 1
        delta = 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
        new_ease_factor = max(1.3, ease_factor + delta)

    next_review = date.today() + timedelta(days=new_interval)
    return new_ease_factor, new_interval, new_repetitions, next_review
