// Group models used by the Groups page (groups_screen.dart).
// Moved out of groups_screen.dart (they were private: _Group, _GroupGoal,
// _LeaderboardEntry) so the unit tests in test/models/ can use them.
// No behaviour change.

/// A shared goal the whole group works toward.
class GroupGoal {
  final String title;
  final int current;
  final int target;
  final DateTime endDate;

  const GroupGoal({
    required this.title,
    required this.current,
    required this.target,
    required this.endDate,
  });

  double get progress =>
      target <= 0 ? 0 : (current / target).clamp(0.0, 1.0).toDouble();

  GroupGoal copyWith({int? current}) => GroupGoal(
        title: title,
        current: current ?? this.current,
        target: target,
        endDate: endDate,
      );

  factory GroupGoal.fromJson(Map<String, dynamic> json) => GroupGoal(
        title: json['title'] as String,
        current: (json['current'] ?? 0) as int,
        target: (json['target'] ?? 0) as int,
        endDate: DateTime.parse(json['end_date'] as String),
      );
}

/// A group . Used for both "My Groups" and "Discover Groups".
class Group {
  final String id;
  final String name;
  final String description;

  /// "Study" or "Health".
  final String category;

  /// Picks the Material icon: "run", "book", "water", "workout".
  final String iconKey;

  /// Code friends type in "Join with a code". Shown on the group page.
  final String? inviteCode;
  final int memberCount;
  final bool isJoined;

  /// Only meaningful when [isJoined] is true.
  final int userRank;
  final int userPoints;

  final GroupGoal? goal;

  const Group({
    required this.id,
    required this.name,
    required this.description,
    required this.category,
    required this.iconKey,
    this.inviteCode,
    required this.memberCount,
    required this.isJoined,
    this.userRank = 0,
    this.userPoints = 0,
    this.goal,
  });

  Group copyWith({
    int? memberCount,
    bool? isJoined,
    int? userRank,
    int? userPoints,
    GroupGoal? goal,
  }) {
    return Group(
      id: id,
      name: name,
      description: description,
      category: category,
      iconKey: iconKey,
      inviteCode: inviteCode,
      memberCount: memberCount ?? this.memberCount,
      isJoined: isJoined ?? this.isJoined,
      userRank: userRank ?? this.userRank,
      userPoints: userPoints ?? this.userPoints,
      goal: goal ?? this.goal,
    );
  }

  factory Group.fromJson(Map<String, dynamic> json) => Group(
        id: json['id'].toString(),
        name: (json['group_name'] ?? json['name'] ?? '') as String,
        description: (json['description'] ?? '') as String,
        category: (json['category'] ?? '') as String,
        iconKey: (json['icon_key'] ?? '') as String,
        inviteCode: (json['group_code'] ?? json['code']) as String?,
        memberCount: (json['member_count'] ?? 0) as int,
        isJoined: (json['is_joined'] ?? false) as bool,
        userRank: (json['user_rank'] ?? 0) as int,
        userPoints: (json['user_points'] ?? 0) as int,
        goal: json['goal'] == null
            ? null
            : GroupGoal.fromJson(json['goal'] as Map<String, dynamic>),
      );
}

/// One row of a group's leaderboard.
class LeaderboardEntry {
  final int rank;
  final String userId;
  final String displayName;
  final int points;

  /// True for the signed-in user's own row (highlighted).
  final bool isMe;

  const LeaderboardEntry({
    required this.rank,
    required this.userId,
    required this.displayName,
    required this.points,
    required this.isMe,
  });

  factory LeaderboardEntry.fromJson(Map<String, dynamic> json) =>
      LeaderboardEntry(
        rank: json['rank'] as int,
        userId: json['user_id'].toString(),
        displayName: (json['display_name'] ?? json['username'] ?? '') as String,
        points: (json['points'] ?? 0) as int,
        isMe: (json['is_me'] ?? false) as bool,
      );
}
