# echo_locator_with_win.py
# Echo Locator with Win Screen, time & click stats
import random
import math
import time
import sys

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GLU import *

SCREEN_W, SCREEN_H = 800, 600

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
    for i in range(segments+1):
        a = (i / segments) * 2.0 * math.pi
        glVertex2f(x + math.cos(a) * r, y + math.sin(a) * r)
    glEnd()
    glDisable(GL_BLEND)

def draw_cross(x, y, size=8):
    glColor3f(1, 0.2, 0.2)
    glBegin(GL_LINES)
    glVertex2f(x-size, y-size); glVertex2f(x+size, y+size)
    glVertex2f(x-size, y+size); glVertex2f(x+size, y-size)
    glEnd()

def ortho_setup(w, h):
    glViewport(0,0,w,h)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluOrtho2D(0, w, 0, h)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()

# render a pygame.font surface as an OpenGL texture and draw it at (x,y)
def draw_text_gl(text, font, x, y):
    # render text to pygame surface
    surf = font.render(text, True, (255, 255, 255))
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

    # FIXED: Flip Y by swapping texture coords for top/bottom
    glBegin(GL_QUADS)
    glTexCoord2f(0, 0); glVertex2f(x, y)           # bottom-left
    glTexCoord2f(1, 0); glVertex2f(x + w, y)       # bottom-right
    glTexCoord2f(1, 1); glVertex2f(x + w, y + h)   # top-right
    glTexCoord2f(0, 1); glVertex2f(x, y + h)       # top-left
    glEnd()

    glDeleteTextures([tex])
    glDisable(GL_TEXTURE_2D)
    glDisable(GL_BLEND)


def create_random_targets(n, pad=50):
    return [Target(random.uniform(pad, SCREEN_W - pad), random.uniform(pad, SCREEN_H - pad), r=10) for _ in range(n)]

def main():
    pygame.init()
    pygame.font.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), DOUBLEBUF | OPENGL)
    pygame.display.set_caption("Echo Locator - click to ping")
    ortho_setup(SCREEN_W, SCREEN_H)
    clock = pygame.time.Clock()

    # fonts
    big_font = pygame.font.SysFont("Arial", 48, bold=True)
    mid_font = pygame.font.SysFont("Arial", 26)
    small_font = pygame.font.SysFont("Arial", 18)

    def reset_level(num_targets=7):
        return {
            "targets": create_random_targets(num_targets),
            "pings": [],
            "score": 0,
            "clicks": 0,
            "started": time.time(),
            "start_time": None,  # set when first click occurs
            "state": "playing"  # 'playing' or 'win'
        }

    state = reset_level(num_targets=7)
    ping_lifetime = 1.0
    max_radius = 200

    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        for ev in pygame.event.get():
            if ev.type == QUIT:
                running = False
            elif ev.type == KEYDOWN:
                if ev.key == K_ESCAPE:
                    running = False
                elif ev.key == K_r and state["state"] == "win":
                    state = reset_level(num_targets=len(state["targets"]))
                # allow restart while playing too
                elif ev.key == K_r and state["state"] == "playing":
                    state = reset_level(num_targets=len(state["targets"]))
            elif ev.type == MOUSEBUTTONDOWN and ev.button == 1 and state["state"] == "playing":
                mx, my = pygame.mouse.get_pos()
                my = SCREEN_H - my
                state["pings"].append({'x': mx, 'y': my, 'start': time.time()})
                state["clicks"] += 1
                if state["start_time"] is None:
                    state["start_time"] = time.time()

        glClearColor(0.02, 0.02, 0.04, 1.0)
        glClear(GL_COLOR_BUFFER_BIT)

        # background faint grid
        glColor3f(0.05, 0.05, 0.08)
        glBegin(GL_LINES)
        step = 50
        for x in range(0, SCREEN_W+1, step):
            glVertex2f(x, 0); glVertex2f(x, SCREEN_H)
        for y in range(0, SCREEN_H+1, step):
            glVertex2f(0, y); glVertex2f(SCREEN_W, y)
        glEnd()

        # draw found targets as crosses
        for t in state["targets"]:
            if t.found:
                draw_cross(t.x, t.y, size=12)

        # update/draw pings
        now = time.time()
        alive_pings = []
        for ping in state["pings"]:
            age = now - ping['start']
            if age > ping_lifetime:
                continue
            alive_pings.append(ping)
            t = max(0.0, min(1.0, age / ping_lifetime))
            radius = t * max_radius
            alpha = max(0.0, 1.0 - t)
            draw_filled_circle(ping['x'], ping['y'], radius, alpha=alpha*0.9)

            # collision
            for targ in state["targets"]:
                if targ.found:
                    continue
                dx = targ.x - ping['x']
                dy = targ.y - ping['y']
                dist = math.hypot(dx, dy)
                if radius >= (dist - targ.r) and dist <= (max_radius + targ.r):
                    targ.found = True
                    state["score"] += 1

        state["pings"] = alive_pings

        # check win
        total_targets = len(state["targets"])
        if state["score"] >= total_targets and state["state"] == "playing":
            state["state"] = "win"
            state["win_time"] = time.time()
            # compute stats
            state["time_taken"] = (state["win_time"] - state["start_time"]) if state["start_time"] else 0.0

        # HUD: simple text in window caption
        pygame.display.set_caption(f"Echo Locator — Targets found: {state['score']}/{total_targets} — Click to ping. Esc to quit. R to restart")

        # If win, draw overlay and text
        if state["state"] == "win":
            # semi-transparent dark overlay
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

            # draw text using pygame font -> OpenGL textured quads
            center_x = SCREEN_W // 2
            # big "You Win!"
            text = "You Win!"
            surf = big_font.render(text, True, (255, 255, 200))
            w, h = surf.get_size()
            draw_text_gl(text, big_font, center_x - w // 2, SCREEN_H - 180)

            # details
            detail = f"Targets: {state['score']}/{total_targets}"
            draw_text_gl(detail, mid_font, center_x - mid_font.size(detail)[0] // 2, SCREEN_H - 260)
            time_s = f"Time: {state.get('time_taken', 0.0):.2f} s"
            draw_text_gl(time_s, mid_font, center_x - mid_font.size(time_s)[0] // 2, SCREEN_H - 300)
            clicks_s = f"Pings used: {state['clicks']}"
            draw_text_gl(clicks_s, mid_font, center_x - mid_font.size(clicks_s)[0] // 2, SCREEN_H - 340)

            # small help
            help_s = "Press R to play again, ESC to quit"
            draw_text_gl(help_s, small_font, center_x - small_font.size(help_s)[0] // 2, SCREEN_H - 400)

        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
