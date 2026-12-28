"""A repeatable stone impact. Mesh coordinates are local to the landing point, in metres."""

import math
import random

import numpy as np


def _cells(rng):
    """Clip each stone to the bisectors of its neighbours on a jittered grid."""
    sites = {(i, j): np.array((i+rng.uniform(-.43, .43), j+rng.uniform(-.43, .43)))
             for i in range(-6, 7) for j in range(-6, 7)}
    for (i, j), point in sites.items():
        if max(abs(i), abs(j)) > 4:
            continue
        centre = point * (.49, .42)
        radius = np.linalg.norm(centre)
        if radius > rng.uniform(1.47, 2.02) or np.linalg.norm(centre/(1.05, .59)) < 1:
            continue
        polygon = point + np.array([[-2, -2], [2, -2], [2, 2], [-2, 2]])
        for x in range(i-2, i+3):
            for y in range(j-2, j+3):
                other = sites[x, y]
                distance = (polygon - (other+point)*.5) @ (other-point)
                if distance.max() <= 0:
                    continue
                clipped = []
                for k, end in enumerate(polygon):
                    a, b = distance[k-1], distance[k]
                    if (a <= 0) != (b <= 0):
                        clipped.append(end + (polygon[k-1]-end)*(b/(b-a)))
                    if b <= 0:
                        clipped.append(end)
                polygon = np.array(clipped)
        yield np.column_stack((polygon*(.49, .42), np.zeros(len(polygon))))


class Fracture:
    """Cracks, displaced paving, airborne chips and three tapered pressure arcs."""

    def __init__(self, seed):
        rng = random.Random(seed)
        self.faces, self.shades = [], []
        self.slabs, self.chips = [], []
        self.count = 0

        def piece(count, faces, shades):
            self.faces.extend(tuple(self.count + index for index in face) for face in faces)
            self.shades.extend(shades)
            self.count += count

        # Broken edges follow a shared irregular perimeter. Keep the centre clear for the actor.
        for corners in _cells(rng):
            centre = corners.mean(axis=0)
            corners += rng.uniform(.03, .14)*(centre - corners)
            # Tilt the inside edge up, exposing a dark side and an irregular lit facet.
            direction = centre + np.array([rng.uniform(-.9,.9), rng.uniform(-.8,.8), 0])
            slope = corners @ direction
            lift = (.055 + .53*rng.random()**1.5) * (.48 if centre[1] < -.28 else 1.)
            heights = .018 + lift*(slope.max()-slope)/max(.001, np.ptp(slope))
            self.slabs.append((corners, heights, .052*np.linalg.norm(centre)+rng.uniform(-.02, .02)))
            n = len(corners)
            roof = [(i, (i+1)%n, 2*n) for i in range(n)]
            walls = [(i, i+n, (i+1)%n+n, (i+1)%n) for i in range(n)]
            tone = rng.choice((1, 2, 2, 3))
            piece(2*n+1, roof+walls, [tone]*(n-1)+[3 if tone<3 else 2]+[rng.choice((0, 1)) for _ in walls])

        self.cracks = []
        for i in range(13):
            angle = (i + rng.uniform(-.43, .43))*math.tau/13
            a = np.array([math.cos(angle), math.sin(angle), 0.])
            side = np.array([-a[1], a[0], 0.])
            # Several paving stones shear at their edge without cracking all
            # the way to the epicentre. Fork the long fissures at a stress point.
            inner, outer = rng.uniform(.76, 1.26), rng.uniform(1.51, 2.)
            start = rng.choice((.07, .10, .38, .65))
            spine = np.array([a*r + side*rng.uniform(-.21, .21)
                              for r in (start, (inner+start)*.5, inner, outer, outer+.24, outer+rng.uniform(.51, 1.28))])
            width = np.array([.033, .024, .027, .015, .007, 0.])*rng.uniform(.53, 1.25)
            fork = np.array([spine[1], spine[1]+side*.14+a*.16, spine[2]+side*.1, spine[2]+side*.55+a*.21])
            line = np.concatenate([np.stack((path, path+thick[:,None]*side), axis=1).reshape(-1, 3)
                                   for path, thick in ((spine, width), (fork, width[2:]*.66))])
            line[:, 2] = .004
            self.cracks.append(line)
            piece(20, [(i, i+2, i+3, i+1) for i in (0, 2, 4, 6, 8, 12, 14, 16)], [0]*8)

        for _ in range(108):
            a = rng.uniform(0, math.tau)
            radial = np.array([math.cos(a), math.sin(a), 0.])
            size = .011 + .17*rng.random()**4
            chip = size*np.array([[-1, -.7, -.52], [.72, -.64, -.56], [1, .55, -.29],
                                  [-.76, .78, -.55], [-.44, -.6, .94], [.73, .52, .31]])
            self.chips.append((chip, radial, rng.uniform(1., 1.35), rng.uniform(.7, 3.5),
                               rng.uniform(1.5, 5.7), rng.uniform(-14, 14), rng.uniform(0., .1)))
            piece(6, [(0, 3, 2, 1), (0, 1, 4), (1, 2, 5), (1, 5, 4),
                      (2, 3, 5), (3, 0, 4), (3, 4, 5)], [0, 1, 2, 3, 1, 0, 2])
        for _ in range(3):
            piece(50, [(i, i+2, i+3, i+1) for i in range(0, 48, 2)], [4]*24)

    def points(self, age):
        """Sample from absolute time so a resumed render and a reverse angle agree."""
        points = []
        for corners, heights, delay in self.slabs:
            t = max(0., age-delay)
            rise = min(1., 13*t) * (.64 + .36*math.exp(-9*max(0., t-.08)))
            top = corners.copy()
            top[:, 2] = heights*rise
            base = corners.copy()
            base[:, 2] = -.03
            if not rise:
                top[:, 2] = -.01
            facet = top.mean(axis=0, keepdims=True)
            facet[0, 2] += heights.max()*rise*.14
            points.extend([top, base, facet])
        spread = min(1., max(0., 7*age))
        points.extend(line*(spread, spread, 1.) for line in self.cracks)

        for chip, radial, radius, speed, launch, spin, delay in self.chips:
            # Two inelastic rebounds on the ground plane. Integrate horizontal travel
            # separately as friction removes speed at each contact, then slide to rest.
            left, travel, rotation, height = max(0., age-delay), 0., 0., 0.
            for _ in range(3):
                duration = 2*launch/9.81
                t = min(left, duration)
                travel += speed*t
                rotation += spin*t
                height = t*(launch-4.905*t)
                left -= t
                if not left:
                    break
                launch, speed, spin = launch*.28, speed*.56, spin*-.43
            slide = min(left, speed/6.)
            travel += slide*(speed-3.*slide)
            x, y = math.cos(rotation), math.sin(rotation)
            rock = chip @ np.array([[x, 0, y], [0, 1, 0], [-y, 0, x]])
            rock += radial*(radius + travel)
            rock[:, 2] += height - rock[:, 2].min()
            if age < delay:
                rock[:, 2] -= .5
            points.append(rock)

        s = np.linspace(0, 1, 25)
        for j in range(3):
            t = min(1., max(0., age/.46))
            angle = j*math.tau/3 + s*(1.32 + .15*j) + t*.52
            r = .18 + (4.1+.26*j)*(1-(1-t)**2) * (1 + .06*np.sin(angle*4))
            z = .065 + t*(.46 + .22*np.sin(angle*2)) + .08*s*s
            edge = np.stack([r*np.cos(angle), r*np.sin(angle), z], axis=1)
            inner = edge.copy()
            inner[:, 2] += .065*np.sin(s*math.pi)**2*(1-t)*(.81+.19*np.cos(angle*14))
            points.append(np.stack([edge, inner], axis=1).reshape(-1, 3))
        return np.concatenate(points)
