import 'package:material_ui/material_ui.dart';

import 'src/app.dart';
import 'src/perf.dart';

void main() {
  Perf.start();
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const StudyApp());
}
