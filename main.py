"""
Name: Matthew Williams, Jevaughani Lee, Chelsea Cunningham, Tyler Falconer, and Josiah Bennett
Program Name: Loan Calculator
Description: Determines monthly payments for a loan based on item information and loan details.
Date: 12/02/2026
"""

import sys
import pygame

from settings import SCREEN_WIDTH, SCREEN_HEIGHT, FPS, GAME_TITLE, MAX_LEVEL
from game import Game
from menus import MainMenu, LevelSelect, ModeSelect, PauseMenu, GameOverScreen

# Variable declarations (module-level)
STATE_MAIN_MENU    = ""
STATE_LEVEL_SELECT = ""
STATE_MODE_SELECT  = ""
STATE_PLAYING      = ""
STATE_PAUSED       = ""
STATE_DYING        = ""
STATE_GAME_OVER    = ""
STATE_GAME_WON     = ""

# Game state identifiers
STATE_MAIN_MENU    = "main_menu"
STATE_LEVEL_SELECT = "level_select"
STATE_MODE_SELECT  = "mode_select"
STATE_PLAYING      = "playing"
STATE_PAUSED       = "paused"
STATE_DYING        = "dying"
STATE_GAME_OVER    = "game_over"
STATE_GAME_WON     = "game_won"


def main():
    """Top level game loop and state machine."""

    # Variable declarations
    screen         = None
    clock          = None
    is_fullscreen  = False
    main_menu      = None
    level_select   = None
    mode_select    = None
    pause_menu     = None
    game_over      = None
    current_state  = ""
    game           = None
    selected_mode  = ""
    slide_timer    = 0.0
    slide_duration = 0.0
    running        = True
    dt             = 0.0
    events         = None
    ev             = None
    obj            = None
    action         = None
    result         = None
    done           = False
    won            = False
    slide_progress = 0.0
    eased          = 0.0
    sw             = 0
    sh             = 0
    temp           = None
    old_screen     = None
    offset_y       = 0
    next_lvl       = 0

    # Pygame setup
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE)
    pygame.display.set_caption(GAME_TITLE)
    clock = pygame.time.Clock()
    is_fullscreen = False

    # Create menu / screen instances
    main_menu    = MainMenu(screen)
    level_select = LevelSelect(screen)
    mode_select  = ModeSelect(screen)
    pause_menu   = PauseMenu(screen)
    game_over    = GameOverScreen(screen)

    # State variables
    current_state  = STATE_MAIN_MENU
    game           = None
    selected_mode  = "normal"
    slide_timer    = 0.0
    slide_duration = 0.8

    running = True

    while running:
        # Time step in seconds
        dt = clock.tick(FPS) / 1000.0

        # Collect events once per frame
        events = pygame.event.get()
        for ev in events:
            if ev.type == pygame.QUIT:
                running = False
            # endif

            # F11 toggles fullscreen
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_F11:
                is_fullscreen = not is_fullscreen
                if is_fullscreen:
                    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                else:
                    screen = pygame.display.set_mode(
                        (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE)
                # endif
                # Propagate new surface to all objects
                for obj in (main_menu, level_select, mode_select,
                            pause_menu, game_over):
                    obj.screen = screen
                # endfor
                if game is not None:
                    game.screen = screen
                # endif
            # endif

            # Handle window resize
            if ev.type == pygame.VIDEORESIZE and not is_fullscreen:
                screen = pygame.display.set_mode(
                    (ev.w, ev.h), pygame.RESIZABLE)
                for obj in (main_menu, level_select, mode_select,
                            pause_menu, game_over):
                    obj.screen = screen
                # endfor
                if game is not None:
                    game.screen = screen
                # endif
            # endif
        # endfor

        # Main menu state
        if current_state == STATE_MAIN_MENU:
            action = main_menu.update(events)
            main_menu.draw()
            if action == "play":
                game = Game(screen, level=1, mode="normal")
                selected_mode = "normal"
                current_state = STATE_PLAYING
            elif action == "levels":
                current_state = STATE_LEVEL_SELECT
            elif action == "modes":
                current_state = STATE_MODE_SELECT
            elif action == "quit":
                running = False
            # endif

        # Level select state
        elif current_state == STATE_LEVEL_SELECT:
            action = level_select.update(events)
            level_select.draw()
            if action == "back":
                current_state = STATE_MAIN_MENU
            elif action is not None:
                # action is an integer level number
                game = Game(screen, level=action, mode=selected_mode)
                current_state = STATE_PLAYING
            # endif

        # Mode select state
        elif current_state == STATE_MODE_SELECT:
            action = mode_select.update(events)
            mode_select.draw()
            if action == "back":
                current_state = STATE_MAIN_MENU
            elif action is not None:
                selected_mode = action
                game = Game(screen, level=1, mode=selected_mode)
                current_state = STATE_PLAYING
            # endif

        # Playing state
        elif current_state == STATE_PLAYING:
            # Check for pause
            for ev in events:
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    current_state = STATE_PAUSED
                # endif
            # endfor

            if current_state == STATE_PLAYING:  # still playing?
                result = game.update(dt, events)
                game.draw()
                if result == "won":
                    slide_timer = 0.0
                    current_state = STATE_GAME_WON
                elif result == "lost":
                    game.start_death()
                    current_state = STATE_DYING
                # endif
            # endif

        # Death animation state
        elif current_state == STATE_DYING:
            done = game.update_death(dt)
            game.draw_death_frame()
            if done:
                slide_timer = 0.0
                current_state = STATE_GAME_OVER
            # endif

        # Paused state
        elif current_state == STATE_PAUSED:
            game.draw()  # show the frozen game behind the overlay
            action = pause_menu.update(events)
            pause_menu.draw()
            if action == "resume":
                current_state = STATE_PLAYING
            elif action == "restart":
                game = Game(screen, level=game.level, mode=game.mode)
                current_state = STATE_PLAYING
            elif action == "menu":
                current_state = STATE_MAIN_MENU
            # endif

        # Game over / won state
        elif current_state in (STATE_GAME_OVER, STATE_GAME_WON):
            won = current_state == STATE_GAME_WON
            game.draw()  # show the frozen game behind the overlay

            # Slide-in transition: overlay slides down from top
            slide_timer += dt
            slide_progress = min(1.0, slide_timer / slide_duration)
            # Ease-out cubic for a smooth deceleration
            eased = 1.0 - (1.0 - slide_progress) ** 3

            if slide_progress < 1.0:
                # Draw game over content to a temp surface, then blit offset
                sw, sh = screen.get_size()
                temp = pygame.Surface((sw, sh), pygame.SRCALPHA)
                # Temporarily redirect game_over drawing to temp surface
                old_screen = game_over.screen
                game_over.screen = temp
                game_over.draw(won=won, level=game.level,
                               battery=game.battery_level, mode=game.mode)
                game_over.screen = old_screen
                # Slide from above: offset_y goes from -sh to 0
                offset_y = int(-sh * (1.0 - eased))
                screen.blit(temp, (0, offset_y))
            else:
                # Fully visible, allow interaction
                action = game_over.update(events, won=won,
                                          level=game.level, mode=game.mode)
                game_over.draw(won=won, level=game.level,
                               battery=game.battery_level, mode=game.mode)
                if action == "retry":
                    game = Game(screen, level=game.level, mode=game.mode)
                    current_state = STATE_PLAYING
                elif action == "next" and won:
                    next_lvl = min(game.level + 1, MAX_LEVEL)
                    game = Game(screen, level=next_lvl, mode=game.mode)
                    current_state = STATE_PLAYING
                elif action == "menu":
                    current_state = STATE_MAIN_MENU
                # endif
            # endif
        # endif

        # Flip display
        pygame.display.flip()
    # endwhile

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
