import 'package:flutter/foundation.dart';
import 'package:flutter/scheduler.dart';

/// Timing marks for the prototype's pass criteria (plan 3.2). Each mark is
/// one logcat line, `PERF <event> ms=<n>`, read with `adb logcat -s flutter`.
class Perf {
  static final Stopwatch sinceMain = Stopwatch();

  static void start() => sinceMain.start();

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
}
