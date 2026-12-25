"""Each process reads an episode of Zork once, however many games it plays."""

import pickle

import pytest

from fortress_engine.entities.loader import EntityLoader


@pytest.fixture(scope="session", autouse=True)
def read_once():
    """Hand every game its own copy of what the loader read the first time."""
    read = EntityLoader.load_episode_data
    known: dict[tuple[str, str], bytes] = {}

    def load_episode_data(self, episode_id, episode):
        key = str(self._world_path), episode_id
        if key not in known:
            known[key] = pickle.dumps(read(self, episode_id, episode))
        return pickle.loads(known[key])

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(EntityLoader, "load_episode_data", load_episode_data)
        yield
