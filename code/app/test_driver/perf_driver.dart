import 'package:integration_test/integration_test_driver.dart';

/// Writes the frame timings of integration_test/perf_test.dart to
/// build/perf.json (one summary per step).
Future<void> main() => integrationDriver(
      responseDataCallback: (data) async {
        if (data != null) await writeResponseData(data, testOutputFilename: 'perf');
      },
    );
