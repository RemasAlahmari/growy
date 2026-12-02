
# Points needed to reach each level. Every user starts at Level 1.
# Level 1 = 0-499, Level 2 = 500-1499, Level 3 = 1500-2999, Level 4 = 3000+ (max)
# The Flutter app uses the same numbers for its progress bar
# (_levelFloors in home_screen.dart). The avatar stage is the same as the level.
LEVEL_THRESHOLDS = [500, 1500, 3000]  # points to reach Level 2, 3 and 4
MIN_LEVEL = 1
MAX_LEVEL = MIN_LEVEL + len(LEVEL_THRESHOLDS)  # 4


LEVEL_THRESHOLDS = [500, 1500, 3000]
MAX_LEVEL = len(LEVEL_THRESHOLDS) + 1


def calculate_level(total_points: int) -> int:
    # New users start at Level 1.
    level = 1
    for threshold in LEVEL_THRESHOLDS:
        if total_points >= threshold:
            level += 1
    return level


def level_floor(level: int) -> int:
    # Points at which each level starts.
    level = max(1, min(level, MAX_LEVEL))
    return 0 if level == 1 else LEVEL_THRESHOLDS[level - 2]


def xp_progress(total_points: int) -> tuple[int, int | None]:
    # Points earned inside the current level and points needed for the next.
    level = calculate_level(total_points)
    into_level = total_points - level_floor(level)

    if level >= MAX_LEVEL:
        return into_level, None

    return into_level, LEVEL_THRESHOLDS[level - 1] - level_floor(level)
