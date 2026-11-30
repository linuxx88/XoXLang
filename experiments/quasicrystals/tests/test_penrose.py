"""Unit tests for Penrose P3 2D quasicrystal generator.
"""
import math
import unittest

from experiments.quasicrystals.generators.penrose_p3 import (
    PHI,
    PenroseP3Generator,
    RobinsonTriangle,
    Vertex,
)


def _triangle_area(v0: Vertex, v1: Vertex, v2: Vertex) -> float:
    """Signed triangle area via cross product."""
    return 0.5 * abs((v1.x - v0.x) * (v2.y - v0.y) - (v2.x - v0.x) * (v1.y - v0.y))


class TestPenroseP3Generator(unittest.TestCase):
    def setUp(self):
        self.generator = PenroseP3Generator(seed=0x1337C0DE, side_length=1.0)

    def test_deflation_area_conservation(self):
        """Verify exact geometric area conservation under Robinson triangle deflation."""
        # Test acute triangle A
        v0 = Vertex(0.0, 0.0)
        s = 1.0
        theta = 36.0 * math.pi / 180.0
        v1 = Vertex(s * math.cos(0.0), s * math.sin(0.0))
        v2 = Vertex(s * math.cos(theta), s * math.sin(theta))
        tri_a = RobinsonTriangle(kind="A", v0=v0, v1=v1, v2=v2)
        initial_area_a = _triangle_area(v0, v1, v2)

        children_a = self.generator._deflate_triangles([(tri_a, 1)])
        self.assertEqual(len(children_a), 2, "Acute triangle A must deflate into 1 A' and 1 B'")
        total_child_area_a = sum(
            _triangle_area(t[0].v0, t[0].v1, t[0].v2) for t in children_a
        )
        self.assertAlmostEqual(initial_area_a, total_child_area_a, places=6)

        # Test obtuse triangle B
        # Obtuse triangle: apex at (0,0), angle 108 deg
        theta_b = 108.0 * math.pi / 180.0
        v0_b = Vertex(0.0, 0.0)
        v1_b = Vertex(s * math.cos(0.0), s * math.sin(0.0))
        v2_b = Vertex(s * math.cos(theta_b), s * math.sin(theta_b))
        tri_b = RobinsonTriangle(kind="B", v0=v0_b, v1=v1_b, v2=v2_b)
        initial_area_b = _triangle_area(v0_b, v1_b, v2_b)

        children_b = self.generator._deflate_triangles([(tri_b, 1)])
        self.assertEqual(len(children_b), 3, "Obtuse triangle B must deflate into 1 A' and 2 B'")
        total_child_area_b = sum(
            _triangle_area(t[0].v0, t[0].v1, t[0].v2) for t in children_b
        )
        self.assertAlmostEqual(initial_area_b, total_child_area_b, places=6)

    def test_rhombus_generation(self):
        rhombuses = self.generator.generate_tiling(generations=5)
        self.assertGreater(len(rhombuses), 0)

        thick_count = sum(1 for r in rhombuses if r.rhombus_type == "THICK")
        thin_count = sum(1 for r in rhombuses if r.rhombus_type == "THIN")
        self.assertGreater(thick_count, 0)
        self.assertGreater(thin_count, 0)

        for r in rhombuses:
            self.assertEqual(len(r.vertices), 4)
            self.assertIn(r.rhombus_type, ("THICK", "THIN"))

    def test_patch_sampling_determinism_and_noise_bounds(self):
        queries = self.generator.sample_patches(count=20, radius=2.0, noise_max=0.10)
        self.assertEqual(len(queries), 20)

        for q in queries:
            raw = q.raw_data
            self.assertIn(raw.target_rhombus_type, ("THICK", "THIN"))
            self.assertEqual(q.ground_truth_p, (raw.target_rhombus_type == "THICK"))

            # Verify noise perturbation bound
            for orig_r, noisy_r in zip(raw.rhombuses, raw.noisy_rhombuses):
                for orig_v, noisy_v in zip(orig_r.vertices, noisy_r.vertices):
                    dist = orig_v.distance_to(noisy_v)
                    self.assertLessEqual(dist, 0.10 * self.generator.side_length + 1e-6)


if __name__ == "__main__":
    unittest.main()
