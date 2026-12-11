/// Done / Easy / Hard and the intervals a plan sets for them (design:
/// code/docs/study-module-ideas.md, "Rating: Done, Easy, Hard").
library;

import 'dart:convert';

enum Rating { done, easy, hard }

/// A plan's intervals, in days, like Anki's deck options: each Hard moves
/// one step along [hard], each Easy one step along [easy]; past the end of
/// a list its last interval repeats. A Hard starts the Easy list over and
/// an Easy starts the Hard list over.
class Intervals {
  const Intervals({this.hard = const [3, 7, 14, 30], this.easy = const [30, 90, 365]});
  final List<int> hard, easy;

  static const standard = Intervals();

  factory Intervals.fromJson(String json) {
    final m = jsonDecode(json) as Map<String, dynamic>;
    List<int> days(String k, List<int> d) {
      final v = (m[k] as List?)?.map((e) => (e as num).toInt()).where((e) => e > 0).toList();
      return v == null || v.isEmpty ? d : v;
    }

    return Intervals(hard: days('hard', standard.hard), easy: days('easy', standard.easy));
  }

  String toJson() => jsonEncode({'hard': hard, 'easy': easy});

  /// The review state after [rating] an item in state [s].
  ReviewState next(ReviewState s, Rating rating) => switch (rating) {
    Rating.done => ReviewState(done: true, hardStep: s.hardStep, easyStep: s.easyStep),
    Rating.hard => ReviewState(days: hard[s.hardStep.clamp(0, hard.length - 1)], hardStep: s.hardStep + 1),
    Rating.easy => ReviewState(days: easy[s.easyStep.clamp(0, easy.length - 1)], easyStep: s.easyStep + 1),
  };
}

/// Where an item stands on its plan's interval lists.
class ReviewState {
  const ReviewState({this.days = 0, this.hardStep = 0, this.easyStep = 0, this.done = false});

  /// Days until the item is due again (0 when [done]).
  final int days;
  final int hardStep, easyStep;

  /// Rated Done: it never comes back in this plan.
  final bool done;

  static const fresh = ReviewState();
}
