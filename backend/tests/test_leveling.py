from leveling import calculate_level, xp_progress

# Level 1 = 0-499, Level 2 = 500-1499, Level 3 = 1500-2999, Level 4 = 3000+ (max)


def test_new_user_starts_at_level_1():
    assert calculate_level(0) == 1


def test_just_below_first_threshold_is_still_level_1():
    assert calculate_level(499) == 1


def test_each_threshold_reaches_the_next_level():
    assert calculate_level(500) == 2
    assert calculate_level(1500) == 3
    assert calculate_level(3000) == 4


def test_one_point_below_each_threshold_stays_on_previous_level():
    assert calculate_level(1499) == 2
    assert calculate_level(2999) == 3


def test_level_stays_at_4_after_max():
    assert calculate_level(10000) == 4


def test_xp_progress_inside_each_level():
    assert xp_progress(0) == (0, 500)
    assert xp_progress(499) == (499, 500)
    assert xp_progress(500) == (0, 1000)
    assert xp_progress(1499) == (999, 1000)
    assert xp_progress(1500) == (0, 1500)


def test_xp_progress_at_max_level_has_no_next_level():
    assert xp_progress(3000) == (0, None)
    assert xp_progress(5000) == (2000, None)
