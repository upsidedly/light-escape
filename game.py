"""
game.py
Core gameplay logic for a single level: player movement, flashlight
raycasting, battery management, enemy AI (chase mode), and all
in-game rendering.
"""

import math
import random
from collections import deque

import pygame

from settings import (
    TILE_SIZE,
    BLACK, WHITE, DARK_GRAY, GRAY, YELLOW, GREEN, RED, ORANGE,
    WALL_COLOR, FLOOR_COLOR, PLAYER_COLOR, BATTERY_COLOR,
    EXIT_COLOR, ENEMY_EYE_COLOR,
    PLAYER_RADIUS, PLAYER_SPEED,
    FLASHLIGHT_RANGE, FLASHLIGHT_SPREAD, FLASHLIGHT_RAY_COUNT,
    AMBIENT_LIGHT_RADIUS, DARKNESS_ALPHA,
    MAX_BATTERY, BATTERY_PICKUP_AMOUNT,
    ENEMY_BASE_SPEED, ENEMY_SPEED_INCREASE, ENEMY_PATH_UPDATE_SEC,
    get_level_settings,
)
from maze_generator import generate_maze, WALL, FLOOR, BATTERY, EXIT_CELL, START_CELL


class Game:
    """Manages a single playthrough of one level."""

    def __init__(self, screen, level=1, mode="normal"):
        # Variable declarations
        self.screen       = None
        self.level        = 0
        self.mode         = ""
        self.maze_rooms_w = 0
        self.maze_rooms_h = 0
        self.battery_count = 0
        self.drain_rate    = 0.0
        self.grid          = None
        self.start_pos     = None
        self.exit_pos      = None
        self.battery_positions = None
        self.grid_height   = 0
        self.grid_width    = 0
        self.world_width   = 0
        self.world_height  = 0
        self.player_x      = 0.0
        self.player_y      = 0.0
        self.player_angle  = 0.0
        self.battery_level       = 0.0
        self.batteries_collected = 0
        self.battery_flash_timer = 0.0
        self.camera_x      = 0.0
        self.camera_y      = 0.0
        self.elapsed_time  = 0.0
        self.enemy_x       = 0.0
        self.enemy_y       = 0.0
        self.enemy_speed   = 0.0
        self.enemy_path    = None
        self.enemy_path_timer = 0.0
        self.flicker_state = True
        self.flicker_timer = 0.0
        self.font_small    = None
        self.font_medium   = None
        self.dying         = False
        self.death_timer   = 0.0
        self.death_duration = 0.0
        self._death_flicker_interval = 0.0
        self._death_flicker_acc      = 0.0
        self._death_light_on         = True
        self.maze_surface  = None

        self.screen = screen
        self.level  = level
        self.mode   = mode

        # Level-specific tuning
        settings           = get_level_settings(level)
        self.maze_rooms_w  = settings["maze_width"]
        self.maze_rooms_h  = settings["maze_height"]
        self.battery_count = settings["battery_count"]
        self.drain_rate    = settings["drain_rate"]

        # Generate the maze
        self.grid, self.start_pos, self.exit_pos, self.battery_positions = \
            generate_maze(self.maze_rooms_w, self.maze_rooms_h, self.battery_count)

        self.grid_height = len(self.grid)
        self.grid_width  = len(self.grid[0])
        self.world_width  = self.grid_width  * TILE_SIZE
        self.world_height = self.grid_height * TILE_SIZE

        # Player state (world pixel coords, centred in the start tile)
        self.player_x = self.start_pos[1] * TILE_SIZE + TILE_SIZE // 2
        self.player_y = self.start_pos[0] * TILE_SIZE + TILE_SIZE // 2
        self.player_angle = 0.0  # radians, where the flashlight points

        # Battery / power
        self.battery_level       = MAX_BATTERY
        self.batteries_collected = 0
        self.battery_flash_timer = 0.0  # brief screen flash on pickup

        # Camera (top-left corner of the viewport in world space)
        self.camera_x = 0.0
        self.camera_y = 0.0

        # Timing
        self.elapsed_time = 0.0

        # Chase-mode enemy
        self.enemy_x = 0.0
        self.enemy_y = 0.0
        self.enemy_speed = ENEMY_BASE_SPEED
        self.enemy_path = []
        self.enemy_path_timer = 0.0

        if self.mode == "chase":
            # Spawn enemy at the midpoint of the maze
            mid_room_r = self.maze_rooms_h // 2
            mid_room_c = self.maze_rooms_w // 2
            mid_grid_r = 2 * mid_room_r + 1
            mid_grid_c = 2 * mid_room_c + 1
            self.enemy_x = mid_grid_c * TILE_SIZE + TILE_SIZE // 2
            self.enemy_y = mid_grid_r * TILE_SIZE + TILE_SIZE // 2
        # endif

        # Flicker-mode state
        self.flicker_state = True   # True = flashlight on
        self.flicker_timer = 0.0
        if self.mode == "flicker":
            self.drain_rate *= 1.5  # damaged flashlight drains faster
        # endif

        # Fonts (cached so we don't recreate them every frame)
        self.font_small  = pygame.font.Font(None, 24)
        self.font_medium = pygame.font.Font(None, 32)

        # Death animation state
        self.dying = False
        self.death_timer = 0.0
        self.death_duration = 2.0  # seconds for the full death animation
        self._death_flicker_interval = 0.08  # seconds between flicker toggles
        self._death_flicker_acc = 0.0
        self._death_light_on = True

        # Pre-render static maze tiles to an offscreen surface for speed
        self._build_maze_surface()

    # Maze surface

    def _build_maze_surface(self):
        """Render walls and floor to an offscreen surface once."""
        # Variable declarations
        row = 0
        col = 0
        x   = 0
        y   = 0

        self.maze_surface = pygame.Surface((self.world_width, self.world_height))
        self.maze_surface.fill(FLOOR_COLOR)

        for row in range(self.grid_height):
            for col in range(self.grid_width):
                if self.grid[row][col] == WALL:
                    x = col * TILE_SIZE
                    y = row * TILE_SIZE
                    pygame.draw.rect(self.maze_surface, WALL_COLOR,
                                     (x, y, TILE_SIZE, TILE_SIZE))
                    # Subtle border gives walls a 3D feel
                    pygame.draw.rect(self.maze_surface, (70, 70, 85),
                                     (x, y, TILE_SIZE, TILE_SIZE), 1)
                # endif
            # endfor
        # endfor

    # UPDATE

    def update(self, dt, events):
        """Advance the game by dt seconds.
        Returns "won", "lost", or None."""

        # Variable declarations
        keys     = None
        dx       = 0.0
        dy       = 0.0
        mx       = 0
        my       = 0
        rel_x    = 0.0
        rel_y    = 0.0
        tile_col = 0
        tile_row = 0
        cell     = 0
        dist     = 0.0

        self.elapsed_time += dt

        # Player movement (WASD / arrow keys)
        keys = pygame.key.get_pressed()
        dx = 0.0
        dy = 0.0
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy = -1
        # endif
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy = 1
        # endif
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx = -1
        # endif
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx = 1
        # endif

        # Normalise diagonal so you don't move faster at 45 degrees
        if dx != 0 and dy != 0:
            dx *= 0.7071
            dy *= 0.7071
        # endif

        self._move_player(dx, dy, dt)

        # Flashlight direction follows the mouse
        mx, my = pygame.mouse.get_pos()
        rel_x = mx - (self.player_x - self.camera_x)
        rel_y = my - (self.player_y - self.camera_y)
        if abs(rel_x) < 1 and abs(rel_y) < 1:
            rel_x = 1  # default: face right
        # endif
        self.player_angle = math.atan2(rel_y, rel_x)

        # Battery drain
        self.battery_level -= self.drain_rate * dt
        self.battery_level  = max(0.0, self.battery_level)
        if self.battery_level <= 0:
            return "lost"
        # endif

        # Pickups and exit check
        tile_col = int(self.player_x // TILE_SIZE)
        tile_row = int(self.player_y // TILE_SIZE)
        cell = self.grid[tile_row][tile_col]

        if cell == BATTERY:
            self.grid[tile_row][tile_col] = FLOOR
            self.battery_level = min(MAX_BATTERY,
                                     self.battery_level + BATTERY_PICKUP_AMOUNT)
            self.batteries_collected += 1
            self.battery_flash_timer = 0.25  # brief flash feedback
        elif cell == EXIT_CELL:
            return "won"
        # endif

        # Flash timer countdown
        if self.battery_flash_timer > 0:
            self.battery_flash_timer -= dt
        # endif

        # Chase-mode enemy
        if self.mode == "chase":
            self._update_enemy(dt)
            dist = math.hypot(self.enemy_x - self.player_x,
                              self.enemy_y - self.player_y)
            if dist < PLAYER_RADIUS * 3:
                return "lost"
            # endif
        # endif

        # Flicker-mode flashlight
        if self.mode == "flicker":
            self._update_flicker(dt)
        # endif

        # Camera tracking
        self._update_camera()

        return None

    # Movement and collision

    def _move_player(self, dx, dy, dt):
        """Move the player with separate X/Y collision (allows wall sliding)."""
        # Variable declarations
        speed = 0.0
        new_x = 0.0
        new_y = 0.0

        speed = PLAYER_SPEED * dt

        new_x = self.player_x + dx * speed
        if not self._collides(new_x, self.player_y):
            self.player_x = new_x
        # endif

        new_y = self.player_y + dy * speed
        if not self._collides(self.player_x, new_y):
            self.player_y = new_y
        # endif

    def _collides(self, x, y):
        """Return True if a circle at (x, y) overlaps any wall tile."""
        # Variable declarations
        margin = 0
        left   = 0
        right  = 0
        top    = 0
        bottom = 0
        ty     = 0
        tx     = 0
        cx     = 0.0
        cy     = 0.0

        margin = PLAYER_RADIUS
        left   = int((x - margin) // TILE_SIZE)
        right  = int((x + margin) // TILE_SIZE)
        top    = int((y - margin) // TILE_SIZE)
        bottom = int((y + margin) // TILE_SIZE)

        for ty in range(top, bottom + 1):
            for tx in range(left, right + 1):
                if self._is_wall(ty, tx):
                    # Closest point on tile rect to the circle centre
                    cx = max(tx * TILE_SIZE, min(x, (tx + 1) * TILE_SIZE))
                    cy = max(ty * TILE_SIZE, min(y, (ty + 1) * TILE_SIZE))
                    if (x - cx) ** 2 + (y - cy) ** 2 < PLAYER_RADIUS ** 2:
                        return True
                    # endif
                # endif
            # endfor
        # endfor
        return False

    def _is_wall(self, row, col):
        """Check if a grid cell is solid. Out-of-bounds counts as wall."""
        if row < 0 or row >= self.grid_height or col < 0 or col >= self.grid_width:
            return True
        # endif
        return self.grid[row][col] == WALL

    # Camera

    def _update_camera(self):
        """Centre the viewport on the player, clamped to world bounds."""
        # Variable declarations
        sw = 0
        sh = 0

        sw, sh = self.screen.get_size()
        self.camera_x = self.player_x - sw // 2
        self.camera_y = self.player_y - sh // 2

        # Clamp so we never show beyond the world edges
        self.camera_x = max(0, min(self.camera_x, self.world_width  - sw))
        self.camera_y = max(0, min(self.camera_y, self.world_height - sh))

        # If the entire world fits on screen, centre it
        if self.world_width < sw:
            self.camera_x = (self.world_width - sw) / 2
        # endif
        if self.world_height < sh:
            self.camera_y = (self.world_height - sh) / 2
        # endif

    # Enemy AI (chase mode)

    def _update_enemy(self, dt):
        """Move the enemy toward the player using BFS pathfinding."""
        # Variable declarations
        enemy_tile  = None
        player_tile = None
        full_path   = None
        target_r    = 0
        target_c    = 0
        target_x    = 0.0
        target_y    = 0.0
        dx          = 0.0
        dy          = 0.0
        dist        = 0.0
        move        = 0.0

        # Speed ramps up over time so the player can't outrun forever
        self.enemy_speed = ENEMY_BASE_SPEED + self.elapsed_time * ENEMY_SPEED_INCREASE
        self.enemy_path_timer += dt

        # Periodically recalculate the path
        if self.enemy_path_timer >= ENEMY_PATH_UPDATE_SEC or not self.enemy_path:
            self.enemy_path_timer = 0
            enemy_tile  = (int(self.enemy_y // TILE_SIZE),
                           int(self.enemy_x // TILE_SIZE))
            player_tile = (int(self.player_y // TILE_SIZE),
                           int(self.player_x // TILE_SIZE))
            full_path = self._bfs_path(enemy_tile, player_tile)
            # Skip the first tile (enemy is already there)
            if len(full_path) > 1:
                self.enemy_path = full_path[1:]
            else:
                self.enemy_path = full_path
            # endif
        # endif

        # Steer toward the next waypoint
        if self.enemy_path:
            target_r, target_c = self.enemy_path[0]
            target_x = target_c * TILE_SIZE + TILE_SIZE // 2
            target_y = target_r * TILE_SIZE + TILE_SIZE // 2

            dx = target_x - self.enemy_x
            dy = target_y - self.enemy_y
            dist = math.hypot(dx, dy)

            if dist < 4:
                self.enemy_path.pop(0)
            elif dist > 0:
                move = self.enemy_speed * dt
                self.enemy_x += (dx / dist) * move
                self.enemy_y += (dy / dist) * move
            # endif
        # endif

    def _bfs_path(self, start, end):
        """Shortest path on the grid from start to end via BFS."""
        # Variable declarations
        queue     = None
        came_from = None
        current   = None
        path      = None
        r         = 0
        c         = 0
        dr        = 0
        dc        = 0
        nb        = None

        if start == end:
            return [start]
        # endif

        queue     = deque([start])
        came_from = {start: None}

        while queue:
            current = queue.popleft()
            if current == end:
                path = []
                while current is not None:
                    path.append(current)
                    current = came_from[current]
                # endwhile
                return path[::-1]
            # endif

            r, c = current
            for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                nb = (r + dr, c + dc)
                if (0 <= nb[0] < self.grid_height and
                        0 <= nb[1] < self.grid_width and
                        nb not in came_from and
                        self.grid[nb[0]][nb[1]] != WALL):
                    came_from[nb] = current
                    queue.append(nb)
                # endif
            # endfor
        # endwhile

        return []  # no path found (shouldn't happen in a connected maze)

    # Flicker mode

    def _update_flicker(self, dt):
        """Toggle the flashlight on/off at random intervals."""
        self.flicker_timer -= dt
        if self.flicker_timer <= 0:
            self.flicker_state = not self.flicker_state
            if self.flicker_state:
                # Flashlight ON for a while
                self.flicker_timer = random.uniform(1.5, 4.0)
            else:
                # Flashlight OFF briefly
                self.flicker_timer = random.uniform(0.2, 0.8)
            # endif
        # endif

    # DRAW

    def draw(self):
        """Render one complete frame of gameplay."""
        # Variable declarations
        sw    = 0
        sh    = 0
        cam_x = 0
        cam_y = 0
        alpha = 0
        flash = None

        self.screen.fill(BLACK)
        sw, sh = self.screen.get_size()

        cam_x = int(self.camera_x)
        cam_y = int(self.camera_y)

        # 1. Static maze (walls + floor)
        self.screen.blit(self.maze_surface, (-cam_x, -cam_y))

        # 2. Dynamic items (batteries, exit marker)
        self._draw_items(cam_x, cam_y)

        # 3. Player sprite
        self._draw_player(cam_x, cam_y)

        # 4. Enemy body (drawn under darkness so it looks like a shadow)
        if self.mode == "chase":
            self._draw_enemy_body(cam_x, cam_y)
        # endif

        # 5. Darkness + flashlight overlay
        self._draw_darkness(cam_x, cam_y)

        # 6. Exit glow (visible through darkness when nearby)
        self._draw_exit_glow(cam_x, cam_y)

        # 7. Enemy eyes (drawn on top of darkness so they glow in the dark)
        if self.mode == "chase":
            self._draw_enemy_eyes(cam_x, cam_y)
        # endif

        # 8. Battery pickup flash
        if self.battery_flash_timer > 0:
            alpha = int(80 * (self.battery_flash_timer / 0.25))
            flash = pygame.Surface((sw, sh), pygame.SRCALPHA)
            flash.fill((255, 255, 200, alpha))
            self.screen.blit(flash, (0, 0))
        # endif

        # 9. HUD (always on top)
        self._draw_hud()

    # Death animation

    def start_death(self):
        """Begin the death animation sequence."""
        self.dying = True
        self.death_timer = 0.0
        self._death_flicker_acc = 0.0
        self._death_light_on = True

    def update_death(self, dt):
        """Advance the death animation. Returns True when finished."""
        # Variable declarations
        progress = 0.0
        interval = 0.0

        self.death_timer += dt
        # Flicker faster as the animation progresses
        progress = min(1.0, self.death_timer / self.death_duration)
        interval = max(0.03, self._death_flicker_interval * (1.0 - progress * 0.8))
        self._death_flicker_acc += dt
        if self._death_flicker_acc >= interval:
            self._death_flicker_acc = 0.0
            self._death_light_on = not self._death_light_on
        # endif
        # After 70% through, keep the light permanently off
        if progress > 0.7:
            self._death_light_on = False
        # endif
        return self.death_timer >= self.death_duration

    def draw_death_frame(self):
        """Draw one frame of the death animation (light flickering out)."""
        # Variable declarations
        sw             = 0
        sh             = 0
        cam_x          = 0
        cam_y          = 0
        progress       = 0.0
        darkness       = None
        player_sx      = 0
        player_sy      = 0
        shrink         = 0.0
        effective_range = 0
        cone           = None
        beam           = None
        ambient_r      = 0
        ambient        = None
        r              = 0
        frac           = 0.0
        alpha          = 0
        vignette_alpha = 0
        vignette       = None

        sw, sh = self.screen.get_size()
        self.screen.fill(BLACK)
        cam_x = int(self.camera_x)
        cam_y = int(self.camera_y)

        # Draw maze, items, player as usual
        self.screen.blit(self.maze_surface, (-cam_x, -cam_y))
        self._draw_items(cam_x, cam_y)
        self._draw_player(cam_x, cam_y)
        if self.mode == "chase":
            self._draw_enemy_body(cam_x, cam_y)
        # endif

        # Custom darkness with shrinking/flickering light
        progress = min(1.0, self.death_timer / self.death_duration)
        darkness = pygame.Surface((sw, sh), pygame.SRCALPHA)
        darkness.fill((0, 0, 0, DARKNESS_ALPHA))

        player_sx = int(self.player_x - cam_x)
        player_sy = int(self.player_y - cam_y)

        # Light shrinks to nothing over the animation
        shrink = max(0.0, 1.0 - progress * 1.4)  # reaches 0 at ~70%

        if self._death_light_on and shrink > 0:
            # Shrinking flashlight cone
            effective_range = int(FLASHLIGHT_RANGE * shrink * 0.5)
            if effective_range > 5:
                cone = self._cast_rays(player_sx, player_sy,
                                       cam_x, cam_y, effective_range)
                if len(cone) >= 3:
                    beam = pygame.Surface((sw, sh), pygame.SRCALPHA)
                    pygame.draw.polygon(beam, (0, 0, 0, DARKNESS_ALPHA), cone)
                    darkness.blit(beam, (0, 0),
                                  special_flags=pygame.BLEND_RGBA_SUB)
                # endif
            # endif
        # endif

        # Shrinking ambient glow
        ambient_r = int(AMBIENT_LIGHT_RADIUS * max(0.0, shrink))
        if ambient_r > 1:
            ambient = pygame.Surface((sw, sh), pygame.SRCALPHA)
            for r in range(ambient_r, 0, -3):
                frac = r / ambient_r
                alpha = int(DARKNESS_ALPHA * (1 - frac))
                pygame.draw.circle(ambient, (0, 0, 0, alpha),
                                   (player_sx, player_sy), r)
            # endfor
            darkness.blit(ambient, (0, 0),
                          special_flags=pygame.BLEND_RGBA_SUB)
        # endif

        self.screen.blit(darkness, (0, 0))

        # Enemy eyes still glow during death
        if self.mode == "chase":
            self._draw_enemy_eyes(cam_x, cam_y)
        # endif

        # Red vignette that intensifies as death progresses
        vignette_alpha = int(60 * progress)
        if vignette_alpha > 0:
            vignette = pygame.Surface((sw, sh), pygame.SRCALPHA)
            vignette.fill((80, 0, 0, vignette_alpha))
            self.screen.blit(vignette, (0, 0))
        # endif

    # Item rendering

    def _draw_items(self, cam_x, cam_y):
        """Draw battery pickups and the exit marker."""
        # Variable declarations
        sw        = 0
        sh        = 0
        start_col = 0
        end_col   = 0
        start_row = 0
        end_row   = 0
        row       = 0
        col       = 0
        cell      = 0
        sx        = 0
        sy        = 0
        cx        = 0
        cy        = 0
        size      = 0
        pts       = None
        pulse     = 0.0
        col_r     = 0
        col_g     = 0
        col_b     = 0
        rect      = None

        sw, sh = self.screen.get_size()
        # Only iterate over tiles currently visible on screen
        start_col = max(0, cam_x // TILE_SIZE)
        end_col   = min(self.grid_width,  (cam_x + sw) // TILE_SIZE + 2)
        start_row = max(0, cam_y // TILE_SIZE)
        end_row   = min(self.grid_height, (cam_y + sh) // TILE_SIZE + 2)

        for row in range(start_row, end_row):
            for col in range(start_col, end_col):
                cell = self.grid[row][col]
                sx = col * TILE_SIZE - cam_x
                sy = row * TILE_SIZE - cam_y
                cx = sx + TILE_SIZE // 2
                cy = sy + TILE_SIZE // 2

                if cell == BATTERY:
                    # Yellow diamond shape
                    size = 8
                    pts = [(cx, cy - size), (cx + size, cy),
                           (cx, cy + size), (cx - size, cy)]
                    pygame.draw.polygon(self.screen, BATTERY_COLOR, pts)
                    pygame.draw.polygon(self.screen, WHITE, pts, 1)

                elif cell == EXIT_CELL:
                    # Pulsing green square
                    pulse = math.sin(self.elapsed_time * 3) * 0.3 + 0.7
                    col_r = int(50  * pulse)
                    col_g = int(220 * pulse)
                    col_b = int(100 * pulse)
                    rect = (sx + 4, sy + 4, TILE_SIZE - 8, TILE_SIZE - 8)
                    pygame.draw.rect(self.screen, (col_r, col_g, col_b), rect)
                    pygame.draw.rect(self.screen, WHITE, rect, 1)
                # endif
            # endfor
        # endfor

    # Player rendering

    def _draw_player(self, cam_x, cam_y):
        """Draw the player circle with a direction indicator line."""
        # Variable declarations
        px    = 0
        py    = 0
        end_x = 0
        end_y = 0

        px = int(self.player_x - cam_x)
        py = int(self.player_y - cam_y)

        pygame.draw.circle(self.screen, PLAYER_COLOR, (px, py), PLAYER_RADIUS)

        # Small line showing flashlight direction
        end_x = px + int(math.cos(self.player_angle) * (PLAYER_RADIUS + 5))
        end_y = py + int(math.sin(self.player_angle) * (PLAYER_RADIUS + 5))
        pygame.draw.line(self.screen, WHITE, (px, py), (end_x, end_y), 2)

    # Enemy rendering

    def _draw_enemy_body(self, cam_x, cam_y):
        """Draw the enemy as a dark silhouette (visible in lit areas)."""
        # Variable declarations
        sw = 0
        sh = 0
        sx = 0
        sy = 0

        sw, sh = self.screen.get_size()
        sx = int(self.enemy_x - cam_x)
        sy = int(self.enemy_y - cam_y)
        if -30 < sx < sw + 30 and -30 < sy < sh + 30:
            pygame.draw.circle(self.screen, (15, 15, 20), (sx, sy), 10)
        # endif

    def _draw_enemy_eyes(self, cam_x, cam_y):
        """Draw glowing red eyes on top of darkness (always visible)."""
        # Variable declarations
        sw       = 0
        sh       = 0
        sx       = 0
        sy       = 0
        offset_x = 0
        eye_x    = 0
        eye_y    = 0
        glow     = None

        sw, sh = self.screen.get_size()
        sx = int(self.enemy_x - cam_x)
        sy = int(self.enemy_y - cam_y)
        if -30 < sx < sw + 30 and -30 < sy < sh + 30:
            for offset_x in (-5, 5):
                eye_x = sx + offset_x
                eye_y = sy - 2
                # Outer glow
                glow = pygame.Surface((24, 24), pygame.SRCALPHA)
                pygame.draw.circle(glow, (220, 0, 0, 60), (12, 12), 10)
                self.screen.blit(glow, (eye_x - 12, eye_y - 12))
                # Bright pupil
                pygame.draw.circle(self.screen, ENEMY_EYE_COLOR, (eye_x, eye_y), 3)
                pygame.draw.circle(self.screen, (255, 140, 140), (eye_x, eye_y), 2)
            # endfor
        # endif

    # Exit glow (visible through darkness)

    def _draw_exit_glow(self, cam_x, cam_y):
        """Faint green glow around the exit, visible when the player is close."""
        # Variable declarations
        exit_wx      = 0
        exit_wy      = 0
        dist         = 0.0
        reveal_range = 0
        intensity    = 0.0
        alpha        = 0
        sx           = 0
        sy           = 0
        radius       = 0
        glow         = None

        exit_wx = self.exit_pos[1] * TILE_SIZE + TILE_SIZE // 2
        exit_wy = self.exit_pos[0] * TILE_SIZE + TILE_SIZE // 2
        dist = math.hypot(self.player_x - exit_wx, self.player_y - exit_wy)

        reveal_range = TILE_SIZE * 6
        if dist < reveal_range:
            intensity = 1.0 - dist / reveal_range
            alpha = int(45 * intensity)
            sx = int(exit_wx - cam_x)
            sy = int(exit_wy - cam_y)
            radius = 35
            glow = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (50, 220, 100, alpha),
                               (radius, radius), radius)
            self.screen.blit(glow, (sx - radius, sy - radius))
        # endif

    # Flashlight / darkness

    def _draw_darkness(self, cam_x, cam_y):
        """Render the darkness overlay with a flashlight cone cut out."""
        # Variable declarations
        sw             = 0
        sh             = 0
        darkness       = None
        player_sx      = 0
        player_sy      = 0
        battery_frac   = 0.0
        effective_range = 0
        flashlight_on  = True
        cone           = None
        beam           = None
        ambient_r      = 0
        ambient        = None
        r              = 0
        frac           = 0.0
        alpha          = 0

        sw, sh = self.screen.get_size()
        darkness = pygame.Surface((sw, sh), pygame.SRCALPHA)
        darkness.fill((0, 0, 0, DARKNESS_ALPHA))

        player_sx = int(self.player_x - cam_x)
        player_sy = int(self.player_y - cam_y)

        # Effective flashlight range shrinks as battery drops
        battery_frac   = self.battery_level / MAX_BATTERY
        effective_range = int(FLASHLIGHT_RANGE * max(0.15, battery_frac))

        # Check whether the flashlight is currently on
        flashlight_on = True
        if self.mode == "flicker" and not self.flicker_state:
            flashlight_on = False
        # endif
        # Low battery flicker (random momentary blackouts)
        if self.battery_level < 20 and random.random() < 0.08:
            flashlight_on = False
        # endif

        if flashlight_on and self.battery_level > 0:
            cone = self._cast_rays(player_sx, player_sy,
                                   cam_x, cam_y, effective_range)
            if len(cone) >= 3:
                beam = pygame.Surface((sw, sh), pygame.SRCALPHA)
                pygame.draw.polygon(beam, (0, 0, 0, DARKNESS_ALPHA), cone)
                darkness.blit(beam, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
            # endif
        # endif

        # Ambient glow (always present, size depends on battery)
        ambient_r = int(AMBIENT_LIGHT_RADIUS * max(0.35, battery_frac))
        ambient = pygame.Surface((sw, sh), pygame.SRCALPHA)
        for r in range(ambient_r, 0, -3):
            frac  = r / ambient_r
            alpha = int(DARKNESS_ALPHA * (1 - frac))
            pygame.draw.circle(ambient, (0, 0, 0, alpha),
                               (player_sx, player_sy), r)
        # endfor
        darkness.blit(ambient, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)

        self.screen.blit(darkness, (0, 0))

    # Raycasting

    def _cast_rays(self, origin_sx, origin_sy, cam_x, cam_y, max_range):
        """Cast rays in a cone and return screen-space polygon points."""
        # Variable declarations
        points     = None
        spread_rad = 0.0
        start_ang  = 0.0
        end_ang    = 0.0
        step_ang   = 0.0
        i          = 0
        angle      = 0.0
        dx         = 0.0
        dy         = 0.0
        hit_x      = 0.0
        hit_y      = 0.0
        dist       = 0
        wx         = 0.0
        wy         = 0.0
        gc         = 0
        gr         = 0

        points = []
        spread_rad = math.radians(FLASHLIGHT_SPREAD)
        start_ang  = self.player_angle - spread_rad
        end_ang    = self.player_angle + spread_rad
        step_ang   = (end_ang - start_ang) / FLASHLIGHT_RAY_COUNT

        for i in range(FLASHLIGHT_RAY_COUNT + 1):
            angle = start_ang + i * step_ang
            dx = math.cos(angle)
            dy = math.sin(angle)

            # March along the ray in world space
            hit_x = self.player_x + dx * max_range
            hit_y = self.player_y + dy * max_range
            for dist in range(2, max_range, 2):
                wx = self.player_x + dx * dist
                wy = self.player_y + dy * dist
                gc = int(wx // TILE_SIZE)
                gr = int(wy // TILE_SIZE)

                if self._is_wall(gr, gc):
                    hit_x = wx
                    hit_y = wy
                    break
                # endif
            # endfor

            # Convert hit point to screen coords
            points.append((int(hit_x - cam_x), int(hit_y - cam_y)))
        # endfor

        # Close the polygon through the player position
        points.insert(0, (origin_sx, origin_sy))
        points.append((origin_sx, origin_sy))
        return points

    # HUD

    def _draw_hud(self):
        """Render the battery bar, level number and mode indicator."""
        # Variable declarations
        sw     = 0
        sh     = 0
        s      = 0.0
        font   = None
        bar_w  = 0
        bar_h  = 0
        bar_x  = 0
        bar_y  = 0
        bg     = None
        fill   = 0
        colour = None
        pct    = None
        lvl    = None
        ml     = None
        mins   = 0
        secs   = 0
        timer  = None

        sw, sh = self.screen.get_size()
        s = min(sw / 1024, sh / 768)  # scale factor relative to base resolution
        font = pygame.font.Font(None, max(10, int(24 * s)))

        # Battery bar dimensions (scaled)
        bar_w = int(260 * s)
        bar_h = int(18 * s)
        bar_x = (sw - bar_w) // 2
        bar_y = int(14 * s)

        # Background
        bg = pygame.Surface((bar_w + 4, bar_h + 4), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 150))
        self.screen.blit(bg, (bar_x - 2, bar_y - 2))

        fill = int(bar_w * (self.battery_level / MAX_BATTERY))
        if self.battery_level > 60:
            colour = GREEN
        elif self.battery_level > 30:
            colour = YELLOW
        else:
            colour = RED
        # endif

        pygame.draw.rect(self.screen, colour, (bar_x, bar_y, fill, bar_h))
        pygame.draw.rect(self.screen, WHITE,  (bar_x, bar_y, bar_w, bar_h), 1)

        # Percentage text right of bar
        pct = font.render(f"{int(self.battery_level)}%", True, WHITE)
        self.screen.blit(pct, (bar_x + bar_w + int(8 * s), bar_y))

        # Level label (top left)
        lvl = font.render(f"Level {self.level}", True, WHITE)
        self.screen.blit(lvl, (int(16 * s), int(14 * s)))

        # Mode label
        if self.mode != "normal":
            ml = font.render(f"[{self.mode.upper()}]", True, ORANGE)
            self.screen.blit(ml, (int(16 * s), int(36 * s)))
        # endif

        # Timer (top right)
        mins = int(self.elapsed_time) // 60
        secs = int(self.elapsed_time) % 60
        timer = font.render(f"{mins:02d}:{secs:02d}", True, GRAY)
        self.screen.blit(timer, (sw - int(70 * s), int(14 * s)))
