"""
settings.py
Central config for all game parameters.
Change values here to tweak gameplay balance and visuals.
"""

# Display
SCREEN_WIDTH  = 1024
SCREEN_HEIGHT = 768
FPS           = 60
GAME_TITLE    = "Light Escape"

# Tile / Grid
TILE_SIZE = 40  # pixels per maze cell

# Colour palette
BLACK      = (0,   0,   0)
WHITE      = (255, 255, 255)
DARK_GRAY  = (30,  30,  35)
GRAY       = (80,  80,  90)
YELLOW     = (255, 220, 50)
GREEN      = (50,  200, 80)
RED        = (220, 50,  50)
ORANGE     = (255, 160, 30)

# Themed colours used in rendering
WALL_COLOR      = (55,  55,  70)
FLOOR_COLOR     = (30,  30,  40)
PLAYER_COLOR    = (180, 190, 255)
BATTERY_COLOR   = (255, 220, 50)
EXIT_COLOR      = (50,  220, 100)
ENEMY_EYE_COLOR = (255, 40,  40)

# Player
PLAYER_RADIUS = 7       # collision radius in pixels
PLAYER_SPEED  = 160.0   # pixels per second

# Flashlight
FLASHLIGHT_RANGE     = 280   # max beam distance in pixels
FLASHLIGHT_SPREAD    = 35    # cone half-angle in degrees
FLASHLIGHT_RAY_COUNT = 100   # number of rays that make up the cone
AMBIENT_LIGHT_RADIUS = 55    # small glow always visible around the player
DARKNESS_ALPHA       = 245   # opacity of the darkness overlay (0-255)

# Battery
MAX_BATTERY           = 100.0
BASE_BATTERY_DRAIN    = 1.0   # units drained per second (base)
BATTERY_PICKUP_AMOUNT = 25.0  # how much one pickup restores

# Enemy (chase mode)
ENEMY_BASE_SPEED      = 90.0   # pixels per second at game start
ENEMY_SPEED_INCREASE  = 3.0    # extra speed gained each elapsed second
ENEMY_PATH_UPDATE_SEC = 0.4    # seconds between path recalculations

# Level progression
MAX_LEVEL = 10


def get_level_settings(level):
    """Return maze size, battery count and drain rate for a given level (1-10).
    Higher levels = bigger maze, fewer batteries, faster drain."""

    maze_width    = 8 + level * 2               # rooms wide: 10 to 28
    maze_height   = 8 + level * 2               # rooms tall: 10 to 28
    battery_count = max(2, 10 - level)           # pickups: 9 down to 2
    drain_rate    = BASE_BATTERY_DRAIN + level * 0.12  # drain/s: ~1.12 to ~2.20

    return {
        "maze_width":    maze_width,
        "maze_height":   maze_height,
        "battery_count": battery_count,
        "drain_rate":    drain_rate,
    }
