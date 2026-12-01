// Unit tests (UT) for groups (FR6) and reminders (FR8).
// Each test calls one small piece of app code directly. No phone, no server.
//
// Run from the Flutter project folder:
//   flutter test test/groups_and_reminders_test.dart
import 'package:flutter_test/flutter_test.dart';
import 'package:growy/models/group.dart';
import 'package:growy/models/habit_summary.dart';
import 'package:growy/services/home_service.dart';
import 'package:growy/services/reminder_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

GroupGoal makeGoal(int current, int target) => GroupGoal(
      title: 'Goal',
      current: current,
      target: target,
      endDate: DateTime(2026, 11, 30),
    );

HabitEntry makeHabit(String name, String category) => HabitEntry(
      habit: HabitSummary(id: name, name: name, category: '', xpValue: 10),
      category: category,
    );

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  // ---------------- FR6 Groups ----------------

  test('UT-FR6.2-01 Group.fromJson reads the backend answer', () {
    final group = Group.fromJson({
      'id': 12,
      'group_name': 'Night Readers',
      'category': 'Study',
      'icon_key': 'book',
      'group_code': 'K7P2QX',
      'member_count': 3,
      'is_joined': true,
    });
    expect(group.id, '12');
    expect(group.name, 'Night Readers');
    expect(group.inviteCode, 'K7P2QX');
    expect(group.memberCount, 3);
    expect(group.goal, isNull);
  });

  test('UT-FR6.3-01 goal bar: half way = 0.5', () {
    expect(makeGoal(500, 1000).progress, 0.5);
  });

  test('UT-FR6.3-02 goal bar: more than the target stops at 1.0 (100%)', () {
    expect(makeGoal(1500, 1000).progress, 1.0);
  });

  test('UT-FR6.3-03 goal bar: target 0 gives 0 (no crash)', () {
    expect(makeGoal(50, 0).progress, 0);
  });

  test('UT-FR6.3-04 LeaderboardEntry uses the username if there is no display name', () {
    final entry = LeaderboardEntry.fromJson({'rank': 2, 'user_id': 8, 'username': 'zad'});
    expect(entry.displayName, 'zad');
    expect(entry.points, 0);
  });

  test('UT-FR6.2-02 a Walking group needs the Walking habit only', () {
    const group = JoinedGroup(id: '1', name: '10K Steps Squad', category: 'Health', iconKey: 'run');
    expect(group.needs(makeHabit('Walking', 'Health')), isTrue);
    expect(group.needs(makeHabit('Workout', 'Health')), isFalse);
  });

  // Expected to FAIL: home_service.dart does not know the "workout" type yet.
  // Record the failure in the outcome table, then fix home_service.dart.
  test('UT-FR6.2-03 a Workout group needs the Workout habit only', () {
    const group = JoinedGroup(id: '6', name: 'Morning Workouts', category: 'Health', iconKey: 'workout');
    expect(group.needs(makeHabit('Workout', 'Health')), isTrue);
    expect(group.needs(makeHabit('Walking', 'Health')), isFalse);
  });

  // ---------------- FR8 Reminders ----------------

  test('UT-FR8.1-01 nothing saved yet: reminder is off at 20:00', () async {
    SharedPreferences.setMockInitialValues({});
    final settings = await ReminderService.loadSettings();
    expect(settings.enabled, isFalse);
    expect(settings.hour, 20);
  });

  test('UT-FR8.1-02 turning the reminder on at 7:30 is saved', () async {
    SharedPreferences.setMockInitialValues({});
    await ReminderService.saveSettings(
      const ReminderSettings(enabled: true, hour: 7, minute: 30),
    );
    final settings = await ReminderService.loadSettings();
    expect(settings.enabled, isTrue);
    expect(settings.hour, 7);
    expect(settings.minute, 30);
  });

  test('UT-FR8.2-01 today, 3 habits left: "3 habits left today"', () {
    expect(ReminderService.reminderText(0, 3)!.title, '🌱 3 habits left today');
  });

  test('UT-FR8.2-02 today, 1 habit left: "1 habit left today"', () {
    expect(ReminderService.reminderText(0, 1)!.title, '🌱 1 habit left today');
  });

  test('UT-FR8.2-03 another day: the general message', () {
    expect(ReminderService.reminderText(2, 3)!.title, '🌱 Time for your habits');
  });

  test('UT-FR8.3-01 today, all habits done: no reminder', () {
    expect(ReminderService.reminderText(0, 0), isNull);
  });

  test('UT-FR8.3-02 all done today, but tomorrow still gets a reminder', () {
    expect(ReminderService.reminderText(1, 0), isNotNull);
  });
}