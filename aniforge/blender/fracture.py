"""A repeatable stone impact. Mesh coordinates are local to the landing point, in metres."""

import math
import random

import numpy as np


class Fracture:
    """Cracks, displaced paving, airborne chips and two short, tapered pressure arcs."""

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
        count = 19
        edges = []
        for i in range(count):
            angle = (i + rng.uniform(-.27, .27)) * math.tau/count
            radial = np.array([math.cos(angle), math.sin(angle), 0.])
            edges.append((radial, rng.uniform(.92, 1.25), rng.uniform(1.44, 1.92)))
        for (a, inner, outer), (b, near, far) in zip(edges, edges[1:] + edges[:1]):
            corners = np.array([a*inner, a*outer, b*far, b*near])
            corners += .036*(corners.mean(axis=0) - corners)
            # Tilt the inside edge up, exposing a dark side and an irregular lit facet.
            lift = rng.uniform(.12, .38)
            heights = np.array([lift, .014, .021, lift*rng.uniform(.52, 1.28)])
            heights *= .55 if a[1] < -.38 else 1.
            side = np.array([-a[1], a[0], 0.])
            spine = np.array([a*r + side*rng.uniform(-.11, .11)
                              for r in (.09, .51, inner, outer, outer+.24, outer+rng.uniform(.51, 1.28))])
            width = np.array([.048, .025, .04, .026, .014, 0.])
            line = np.stack((spine, spine+width[:, None]*side), axis=1).reshape(-1, 3)
            line[:, 2] = .004
            self.slabs.append((corners, heights, line, rng.uniform(0, .07)))
            piece(8, [(0, 1, 2), (2, 3, 0), (0, 4, 5, 1), (1, 5, 6, 2),
                      (2, 6, 7, 3), (3, 7, 4, 0)], [rng.choice([2, 3]), 3, 1, 0, 1, 0])
            piece(12, [(i, i+2, i+3, i+1) for i in range(0, 10, 2)], [0]*5)

        for _ in range(70):
            a = rng.uniform(0, math.tau)
            radial = np.array([math.cos(a), math.sin(a), 0.])
            size = .017 + .105*rng.random()**3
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
        for corners, heights, line, delay in self.slabs:
            t = max(0., age-delay)
            rise = min(1., 13*t) * (.64 + .36*math.exp(-9*max(0., t-.08)))
            top = corners.copy()
            top[:, 2] = heights*rise
            base = corners.copy()
            base[:, 2] = -.03
            if not rise:
                top[:, 2] = -.01
            points.extend([top, base, line * (min(1., 6*t), min(1., 6*t), 1.)])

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
                rock[:, 2] -= .3
            points.append(rock)

        s = np.linspace(0, 1, 25)
        for j in range(3):
            t = min(1., max(0., age/.46))
            angle = j*math.tau/3 + s*1.86 + t
            r = .18 + 4.6*(1-(1-t)**2)
            z = .11 + t*(.84 + .36*np.sin(angle*2))
            edge = np.stack([r*np.cos(angle), r*np.sin(angle), z], axis=1)
            inner = edge.copy()
            inner[:, 2] += .1*np.sin(s*math.pi)*(1-t)
            points.append(np.stack([edge, inner], axis=1).reshape(-1, 3))
        return np.concatenate(points)
