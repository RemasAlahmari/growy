// verification_service.dart: sends a habit photo to the backend for AI checking

import 'dart:convert';
import 'dart:async';
import 'dart:io';

import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/foundation.dart' show debugPrint;
import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';
import 'package:image_picker/image_picker.dart';

import 'api_client.dart';

/// What POST /habits/{id}/complete/ai returns.
class VerificationResult {
  const VerificationResult({
    required this.status,
    this.predictedLabel,
    this.confidence,
    this.confidenceLevel,
    this.reason,
    this.pointsEarned = 0,
    this.totalPoints,
    this.currentLevel,
    this.leveledUp = false,
    this.attemptsRemaining,
  });

  final String status; // "verified" or "rejected"
  final String? predictedLabel; // the activity the AI detected, e.g. "walking"
  final double? confidence; // 0.0 – 1.0 (null with Gemini, which gives a level instead)
  final String? confidenceLevel; // "high", "medium" or "low"
  final String? reason; // one sentence from the AI explaining its decision
  final int pointsEarned;

  /// The user's XP total after this attempt.
  final int? totalPoints;

  /// The user's level after this attempt (1–4), decided by the backend.
  final int? currentLevel;

  /// True when this verification moved the user up a level.
  final bool leveledUp;

  /// Rejected attempts the user still has today (null if the backend didn't send it).
  final int? attemptsRemaining;

  bool get isVerified => status == 'verified';

  // Build the result from the backend's JSON (missing values get safe defaults)
  factory VerificationResult.fromJson(Map<String, dynamic> json) {
    return VerificationResult(
      status: json['verification_status'] as String? ?? 'rejected',
      predictedLabel: json['predicted_label'] as String?,
      confidence: (json['confidence'] as num?)?.toDouble(),
      confidenceLevel: json['confidence_level'] as String?,
      reason: json['reason'] as String?,
      pointsEarned: (json['points_earned'] as num? ?? 0).toInt(),
      totalPoints: (json['total_points'] as num?)?.toInt(),
      currentLevel: (json['current_level'] as num?)?.toInt(),
      leveledUp: json['leveled_up'] as bool? ?? false,
      attemptsRemaining: (json['attempts_remaining'] as num?)?.toInt(),
    );
  }
}

/// An error with a message that is safe to show to the user.
class VerificationException implements Exception {
  VerificationException(this.message, {this.outOfAttempts = false});
  final String message;

  /// True when the backend refused because today's attempts are used up (HTTP 429).
  final bool outOfAttempts;

  @override
  String toString() => message;
}

class VerificationService {
  /// [client] and [getToken] are only passed by tests (a fake server and a
  /// fake login). The app calls `VerificationService()` and gets the real
  /// network and the Firebase login, exactly as before.
  VerificationService({
    http.Client? client,
    Future<String?> Function()? getToken,
  })  : _client = client,
        _getToken = getToken ?? _firebaseToken;

  final http.Client? _client;
  final Future<String?> Function() _getToken;

  // The AI usually answers in a few seconds; the backend gives up after 60 s.
  static const Duration _timeout = Duration(seconds: 60);

  /// The logged-in user's Firebase ID token, or null when nobody is logged in.
  static Future<String?> _firebaseToken() async {
    final user = FirebaseAuth.instance.currentUser;
    if (user == null) return null;
    return user.getIdToken();
  }

  /// Uploads the photo as multipart form-data, field name "file".
  Future<VerificationResult> submitPhoto({
    required String habitId,
    required XFile photo,
  }) async {
    // 1. Must be logged in
    final token = await _getToken();
    if (token == null) {
      throw VerificationException('You are not logged in.');
    }

    // 2. Build the upload request (address, token, photo)
    final uri = ApiClient.uri('/habits/$habitId/complete/ai');
    final bytes = await photo.readAsBytes();
    final isPng = photo.name.toLowerCase().endsWith('.png');

    final request = http.MultipartRequest('POST', uri)
      ..headers['Authorization'] = 'Bearer $token'
      ..files.add(
        http.MultipartFile.fromBytes(
          'file',
          bytes,
          filename: photo.name,
          contentType: MediaType('image', isPng ? 'png' : 'jpeg'),
        ),
      );

    // Same "can't reach the server" error for all connection problems
    VerificationException _unreachable(Object e) {
      debugPrint('Photo upload failed: $e');
      return VerificationException(
        'Could not reach the server. Check your connection and try again.',
      );
    }
    // 3. Send it with a time limit; connection problems become a clear message
    final http.Response response;
    try {
      final client = _client;
      final sending = client == null ? request.send() : client.send(request);
      final streamed = await sending.timeout(_timeout);
      response = await http.Response.fromStream(streamed);
    } on TimeoutException {
      throw _unreachable('timeout');
    } on SocketException catch (e) {
      throw _unreachable(e);
    } on http.ClientException catch (e) {
      throw _unreachable(e);
    }

    // 4. Read the answer: success, or a message for each error status
    if (response.statusCode == 200) {
      return VerificationResult.fromJson(
        jsonDecode(response.body) as Map<String, dynamic>,
      );
    }
    if (response.statusCode == 409) {
      throw VerificationException('You already completed this habit today.');
    }
    if (response.statusCode == 413 || response.statusCode == 415) {
      throw VerificationException('Please use a JPG or PNG photo under 5 MB.');
    }
    if (response.statusCode == 429) {
      throw VerificationException(
        "You've used all your attempts for this habit today. Try again tomorrow.",
        outOfAttempts: true,
      );
    }
    if (response.statusCode == 503) {
      throw VerificationException(
        'Photo checking is busy right now. Please try again in a minute.',
      );
    }
    if (response.statusCode == 401) {
      throw VerificationException('Your session expired. Please log in again.');
    }
    throw VerificationException(
      'Something went wrong (${response.statusCode}). Please try again.',
    );
  }

}