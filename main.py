from pathlib import Path

from editor import ScenarioEditor, ask
from engine import GameEngine
from storage import SaveManager, ScenarioLoader


class UserInterface:
    def play(self, path):
        story = ScenarioLoader.load(path)
        game = GameEngine(story)
        save = path.with_suffix(".save.json")
        while True:
            scene = game.scene
            state = game.state
            print("\n" + scene.text)
            print(
                f"Энергия {state.energy}/5   Инвентарь:",
                ", ".join(sorted(state.inventory)) or "пусто",
            )
            if scene.is_final:
                print("Конец истории")
            for n, choice in enumerate(scene.choices, 1):
                reason = state.blocked(choice)
                label = f" [{reason}]" if reason else ""
                print(f"{n}. {choice.text} (−{choice.cost}){label}")
            cmd = (
                input("s — сохранить, l — загрузить, 0 — меню, номер — действие\n> ")
                .strip()
                .lower()
            )
            try:
                if cmd == "0":
                    return
                if cmd == "s":
                    SaveManager.save(save, state, story.version)
                    print("Прогресс сохранён")
                elif cmd == "l":
                    game.restore(SaveManager.load(save, story.version))
                elif cmd.isdecimal():
                    game.choose(int(cmd))
                else:
                    print("Введите команду из списка")
            except (ValueError, OSError) as e:
                print("Ошибка:", e)

    def run(self):
        while True:
            cmd = input(
                "\nМАЯК   1 Играть   2 Свой сценарий   3 Редактор   0 Выход\n> "
            ).strip()
            try:
                if cmd == "0":
                    return
                if cmd == "1":
                    self.play(Path(__file__).with_name("lighthouse.json"))
                elif cmd == "2":
                    self.play(Path(ask("Сценарий", "story.json")))
                elif cmd == "3":
                    ScenarioEditor().run()
            except (ValueError, OSError) as e:
                print("Ошибка:", e)


if __name__ == "__main__":
    try:
        UserInterface().run()
    except (EOFError, KeyboardInterrupt):
        print()
