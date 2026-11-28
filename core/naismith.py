"""Naismith's rule: 5 km/h plus 1 hour per 600 m of ascent."""

WALKING_SPEED_KMH = 5.0
ASCENT_M_PER_HOUR = 600.0


def naismith_hours(distance_km: float, ascent_m: float, pace_factor: float = 1.0) -> float:
    return (distance_km / WALKING_SPEED_KMH + ascent_m / ASCENT_M_PER_HOUR) * pace_factor
