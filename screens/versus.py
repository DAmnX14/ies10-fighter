"""Placa VS antes de cada combate (estilo arcade de los 90) y lanzamiento de partidas.

Secuencia (60 cuadros por segundo):
  0    redoble de tambor que crece                  (sonido vs_redoble)
  10   entra el retrato del jugador 1 desde la izquierda, con golpe al llegar; el locutor dice su nombre
  36   entra el retrato del jugador 2 desde la derecha, con golpe al llegar
  72   cae el «VS»: destello, temblor, onda expansiva y chispas   (sonido vs_impacto)
  86   el locutor dice «versus»; 144: dice el nombre del jugador 2
  255  arranca la pelea (o antes con ENTER / botón: el primer toque adelanta la placa)
En Versus / VS CPU / Entrenamiento se puede cambiar el escenario con ← →.
"""
import math
import os
import random
import pygame
import config as C
from game import assets, ui
from game.characters_data import CHARACTERS
from screens.common import Scene, nav

W, H = C.WIDTH, C.HEIGHT
PORT = 360                  # lado del retrato
FR = 12                     # grosor del marco
BOX = PORT + FR * 2         # retrato con marco
P_Y = 104                   # borde de arriba del marco
P1_X = 52                   # borde izquierdo del marco 1 (el 2 es simétrico)
P2_X = W - P1_X - BOX
PLATE_Y = P_Y + BOX + 12    # placa del nombre
PLATE_H = 50
TITLE_Y = PLATE_Y + PLATE_H + 6    # apodo, debajo de la placa
QUOTE_Y = TITLE_Y + 22
STRIP_Y = H - 88            # franja del escenario
SLIDE1 = (10, 28)
SLIDE2 = (36, 54)
SLAM = 72
T_NAME1, T_VERSUS, T_NAME2 = 22, 86, 144
AUTO = 255
VS_CY = P_Y + BOX // 2

_thumbs = {}


def ease_out_back(x):
    x = max(0.0, min(1.0, x))
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def _mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def stage_thumb(sid, w=106, h=60):
    if sid not in _thumbs:
        try:
            img = pygame.image.load(os.path.join(C.ASSETS, 'backgrounds', C.STAGES[sid]['file'])).convert()
            iw, ih = img.get_size()
            k = max(w / iw, h / ih)
            img = pygame.transform.smoothscale(img, (max(w, int(iw * k)), max(h, int(ih * k))))
            out = pygame.Surface((w, h))
            out.blit(img, (-(img.get_width() - w) // 2, -(img.get_height() - h) // 2))
        except (pygame.error, FileNotFoundError, KeyError):
            out = pygame.Surface((w, h))
            out.fill((40, 40, 60))
        _thumbs[sid] = out
    return _thumbs[sid]


def _frame():
    """Marco metálico dorado con biselado (centro transparente)."""
    s = pygame.Surface((BOX, BOX), pygame.SRCALPHA)
    pygame.draw.rect(s, (0, 0, 0), (0, 0, BOX, BOX), 4)
    for i in range(4, FR - 2):
        k = (i - 4) / (FR - 6)
        light = _mix((255, 246, 190), (230, 170, 40), k)
        dark = _mix((150, 90, 10), (90, 50, 0), k)
        r = pygame.Rect(i, i, BOX - 2 * i, BOX - 2 * i)
        pygame.draw.line(s, light, r.topleft, (r.right - 1, r.top))
        pygame.draw.line(s, light, r.topleft, (r.left, r.bottom - 1))
        pygame.draw.line(s, dark, (r.left, r.bottom - 1), (r.right - 1, r.bottom - 1))
        pygame.draw.line(s, dark, (r.right - 1, r.top), (r.right - 1, r.bottom - 1))
    pygame.draw.rect(s, (0, 0, 0), (FR - 2, FR - 2, BOX - 2 * (FR - 2), BOX - 2 * (FR - 2)), 2)
    for (x, y) in ((FR // 2, FR // 2), (BOX - FR // 2, FR // 2), (FR // 2, BOX - FR // 2), (BOX - FR // 2, BOX - FR // 2)):
        pygame.draw.circle(s, (60, 30, 0), (x, y), 4)
        pygame.draw.circle(s, (255, 250, 210), (x - 1, y - 1), 2)
    return s


def _portrait_card(name, flip):
    """Retrato con fondo del color del personaje (degradado y rayos) y su marco."""
    d = CHARACTERS[name]
    col, col2 = d['color'], d.get('color2', d['color'])
    s = pygame.Surface((BOX, BOX))
    for y in range(BOX):
        k = y / BOX
        pygame.draw.line(s, _mix(_mix(col, (0, 0, 0), 0.25), _mix(col, (0, 0, 0), 0.85), k), (0, y), (BOX, y))
    # rayos de fondo
    cx, cy = BOX // 2, int(BOX * 0.42)
    rays = pygame.Surface((BOX, BOX), pygame.SRCALPHA)
    for i in range(18):
        a0 = i * math.tau / 18
        a1 = a0 + math.tau / 36
        pts = [(cx, cy), (cx + math.cos(a0) * BOX, cy + math.sin(a0) * BOX), (cx + math.cos(a1) * BOX, cy + math.sin(a1) * BOX)]
        pygame.draw.polygon(rays, (*_mix(col2, (255, 255, 255), 0.3), 38), pts)
    s.blit(rays, (0, 0))
    por = assets.character(name).portrait_at(PORT, flip=flip)
    s.blit(por, (FR, FR))
    # brillo de vidrio arriba
    gl = pygame.Surface((BOX, BOX // 3), pygame.SRCALPHA)
    for y in range(gl.get_height()):
        pygame.draw.line(gl, (255, 255, 255, int(40 * (1 - y / gl.get_height()))), (0, y), (BOX, y))
    s.blit(gl, (0, 0))
    s.blit(_frame(), (0, 0))
    return s


def _name_plate(name, side):
    """Placa inclinada con el nombre (el apodo va en su propia línea, debajo)."""
    d = CHARACTERS[name]
    col = d['color']
    w, h = BOX + 30, PLATE_H
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    sk = 22
    pts = [(sk, 0), (w, 0), (w - sk, h), (0, h)] if side == 1 else [(0, 0), (w - sk, 0), (w, h), (sk, h)]
    pygame.draw.polygon(s, (0, 0, 0), pts)
    inner = [(x + (3 if x < w / 2 else -3), y + (3 if y == 0 else -3)) for (x, y) in pts]
    grad = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        pygame.draw.line(grad, (*_mix(_mix(col, (255, 255, 255), 0.25), _mix(col, (0, 0, 0), 0.55), y / h), 255),
                         (0, y), (w, y))
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), inner)
    grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    s.blit(grad, (0, 0))
    pygame.draw.polygon(s, (255, 240, 170), inner, 2)
    nm = ui.text_gradient(d['display'], 30, (255, 255, 255), _mix(col, (255, 255, 255), 0.35), outline=(0, 0, 0),
                          extrude=4, extrude_color=(0, 0, 0))
    if side == 1:
        s.blit(nm, (sk + 14, (h - nm.get_height()) // 2 - 1))
    else:
        s.blit(nm, (w - sk - 14 - nm.get_width(), (h - nm.get_height()) // 2 - 1))
    return s


def _badge(txt, col):
    t = ui.text_outline(txt, 14, (255, 255, 255))
    s = pygame.Surface((t.get_width() + 18, t.get_height() + 8), pygame.SRCALPHA)
    pygame.draw.rect(s, (0, 0, 0), s.get_rect(), border_radius=6)
    pygame.draw.rect(s, col, s.get_rect().inflate(-4, -4), border_radius=5)
    s.blit(t, (9, 4))
    return s


class VersusScreen(Scene):
    def __init__(self, game, c1, c2, mode, on_done=None, subtitle=None, difficulty=None):
        super().__init__(game)
        self.c1, self.c2, self.mode = c1, c2, mode
        self.on_done = on_done
        self.subtitle = subtitle
        self.difficulty = difficulty
        self.audio = game.audio
        self.audio.stop_music(300)
        self.audio.play('vs_redoble')
        self.started = False
        d1, d2 = CHARACTERS[c1], CHARACTERS[c2]
        self.d1, self.d2 = d1, d2
        # todo lo fijo se arma una sola vez
        self.card1 = _portrait_card(c1, False)
        self.card2 = _portrait_card(c2, True)
        self.plate1 = _name_plate(c1, 1)
        self.plate2 = _name_plate(c2, 2)
        two = mode == 'versus'
        self.badge1 = _badge('1P', (200, 30, 40))
        self.badge2 = _badge('2P' if two else 'CPU', (30, 80, 220) if two else (90, 90, 110))
        from screens.character_select import wrap
        self.quotes = []
        self.titles = [ui.text_outline(d.get('title', ''), 11, (255, 214, 10)) for d in (d1, d2)]
        for d in (d1, d2):
            self.quotes.append([ui.text_outline(ln, 11, C.WHITE).copy() for ln in wrap('«' + d['quote'] + '»', 11, BOX)])
        self.vs_img = ui.text_gradient('VS', 150, (255, 255, 215), (255, 60, 0), outline=(30, 0, 0), extrude=12,
                                       extrude_color=(110, 10, 0))
        self.vs_hot = ui.text_gradient('VS', 150, (255, 255, 255), (255, 230, 120), outline=(60, 10, 0), extrude=12,
                                       extrude_color=(160, 40, 0))
        self.bg = self._background()
        self.canvas = pygame.Surface((W, H))
        self.fx = pygame.Surface((W, H), pygame.SRCALPHA)
        self.shake = 0.0
        self.sparks = []
        self.land = {1: -99, 2: -99}

    # ---------------------------------------------------------------- armado
    def _background(self):
        s = pygame.Surface((W, H))
        s.fill((6, 4, 16))
        for side, d in ((1, self.d1), (2, self.d2)):
            col = d['color']
            half = pygame.Surface((W, H), pygame.SRCALPHA)
            for y in range(H):
                pygame.draw.line(half, (*_mix(_mix(col, (0, 0, 0), 0.55), _mix(col, (0, 0, 0), 0.9), y / H), 255),
                                 (0, y), (W, y))
            mask = pygame.Surface((W, H), pygame.SRCALPHA)
            if side == 1:
                pts = [(0, 0), (W / 2 + 70, 0), (W / 2 - 70, H), (0, H)]
            else:
                pts = [(W, 0), (W / 2 + 70, 0), (W / 2 - 70, H), (W, H)]
            pygame.draw.polygon(mask, (255, 255, 255, 255), pts)
            half.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            s.blit(half, (0, 0))
        # trama de puntos (como impresión de revista de los 90)
        dots = pygame.Surface((W, H), pygame.SRCALPHA)
        for y in range(0, H, 8):
            for x in range((y // 8) % 2 * 4, W, 8):
                pygame.draw.rect(dots, (255, 255, 255, 14), (x, y, 2, 2))
        s.blit(dots, (0, 0))
        return s

    # ---------------------------------------------------------------- lógica
    def handle_event(self, e):
        a = nav(e)
        if a in ('left', 'right') and self.on_done is None and not self.started:
            order = C.STAGE_ORDER
            cur = getattr(self.game, 'stage_id', 'aula')
            self.game.stage_id = order[(order.index(cur) + (1 if a == 'right' else -1)) % len(order)]
            self.audio.play('menu_mover')
            self.t = min(self.t, 170)          # da tiempo para elegir
        if a == 'ok':
            if self.t < SLAM - 1:
                self.t = SLAM - 1              # primer toque: completa la placa
                self.land = {1: -99, 2: -99}
            elif self.t > SLAM + 20:
                self.go()

    def go(self):
        if self.started:
            return
        self.started = True
        g = self.game
        if self.on_done:
            self.on_done()
            return
        start_fight(g, self.c1, self.c2, self.mode, self.difficulty)

    def _burst(self, x, y, n, speed, colors, life=(24, 46)):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            v = random.uniform(*speed)
            self.sparks.append([x, y, math.cos(a) * v, math.sin(a) * v - 2, random.randint(*life), random.choice(colors)])

    def update(self):
        super().update()
        t = self.t
        if t == SLIDE1[1]:
            self.land[1] = t
            self.shake = max(self.shake, 6)
            self.audio.play('golpe_fuerte', 0.55)
            self._burst(P1_X + BOX, VS_CY, 14, (3, 8), [(255, 240, 170), (255, 255, 255)], (12, 24))
        if t == SLIDE2[1]:
            self.land[2] = t
            self.shake = max(self.shake, 6)
            self.audio.play('golpe_fuerte', 0.55)
            self._burst(P2_X, VS_CY, 14, (3, 8), [(255, 240, 170), (255, 255, 255)], (12, 24))
        if t == SLAM:
            self.shake = 16
            self.audio.play('vs_impacto')
            self._burst(W / 2, VS_CY, 70, (5, 17), [(255, 255, 255), (255, 230, 90), (255, 140, 20), (255, 80, 0)])
        if t == T_NAME1:
            self.audio.announce(f'loc_{self.c1}')
        if t == T_VERSUS:
            self.audio.announce('loc_versus')
        if t == T_NAME2:
            self.audio.announce(f'loc_{self.c2}')
        if t >= AUTO:
            self.go()
        self.shake *= 0.84
        for p in self.sparks:
            p[0] += p[2]; p[1] += p[3]; p[3] += 0.35; p[2] *= 0.97; p[4] -= 1
        self.sparks = [p for p in self.sparks if p[4] > 0]

    # ---------------------------------------------------------------- dibujo
    def _slide(self, rng, from_x, to_x):
        t = self.t
        if t < rng[0]:
            return None
        k = ease_out_back((t - rng[0]) / (rng[1] - rng[0]))
        return from_x + (to_x - from_x) * k

    def _bolt(self, cv, t):
        """Rayo zigzagueante en la unión de las dos mitades."""
        rnd = random.Random(t // 3)
        pts = []
        steps = 14
        for i in range(steps + 1):
            y = H * i / steps
            x = W / 2 + 70 - 140 * i / steps + (rnd.uniform(-18, 18) if 0 < i < steps else 0)
            pts.append((x, y))
        hot = t >= SLAM
        pygame.draw.lines(cv, (120, 200, 255) if hot else (90, 90, 140), False, pts, 9 if hot else 3)
        pygame.draw.lines(cv, (255, 255, 255), False, pts, 3 if hot else 1)

    def _rays(self, fx, t):
        if t < SLAM:
            return
        k = min(1.0, (t - SLAM) / 10)
        cx, cy = W / 2, VS_CY
        rot = t * 0.012
        R = 900
        for i in range(16):
            a0 = rot + i * math.tau / 16
            a1 = a0 + math.tau / 32
            pts = [(cx, cy), (cx + math.cos(a0) * R, cy + math.sin(a0) * R), (cx + math.cos(a1) * R, cy + math.sin(a1) * R)]
            pygame.draw.polygon(fx, (255, 220, 120, int(34 * k)), pts)

    def draw(self, surf):
        t = self.t
        cv = self.canvas
        cv.blit(self.bg, (0, 0))
        # líneas de velocidad que se alejan del centro
        for i in range(22):
            y = (i * 37 + 11) % H
            L = 60 + (i * 53) % 140
            x = (i * 97 + t * (14 + i % 5 * 3)) % (W // 2 + 200)
            pygame.draw.line(cv, _mix(self.d1['color'], (0, 0, 0), 0.25), (W / 2 - x, y), (W / 2 - x - L, y), 2)
            y2 = (i * 41 + 29) % H
            x2 = (i * 89 + t * (14 + i % 4 * 3)) % (W // 2 + 200)
            pygame.draw.line(cv, _mix(self.d2['color'], (0, 0, 0), 0.25), (W / 2 + x2, y2), (W / 2 + x2 + L, y2), 2)
        fx = self.fx
        fx.fill((0, 0, 0, 0))
        self._rays(fx, t)
        cv.blit(fx, (0, 0))
        self._bolt(cv, t)
        # retratos que entran deslizándose con su placa de nombre
        for side in (1, 2):
            if side == 1:
                x = self._slide(SLIDE1, -BOX - 60, P1_X)
                card, plate, badge = self.card1, self.plate1, self.badge1
            else:
                x = self._slide(SLIDE2, W + 60, P2_X)
                card, plate, badge = self.card2, self.plate2, self.badge2
            if x is None:
                continue
            cv.blit(card, (x, P_Y))
            lt = t - self.land[side]
            if 0 <= lt < 8:                    # destello al llegar
                fl = pygame.Surface((BOX, BOX), pygame.SRCALPHA)
                fl.fill((255, 255, 255, int(200 * (1 - lt / 8))))
                cv.blit(fl, (x, P_Y))
            cv.blit(plate, (x - 15, PLATE_Y))
            bx = x + 6 if side == 1 else x + BOX - 6 - badge.get_width()
            cv.blit(badge, (bx, P_Y - badge.get_height() - 6))
            ti = self.titles[side - 1]
            cv.blit(ti, (x + 4 if side == 1 else x + BOX - 4 - ti.get_width(), TITLE_Y))
            # frase: aparece después del «VS»
            if t > SLAM + 14:
                a = min(255, (t - SLAM - 14) * 18)
                for li, q in enumerate(self.quotes[side - 1]):
                    q.set_alpha(a)
                    qx = x if side == 1 else x + BOX - q.get_width()
                    cv.blit(q, (qx, QUOTE_Y + li * 17))
        # «VS»: cae desde la cámara y rebota
        if t >= SLAM - 8:
            if t < SLAM:
                k = (t - (SLAM - 8)) / 8
                sc = 4.0 - 3.0 * k * k
                alpha = int(60 + 195 * k)
            else:
                dt = t - SLAM
                sc = 1.0 + 0.22 * math.exp(-dt / 5) * math.cos(dt * 0.7) + 0.025 * math.sin(t * 0.15)
                alpha = 255
            hot = t < SLAM + 6 or (t % 50) < 3
            img = self.vs_hot if hot else self.vs_img
            iw, ih = img.get_size()
            vs = pygame.transform.scale(img, (max(1, int(iw * sc)), max(1, int(ih * sc))))
            if alpha < 255:
                vs.set_alpha(alpha)
            ui.blit_center(cv, vs, W / 2, VS_CY)
        # onda expansiva
        if SLAM <= t < SLAM + 22:
            k = (t - SLAM) / 22
            r = int(40 + 620 * k)
            pygame.draw.circle(cv, _mix((255, 255, 255), (255, 170, 40), k), (W // 2, VS_CY), r, max(1, int(14 * (1 - k))))
        # chispas
        for p in self.sparks:
            x, y, vx, vy = p[0], p[1], p[2], p[3]
            pygame.draw.line(cv, p[5], (x, y), (x - vx * 1.6, y - vy * 1.6), 3 if p[4] > 18 else 2)
        # textos de arriba y franja del escenario
        if self.subtitle:
            ui.blit_center(cv, ui.text_outline(self.subtitle, 18, C.YELLOW), W / 2, 34)
        self._stage_strip(cv, t)
        # destello blanco del impacto
        if SLAM <= t < SLAM + 9:
            fl = pygame.Surface((W, H))
            fl.fill((255, 255, 255))
            fl.set_alpha(int(235 * (1 - (t - SLAM) / 9)))
            cv.blit(fl, (0, 0))
        # temblor de pantalla
        surf.fill((0, 0, 0))
        sx = sy = 0
        if self.shake > 0.6:
            sx = random.uniform(-self.shake, self.shake)
            sy = random.uniform(-self.shake, self.shake) * 0.6
        surf.blit(cv, (round(sx), round(sy)))

    def _stage_strip(self, cv, t):
        sid = getattr(self.game, 'stage_id', 'aula')
        sname = C.STAGES[sid]['name']
        thumb = stage_thumb(sid)
        lab = ui.text_outline(f'ESCENARIO: {sname}', 16, C.CYAN)
        tw = thumb.get_width() + 14 + lab.get_width()
        x0 = (W - tw) // 2
        y0 = STRIP_Y
        sel = self.on_done is None
        back = pygame.Rect(x0 - 50 if sel else x0 - 14, y0 - 6, tw + (100 if sel else 28), thumb.get_height() + 12)
        sh = pygame.Surface(back.size, pygame.SRCALPHA)
        sh.fill((0, 0, 0, 170))
        cv.blit(sh, back.topleft)
        pygame.draw.rect(cv, (255, 214, 10), back, 2)
        cv.blit(thumb, (x0, y0))
        pygame.draw.rect(cv, (0, 0, 0), (x0, y0, thumb.get_width(), thumb.get_height()), 2)
        cv.blit(lab, (x0 + thumb.get_width() + 14, y0 + (thumb.get_height() - lab.get_height()) // 2))
        if sel:
            pul = 3 * math.sin(t * 0.2)
            arr_l = ui.text_outline('←', 18, C.YELLOW)
            arr_r = ui.text_outline('→', 18, C.YELLOW)
            ui.blit_center(cv, arr_l, back.left + 22 - pul, back.centery)
            ui.blit_center(cv, arr_r, back.right - 22 + pul, back.centery)
            ui.blit_center(cv, ui.text('← → CAMBIAR ESCENARIO   ENTER PELEAR', 9, C.WHITE), W / 2, H - 10)


def start_fight(g, c1, c2, mode, difficulty=None, on_finish=None, subtitle=None):
    from screens.fight import FightScene
    from screens.results import ResultScreen

    if difficulty is None:
        difficulty = g.settings['difficulty']

    def finish(scene):
        m = scene.match
        win = m.winner
        if on_finish:
            on_finish(scene, win.side)
            return
        g.change(lambda: ResultScreen(g, c1, c2, win.side, mode, difficulty))

    g.change(lambda: FightScene(g, c1, c2, mode, finish, difficulty))
