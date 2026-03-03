"""
menus.py
All non-gameplay screens: main menu, level selector, special mode picker,
pause overlay, and game over / victory screen.

Every screen class has:
    update(events) - returns an action string or None
    draw()

UI scales proportionally based on window size relative to 1024x768 base.
"""

import math
import random
import pygame

from settings import (
    BLACK, WHITE, DARK_GRAY, GRAY, YELLOW, GREEN, RED, ORANGE,
    MAX_LEVEL,
)

# Reference resolution used to calculate the scale factor
BASE_W, BASE_H = 1024, 768


def _scale_factor(surface):
    """Return a float scale relative to the 1024x768 base resolution."""
    sw, sh = surface.get_size()
    return min(sw / BASE_W, sh / BASE_H)


def _font(size, scale):
    """Create a pygame font scaled by the given factor."""
    return pygame.font.Font(None, max(10, int(size * scale)))


# Shared helpers

class _Button:
    """Simple rectangular button with hover highlighting."""

    def __init__(self, text, color=WHITE, hover_color=YELLOW):
        self.rect        = pygame.Rect(0, 0, 10, 10)
        self.text        = text
        self.color       = color
        self.hover_color = hover_color
        self.hovered     = False

    def place(self, x, y, w, h):
        """Set position and size (called each frame by the parent layout)."""
        self.rect = pygame.Rect(int(x), int(y), int(w), int(h))

    def update(self, mouse_pos):
        self.hovered = self.rect.collidepoint(mouse_pos)

    def draw(self, surface, font):
        colour = self.hover_color if self.hovered else self.color
        pygame.draw.rect(surface, (30, 30, 40), self.rect)
        bw = max(1, self.rect.h // 25)
        pygame.draw.rect(surface, colour, self.rect, bw)
        txt = font.render(self.text, True, colour)
        surface.blit(txt, txt.get_rect(center=self.rect.center))

    def clicked(self, events):
        """Return True if the button was left-clicked this frame."""
        if not self.hovered:
            return False
        for ev in events:
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                return True
        return False


def _draw_dark_overlay(surface, alpha=180):
    """Semi-transparent black backdrop used by overlays (pause, game over)."""
    sw, sh = surface.get_size()
    overlay = pygame.Surface((sw, sh), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, alpha))
    surface.blit(overlay, (0, 0))


# Main Menu

class MainMenu:
    """Title screen with Play, Level Select, Special Modes and Quit buttons."""

    def __init__(self, screen):
        self.screen = screen
        self.buttons = {
            "play":   _Button("PLAY"),
            "levels": _Button("LEVEL SELECT"),
            "modes":  _Button("SPECIAL MODES"),
            "quit":   _Button("QUIT", RED, (255, 120, 120)),
        }

        sw, sh = screen.get_size()
        self._particles = [
            {"x": random.randint(0, sw),
             "y": random.randint(0, sh),
             "speed": random.uniform(8, 30),
             "size": random.randint(1, 3),
             "alpha": random.randint(30, 100)}
            for _ in range(40)
        ]
        self._time = 0.0

    def _layout(self, s, sw, sh):
        """Position and size buttons proportionally."""
        bw = int(280 * s)
        bh = int(50 * s)
        gap = int(18 * s)
        cx = sw // 2 - bw // 2
        top = int(sh * 0.42)
        for idx, name in enumerate(("play", "levels", "modes", "quit")):
            self.buttons[name].place(cx, top + idx * (bh + gap), bw, bh)

    def update(self, events):
        self._time += 1 / 60
        s = _scale_factor(self.screen)
        sw, sh = self.screen.get_size()
        self._layout(s, sw, sh)
        mouse = pygame.mouse.get_pos()
        for btn in self.buttons.values():
            btn.update(mouse)
        for key, btn in self.buttons.items():
            if btn.clicked(events):
                return key
        return None

    def draw(self):
        sw, sh = self.screen.get_size()
        s = _scale_factor(self.screen)
        self.screen.fill((8, 8, 14))
        self._layout(s, sw, sh)

        # Floating particles
        for p in self._particles:
            p["y"] -= p["speed"] * (1 / 60)
            if p["y"] < -5:
                p["y"] = sh + 5
                p["x"] = random.randint(0, sw)
            sz = max(1, int(p["size"] * s))
            surf = pygame.Surface((sz * 2, sz * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (255, 220, 120, p["alpha"]), (sz, sz), sz)
            self.screen.blit(surf, (int(p["x"]), int(p["y"])))

        # Title with flicker
        flicker = random.uniform(0.88, 1.0)
        title_col = (int(255 * flicker), int(210 * flicker), int(80 * flicker))
        title = _font(80, s).render("LIGHT  ESCAPE", True, title_col)
        self.screen.blit(title, title.get_rect(centerx=sw // 2, centery=int(sh * 0.18)))

        # Subtitle
        sub = _font(28, s).render("Find the exit before the darkness takes you.", True, GRAY)
        self.screen.blit(sub, sub.get_rect(centerx=sw // 2, centery=int(sh * 0.30)))

        # Buttons
        font_btn = _font(36, s)
        for btn in self.buttons.values():
            btn.draw(self.screen, font_btn)

        # Footer
        foot = _font(28, s).render(
            "WASD to move  |  Mouse aims flashlight  |  ESC to pause", True, (60, 60, 70))
        self.screen.blit(foot, foot.get_rect(centerx=sw // 2, y=sh - int(40 * s)))


# Level Selector

class LevelSelect:
    """Grid of numbered level buttons (1 to MAX_LEVEL) plus a Back button."""

    def __init__(self, screen):
        self.screen = screen
        self.level_buttons: dict[int, _Button] = {}
        for i in range(1, MAX_LEVEL + 1):
            self.level_buttons[i] = _Button(str(i))
        self.back_btn = _Button("BACK")

    def _layout(self, s, sw, sh):
        cols = 5
        bw = int(70 * s)
        bh = int(70 * s)
        gap = int(16 * s)
        grid_w = cols * bw + (cols - 1) * gap
        start_x = (sw - grid_w) // 2
        start_y = int(sh * 0.30)
        for i in range(1, MAX_LEVEL + 1):
            row = (i - 1) // cols
            col = (i - 1) % cols
            x = start_x + col * (bw + gap)
            y = start_y + row * (bh + gap)
            self.level_buttons[i].place(x, y, bw, bh)
        bbw, bbh = int(200 * s), int(48 * s)
        self.back_btn.place(sw // 2 - bbw // 2, sh - int(100 * s), bbw, bbh)

    def update(self, events):
        s = _scale_factor(self.screen)
        sw, sh = self.screen.get_size()
        self._layout(s, sw, sh)
        mouse = pygame.mouse.get_pos()
        for lvl, btn in self.level_buttons.items():
            btn.update(mouse)
            if btn.clicked(events):
                return lvl
        self.back_btn.update(mouse)
        if self.back_btn.clicked(events):
            return "back"
        return None

    def draw(self):
        sw, sh = self.screen.get_size()
        s = _scale_factor(self.screen)
        self.screen.fill((8, 8, 14))
        self._layout(s, sw, sh)

        header = _font(56, s).render("SELECT LEVEL", True, WHITE)
        self.screen.blit(header, header.get_rect(centerx=sw // 2, centery=int(sh * 0.14)))

        desc = _font(24, s).render(
            "Higher levels have bigger mazes and fewer batteries.", True, GRAY)
        self.screen.blit(desc, desc.get_rect(centerx=sw // 2, centery=int(sh * 0.23)))

        font_btn = _font(36, s)
        for btn in self.level_buttons.values():
            btn.draw(self.screen, font_btn)
        self.back_btn.draw(self.screen, font_btn)


# Special Mode Selector

class ModeSelect:
    """Pick between Chase and Flicker special modes, or go back."""

    def __init__(self, screen):
        self.screen = screen
        self.chase_btn   = _Button("CHASE MODE",   ORANGE, YELLOW)
        self.flicker_btn = _Button("FLICKER MODE", ORANGE, YELLOW)
        self.back_btn    = _Button("BACK")

    def _layout(self, s, sw, sh):
        bw = int(360 * s)
        bh = int(55 * s)
        cx = sw // 2 - bw // 2
        self.chase_btn.place(cx, int(sh * 0.36), bw, bh)
        self.flicker_btn.place(cx, int(sh * 0.52), bw, bh)
        bbw, bbh = int(200 * s), int(48 * s)
        self.back_btn.place(sw // 2 - bbw // 2, sh - int(100 * s), bbw, bbh)

    def update(self, events):
        s = _scale_factor(self.screen)
        sw, sh = self.screen.get_size()
        self._layout(s, sw, sh)
        mouse = pygame.mouse.get_pos()
        for btn in (self.chase_btn, self.flicker_btn, self.back_btn):
            btn.update(mouse)
        if self.chase_btn.clicked(events):
            return "chase"
        if self.flicker_btn.clicked(events):
            return "flicker"
        if self.back_btn.clicked(events):
            return "back"
        return None

    def draw(self):
        sw, sh = self.screen.get_size()
        s = _scale_factor(self.screen)
        self.screen.fill((8, 8, 14))
        self._layout(s, sw, sh)

        header = _font(56, s).render("SPECIAL MODES", True, WHITE)
        self.screen.blit(header, header.get_rect(centerx=sw // 2, centery=int(sh * 0.14)))

        note = _font(24, s).render(
            "Starts at Level 1 with the selected modifier.", True, GRAY)
        self.screen.blit(note, note.get_rect(centerx=sw // 2, centery=int(sh * 0.23)))

        font_btn = _font(36, s)
        self.chase_btn.draw(self.screen, font_btn)
        chase_desc = _font(24, s).render(
            "A shadow creature hunts you. Escape before it catches you!",
            True, (180, 180, 190))
        self.screen.blit(chase_desc,
                         chase_desc.get_rect(centerx=sw // 2,
                                             y=self.chase_btn.rect.bottom + int(8 * s)))

        self.flicker_btn.draw(self.screen, font_btn)
        flicker_desc = _font(24, s).render(
            "Your flashlight is damaged - it flickers on and off randomly.",
            True, (180, 180, 190))
        self.screen.blit(flicker_desc,
                         flicker_desc.get_rect(centerx=sw // 2,
                                               y=self.flicker_btn.rect.bottom + int(8 * s)))

        self.back_btn.draw(self.screen, font_btn)


# Pause Menu

class PauseMenu:
    """Semi-transparent overlay drawn on top of the frozen game."""

    def __init__(self, screen):
        self.screen = screen
        self.resume_btn  = _Button("RESUME")
        self.restart_btn = _Button("RESTART")
        self.menu_btn    = _Button("MAIN  MENU")

    def _layout(self, s, sw, sh):
        bw = int(280 * s)
        bh = int(50 * s)
        gap = int(20 * s)
        cx = sw // 2 - bw // 2
        top = int(sh * 0.44)
        self.resume_btn.place(cx, top, bw, bh)
        self.restart_btn.place(cx, top + bh + gap, bw, bh)
        self.menu_btn.place(cx, top + 2 * (bh + gap), bw, bh)

    def update(self, events):
        s = _scale_factor(self.screen)
        sw, sh = self.screen.get_size()
        self._layout(s, sw, sh)
        mouse = pygame.mouse.get_pos()
        for btn in (self.resume_btn, self.restart_btn, self.menu_btn):
            btn.update(mouse)
        if self.resume_btn.clicked(events):
            return "resume"
        if self.restart_btn.clicked(events):
            return "restart"
        if self.menu_btn.clicked(events):
            return "menu"
        for ev in events:
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                return "resume"
        return None

    def draw(self):
        sw, sh = self.screen.get_size()
        s = _scale_factor(self.screen)
        _draw_dark_overlay(self.screen, alpha=180)
        self._layout(s, sw, sh)

        title = _font(60, s).render("PAUSED", True, WHITE)
        self.screen.blit(title, title.get_rect(centerx=sw // 2, centery=int(sh * 0.33)))

        font_btn = _font(36, s)
        for btn in (self.resume_btn, self.restart_btn, self.menu_btn):
            btn.draw(self.screen, font_btn)


# Game Over / Victory Screen

class GameOverScreen:
    """Shown when the player wins or loses. Offers retry / next / menu."""

    def __init__(self, screen):
        self.screen = screen
        self.retry_btn = _Button("RETRY")
        self.next_btn  = _Button("NEXT LEVEL")
        self.menu_btn  = _Button("MAIN MENU")

    def _layout(self, s, sw, sh):
        bw = int(280 * s)
        bh = int(50 * s)
        gap = int(20 * s)
        cx = sw // 2 - bw // 2
        top = int(sh * 0.56)
        self.retry_btn.place(cx, top, bw, bh)
        self.next_btn.place(cx, top + bh + gap, bw, bh)
        self.menu_btn.place(cx, top + 2 * (bh + gap), bw, bh)

    def update(self, events, *, won, level, mode):
        s = _scale_factor(self.screen)
        sw, sh = self.screen.get_size()
        self._layout(s, sw, sh)
        mouse = pygame.mouse.get_pos()
        for btn in (self.retry_btn, self.next_btn, self.menu_btn):
            btn.update(mouse)
        if self.retry_btn.clicked(events):
            return "retry"
        if won and self.next_btn.clicked(events):
            return "next"
        if self.menu_btn.clicked(events):
            return "menu"
        return None

    def draw(self, *, won, level, battery, mode):
        sw, sh = self.screen.get_size()
        s = _scale_factor(self.screen)
        _draw_dark_overlay(self.screen, alpha=200)
        self._layout(s, sw, sh)

        if won:
            title_text  = "YOU  ESCAPED!"
            title_color = GREEN
            sub_text    = f"Level {level} cleared."
        else:
            title_text  = "DARKNESS  CAUGHT  YOU"
            title_color = RED
            sub_text    = f"Level {level} failed."

        title = _font(72, s).render(title_text, True, title_color)
        self.screen.blit(title, title.get_rect(centerx=sw // 2, centery=int(sh * 0.25)))

        sub = _font(32, s).render(sub_text, True, GRAY)
        self.screen.blit(sub, sub.get_rect(centerx=sw // 2, centery=int(sh * 0.37)))

        bat_txt = _font(26, s).render(
            f"Battery remaining: {int(battery)}%", True, YELLOW if battery > 0 else RED)
        self.screen.blit(bat_txt, bat_txt.get_rect(centerx=sw // 2, centery=int(sh * 0.44)))

        if mode != "normal":
            mode_txt = _font(26, s).render(f"Mode: {mode.title()}", True, ORANGE)
            self.screen.blit(mode_txt,
                             mode_txt.get_rect(centerx=sw // 2, centery=int(sh * 0.48)))

        font_btn = _font(36, s)
        self.retry_btn.draw(self.screen, font_btn)
        if won:
            self.next_btn.draw(self.screen, font_btn)
        self.menu_btn.draw(self.screen, font_btn)
