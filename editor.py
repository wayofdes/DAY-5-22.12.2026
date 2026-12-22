from pathlib import Path

from storage import ScenarioLoader, read_json, write_json


def ask(label, default=""):
    while True:
        answer = (
            input(label + (f" [{default}]" if default else "") + ": ").strip()
            or default
        )
        if answer:
            return answer
        print("Заполните поле.")


def yes(label):
    return input(label + " (д/н): ").strip().lower() in ("д", "да", "y")


class ScenarioEditor:
    def __init__(self):
        self.data = {"start_scene": "", "scenes": {}}

    def edit_scene(self):
        key = ask("ID сцены")
        scenes = self.data["scenes"]
        old = scenes.get(key, {})
        description = ask("Описание", old.get("text", ""))
        if old and not yes("Заменить тип сцены и варианты переходов?"):
            old["text"] = description
            return
        final = yes("Это финал?")
        options = []
        while not final:
            title = input("Действие (Enter завершает список): ").strip()
            if not title:
                break
            target = ask("ID следующей сцены")
            req = input("Нужный предмет (Enter — нет): ").strip()
            give = input("Выдать предмет (Enter — нет): ").strip()
            while True:
                cost = ask("Расход энергии 0–5", "0")
                if cost in list("012345"):
                    break
            options.append(
                {
                    "text": title,
                    "next_scene": target,
                    "req_item": req,
                    "give_item": give,
                    "cost": int(cost),
                    "rest": yes("Восстановить энергию?"),
                }
            )
        scenes[key] = {"text": description, "is_final": final, "choices": options}
        if not self.data["start_scene"]:
            self.data["start_scene"] = key

    def run(self):
        while True:
            print("\nРедактор. Старт:", self.data["start_scene"] or "—")
            for key, row in self.data["scenes"].items():
                print(
                    key,
                    "→",
                    ", ".join(x["next_scene"] for x in row.get("choices", []))
                    or "финал",
                )
            cmd = input(
                "1 Сцена   2 Старт   3 Удалить   4 Открыть   5 Экспорт   0 Выход\n> "
            ).strip()
            try:
                if cmd == "0":
                    return
                if cmd == "1":
                    self.edit_scene()
                elif cmd == "2":
                    self.data["start_scene"] = ask("ID старта")
                elif cmd == "3":
                    self.data["scenes"].pop(ask("ID для удаления"), None)
                elif cmd == "4":
                    data = read_json(ask("Файл", "lighthouse.json"))
                    ScenarioLoader.parse(data)
                    self.data = data
                elif cmd == "5":
                    ScenarioLoader.parse(self.data)
                    path = Path(ask("Сохранить в", "story.json"))
                    if path.suffix.lower() != ".json":
                        raise ValueError("Укажите файл .json")
                    if not path.exists() or yes("Заменить существующий файл?"):
                        write_json(path, self.data)
                        print("Сценарий сохранён:", path)
            except (ValueError, OSError) as e:
                print("Ошибка:", e)
