import 'dart:developer' show Timeline;
import 'dart:ui' show FramePhase, FrameTiming;

import 'package:flutter/foundation.dart';
import 'package:flutter/scheduler.dart';

/// Timing marks for the prototype's pass criteria (plan 3.2). Each mark is
/// one logcat line, `PERF <event> ...`, read with `adb logcat -s flutter`.
class Perf {
  static final Stopwatch sinceMain = Stopwatch();

  static void start() {
    sinceMain.start();
  }

  static void log(String event, int ms) => debugPrint('PERF $event ms=$ms');

  /// Logs [event] with the time from [sw] once the next frame is on screen.
  static void afterFrame(String event, Stopwatch sw) {
    SchedulerBinding.instance.addPostFrameCallback((_) {
      // The post-frame callback runs after build/layout/paint were submitted;
      // the frame after it is the one the user sees.
      SchedulerBinding.instance.addPostFrameCallback((_) => log(event, sw.elapsedMilliseconds));
      SchedulerBinding.instance.scheduleFrame();
    });
  }

  // ---- Frames during page turns (pass criterion: 60 fps) -------------------

  static final List<_Turn> _turns = [];
  static bool _listening = false;

  /// A swipe (or animated page turn) started.
  static void turnStart() {
    if (!_listening) {
      _listening = true;
      SchedulerBinding.instance.addTimingsCallback(_onTimings);
    }
    _turns.add(_Turn(Timeline.now));
    if (_turns.length > 50) _turns.removeAt(0);
  }

  /// The swipe ended; its frame summary is logged once the engine has
  /// reported the timings (they arrive in batches).
  static void turnEnd() {
    if (_turns.isEmpty || _turns.last.end != null) return;
    final turn = _turns.last..end = Timeline.now;
    Future.delayed(const Duration(milliseconds: 1500), () {
      debugPrint(
        'PERF page_turn frames=${turn.frames} slow=${turn.slow} '
        'worst_build_ms=${turn.worstBuild.toStringAsFixed(1)} '
        'worst_raster_ms=${turn.worstRaster.toStringAsFixed(1)}',
      );
    });
  }

  static void _onTimings(List<FrameTiming> timings) {
    for (final t in timings) {
      final vsync = t.timestampInMicroseconds(FramePhase.vsyncStart);
      for (final turn in _turns) {
        if (vsync >= turn.start && (turn.end == null || vsync <= turn.end!)) {
          final build = t.buildDuration.inMicroseconds / 1000, raster = t.rasterDuration.inMicroseconds / 1000;
          turn.frames++;
          if (build > 16.7 || raster > 16.7) turn.slow++;
          if (build > turn.worstBuild) turn.worstBuild = build;
          if (raster > turn.worstRaster) turn.worstRaster = raster;
        }
      }
    }
  }
}

class _Turn {
  _Turn(this.start);
  final int start;
  int? end;
  int frames = 0, slow = 0;
  double worstBuild = 0, worstRaster = 0;
}
