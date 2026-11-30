"""Penrose P3 (2D) quasicrystal generator and circular patch sampler.
"""
from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

from ..models import PatchQuery, Rhombus, RobinsonTriangle, SpatialQuery, Vertex

PHI = (1.0 + 5.0**0.5) / 2.0


def _lerp(v1: Vertex, v2: Vertex, t: float) -> Vertex:
    """Linear interpolation between two vertices."""
    return Vertex(v1.x + t * (v2.x - v1.x), v1.y + t * (v2.y - v1.y))


class PenroseP3Generator:
    """Penrose P3 (rhombus) tiling generator using Robinson triangle deflation."""

    def __init__(self, seed: int = 0x1337C0DE, side_length: float = 1.0):
        self.seed = seed
        self.side_length = side_length
        self._rhombuses: Optional[List[Rhombus]] = None

    def _deflate_triangles(
        self, triangles: Sequence[Tuple[RobinsonTriangle, int]]
    ) -> List[Tuple[RobinsonTriangle, int]]:
        """Apply one step of exact Robinson triangle deflation (factor 1/phi).

        Each triangle is represented by (RobinsonTriangle, chirality: +/-1).
        """
        next_gen: List[Tuple[RobinsonTriangle, int]] = []

        for tri, ch in triangles:
            kind, v0, v1, v2 = tri.kind, tri.v0, tri.v1, tri.v2
            if kind == "A":
                # Acute Robinson triangle: bisect at V2 (ch=+1) or V1 (ch=-1)
                if ch == 1:
                    p = _lerp(v1, v0, 1.0 / (PHI * PHI))
                    # A' (acute)
                    t_a = RobinsonTriangle(kind="A", v0=v2, v1=p, v2=v1)
                    # B' (obtuse)
                    t_b = RobinsonTriangle(kind="B", v0=p, v1=v2, v2=v0)
                    next_gen.append((t_a, -1))
                    next_gen.append((t_b, 1))
                else:
                    p = _lerp(v2, v0, 1.0 / (PHI * PHI))
                    t_a = RobinsonTriangle(kind="A", v0=v1, v1=v2, v2=p)
                    t_b = RobinsonTriangle(kind="B", v0=p, v1=v0, v2=v1)
                    next_gen.append((t_a, 1))
                    next_gen.append((t_b, -1))
            else:
                # Obtuse Robinson triangle B
                if ch == 1:
                    q = _lerp(v1, v0, 1.0 / PHI)
                    r = _lerp(v1, v2, 1.0 / PHI)
                    t_a = RobinsonTriangle(kind="A", v0=r, v1=q, v2=v0)
                    t_b1 = RobinsonTriangle(kind="B", v0=q, v1=v1, v2=r)
                    t_b2 = RobinsonTriangle(kind="B", v0=r, v1=v0, v2=v2)
                    next_gen.append((t_a, 1))
                    next_gen.append((t_b1, -1))
                    next_gen.append((t_b2, 1))
                else:
                    q = _lerp(v2, v0, 1.0 / PHI)
                    r = _lerp(v2, v1, 1.0 / PHI)
                    t_a = RobinsonTriangle(kind="A", v0=r, v1=v0, v2=q)
                    t_b1 = RobinsonTriangle(kind="B", v0=q, v1=r, v2=v2)
                    t_b2 = RobinsonTriangle(kind="B", v0=r, v1=v1, v2=v0)
                    next_gen.append((t_a, -1))
                    next_gen.append((t_b1, 1))
                    next_gen.append((t_b2, -1))

        return next_gen

    def generate_tiling(self, generations: int = 7) -> List[Rhombus]:
        """Generate Penrose P3 rhombuses by deflating a 10-triangle decagonal rosette."""
        # Initial rosette of 10 acute triangles around the origin
        triangles: List[Tuple[RobinsonTriangle, int]] = []
        origin = Vertex(0.0, 0.0)
        s = self.side_length

        for k in range(10):
            theta1 = k * math.pi / 5.0
            theta2 = (k + 1) * math.pi / 5.0
            v1 = Vertex(s * math.cos(theta1), s * math.sin(theta1))
            v2 = Vertex(s * math.cos(theta2), s * math.sin(theta2))
            if k % 2 == 0:
                t = RobinsonTriangle(kind="A", v0=origin, v1=v1, v2=v2)
                triangles.append((t, 1))
            else:
                t = RobinsonTriangle(kind="A", v0=origin, v1=v2, v2=v1)
                triangles.append((t, -1))

        # Deflate for the specified generations
        for _ in range(generations):
            triangles = self._deflate_triangles(triangles)

        # Pair Robinson triangles into rhombuses across their shared base edge (v1, v2)
        edges_a: Dict[Tuple[Vertex, Vertex], List[RobinsonTriangle]] = defaultdict(list)
        edges_b: Dict[Tuple[Vertex, Vertex], List[RobinsonTriangle]] = defaultdict(list)

        for tri, _ in triangles:
            # Sort vertices by rounded coordinate tuple for canonical edge key
            edge_key = (
                (tri.v1, tri.v2)
                if tri.v1.rounded_coords() <= tri.v2.rounded_coords()
                else (tri.v2, tri.v1)
            )
            if tri.kind == "A":
                edges_a[edge_key].append(tri)
            else:
                edges_b[edge_key].append(tri)

        rhombuses: List[Rhombus] = []

        # Form THIN rhombuses from paired A triangles
        for edge_key, pair in edges_a.items():
            if len(pair) == 2:
                t1, t2 = pair[0], pair[1]
                v_common1, v_common2 = edge_key[0], edge_key[1]
                verts = (t1.v0, v_common1, t2.v0, v_common2)
                center = Vertex(
                    sum(v.x for v in verts) / 4.0,
                    sum(v.y for v in verts) / 4.0,
                )
                rhombuses.append(
                    Rhombus(
                        rhombus_type="THIN",
                        vertices=verts,
                        center=center,
                        triangles=(t1, t2),
                    )
                )

        # Form THICK rhombuses from paired B triangles
        for edge_key, pair in edges_b.items():
            if len(pair) == 2:
                t1, t2 = pair[0], pair[1]
                v_common1, v_common2 = edge_key[0], edge_key[1]
                verts = (t1.v0, v_common1, t2.v0, v_common2)
                center = Vertex(
                    sum(v.x for v in verts) / 4.0,
                    sum(v.y for v in verts) / 4.0,
                )
                rhombuses.append(
                    Rhombus(
                        rhombus_type="THICK",
                        vertices=verts,
                        center=center,
                        triangles=(t1, t2),
                    )
                )

        self._rhombuses = rhombuses
        return rhombuses

    @property
    def rhombuses(self) -> List[Rhombus]:
        if self._rhombuses is None:
            self.generate_tiling(generations=7)
        return self._rhombuses

    def sample_patches(
        self,
        count: int = 500,
        radius: float = 3.0 * (PHI**2),
        noise_max: float = 0.15,
    ) -> List[SpatialQuery]:
        """Sample deterministic circular patches with bounded coordinate perturbations."""
        rhombuses = self.rhombuses
        if not rhombuses:
            raise RuntimeError("No rhombuses generated.")

        rng = random.Random(self.seed)
        candidate_centers = [r.center for r in rhombuses]

        queries: List[SpatialQuery] = []
        sampled_indices = rng.sample(range(len(candidate_centers)), min(count, len(candidate_centers)))

        for i, idx in enumerate(sampled_indices):
            center = candidate_centers[idx]
            # Gather all rhombuses within the circular radius
            patch_rhombuses = [
                r for r in rhombuses if center.distance_to(r.center) <= radius
            ]
            if not patch_rhombuses:
                patch_rhombuses = [rhombuses[idx]]

            # Target rhombus is the one closest to center
            patch_rhombuses.sort(key=lambda r: center.distance_to(r.center))
            target_rhombus = patch_rhombuses[0]

            # Generate noisy rhombuses
            noisy_list: List[Rhombus] = []
            for r in patch_rhombuses:
                noisy_verts: List[Vertex] = []
                for v in r.vertices:
                    angle = rng.uniform(0.0, 2.0 * math.pi)
                    dist = rng.uniform(0.0, noise_max * self.side_length)
                    noisy_verts.append(
                        Vertex(v.x + dist * math.cos(angle), v.y + dist * math.sin(angle))
                    )
                noisy_center = Vertex(
                    sum(v.x for v in noisy_verts) / 4.0,
                    sum(v.y for v in noisy_verts) / 4.0,
                )
                noisy_list.append(
                    Rhombus(
                        rhombus_type=r.rhombus_type,
                        vertices=tuple(noisy_verts),
                        center=noisy_center,
                        triangles=r.triangles,
                    )
                )

            target_type = target_rhombus.rhombus_type
            pq = PatchQuery(
                patch_id=i,
                center=center,
                radius=radius,
                rhombuses=tuple(patch_rhombuses),
                noisy_rhombuses=tuple(noisy_list),
                target_rhombus_type=target_type,
                ground_truth_p=(target_type == "THICK"),
            )

            sq = SpatialQuery(
                query_id=f"penrose_2d_{i:04d}",
                dimension=2,
                raw_data=pq,
                ground_truth_p=pq.ground_truth_p,
            )
            queries.append(sq)

        return queries
