"""
Chequeo de balance con datos (método «balance-check»: medir antes de opinar).

1) FRAME DATA de cada golpe de cada luchador (en ticks de 60 por segundo):
   arranque (hasta el primer cuadro que pega), activos, recuperación y VENTAJA AL BLOQUEO
   (aturdimiento del que bloquea menos lo que le falta al atacante para volver a moverse:
   positivo = el atacante queda con ventaja; negativo = queda expuesto a un castigo).
2) TORNEO: todos contra todos, CPU contra CPU al mismo nivel, sin dibujar (rápido),
   con % de victorias por luchador.

Uso:  python tools/balance_check.py frames
      python tools/balance_check.py torneo [peleas_por_cruce]
"""
import os, sys, random, json, itertools
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
import config as C

NORMALS = ['golpe', 'patada', 'golpe_fuerte', 'patada_fuerte', 'golpe_agachado', 'patada_agachado']


def frame_data(g):
    from game.combat import Match
    out = {}
    for c in C.CHARACTERS:
        m = Match(g, c, 'pantoja' if c != 'pantoja' else 'luciano', 'versus')
        f = m.p1
        rows = {}
        for key, mv in f.moves.items():
            if mv.get('ult') or not mv.get('hits') or mv.get('air'):
                continue
            nfr = f.spr.info(mv['anim'])['frames']
            lens = []
            for fr in range(nfr):
                f.move = mv; f.mframe = fr
                lens.append(f.frame_len())
            f.move = None
            starts = [sum(lens[:i]) for i in range(nfr)]
            total = sum(lens)
            h0 = min(h['f'][0] for h in mv['hits'])
            h1 = max(min(h['f'][1], nfr - 1) for h in mv['hits'])
            startup = starts[h0] + 1
            active = sum(lens[h0:h1 + 1])
            recovery = total - (starts[h1] + lens[h1])
            first = min(mv['hits'], key=lambda h: h['f'][0])
            remaining = total - starts[h0]            # lo que le queda al atacante desde que pega
            on_block = first['bstun'] - remaining
            rows[key] = dict(arranque=startup, activos=active, recuperacion=recovery, total=total,
                             bloqueo=on_block, daño=first['dmg'])
        out[c] = rows
    return out


def tournament(g, n=2, level=2, seed=1):
    from game.combat import Match
    from game.ai import AIController
    from game.controls import InputState
    random.seed(seed)
    g.settings['rounds_to_win'] = 2
    g.settings['round_time'] = 99
    wins = {c: 0 for c in C.CHARACTERS}
    games = {c: 0 for c in C.CHARACTERS}
    pair = {}
    fighters = list(C.CHARACTERS)
    for a, b in itertools.permutations(fighters, 2):
        for k in range(n):
            g.stage_id = C.STAGE_ORDER[(k + len(a)) % len(C.STAGE_ORDER)]
            ai1, ai2 = AIController(level), AIController(level)
            m = Match(g, a, b, 'cpu', ai1, ai2, level)
            if m.encounter:
                m.encounter.skip()
            ins = {1: InputState(), 2: InputState()}
            for _ in range(60 * 60 * 6):
                for side, ai in ((1, ai1), (2, ai2)):
                    me = m.p1 if side == 1 else m.p2
                    ins[side].set(ai.read(me, me.opponent(), m))
                m.update(ins)
                if m.state == 'match_over':
                    break
            w = m.winner.name if m.winner else None
            games[a] += 1; games[b] += 1
            if w:
                wins[w] += 1
                pair.setdefault((a, b), [0, 0])[0 if w == a else 1] += 1
        sys.stdout.write('.'); sys.stdout.flush()
    print()
    return {c: round(100 * wins[c] / max(1, games[c]), 1) for c in fighters}, pair


def main():
    from main import Game
    g = Game()
    g.audio.play = lambda *a, **k: None
    g.audio.voice = lambda *a, **k: None
    g.audio.announce = lambda *a, **k: None
    g.audio.grunt = lambda *a, **k: None
    what = sys.argv[1] if len(sys.argv) > 1 else 'frames'
    if what == 'frames':
        fd = frame_data(g)
        print(f"{'luchador':9} {'golpe':16} {'arr':>4} {'act':>4} {'rec':>4} {'bloq':>5} {'daño':>5}")
        for c, rows in fd.items():
            for k, r in rows.items():
                flag = ' <- seguro con ventaja' if r['bloqueo'] > 2 and k in ('golpe_fuerte', 'patada_fuerte') else ''
                print(f"{c:9} {k:16} {r['arranque']:4} {r['activos']:4} {r['recuperacion']:4} {r['bloqueo']:+5} "
                      f"{r['daño']:5}{flag}")
        json.dump(fd, open(os.path.join(ROOT, 'documentation', 'frame_data.json'), 'w'), indent=1)
    else:
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 2
        rates, pair = tournament(g, n)
        for c, r in sorted(rates.items(), key=lambda x: -x[1]):
            print(f'{c:9} {r:5.1f}% {"#" * int(r / 2)}')


if __name__ == '__main__':
    main()
