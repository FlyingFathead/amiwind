"""BMODEL-EDGES-OUT-SEYDA-72: a brush model that runs out of clip edges is named once, not printed every clip.

id's R_RecursiveClipBPoly printed "Out of edges for bmodel" at every clip that overflowed MAX_BMODEL_EDGES, every
frame, which filled the console near Seyda Neen and in the wilderness on v0.0.73-dev11. Both overflow points now go
through R_BmodelEdgesOut, which counts every one and prints one line per model, the first time, with its name (the
same way R_BmodelFaceSkipped names a face it leaves out). The faces are still cut where the table runs out: that is
the open entry. REGRESSION: BMODEL-EDGES-OUT-SEYDA-72 (fails on the per-clip print of id's code).
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "engine" / "aga" / "src" / "r_bsp.c"


class BmodelEdgesOutTests(unittest.TestCase):
    def setUp(self):
        self.text = SRC.read_text(encoding="latin-1")

    def test_no_per_clip_print_left(self):
        self.assertNotIn('Con_Printf ("Out of edges for bmodel\\n")', self.text)

    def test_both_overflow_points_go_through_the_helper(self):
        body = self.text.split("void R_RecursiveClipBPoly (bedge_t *pedges", 1)[1]
        body = body.split("\n}\n", 1)[0]
        self.assertEqual(len(re.findall(r"R_BmodelEdgesOut \(\);", body)), 2)
        self.assertIn("MAX_BMODEL_EDGES - 1", body)
        self.assertIn("MAX_BMODEL_EDGES - 2", body)

    def test_helper_counts_every_clip_and_names_each_model_once(self):
        helper = self.text.split("static void R_BmodelEdgesOut (void)", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("r_bmodel_edgeouts++;", helper)
        self.assertIn("r_bmodel_edgenamed[i] == m", helper)
        self.assertIn("return;", helper)
        self.assertEqual(helper.count("Con_Printf"), 1)
        self.assertIn("m->name", helper)


if __name__ == "__main__":
    unittest.main()
