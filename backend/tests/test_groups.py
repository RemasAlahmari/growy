"""Groups: create, discover, join, join by code, dismiss/undo, leave, leaderboard, goals.

Run from the backend folder:  python -m pytest tests/test_groups.py -v
"""
from datetime import datetime, timedelta, timezone

from sqlmodel import select

import main
from auth import verify_token
from conftest import TEST_UID, get_user, habit_id, upload
from models import HabitLog, Group, GroupMember
from seed_groups import GROUPS, ensure_groups


def seed(db):
    ensure_groups(db)
    return {r.name: r.id for r in db.exec(select(Group)).all()}


def as_other():
    main.app.dependency_overrides[verify_token] = lambda: {"uid": "other-uid", "email": "o@example.com"}


def as_tester():
    main.app.dependency_overrides[verify_token] = lambda: {"uid": TEST_UID, "email": "t@example.com"}


GROUP_KEYS = {"id", "group_name", "description", "category", "icon_key", "group_code",
              "member_count", "is_joined", "user_rank", "user_points", "goal"}


def test_seed_adds_default_groups_once(db):
    ensure_groups(db)
    report = ensure_groups(db)
    assert all(line.startswith("Unchanged") for line in report)
    assert len(db.exec(select(Group)).all()) == len(GROUPS)


def test_discover_lists_all_groups_for_new_user(client, db):
    seed(db)
    groups = client.get("/groups/discover").json()
    assert len(groups) == len(GROUPS)
    g = groups[0]
    assert GROUP_KEYS <= g.keys()
    assert g["is_joined"] is False
    assert g["group_code"] is None  # invite codes are only shown to members
    assert client.get("/groups/mine").json() == []


def test_join_moves_group_to_mine(client, db):
    ids = seed(db)
    r = client.post(f"/groups/{ids['Study Together']}/join")
    assert r.status_code == 200, r.text
    g = r.json()
    assert g["is_joined"] is True
    assert g["group_code"] == "STUDY24"
    assert g["member_count"] == 1
    assert g["user_rank"] == 1 and g["user_points"] == 0
    assert [x["group_name"] for x in client.get("/groups/mine").json()] == ["Study Together"]
    assert all(x["group_name"] != "Study Together" for x in client.get("/groups/discover").json())


def test_join_twice_is_safe(client, db):
    ids = seed(db)
    client.post(f"/groups/{ids['Study Together']}/join")
    r = client.post(f"/groups/{ids['Study Together']}/join")
    assert r.status_code == 200
    assert r.json()["member_count"] == 1


def test_join_by_code_is_case_insensitive(client, db):
    seed(db)
    r = client.post("/groups/join", json={"group_code": "  read20 "})
    assert r.status_code == 200, r.text
    assert r.json()["group_name"] == "Book Club Readers"


def test_join_by_unknown_code_is_404(client, db):
    seed(db)
    r = client.post("/groups/join", json={"group_code": "NOPE99"})
    assert r.status_code == 404
    assert client.post("/groups/join", json={"group_code": "   "}).status_code == 422


def test_join_unknown_group_is_404(client, db):
    seed(db)
    assert client.post("/groups/9999/join").status_code == 404


def test_dismiss_and_undo(client, db):
    ids = seed(db)
    gid = ids["Morning Runners"]
    assert client.post(f"/groups/{gid}/dismiss").status_code == 200
    assert all(g["id"] != gid for g in client.get("/groups/discover").json())
    assert client.post(f"/groups/{gid}/dismiss").status_code == 200  # twice is fine
    assert client.delete(f"/groups/{gid}/dismiss").status_code == 200
    assert any(g["id"] == gid for g in client.get("/groups/discover").json())


def test_joining_a_dismissed_group_by_code_works(client, db):
    ids = seed(db)
    client.post(f"/groups/{ids['Morning Runners']}/dismiss")
    r = client.post("/groups/join", json={"group_code": "GROWY1"})
    assert r.json()["is_joined"] is True


def test_leave_group(client, db):
    ids = seed(db)
    gid = ids["Hydration Heroes"]
    client.post(f"/groups/{gid}/join")
    assert client.delete(f"/groups/{gid}/membership").status_code == 200
    assert client.get("/groups/mine").json() == []
    assert any(g["id"] == gid for g in client.get("/groups/discover").json())
    assert client.delete(f"/groups/{gid}/membership").status_code == 200  # already left


def test_leaderboard_needs_membership(client, db):
    ids = seed(db)
    assert client.get(f"/groups/{ids['Study Together']}/leaderboard").status_code == 403


def test_points_count_only_after_joining_and_rank_members(client, db):
    ids = seed(db)
    gid = ids["Study Together"]
    tester = get_user(db)
    other = get_user(db, "other-uid")

    # XP earned BEFORE joining doesn't count in the group
    db.add(HabitLog(habit_id=habit_id(db, "Walking"), user_id=tester.id, points_earned=10,
                    verification_status="verified",
                    completed_at=datetime.now(timezone.utc) - timedelta(days=2)))
    db.commit()

    client.post(f"/groups/{gid}/join")            # tester joins
    as_other()
    client.post(f"/groups/{gid}/join")            # other joins
    as_tester()

    upload(client, habit_id(db, "Reading"))       # tester verifies after joining: +10
    board = client.get(f"/groups/{gid}/leaderboard").json()
    assert [(e["display_name"], e["points"], e["rank"], e["is_me"]) for e in board] == [
        ("tester", 10, 1, True),
        ("other", 0, 2, False),
    ]
    mine = client.get("/groups/mine").json()[0]
    assert mine["user_rank"] == 1 and mine["user_points"] == 10 and mine["member_count"] == 2

    as_other()
    assert client.get(f"/groups/{gid}/leaderboard").json()[1]["is_me"] is True
    assert other.id == client.get(f"/groups/{gid}/leaderboard").json()[1]["user_id"]


def test_ties_go_to_who_joined_first(client, db):
    ids = seed(db)
    gid = ids["Study Together"]
    client.post(f"/groups/{gid}/join")
    as_other()
    client.post(f"/groups/{gid}/join")
    board = client.get(f"/groups/{gid}/leaderboard").json()
    assert [e["display_name"] for e in board] == ["tester", "other"]


def test_group_goal_counts_this_months_xp(client, db):
    ids = seed(db)
    gid = ids["Study Together"]
    client.post(f"/groups/{gid}/join")
    upload(client, habit_id(db, "Reading"))
    goal = client.get("/groups/mine").json()[0]["goal"]
    assert goal["target"] == 900
    assert goal["current"] == 10
    assert goal["title"]
    datetime.fromisoformat(goal["end_date"])  # a valid date
    no_goal = next(g for g in client.get("/groups/discover").json() if g["group_name"] == "Hydration Heroes")
    assert no_goal["goal"] is None


def test_groups_joined_on_profile(client, db):
    ids = seed(db)
    client.post(f"/groups/{ids['Study Together']}/join")
    client.post(f"/groups/{ids['Book Club Readers']}/join")
    assert client.get("/users/me").json()["groups_joined"] == 2


def test_discover_sorts_bigger_groups_first(client, db):
    ids = seed(db)
    as_other()
    client.post(f"/groups/{ids['Exam Prep Circle']}/join")
    as_tester()
    assert client.get("/groups/discover").json()[0]["group_name"] == "Exam Prep Circle"


def test_unknown_user_gets_404(client, db):
    seed(db)
    main.app.dependency_overrides[verify_token] = lambda: {"uid": "nobody", "email": "n@example.com"}
    assert client.get("/groups/mine").status_code == 404


def test_membership_rows_are_unique(db):
    ids = seed(db)
    user = get_user(db)
    db.add(GroupMember(group_id=ids["Study Together"], user_id=user.id))
    db.commit()
    db.add(GroupMember(group_id=ids["Study Together"], user_id=user.id))
    try:
        db.commit()
        raised = False
    except Exception:
        db.rollback()
        raised = True
    assert raised


# ---------------------------------------------------------------------------
# Create a group (POST /groups) and group points.
# The ID in each comment is the row in Growy_Test_Outcomes.
# ---------------------------------------------------------------------------
def create_group(client, name="Night Readers", icon_key="book", goal_target=None,
                 description="Read before bed."):
    # Sends POST /groups like the "Create a group" sheet in the app.
    body = {"name": name, "description": description, "icon_key": icon_key}
    if goal_target is not None:
        body["goal_target"] = goal_target
    return client.post("/groups", json=body)


def test_create_group(client):
    # IT-FR6.1-01: a valid group is created and the creator is already a member.
    r = create_group(client)
    assert r.status_code == 200, r.text
    g = r.json()
    assert g["group_name"] == "Night Readers"
    assert g["is_joined"] is True
    assert g["member_count"] == 1


def test_create_group_invite_code(client):
    # IT-FR6.1-02: 6 characters, never 0, O, 1, I or L; two groups get different codes.
    code_a = create_group(client, name="Group A").json()["group_code"]
    code_b = create_group(client, name="Group B").json()["group_code"]
    assert len(code_a) == 6
    for letter in "0O1IL":
        assert letter not in code_a
    assert code_a != code_b


def test_create_group_type_decides_category(client):
    # IT-FR6.1-03: book -> Study, run/water/workout -> Health, "RUN" is accepted;
    # the new group is in My Groups.
    assert create_group(client, name="Readers", icon_key="book").json()["category"] == "Study"
    assert create_group(client, name="Walkers", icon_key="run").json()["category"] == "Health"
    assert create_group(client, name="Drinkers", icon_key="water").json()["category"] == "Health"
    assert create_group(client, name="Lifters", icon_key="workout").json()["category"] == "Health"
    assert create_group(client, name="Runners", icon_key="RUN").json()["icon_key"] == "run"
    assert "Readers" in [g["group_name"] for g in client.get("/groups/mine").json()]


def test_create_group_name_rules(client):
    # IT-FR6.1-04: extra spaces are removed; 2 and 41 characters are refused.
    assert create_group(client, name="  My   Group ").json()["group_name"] == "My Group"
    assert create_group(client, name="ab").status_code == 422
    assert create_group(client, name="x" * 41).status_code == 422


def test_create_group_description_too_long(client):
    # IT-FR6.1-05: a description over 200 characters is refused.
    assert create_group(client, description="d" * 201).status_code == 422


def test_create_group_unknown_type(client):
    # IT-FR6.1-06: only run, book, water and workout exist.
    assert create_group(client, icon_key="swim").status_code == 422


def test_create_group_goal(client):
    # IT-FR6.1-07: no goal -> null; 1000 -> title; 99, 0 and 100001 are refused.
    assert create_group(client, name="No Goal").json()["goal"] is None
    goal = create_group(client, name="Big Goal", goal_target=1000).json()["goal"]
    assert goal["title"] == "Earn 1,000 XP together this month"
    assert create_group(client, name="Goal 99", goal_target=99).status_code == 422
    assert create_group(client, name="Goal 0", goal_target=0).status_code == 422
    assert create_group(client, name="Goal Huge", goal_target=100001).status_code == 422


def test_create_group_name_taken(client, db):
    # IT-FR6.1-08: "Study Together" exists, so "study together" -> 409.
    seed(db)
    assert create_group(client, name="study together").status_code == 409


def test_created_group_found_and_joined_by_another_user(client):
    # IT-FR6.1-09: another user sees it in discover without the code, and joins with the code.
    code = create_group(client).json()["group_code"]
    as_other()
    found = [g for g in client.get("/groups/discover").json() if g["group_name"] == "Night Readers"]
    assert len(found) == 1
    assert found[0]["group_code"] is None
    r = client.post("/groups/join", json={"group_code": code})
    assert r.status_code == 200, r.text
    assert r.json()["member_count"] == 2
    as_tester()


def test_only_the_groups_habit_counts(client, db, fake_ai):
    # IT-FR6.3-05: in a Reading group, a Walking photo adds 0 and a Reading photo adds 10.
    gid = seed(db)["Study Together"]
    client.post(f"/groups/{gid}/join")
    fake_ai("walking")
    upload(client, habit_id(db, "Walking"))
    assert client.get("/groups/mine").json()[0]["user_points"] == 0
    fake_ai("reading")
    upload(client, habit_id(db, "Reading"))
    assert client.get("/groups/mine").json()[0]["user_points"] == 10


def test_leave_and_rejoin_starts_from_zero(client, db):
    # IT-FR6.4-03: after leaving and joining again, earlier points don't count.
    gid = seed(db)["Study Together"]
    client.post(f"/groups/{gid}/join")
    upload(client, habit_id(db, "Reading"))          # +10 in the group
    client.delete(f"/groups/{gid}/membership")      # leave
    assert client.post(f"/groups/{gid}/join").json()["user_points"] == 0