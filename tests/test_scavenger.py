from scavenger import haunt_title, hunt_for_age, hunt_for_scare_level, normalize_scare_level


def test_hunt_levels_are_age_adjusted():
    assert hunt_for_age(7, "A")[0] == "light"
    assert hunt_for_age(12, "A")[0] == "medium"
    assert hunt_for_age(17, "A")[0] == "high"


def test_hunt_is_deterministic_for_ticket():
    assert hunt_for_age(10, "HH-1") == hunt_for_age(10, "HH-1")


def test_scare_level_hunts_are_object_based():
    items = hunt_for_scare_level("INSANE", "HH-1")
    assert len(items) == 6
    assert {"title", "description"} <= set(items[0])


def test_scare_level_normalization():
    assert normalize_scare_level("no scares") == "NO SCARES"
    assert normalize_scare_level("bonkers") == "Medium"


def test_haunt_title_uses_first_name_and_costume():
    assert haunt_title("Mina Harker", "vampire queen") == "Mina the Vampire Queen"
