"""Generate two UTF-8 Caldera variants. All lengths outside the grid are metres."""
from pathlib import Path
import math

HERE = Path(__file__).resolve().parent
DIGITS = '0123456789abcdefghijklmnopqrstuvwxyz'


def draw(name, width, height, deploy, title, posts):
    nx, ny = width * 2, height * 2
    hx, hy = width / 2, height / 2
    def terrain(x,y):
        # Fold the two fronts on top of each other by rotating 180 degrees.
        if x>hx:
            return terrain(width-x,height-y)
        a,b = hx-x, abs(y-hy)
        # The side platforms remain solid around the entire deployment rectangle.
        if (x < .5 or y < .5 or y > height-.5 or (x + min(y,height-y) < 2.5)):
            return '~'
        if a < 5.0 and b < 5.25 and (a/5.0)**2+(b/5.25)**2<1:
            island=(a/2.4)**2+(b/2.15)**2<=1
            return '.' if island or a<1.0 else '~'
        # Elevated stone blocks at the two entrances to the outer ring.
        if (hx-5 <= x < hx-4 and 6<=b<7.5 and y<hy) or (hx-2.5<=x<hx-1.5 and 7.5<=b<8.5 and y>hy):
            return '#'
        if ((a-6.25)**2/2.1**2 + (y-hy+8.5)**2/1.35**2 < 1 or
            (a-2.5)**2/2.6**2 + (y-hy-10.5)**2/1.2**2 < 1):
            return '"'
        return '.'
    def wave(x,y):
        if terrain(x,y)=='~':return '.'
        a,b=abs(x-hx),abs(y-hy)
        # Preserve the two approaches longer than their banks. The island goes last.
        r=math.hypot(a,b)
        if r<2.45: return 'g'
        if a<=1 and b<=5.5:return 'e' if b>3.5 else 'f'
        return DIGITS[max(0,min(13,math.floor(17.3-r)))]
    def grid(fn):
        return [''.join(fn((x+.5)/2,(y+.5)/2) for x in range(nx)) for y in range(ny)]
    players = posts+[(width-x,height-y) for x,y in posts]
    lines = ['// '+title+' · 旋转对称 · 克隆歼灭，双桥通往中心岛。', 'CELL 500',
             'NAME '+name,'MODES 3',
             'SPAWN 3 '+' '.join(f'{x:g} {y:g}' for x,y in players),
             'DEPLOY '+' '.join(map(str,deploy)),f'GRID {nx} {ny}',*grid(terrain),'COLLAPSE',*grid(wave)]
    for layer in (grid(terrain),grid(wave)):
        assert layer==[row[::-1] for row in reversed(layer)]
    (HERE/(name+'.txt')).write_text('\n'.join(lines)+'\n', encoding='utf-8', newline='\n')


if __name__=='__main__':
    draw('rim',30,24,(2,4,8,20),'环火台',
         [(3.5,9),(5,12),(3.5,15),(7.5,8.5),(7.5,15.5)])
    draw('basin',32,32,(2,2.5,10,29.5),'熔岩盆地',
         [(4,12.5),(6,16),(4,19.5),(8.5,11.5),(8.5,20.5)])
