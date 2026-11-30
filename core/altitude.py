"""Altitude reminders for high-altitude summit plans (e.g. Kilimanjaro). General guidance only."""

ALTITUDE_DISCLAIMER = (
    "General preparation reminders, not medical advice. "
    "Talk to a GP or travel clinic about altitude before you go."
)

ALTITUDE_REMINDERS: list[tuple[str, str]] = [
    ("route", "Choose a route with acclimatisation days (longer itineraries summit more often)"),
    ("clinic", "Book a GP or travel clinic appointment to discuss altitude and any medication"),
    ("symptoms", "Learn the signs of altitude sickness (AMS, HAPE, HACE) and when to descend"),
    ("descent", "Agree a descent plan with your guide or operator"),
    ("insurance", "Check your travel insurance covers trekking to the summit altitude"),
    ("hydration", "Plan to drink plenty of water every day on the mountain"),
    ("pace", "Walk slowly (\"pole pole\") and climb high, sleep low where the route allows"),
    ("sleep", "Pack for cold nights at high camps (sleeping bag rated well below freezing)"),
]
ALTITUDE_KEYS = {key for key, _ in ALTITUDE_REMINDERS}
