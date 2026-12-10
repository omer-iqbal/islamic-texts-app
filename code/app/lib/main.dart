import 'package:material_ui/material_ui.dart';

import 'src/app.dart';
import 'src/perf.dart';
import 'src/settings.dart';

Future<void> main() async {
  Perf.start();
  WidgetsFlutterBinding.ensureInitialized();
  runApp(StudyApp(settings: await Settings.load()));
}
