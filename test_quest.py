import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from editor import ScenarioEditor
from engine import GameEngine, PlayerState
from main import UserInterface
from storage import SaveManager, ScenarioLoader, read_json


class QuestTests(unittest.TestCase):
    def setUp(self):
        self.data = read_json(Path(__file__).with_name("lighthouse.json"))
        self.story = ScenarioLoader.parse(self.data)
        self.game = GameEngine(self.story)
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "test.json"

    def test_endings(self):
        for route, end in [([1, 1, 2, 1], "light"), ([1, 2, 3], "signal")]:
            game = GameEngine(self.story)
            for n in route:
                game.choose(n)
            self.assertEqual(game.state.current_scene_id, end)
            self.assertTrue(game.scene.is_final)

    def test_conditions(self):
        with self.assertRaises(ValueError):
            self.game.choose(2)
        for n in [1, 2, 2]:
            self.game.choose(n)
        with self.assertRaises(ValueError):
            self.game.choose(1)
        for n in [2, 4, 2, 1]:
            self.game.choose(n)
        self.assertTrue(self.game.scene.is_final)

    def test_save(self):
        self.game.choose(1)
        previous = self.game.state
        SaveManager.save(self.file, previous, self.story.version)
        self.game.choose(2)
        self.game.restore(SaveManager.load(self.file, self.story.version))
        self.assertEqual(previous, self.game.state)
        with self.assertRaises(ValueError):
            SaveManager.load(self.file, "other")
        with self.assertRaises(ValueError):
            self.game.restore(PlayerState("hut"))

    def test_json(self):
        for raw in ["{", '{"a":1,"a":2}', "[]"]:
            self.file.write_text(raw)
            with self.assertRaises(ValueError):
                ScenarioLoader.load(self.file)

    def test_missing_link(self):
        del self.data["scenes"]["hut"]
        with self.assertRaises(ValueError):
            ScenarioLoader.parse(self.data)

    def test_loop(self):
        self.data["scenes"]["tower"]["choices"] = [
            {"text": "назад", "next_scene": "tower"}
        ]
        with self.assertRaisesRegex(ValueError, "Тупик"):
            ScenarioLoader.parse(self.data)

    def test_no_finish(self):
        for i in [1, 2]:
            self.data["scenes"]["pier"]["choices"][i]["req_item"] = "карта"
        with self.assertRaisesRegex(ValueError, "финала"):
            ScenarioLoader.parse(self.data)

    def test_editor(self):
        commands = []
        for key, target in [("a", "b"), ("b", "c")]:
            commands.extend(
                ["1", key, "Комната", "н", "Вперёд", target, "", "", "", "н", ""]
            )
        commands.extend(["1", "c", "Выход", "д", "5", str(self.file), "0"])
        with patch("builtins.input", side_effect=commands), redirect_stdout(StringIO()):
            ScenarioEditor().run()
        story = ScenarioLoader.load(self.file)
        self.assertEqual(len(story.scenes), 3)
        with (
            patch("builtins.input", side_effect=["1", "1", "0"]),
            redirect_stdout(StringIO()) as out,
        ):
            UserInterface().play(self.file)
        self.assertIn("Конец истории", out.getvalue())
