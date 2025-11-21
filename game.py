# echo_locator_game.py
# Echo Locator with Start Screen, 10-second Timer, Win & Lose screens

import random
import math
import time
import sys

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GLU import *

SCREEN_W, SCREEN_H = 800, 600
TIME_LIMIT = 10.0  # seconds to find all targets


class Target:
    def __init__(self, x, y, r=10):
        self.x = x
        self.y = y
        self.r = r
        self.found = False


def draw_filled_circle(x, y, r, alpha=1.0, segments=32):
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glColor4f(1.0, 1.0, 1.0, alpha)
    glBegin(GL_TRIANGLE_FAN)
    glVertex2f(x, y)
    for i in range(segments + 1):
        a = (i / segments) * 2.0 * math.pi
        glVertex2f(x + math.cos(a) * r, y + math.sin(a) * r)
    glEnd()
    glDisable(GL_BLEND)


def draw_cross(x, y, size=8):
    glColor3f(1, 0.2, 0.2)
    glBegin(GL_LINES)
    glVertex2f(x - size, y - size)
    glVertex2f(x + size, y + size)
    glVertex2f(x - size, y + size)
    glVertex2f(x + size, y - size)
    glEnd()


def ortho_setup(w, h):
    glViewport(0, 0, w, h)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluOrtho2D(0, w, 0, h)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()


def draw_text_gl(text, font, x, y, color=(255, 255, 255)):
    """Render pygame font text as textured quad at (x, y) in OpenGL coords."""
    surf = font.render(text, True, color)
    data = pygame.image.tostring(surf, "RGBA", True)
    w, h = surf.get_size()

    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glEnable(GL_TEXTURE_2D)

    tex = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)

    glColor4f(1, 1, 1, 1)

    # Correct orientation: (0,0) bottom, (0,1) top
    glBegin(GL_QUADS)
    glTexCoord2f(0, 0)
    glVertex2f(x, y)            # bottom-left
    glTexCoord2f(1, 0)
    glVertex2f(x + w, y)        # bottom-right
    glTexCoord2f(1, 1)
    glVertex2f(x + w, y + h)    # top-right
    glTexCoord2f(0, 1)
    glVertex2f(x, y + h)        # top-left
    glEnd()

    glDeleteTextures([tex])
    glDisable(GL_TEXTURE_2D)
    glDisable(GL_BLEND)


def create_random_targets(n, pad=50):
    return [
        Target(
            random.uniform(pad, SCREEN_W - pad),
            random.uniform(pad, SCREEN_H - pad),
            r=10,
        )
        for _ in range(n)
    ]


def reset_level(num_targets=7):
    return {
        "targets": create_random_targets(num_targets),
        "pings": [],
        "score": 0,
        "clicks": 0,
        "state": "start",      # 'start' -> 'playing' -> 'win' / 'lose'
        "start_time": None,    # time when playing actually starts
        "time_taken": 0.0,
        "win_time": None,
    }


def main():
    pygame.init()
    pygame.font.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), DOUBLEBUF | OPENGL)
    pygame.display.set_caption("Echo Locator")
    ortho_setup(SCREEN_W, SCREEN_H)
    clock = pygame.time.Clock()

    # fonts
    big_font = pygame.font.SysFont("Arial", 48, bold=True)
    mid_font = pygame.font.SysFont("Arial", 26)
    small_font = pygame.font.SysFont("Arial", 18)

    state = reset_level(num_targets=7)
    ping_lifetime = 1.0
    max_radius = 200.0

    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        now = time.time()

        # ---- INPUT HANDLING ----
        for ev in pygame.event.get():
            if ev.type == QUIT:
                running = False

            elif ev.type == KEYDOWN:
                if ev.key == K_ESCAPE:
                    running = False

                # Start game from start screen
                elif ev.key == K_SPACE and state["state"] == "start":
                    state["state"] = "playing"
                    state["start_time"] = time.time()

                # Restart from win/lose or even from playing
                elif ev.key == K_r and state["state"] in ("win", "lose", "playing"):
                    state = reset_level(num_targets=len(state["targets"]))

            elif ev.type == MOUSEBUTTONDOWN and ev.button == 1:
                # From start screen: click to start
                if state["state"] == "start":
                    state["state"] = "playing"
                    state["start_time"] = time.time()
                # In playing state: click to ping
                elif state["state"] == "playing":
                    mx, my = pygame.mouse.get_pos()
                    my = SCREEN_H - my
                    state["pings"].append({"x": mx, "y": my, "start": time.time()})
                    state["clicks"] += 1

        # ---- CLEAR SCREEN ----
        glClearColor(0.02, 0.02, 0.04, 1.0)
        glClear(GL_COLOR_BUFFER_BIT)

        # ---- BACKGROUND GRID ----
        glColor3f(0.05, 0.05, 0.08)
        glBegin(GL_LINES)
        step = 50
        for x in range(0, SCREEN_W + 1, step):
            glVertex2f(x, 0)
            glVertex2f(x, SCREEN_H)
        for y in range(0, SCREEN_H + 1, step):
            glVertex2f(0, y)
            glVertex2f(SCREEN_W, y)
        glEnd()

        total_targets = len(state["targets"])

        # ---- DRAW FOUND TARGETS ----
        for t in state["targets"]:
            if t.found:
                draw_cross(t.x, t.y, size=12)

        # ---- GAME LOGIC WHILE PLAYING ----
        remaining_time = TIME_LIMIT
        if state["state"] == "playing":
            if state["start_time"] is not None:
                elapsed = now - state["start_time"]
                remaining_time = max(0.0, TIME_LIMIT - elapsed)

                # time up and not all found => lose
                if remaining_time <= 0.0 and state["score"] < total_targets:
                    state["state"] = "lose"
                    state["time_taken"] = TIME_LIMIT
                    state["win_time"] = now

        # Update & draw pings (only meaningful in playing)
        if state["state"] in ("playing",):
            alive_pings = []
            for ping in state["pings"]:
                age = now - ping["start"]
                if age > ping_lifetime:
                    continue
                alive_pings.append(ping)
                t = max(0.0, min(1.0, age / ping_lifetime))
                radius = t * max_radius
                alpha = max(0.0, 1.0 - t)
                draw_filled_circle(ping["x"], ping["y"], radius, alpha=alpha * 0.9)

                # collision with hidden targets
                for targ in state["targets"]:
                    if targ.found:
                        continue
                    dx = targ.x - ping["x"]
                    dy = targ.y - ping["y"]
                    dist = math.hypot(dx, dy)
                    if radius >= (dist - targ.r) and dist <= (max_radius + targ.r):
                        targ.found = True
                        state["score"] += 1

            state["pings"] = alive_pings

            # check win (all targets found)
            if state["score"] >= total_targets and state["state"] == "playing":
                state["state"] = "win"
                state["win_time"] = now
                if state["start_time"] is not None:
                    state["time_taken"] = min(
                        TIME_LIMIT, state["win_time"] - state["start_time"]
                    )
                else:
                    state["time_taken"] = 0.0

        # ---- WINDOW TITLE / HUD ----
        if state["state"] == "playing" and state["start_time"] is not None:
            caption = (
                f"Echo Locator — Targets: {state['score']}/{total_targets} | "
                f"Time left: {remaining_time:0.2f}s | Pings: {state['clicks']} "
                f"(ESC to quit, R to restart)"
            )
        else:
            caption = "Echo Locator (ESC to quit, R to restart)"
        pygame.display.set_caption(caption)

        # ---- STATE-SPECIFIC OVERLAYS ----

        # START SCREEN
        if state["state"] == "start":
            glEnable(GL_BLEND)
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            glColor4f(0.0, 0.0, 0.0, 0.7)
            glBegin(GL_QUADS)
            glVertex2f(0, 0)
            glVertex2f(SCREEN_W, 0)
            glVertex2f(SCREEN_W, SCREEN_H)
            glVertex2f(0, SCREEN_H)
            glEnd()
            glDisable(GL_BLEND)

            title = "Echo Locator"
            st = "Find all hidden targets using echo pings"
            tlim = f"You have {TIME_LIMIT:.0f} seconds!"
            instr1 = "Click or press SPACE to start"
            instr2 = "Left click to ping, ESC to quit, R to restart"

            cx = SCREEN_W // 2

            tw, th = big_font.size(title)
            draw_text_gl(title, big_font, cx - tw // 2, SCREEN_H - 200, (255, 255, 200))

            sw, _ = mid_font.size(st)
            draw_text_gl(st, mid_font, cx - sw // 2, SCREEN_H - 260)

            lw, _ = mid_font.size(tlim)
            draw_text_gl(tlim, mid_font, cx - lw // 2, SCREEN_H - 300)

            i1w, _ = small_font.size(instr1)
            draw_text_gl(instr1, small_font, cx - i1w // 2, SCREEN_H - 360)

            i2w, _ = small_font.size(instr2)
            draw_text_gl(instr2, small_font, cx - i2w // 2, SCREEN_H - 390)

        # WIN SCREEN
        elif state["state"] == "win":
            glEnable(GL_BLEND)
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            glColor4f(0.01, 0.01, 0.02, 0.85)
            glBegin(GL_QUADS)
            glVertex2f(0, 0)
            glVertex2f(SCREEN_W, 0)
            glVertex2f(SCREEN_W, SCREEN_H)
            glVertex2f(0, SCREEN_H)
            glEnd()
            glDisable(GL_BLEND)

            cx = SCREEN_W // 2
            title = "You Win!"
            tw, _ = big_font.size(title)
            draw_text_gl(title, big_font, cx - tw // 2, SCREEN_H - 200, (200, 255, 200))

            detail = f"Targets: {state['score']}/{total_targets}"
            dw, _ = mid_font.size(detail)
            draw_text_gl(detail, mid_font, cx - dw // 2, SCREEN_H - 260)

            ts = f"Time: {state.get('time_taken', 0.0):.2f} s"
            tw2, _ = mid_font.size(ts)
            draw_text_gl(ts, mid_font, cx - tw2 // 2, SCREEN_H - 300)

            clicks_s = f"Pings used: {state['clicks']}"
            cw, _ = mid_font.size(clicks_s)
            draw_text_gl(clicks_s, mid_font, cx - cw // 2, SCREEN_H - 340)

            help_s = "Press R to play again, ESC to quit"
            hw, _ = small_font.size(help_s)
            draw_text_gl(help_s, small_font, cx - hw // 2, SCREEN_H - 390)

        # LOSE SCREEN
        elif state["state"] == "lose":
            glEnable(GL_BLEND)
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            glColor4f(0.02, 0.0, 0.0, 0.85)
            glBegin(GL_QUADS)
            glVertex2f(0, 0)
            glVertex2f(SCREEN_W, 0)
            glVertex2f(SCREEN_W, SCREEN_H)
            glVertex2f(0, SCREEN_H)
            glEnd()
            glDisable(GL_BLEND)

            cx = SCREEN_W // 2
            title = "You Lose!"
            tw, _ = big_font.size(title)
            draw_text_gl(title, big_font, cx - tw // 2, SCREEN_H - 200, (255, 180, 180))

            detail = f"Targets found: {state['score']}/{total_targets}"
            dw, _ = mid_font.size(detail)
            draw_text_gl(detail, mid_font, cx - dw // 2, SCREEN_H - 260)

            ts = f"Time up! Limit was {TIME_LIMIT:.0f} s"
            tw2, _ = mid_font.size(ts)
            draw_text_gl(ts, mid_font, cx - tw2 // 2, SCREEN_H - 300)

            clicks_s = f"Pings used: {state['clicks']}"
            cw, _ = mid_font.size(clicks_s)
            draw_text_gl(clicks_s, mid_font, cx - cw // 2, SCREEN_H - 340)

            help_s = "Press R to try again, ESC to quit"
            hw, _ = small_font.size(help_s)
            draw_text_gl(help_s, small_font, cx - hw // 2, SCREEN_H - 390)

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
