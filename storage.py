import json
from collections import defaultdict, deque
from hashlib import sha256
from pathlib import Path

from engine import Choice, PlayerState, Scenario, Scene


def unique(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"Повторяется поле {key}")
        data[key] = value
    return data


def read_json(path):
    raw = Path(path).read_text(encoding="utf-8-sig")
    try:
        data = json.loads(raw, object_pairs_hook=unique)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Ошибка JSON, строка {exc.lineno}, столбец {exc.colno}"
        ) from exc
    except RecursionError as exc:
        raise ValueError("Слишком много вложенных объектов") from exc
    if not isinstance(data, dict):
        raise ValueError("Ожидался объект JSON")
    return data


def write_json(path, data):
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    temp.replace(path)


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Ожидалась непустая строка")
    return value


class ScenarioLoader:
    @staticmethod
    def load(path):
        return ScenarioLoader.parse(read_json(path))

    @staticmethod
    def parse(data):
        raw = data.get("scenes")
        start = text(data.get("start_scene"))
        if not isinstance(raw, dict) or start not in raw:
            raise ValueError("Не найдена начальная сцена")
        scenes = {}
        for key, row in raw.items():
            text(key)
            if not isinstance(row, dict):
                raise ValueError(f"Ошибка в сцене {key}")
            final = row.get("is_final", False)
            options = row.get("choices", [])
            if (
                type(final) != bool
                or not isinstance(options, list)
                or final == bool(options)
            ):
                raise ValueError(
                    f"{key}: у финала нет действий, у обычной сцены должно быть действие"
                )
            choices = []
            for item in options:
                if not isinstance(item, dict) or set(item) - set(
                    Choice.__annotations__
                ):
                    raise ValueError(f"{key}: неверный формат действия")
                target = text(item.get("next_scene"))
                if target not in raw:
                    raise ValueError(f"{key}: нет сцены {target}")
                text(item.get("text"))
                for field in ("give_item", "req_item"):
                    if field in item and item[field] != "":
                        text(item[field])
                cost = item.get("cost", 0)
                if (
                    type(cost) != int
                    or not 0 <= cost <= 5
                    or type(item.get("rest", False)) != bool
                ):
                    raise ValueError(f"{key}: проверьте энергию и отдых")
                choices.append(Choice(**item))
            scenes[key] = Scene(text(row.get("text")), final, tuple(choices))
        states = ScenarioLoader.check_paths(start, scenes)
        version = sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
        return Scenario(start, scenes, states, version)

    @staticmethod
    def check_paths(start, scenes):
        # Сначала находим реальные переходы с учётом предметов и энергии.
        first = PlayerState(start)
        queue = deque([first])
        seen = {first}
        reverse = defaultdict(set)
        finals = set()
        while queue:
            state = queue.popleft()
            scene = scenes[state.current_scene_id]
            if scene.is_final:
                finals.add(state)
            for option in scene.choices:
                if state.blocked(option):
                    continue
                nxt = state.advance(option)
                reverse[nxt].add(state)
                if nxt not in seen:
                    if len(seen) >= 50000:
                        raise ValueError("Сценарий превышает 50 000 состояний")
                    seen.add(nxt)
                    queue.append(nxt)
        if not finals:
            raise ValueError("Нет доступного финала")
        # Обратный обход выявляет даже замкнутые ветки без выхода.
        queue.extend(finals)
        while queue:
            for prev in reverse[queue.popleft()]:
                if prev not in finals:
                    finals.add(prev)
                    queue.append(prev)
        for state in seen - finals:
            raise ValueError(
                f"Тупик в сцене {state.current_scene_id}, энергия {state.energy}"
            )
        missing = set(scenes) - {s.current_scene_id for s in seen}
        if missing:
            raise ValueError("Недоступные сцены: " + ", ".join(sorted(missing)))
        return frozenset(seen)


class SaveManager:
    @staticmethod
    def save(path, state, version):
        write_json(
            path,
            {
                "version": version,
                "current_scene_id": state.current_scene_id,
                "inventory": sorted(state.inventory),
                "stats": {"energy": state.energy},
            },
        )

    @staticmethod
    def load(path, version):
        data = read_json(path)
        if data.get("version") != version:
            raise ValueError("Сохранение от другого сценария или версии")
        items = data.get("inventory")
        stats = data.get("stats")
        if (
            not isinstance(items, list)
            or not isinstance(stats, dict)
            or type(stats.get("energy")) != int
        ):
            raise ValueError("Сохранение повреждено")
        return PlayerState(
            text(data.get("current_scene_id")),
            frozenset(map(text, items)),
            stats["energy"],
        )
