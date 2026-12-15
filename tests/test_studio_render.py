import unittest

from studio import render


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.shot = {
            "scene": "gate",
            "phrases": ["Same request.", "Different role."],
            "at": [0, 1],
        }
        self.plan = {"episode": "series-preview", "shots": [self.shot]}

    def test_captions_are_voice_script(self):
        render.validate(self.plan)
        self.assertEqual(render.speech(self.shot), "Same request. Different role.")
        for scene in render.SCENES:
            frame = render.frame(
                dict(self.shot, scene=scene), 0, 0.8, 1, "Different role."
            )
            self.assertEqual(frame.size, (720, 1280))

    def test_bad_cues_or_paths_fail_before_voice(self):
        for times in ([1, 2], [0], [0, -1], [0, float("nan")]):
            with self.assertRaises(ValueError):
                render.validate(dict(self.plan, shots=[dict(self.shot, at=times)]))
        with self.assertRaises(ValueError):
            render.validate(dict(self.plan, episode="series-../../other"))
