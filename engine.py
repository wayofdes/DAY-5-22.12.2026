from dataclasses import dataclass


@dataclass(frozen=True)
class Choice:
    text: str
    next_scene: str
    req_item: str = ""
    give_item: str = ""
    cost: int = 0
    rest: bool = False


@dataclass(frozen=True)
class Scene:
    text: str
    is_final: bool
    choices: tuple[Choice, ...]


@dataclass(frozen=True)
class PlayerState:
    current_scene_id: str
    inventory: frozenset[str] = frozenset()
    energy: int = 5

    def blocked(self, choice: Choice) -> str:
        if choice.req_item and choice.req_item not in self.inventory:
            return "Нужен предмет: " + choice.req_item
        if self.energy < choice.cost:
            return f"Нужно энергии: {choice.cost}"
        return ""

    def advance(self, choice: Choice):
        reason = self.blocked(choice)
        if reason:
            raise ValueError(reason)
        items = self.inventory
        if choice.give_item:
            items = items | {choice.give_item}
        return PlayerState(
            choice.next_scene, items, 5 if choice.rest else self.energy - choice.cost
        )


@dataclass
class Scenario:
    start: str
    scenes: dict[str, Scene]
    reachable: frozenset[PlayerState]
    version: str


class GameEngine:
    def __init__(self, story: Scenario):
        self._story = story
        self._state = PlayerState(story.start)

    @property
    def state(self):
        return self._state

    @property
    def scene(self):
        return self._story.scenes[self.state.current_scene_id]

    def choose(self, number: int):
        if not 1 <= number <= len(self.scene.choices):
            raise ValueError("Нет такого действия")
        self._state = self.state.advance(self.scene.choices[number - 1])

    def restore(self, state: PlayerState):
        if state not in self._story.reachable:
            raise ValueError("Недопустимое состояние игрока")
        self._state = state
