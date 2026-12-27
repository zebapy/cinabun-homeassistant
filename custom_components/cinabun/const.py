"""Constants for the Cinabun integration."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "cinabun"

CONF_TV_ENTITY: Final = "tv_entity"

DEFAULT_URL: Final = "https://app.cinabun.com"
CINEMETA_URL: Final = "https://v3-cinemeta.strem.io"

# The LG webOS app id. It keeps the app's old name so installed TVs don't become a new app.
WEBOS_APP_ID: Final = "codes.zeb.bijo"

# Three API calls per refresh, well under an API key's 60 requests a minute.
ACTIVITY_INTERVAL: Final = timedelta(seconds=30)
# "Send to Home Assistant" should feel quick: 12 calls a minute, so 18 in all with the above.
SENDS_INTERVAL: Final = timedelta(seconds=5)
# One Cinemeta call per followed show, so this runs rarely.
UPCOMING_INTERVAL: Final = timedelta(hours=6)

# The player saves progress every 15 seconds, so a save newer than this means it's still playing.
PLAYING_WITHIN: Final = timedelta(seconds=45)

# How far ahead the Upcoming list and sensor look.
UPCOMING_DAYS: Final = 14

# Followed shows checked for new episodes, newest first (each is a Cinemeta call).
MAX_SHOWS: Final = 40
