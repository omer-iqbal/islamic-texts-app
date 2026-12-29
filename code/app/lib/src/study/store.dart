/// The reader's study data in study.sqlite (design: code/docs/study-module-ideas.md,
/// "Data model"): plans, their daily sections, review items, the log of
/// every rating, detours and marks. The file is the app's own: the pipeline
/// never writes it and a new bundle never replaces it.
library;

import 'dart:convert';
import 'dart:io';

import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

import 'daily_progress.dart';
import 'ids.dart';
import 'intervals.dart';
import 'layout.dart';
import 'plan_day.dart';
import 'plan_settings.dart';
import 'quran_sections.dart';

/// Schema migrations: entry i takes the file from version i to i + 1. Never
/// edit a shipped entry; add a new one. Each has a test in study_store_test.
const List<List<String>> migrations = [
  [
    'CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)',
    '''CREATE TABLE plan (id TEXT PRIMARY KEY, name TEXT NOT NULL,
         kind TEXT NOT NULL,              -- quran (later: hadith)
         scope TEXT NOT NULL,             -- JSON: {"start": "6:1"}
         days INTEGER NOT NULL,           -- sections the plan was cut into
         pace TEXT NOT NULL,              -- JSON: {"days": 300} or {"pages": 2}
         division TEXT NOT NULL,          -- strict | ruku
         tolerance INTEGER NOT NULL,      -- lines a section may move to end on a ruku
         rule TEXT NOT NULL,              -- JSON: intervals for Easy and Hard
         start_date TEXT NOT NULL,
         status TEXT NOT NULL,            -- active | paused | archived
         paused_since TEXT, paused_days INTEGER NOT NULL DEFAULT 0,
         created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0,
         device_id TEXT NOT NULL)''',
    '''CREATE TABLE section (id TEXT PRIMARY KEY, plan_id TEXT NOT NULL,
         seq INTEGER NOT NULL,            -- position of its first ayah in plan order
         first_key TEXT NOT NULL, last_key TEXT NOT NULL, lines INTEGER NOT NULL,
         read_on TEXT,                    -- the day it was first rated
         updated_at TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0, device_id TEXT NOT NULL)''',
    'CREATE INDEX section_plan ON section(plan_id, seq)',
    '''CREATE TABLE item (id TEXT PRIMARY KEY, plan_id TEXT NOT NULL,
         target_key TEXT NOT NULL,        -- 2:203-2:219: a section or a ruku
         kind TEXT NOT NULL,              -- section | ruku
         focus TEXT NOT NULL DEFAULT '[]',-- JSON: ayahs marked Hard, highlighted on return
         state TEXT NOT NULL,             -- review | done
         due TEXT, hard_step INTEGER NOT NULL DEFAULT 0, easy_step INTEGER NOT NULL DEFAULT 0,
         reps INTEGER NOT NULL DEFAULT 0, last_rating TEXT,
         created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0,
         device_id TEXT NOT NULL, UNIQUE (plan_id, target_key))''',
    '''CREATE TABLE review_log (id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, item_id TEXT,
         target_key TEXT NOT NULL, reviewed_at TEXT NOT NULL,
         rating TEXT NOT NULL,            -- done | easy | hard
         interval_days INTEGER NOT NULL, device_id TEXT NOT NULL)''',
    '''CREATE TABLE detour (id TEXT PRIMARY KEY, plan_id TEXT NOT NULL,
         first_key TEXT NOT NULL, last_key TEXT NOT NULL, label TEXT NOT NULL,
         ord INTEGER NOT NULL,            -- order in Today, lowest first
         status TEXT NOT NULL,            -- open | read | ended
         created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0,
         device_id TEXT NOT NULL)''',
    '''CREATE TABLE mark (id TEXT PRIMARY KEY, target_key TEXT NOT NULL,
         mark TEXT NOT NULL,              -- unfamiliar | hard | bookmark
         note TEXT NOT NULL DEFAULT '',
         created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0,
         device_id TEXT NOT NULL, UNIQUE (target_key, mark))''',
  ],
  // v2 (2026-12-13): free-form log plans, and each plan's own reading settings.
  [
    "ALTER TABLE plan ADD COLUMN mode TEXT NOT NULL DEFAULT 'schedule'", // schedule | log
    "ALTER TABLE plan ADD COLUMN settings TEXT NOT NULL DEFAULT '{}'", // JSON: PlanSettings
    '''CREATE TABLE read_log (id TEXT PRIMARY KEY, plan_id TEXT NOT NULL,
         unit TEXT NOT NULL,              -- page | ruku
         unit_key TEXT NOT NULL,          -- page:128, or a ruku as 6:1-6:10
         read_on TEXT NOT NULL,
         created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0,
         device_id TEXT NOT NULL)''',
    'CREATE INDEX read_log_plan ON read_log(plan_id, unit_key)',
  ],
];

/// The file is newer than this app (an older APK was installed over a newer one).
class StudyStoreTooNew implements Exception {
  StudyStoreTooNew(this.fileVersion);
  final int fileVersion;
  @override
  String toString() =>
      'study.sqlite is version $fileVersion; this app knows up to ${migrations.length}. '
      'Install the newer app, or restore a backup.';
}

/// A plan as listed on Home and on its own screen.
class StudyPlan {
  const StudyPlan({
    required this.id,
    required this.name,
    required this.startKey,
    required this.days,
    required this.pace,
    required this.division,
    required this.tolerance,
    required this.intervals,
    required this.startDate,
    required this.status,
    required this.pausedDays,
    this.pausedSince,
    this.mode = 'schedule',
    this.settings = const PlanSettings(),
  });

  final String id, name, startKey, status;
  final int days, tolerance, pausedDays;
  final Map<String, dynamic> pace;
  final Division division;
  final Intervals intervals;
  final DateTime startDate;
  final String? pausedSince;

  /// 'schedule' (a scope cut into days) or 'log' (free-form: log what you read).
  final String mode;
  final PlanSettings settings;

  bool get paused => status == 'paused';
  bool get isLog => mode == 'log';
}

/// One reading logged in a free-form plan.
class LogEntry {
  const LogEntry(this.id, this.unit, this.unitKey, this.readOn);
  final String id, unit, unitKey, readOn;
}

/// How often each unit of a log was read, and when last: unit key to (times, last day).
Map<String, (int, String)> logHistory(List<LogEntry> log) {
  final out = <String, (int, String)>{};
  for (final e in log) {
    final (n, last) = out[e.unitKey] ?? (0, e.readOn);
    out[e.unitKey] = (n + 1, last.compareTo(e.readOn) >= 0 ? last : e.readOn);
  }
  return out;
}

/// A review item that is due: a section or a ruku to read again.
class DueItem {
  const DueItem(this.id, this.targetKey, this.kind, this.focus, this.lastRating, this.due);
  final String id, targetKey, kind;
  final List<String> focus;
  final String? lastRating;
  final String due;
}

/// Everything a plan's day needs, read in one go.
class PlanSnapshot {
  const PlanSnapshot(
    this.plan,
    this.sections,
    this.detours,
    this.due,
    this.progress,
    this.today, {
    this.notes = const {},
    this.log = const [],
  });
  final StudyPlan plan;

  /// A free-form plan's log, newest first (empty for scheduled plans).
  final List<LogEntry> log;
  final List<PlanSection> sections; // plan order
  final List<StoredDetour> detours; // open ones, Today order
  final List<DueItem> due;
  final PlanProgress progress;
  final List<PlanSection> today;

  /// Notes on the hard ayahs of the reviews due, by ayah key.
  final Map<String, String> notes;

  int get dueCount => due.length;

  /// What "Read on" offers once today's reading is done (null while paused).
  PlanSection? get next => plan.paused || progress.notStarted ? null : nextReading(sections, detours, today);
}

class StoredDetour extends Detour {
  const StoredDetour(super.id, super.first, super.last, super.ord, this.firstKey, this.lastKey, {super.label});
  final String firstKey, lastKey;
}

class StudyStore {
  StudyStore._(this.db, this.deviceId, this.path);

  final Database db;
  final String deviceId, path;

  /// Opens (or creates) the store at [path], running any migrations.
  /// [factory] lets tests use an in-memory database on the PC.
  static Future<StudyStore> open(String path, {DatabaseFactory? factory}) async {
    final f = factory ?? databaseFactory;
    final db = await f.openDatabase(
      path,
      options: OpenDatabaseOptions(
        version: migrations.length,
        onCreate: (db, _) => _migrate(db, 0, migrations.length),
        onUpgrade: (db, from, to) => _migrate(db, from, to),
        onDowngrade: (db, from, _) => throw StudyStoreTooNew(from),
      ),
    );
    final row = await db.rawQuery("SELECT value FROM meta WHERE key = 'device_id'");
    var device = row.isEmpty ? null : row.first['value'] as String;
    if (device == null) {
      device = uuidV7();
      await db.insert('meta', {'key': 'device_id', 'value': device});
    }
    return StudyStore._(db, device, path);
  }

  /// Replaces [current]'s file with the backup at [source] and returns the
  /// store reopened. Checks first that [source] opens as a study store from
  /// this app or an older one (a newer one throws [StudyStoreTooNew]);
  /// anything else throws and changes nothing. If [current] holds any plan,
  /// it is saved to [safetyDir] first, and that copy's path is in [saved].
  static Future<StudyStore> restoreInto(
    StudyStore current,
    String source,
    String safetyDir,
    DateTime today, {
    DatabaseFactory? factory,
    List<String>? saved,
  }) async {
    final f = factory ?? databaseFactory;
    // Open the backup alone first: it migrates to this version, and must read as a store.
    final check = await open(source, factory: f);
    try {
      await check.db.query('plan', limit: 1);
    } finally {
      await check.close();
    }
    if ((await current.db.query('plan', limit: 1)).isNotEmpty) {
      saved?.add(await current.exportTo(safetyDir, today));
    }
    final path = current.path;
    await current.close();
    await File(source).copy(path);
    for (final extra in ['-journal', '-wal', '-shm']) {
      final x = File('$path$extra');
      if (x.existsSync()) x.deleteSync();
    }
    return open(path, factory: f);
  }

  /// The app's own store, next to the content databases.
  static Future<StudyStore> openDefault() async => open(p.join(await getDatabasesPath(), 'study.sqlite'));

  static Future<void> _migrate(Database db, int from, int to) async {
    for (var v = from; v < to; v++) {
      for (final sql in migrations[v]) {
        await db.execute(sql);
      }
    }
  }

  Future<void> close() => db.close();

  String _now() => DateTime.now().toUtc().toIso8601String();

  // ---- plans

  /// Creates a Quran plan: cuts the whole Quran from [startKey] into daily
  /// sections and stores them. Give [days], or [pagesPerDay].
  Future<StudyPlan> createQuranPlan(
    QuranLayout layout, {
    required String name,
    String startKey = '1:1',
    int? days,
    double? pagesPerDay,
    Division division = Division.flexible,
    int tolerance = 8,
    Intervals intervals = Intervals.standard,
    PlanSettings settings = const PlanSettings(),
    required DateTime startDate,
  }) async {
    assert((days == null) != (pagesPerDay == null), 'give days or pagesPerDay');
    final start = layout.indexOf(startKey);
    final n = days ?? daysForPages(layout.totalLines, pagesPerDay!);
    final cut = cutSections(layout.ayahs, days: n, start: start, division: division);
    final id = uuidV7(), now = _now();
    await db.transaction((t) async {
      await t.insert('plan', {
        'id': id,
        'name': name,
        'kind': 'quran',
        'scope': jsonEncode({'start': startKey}),
        'days': cut.length,
        'pace': jsonEncode(days != null ? {'days': days} : {'pages': pagesPerDay}),
        'division': division.name,
        'tolerance': tolerance,
        'rule': intervals.toJson(),
        'start_date': dayKey(startDate),
        'mode': 'schedule',
        'settings': settings.toJson(),
        'status': 'active',
        'created_at': now,
        'updated_at': now,
        'device_id': deviceId,
      });
      final b = t.batch();
      for (final s in cut) {
        b.insert('section', _sectionRow(id, s, layout, start, now));
      }
      await b.commit(noResult: true);
    });
    return (await plan(id))!;
  }

  Map<String, Object?> _sectionRow(String planId, QuranSection s, QuranLayout layout, int start, String now) => {
    'id': uuidV7(),
    'plan_id': planId,
    'seq': (s.first - start) % layout.length,
    'first_key': layout.keyAt(s.first),
    'last_key': layout.keyAt(s.last),
    'lines': s.lines,
    'updated_at': now,
    'device_id': deviceId,
  };

  StudyPlan _plan(Map<String, Object?> r) => StudyPlan(
    id: r['id'] as String,
    name: r['name'] as String,
    startKey: (jsonDecode(r['scope'] as String) as Map)['start'] as String? ?? '1:1',
    days: r['days'] as int,
    pace: (jsonDecode(r['pace'] as String) as Map).cast<String, dynamic>(),
    division: Division.parse(r['division'] as String),
    tolerance: r['tolerance'] as int,
    intervals: Intervals.fromJson(r['rule'] as String),
    startDate: parseDay(r['start_date'] as String),
    status: r['status'] as String,
    pausedDays: r['paused_days'] as int,
    pausedSince: r['paused_since'] as String?,
    mode: r['mode'] as String,
    settings: PlanSettings.fromJson(r['settings'] as String),
  );

  Future<List<StudyPlan>> plans() async => [
    for (final r in await db.query('plan', where: "deleted = 0 AND status != 'archived'", orderBy: 'created_at'))
      _plan(r),
  ];

  Future<StudyPlan?> plan(String id) async {
    final r = await db.query('plan', where: 'id = ? AND deleted = 0', whereArgs: [id]);
    return r.isEmpty ? null : _plan(r.first);
  }

  /// A free-form plan: no schedule; you log the pages or rukus ([settings]'s
  /// unit) you read, and it keeps the log.
  Future<StudyPlan> createLogPlan({
    required String name,
    PlanSettings settings = const PlanSettings(unit: StudyUnit.page),
    required DateTime startDate,
  }) async {
    final id = uuidV7(), now = _now();
    await db.insert('plan', {
      'id': id,
      'name': name,
      'kind': 'quran',
      'scope': '{}',
      'days': 0,
      'pace': '{}',
      'division': Division.flexible.name,
      'tolerance': 0,
      'rule': Intervals.standard.toJson(),
      'start_date': dayKey(startDate),
      'mode': 'log',
      'settings': settings.toJson(),
      'status': 'active',
      'created_at': now,
      'updated_at': now,
      'device_id': deviceId,
    });
    return (await plan(id))!;
  }

  /// Changes a plan's own reading settings (never the app's).
  Future<void> setSettings(String planId, PlanSettings settings) =>
      db.update('plan', {'settings': settings.toJson(), 'updated_at': _now()}, where: 'id = ?', whereArgs: [planId]);

  /// Logs [unitKey] (page:128, or a ruku as 6:1-6:10) as read on [today].
  /// A unit can be logged any number of times.
  Future<void> logRead(String planId, String unit, String unitKey, DateTime today) {
    final now = _now();
    return db.insert('read_log', {
      'id': uuidV7(),
      'plan_id': planId,
      'unit': unit,
      'unit_key': unitKey,
      'read_on': dayKey(today),
      'created_at': now,
      'updated_at': now,
      'device_id': deviceId,
    });
  }

  /// A plan's log, newest first.
  Future<List<LogEntry>> readLog(String planId) async => [
    for (final r in await db.query(
      'read_log',
      where: 'plan_id = ? AND deleted = 0',
      whereArgs: [planId],
      orderBy: 'read_on DESC, created_at DESC',
    ))
      LogEntry(r['id'] as String, r['unit'] as String, r['unit_key'] as String, r['read_on'] as String),
  ];

  /// Takes a log entry back (logged by mistake).
  Future<void> unlog(String entryId) =>
      db.update('read_log', {'deleted': 1, 'updated_at': _now()}, where: 'id = ?', whereArgs: [entryId]);

  Future<void> rename(String planId, String name) =>
      db.update('plan', {'name': name, 'updated_at': _now()}, where: 'id = ?', whereArgs: [planId]);

  Future<void> setIntervals(String planId, Intervals iv) =>
      db.update('plan', {'rule': iv.toJson(), 'updated_at': _now()}, where: 'id = ?', whereArgs: [planId]);

  /// Pauses a plan: nothing is due, and the days paused move its end date out.
  Future<void> pause(String planId, DateTime today) => db.update(
    'plan',
    {'status': 'paused', 'paused_since': dayKey(today), 'updated_at': _now()},
    where: "id = ? AND status = 'active'",
    whereArgs: [planId],
  );

  Future<void> resume(String planId, DateTime today) async {
    final pl = await plan(planId);
    if (pl == null || !pl.paused) return;
    final since = pl.pausedSince == null ? today : parseDay(pl.pausedSince!);
    await db.update(
      'plan',
      {
        'status': 'active',
        'paused_since': null,
        'paused_days': pl.pausedDays + daysBetween(since, today),
        'updated_at': _now(),
      },
      where: 'id = ?',
      whereArgs: [planId],
    );
  }

  Future<void> archive(String planId) =>
      db.update('plan', {'status': 'archived', 'updated_at': _now()}, where: 'id = ?', whereArgs: [planId]);

  // ---- a plan's day

  Future<List<PlanSection>> _sections(String planId, QuranLayout layout) async => [
    for (final r in await db.query(
      'section',
      where: 'plan_id = ? AND deleted = 0',
      whereArgs: [planId],
      orderBy: 'seq',
    ))
      PlanSection(
        r['id'] as String,
        QuranSection(
          layout.indexOf(r['first_key'] as String),
          layout.indexOf(r['last_key'] as String),
          r['lines'] as int,
        ),
        readOn: r['read_on'] as String?,
      ),
  ];

  Future<List<StoredDetour>> _openDetours(String planId, QuranLayout layout) async => [
    for (final r in await db.query(
      'detour',
      where: "plan_id = ? AND deleted = 0 AND status = 'open'",
      whereArgs: [planId],
      orderBy: 'ord',
    ))
      StoredDetour(
        r['id'] as String,
        layout.indexOf(r['first_key'] as String),
        layout.indexOf(r['last_key'] as String),
        r['ord'] as int,
        r['first_key'] as String,
        r['last_key'] as String,
        label: r['label'] as String,
      ),
  ];

  /// Review items due on [today], Hard ones first, then the longest overdue.
  Future<List<DueItem>> dueItems(String planId, DateTime today) async => [
    for (final r in await db.query(
      'item',
      where: "plan_id = ? AND deleted = 0 AND state = 'review' AND due <= ?",
      whereArgs: [planId, dayKey(today)],
      orderBy: "last_rating = 'hard' DESC, due, target_key",
    ))
      DueItem(
        r['id'] as String,
        r['target_key'] as String,
        r['kind'] as String,
        (jsonDecode(r['focus'] as String) as List).cast<String>(),
        r['last_rating'] as String?,
        r['due'] as String,
      ),
  ];

  Future<PlanSnapshot?> snapshot(String planId, QuranLayout layout, DateTime today) async {
    final pl = await plan(planId);
    if (pl == null) return null;
    if (pl.isLog) {
      final empty = planProgress(const [], start: pl.startDate, days: 0, today: today);
      return PlanSnapshot(pl, const [], const [], const [], empty, const [], log: await readLog(planId));
    }
    final sections = await _sections(planId, layout);
    final detours = await _openDetours(planId, layout);
    // Days paused so far, including a pause still running.
    final paused = pl.pausedDays + (pl.pausedSince == null ? 0 : daysBetween(parseDay(pl.pausedSince!), today));
    final progress = planProgress(
      sections,
      start: pl.startDate,
      days: pl.days,
      today: today,
      pausedDays: paused,
      rebase: Rebase.fromJson(pl.pace['rebase']),
    );
    final todays = pl.paused || today.isBefore(pl.startDate)
        ? const <PlanSection>[]
        : todaysReading(sections, detours, target: progress.target, today: dayKey(today));
    final due = pl.paused ? const <DueItem>[] : await dueItems(planId, today);
    final focus = {for (final d in due) ...d.focus};
    final notes = <String, String>{
      if (focus.isNotEmpty)
        for (final r in await db.query(
          'mark',
          where:
              "mark = 'hard' AND deleted = 0 AND note != '' AND target_key IN (${List.filled(focus.length, '?').join(',')})",
          whereArgs: focus.toList(),
        ))
          r['target_key'] as String: r['note'] as String,
    };
    return PlanSnapshot(pl, sections, detours, due, progress, todays, notes: notes);
  }

  // ---- ratings

  /// Rates a section read for the first time (or again from Today):
  /// marks it read and, for Easy or Hard, schedules it to come back. On a
  /// first read, a review already waiting on the same ayahs (a ruku with a
  /// hard ayah, when the day's section is exactly that ruku) is kept as it is.
  Future<void> rateSection(String planId, PlanSection s, Rating rating, QuranLayout layout, DateTime today) async {
    final key = '${layout.keyAt(s.range.first)}-${layout.keyAt(s.range.last)}';
    await db.transaction((t) async {
      if (!s.isRead) {
        await t.update('section', {'read_on': dayKey(today), 'updated_at': _now()}, where: 'id = ?', whereArgs: [s.id]);
      }
      await _rate(t, planId, key, 'section', rating, today, keepScheduled: !s.isRead);
      await _closeReadDetours(t, planId, layout);
    });
  }

  /// How each passage was rated: target key to (last rating, ratings given).
  Future<Map<String, (Rating, int)>> ratings(String planId) async {
    final out = <String, (Rating, int)>{};
    for (final r in await db.query(
      'review_log',
      where: 'plan_id = ?',
      whereArgs: [planId],
      orderBy: 'reviewed_at, rowid',
    )) {
      final key = r['target_key'] as String;
      out[key] = (Rating.values.byName(r['rating'] as String), (out[key]?.$2 ?? 0) + 1);
    }
    return out;
  }

  /// Every rating of a plan, in the order given, each on the reader's own (local) day.
  Future<List<RatedPassage>> ratingLog(String planId) async => [
    for (final r in await db.query(
      'review_log',
      where: 'plan_id = ?',
      whereArgs: [planId],
      orderBy: 'reviewed_at, rowid',
    ))
      if ((r['target_key'] as String).split('-') case [final first, final last])
        if (DateTime.parse(r['reviewed_at'] as String).toLocal() case final at)
          (
            first: first,
            last: last,
            rating: Rating.values.byName(r['rating'] as String),
            day: DateTime(at.year, at.month, at.day),
          ),
  ];

  /// Whether [s]'s rating can still be changed: it was rated once and has
  /// not come back as a review since.
  Future<bool> canCorrect(String planId, PlanSection s, QuranLayout layout) async =>
      s.isRead && ((await ratings(planId))[_key(s, layout)]?.$2 ?? 0) <= 1;

  String _key(PlanSection s, QuranLayout layout) => '${layout.keyAt(s.range.first)}-${layout.keyAt(s.range.last)}';

  /// Changes the rating a read section was given, as if [rating] had been
  /// chosen on the day it was read. Only while [canCorrect].
  Future<void> correctRating(String planId, PlanSection s, Rating rating, QuranLayout layout) async {
    if (!await canCorrect(planId, s, layout)) throw StateError('${_key(s, layout)} was reviewed since');
    final pl = (await plan(planId))!;
    final key = _key(s, layout);
    final next = pl.intervals.next(ReviewState.fresh, rating);
    await db.transaction((t) async {
      final now = _now();
      final rows = await t.query('item', where: 'plan_id = ? AND target_key = ?', whereArgs: [planId, key]);
      String? itemId = rows.isEmpty ? null : rows.first['id'] as String;
      if (next.done) {
        if (itemId != null) {
          await t.update('item', {'deleted': 1, 'updated_at': now}, where: 'id = ?', whereArgs: [itemId]);
        }
        itemId = null;
      } else {
        final values = {
          'state': 'review',
          'due': dayKey(addDays(parseDay(s.readOn!), next.days)),
          'hard_step': next.hardStep,
          'easy_step': next.easyStep,
          'reps': 1,
          'last_rating': rating.name,
          'deleted': 0,
          'updated_at': now,
        };
        if (itemId == null) {
          itemId = uuidV7();
          await t.insert('item', {
            ...values,
            'id': itemId,
            'plan_id': planId,
            'target_key': key,
            'kind': 'section',
            'created_at': now,
            'device_id': deviceId,
          });
        } else {
          await t.update('item', values, where: 'id = ?', whereArgs: [itemId]);
        }
      }
      // The correction replaces the first rating in the log.
      await t.update(
        'review_log',
        {'rating': rating.name, 'interval_days': next.days, 'item_id': itemId},
        where: 'plan_id = ? AND target_key = ?',
        whereArgs: [planId, key],
      );
    });
  }

  /// Takes back a section's reading (read by mistake): it is unread again,
  /// back in the plan's queue, and its rating is gone. Only while [canCorrect].
  Future<void> markUnread(String planId, PlanSection s, QuranLayout layout) async {
    if (!await canCorrect(planId, s, layout)) throw StateError('${_key(s, layout)} was reviewed since');
    final key = _key(s, layout);
    await db.transaction((t) async {
      final now = _now();
      await t.update('section', {'read_on': null, 'updated_at': now}, where: 'id = ?', whereArgs: [s.id]);
      await t.update(
        'item',
        {'deleted': 1, 'updated_at': now},
        where: 'plan_id = ? AND target_key = ?',
        whereArgs: [planId, key],
      );
      await t.delete('review_log', where: 'plan_id = ? AND target_key = ?', whereArgs: [planId, key]);
    });
  }

  /// Stops reading [s] partway: the part before ayah index [at] is read
  /// today and rated [rating]; the rest stays unread, a section of its own
  /// that comes next. Returns the part read.
  Future<QuranSection> stopAt(
    String planId,
    PlanSection s,
    int at,
    Rating rating,
    QuranLayout layout,
    DateTime today,
  ) async {
    if (s.isRead || at <= s.range.first || at > s.range.last) {
      throw ArgumentError('cannot stop ${s.range} at $at');
    }
    final pl = (await plan(planId))!;
    final parts = splitAt([s.range], at, layout.lines);
    final start = layout.indexOf(pl.startKey);
    await db.transaction((t) async {
      final now = _now();
      await t.update('section', {'deleted': 1, 'updated_at': now}, where: 'id = ?', whereArgs: [s.id]);
      await t.insert('section', {..._sectionRow(planId, parts[0], layout, start, now), 'read_on': dayKey(today)});
      await t.insert('section', _sectionRow(planId, parts[1], layout, start, now));
      final key = '${layout.keyAt(parts[0].first)}-${layout.keyAt(parts[0].last)}';
      await _rate(t, planId, key, 'section', rating, today, keepScheduled: true);
      await _closeReadDetours(t, planId, layout);
    });
    return parts[0];
  }

  /// Rates a due review item.
  Future<void> rateItem(String planId, DueItem item, Rating rating, DateTime today) =>
      db.transaction((t) => _rate(t, planId, item.targetKey, item.kind, rating, today));

  Future<void> _rate(
    Transaction t,
    String planId,
    String key,
    String kind,
    Rating rating,
    DateTime today, {
    String? focus,
    bool keepScheduled = false,
  }) async {
    final pl = _plan((await t.query('plan', where: 'id = ?', whereArgs: [planId])).first);
    final rows = await t.query('item', where: 'plan_id = ? AND target_key = ?', whereArgs: [planId, key]);
    final old = rows.isEmpty ? null : rows.first;
    if (keepScheduled && old != null && old['state'] == 'review' && old['deleted'] == 0) {
      await t.insert('review_log', {
        'id': uuidV7(),
        'plan_id': planId,
        'item_id': old['id'],
        'target_key': key,
        'reviewed_at': _now(),
        'rating': rating.name,
        'interval_days': daysBetween(today, parseDay(old['due'] as String)),
        'device_id': deviceId,
      });
      return;
    }
    final state = old == null
        ? ReviewState.fresh
        : ReviewState(hardStep: old['hard_step'] as int, easyStep: old['easy_step'] as int);
    final next = pl.intervals.next(state, rating);
    final focusList = <String>{
      ...?(old == null ? null : (jsonDecode(old['focus'] as String) as List).cast<String>()),
      ?focus,
    }.toList();
    final now = _now();
    final values = {
      'state': next.done ? 'done' : 'review',
      'due': next.done ? null : dayKey(addDays(today, next.days)),
      'hard_step': next.hardStep,
      'easy_step': next.easyStep,
      'reps': (old?['reps'] as int? ?? 0) + 1,
      'last_rating': rating.name,
      'focus': jsonEncode(focusList),
      'deleted': 0,
      'updated_at': now,
    };
    String itemId;
    if (old == null) {
      itemId = uuidV7();
      // A first Done needs no item: the log keeps it.
      if (!next.done) {
        await t.insert('item', {
          ...values,
          'id': itemId,
          'plan_id': planId,
          'target_key': key,
          'kind': kind,
          'created_at': now,
          'device_id': deviceId,
        });
      }
    } else {
      itemId = old['id'] as String;
      await t.update('item', values, where: 'id = ?', whereArgs: [itemId]);
    }
    await t.insert('review_log', {
      'id': uuidV7(),
      'plan_id': planId,
      'item_id': next.done && old == null ? null : itemId,
      'target_key': key,
      'reviewed_at': now,
      'rating': rating.name,
      'interval_days': next.days,
      'device_id': deviceId,
    });
  }

  // ---- detours

  /// Adds a detour over ayahs [firstKey]..[lastKey] ("Study now"): the
  /// plan's unread sections are re-cut at its edges, and it comes first in
  /// Today, ahead of the detours already open.
  Future<StoredDetour> addDetour(
    String planId,
    String firstKey,
    String lastKey,
    QuranLayout layout, {
    String label = '',
  }) async {
    final pl = (await plan(planId))!;
    final start = layout.indexOf(pl.startKey);
    final first = layout.indexOf(firstKey), last = layout.indexOf(lastKey);
    if (first > last) throw ArgumentError('detour runs backwards: $firstKey..$lastKey');
    final id = uuidV7();
    await db.transaction((t) async {
      await _recut(t, planId, first, last, layout, start);
      final now = _now();
      final low = (await t.rawQuery(
        "SELECT min(ord) m FROM detour WHERE plan_id = ? AND deleted = 0 AND status = 'open'",
        [planId],
      )).first['m'];
      await t.insert('detour', {
        'id': id,
        'plan_id': planId,
        'first_key': firstKey,
        'last_key': lastKey,
        'label': label,
        'ord': low == null ? 0 : (low as int) - 1,
        'status': 'open',
        'created_at': now,
        'updated_at': now,
        'device_id': deviceId,
      });
      await _closeReadDetours(t, planId, layout);
    });
    return (await _openDetours(
      planId,
      layout,
    )).firstWhere((d) => d.id == id, orElse: () => StoredDetour(id, first, last, 0, firstKey, lastKey, label: label));
  }

  /// Re-cuts the plan's unread sections at ayahs [first] and [last], so that
  /// sections fall wholly inside or outside them; read sections stay whole.
  Future<void> _recut(Transaction t, String planId, int first, int last, QuranLayout layout, int start) async {
    final rows = await t.query('section', where: 'plan_id = ? AND deleted = 0', whereArgs: [planId]);
    final byRange = <QuranSection, Map<String, Object?>>{
      for (final r in rows)
        QuranSection(
          layout.indexOf(r['first_key'] as String),
          layout.indexOf(r['last_key'] as String),
          r['lines'] as int,
        ): r,
    };
    final read = {
      for (final e in byRange.entries)
        if (e.value['read_on'] != null) e.key,
    };
    final cut = cutForDetour(byRange.keys.toList(), first, last, layout.lines, keep: read);
    final now = _now();
    final kept = cut.toSet();
    for (final e in byRange.entries) {
      if (!kept.contains(e.key)) {
        await t.update('section', {'deleted': 1, 'updated_at': now}, where: 'id = ?', whereArgs: [e.value['id']]);
      }
    }
    for (final s in cut) {
      if (!byRange.containsKey(s)) await t.insert('section', _sectionRow(planId, s, layout, start, now));
    }
  }

  /// Re-plans the unread part into [days] days from [today] (after missed
  /// days, or for a new pace): what was read stays as it is; the rest is
  /// cut again by the plan's rules, and the pace is measured from today.
  Future<void> replan(String planId, QuranLayout layout, {required int days, required DateTime today}) async {
    final pl = (await plan(planId))!;
    final sections = await _sections(planId, layout);
    final detours = await _openDetours(planId, layout);
    final read = {
      for (final x in sections)
        if (x.isRead) x.range,
    };
    final fresh = recutUnread(
      layout.ayahs,
      [for (final x in sections) x.range],
      read,
      days: days,
      division: pl.division,
    );
    final readLines = sections.where((x) => x.isRead).fold<int>(0, (a, x) => a + x.lines);
    final start = layout.indexOf(pl.startKey);
    await db.transaction((t) async {
      final now = _now();
      for (final x in sections.where((x) => !x.isRead)) {
        await t.update('section', {'deleted': 1, 'updated_at': now}, where: 'id = ?', whereArgs: [x.id]);
      }
      for (final x in fresh) {
        await t.insert('section', _sectionRow(planId, x, layout, start, now));
      }
      // Open detours still start and end on section edges.
      for (final d in detours) {
        await _recut(t, planId, d.first, d.last, layout, start);
      }
      await t.update(
        'plan',
        {
          'pace': jsonEncode({...pl.pace, 'rebase': Rebase(today, readLines, days).toJson()}),
          'days': read.length + fresh.length,
          'paused_days': 0,
          if (pl.pausedSince != null) 'paused_since': dayKey(today),
          'updated_at': now,
        },
        where: 'id = ?',
        whereArgs: [planId],
      );
    });
  }

  /// Rates a passage read outside the plan (in a class, with a friend):
  /// the plan's unread sections inside it count as read today, and Easy or
  /// Hard bring the passage back like any reading.
  Future<void> ratePassage(
    String planId,
    String firstKey,
    String lastKey,
    Rating rating,
    QuranLayout layout,
    DateTime today,
  ) async {
    final pl = (await plan(planId))!;
    final first = layout.indexOf(firstKey), last = layout.indexOf(lastKey);
    if (first > last) throw ArgumentError('passage runs backwards: $firstKey..$lastKey');
    await db.transaction((t) async {
      await _recut(t, planId, first, last, layout, layout.indexOf(pl.startKey));
      final now = _now();
      for (final r in await t.query(
        'section',
        where: 'plan_id = ? AND deleted = 0 AND read_on IS NULL',
        whereArgs: [planId],
      )) {
        final a = layout.indexOf(r['first_key'] as String), b = layout.indexOf(r['last_key'] as String);
        if (first <= a && b <= last) {
          await t.update(
            'section',
            {'read_on': dayKey(today), 'updated_at': now},
            where: 'id = ?',
            whereArgs: [r['id']],
          );
        }
      }
      await _rate(t, planId, '$firstKey-$lastKey', 'passage', rating, today);
      await _closeReadDetours(t, planId, layout);
    });
  }

  /// Ends a detour early: its unread sections wait for the main plan.
  Future<void> endDetour(String detourId) =>
      db.update('detour', {'status': 'ended', 'updated_at': _now()}, where: 'id = ?', whereArgs: [detourId]);

  /// Puts a plan's open detours in the order given.
  Future<void> reorderDetours(List<String> detourIds) => db.transaction((t) async {
    for (var i = 0; i < detourIds.length; i++) {
      await t.update('detour', {'ord': i, 'updated_at': _now()}, where: 'id = ?', whereArgs: [detourIds[i]]);
    }
  });

  /// Closes open detours whose sections are all read.
  Future<void> _closeReadDetours(Transaction t, String planId, QuranLayout layout) async {
    final open = await t.query('detour', where: "plan_id = ? AND deleted = 0 AND status = 'open'", whereArgs: [planId]);
    if (open.isEmpty) return;
    final unread = [
      for (final r in await t.query(
        'section',
        where: 'plan_id = ? AND deleted = 0 AND read_on IS NULL',
        whereArgs: [planId],
      ))
        (layout.indexOf(r['first_key'] as String), layout.indexOf(r['last_key'] as String)),
    ];
    for (final d in open) {
      final a = layout.indexOf(d['first_key'] as String), b = layout.indexOf(d['last_key'] as String);
      if (!unread.any((u) => a <= u.$1 && u.$2 <= b)) {
        await t.update('detour', {'status': 'read', 'updated_at': _now()}, where: 'id = ?', whereArgs: [d['id']]);
      }
    }
  }

  // ---- marks

  Future<bool> hasMark(String targetKey, String mark) async => (await db.query(
    'mark',
    where: 'target_key = ? AND mark = ? AND deleted = 0',
    whereArgs: [targetKey, mark],
  )).isNotEmpty;

  /// Sets or clears a mark ("unfamiliar" on a word, "hard" on an ayah).
  Future<void> setMark(String targetKey, String mark, bool on, {String note = ''}) =>
      db.transaction((t) => _mark(t, targetKey, mark, on, note: note));

  Future<void> _mark(Transaction t, String key, String mark, bool on, {String note = ''}) async {
    final now = _now();
    final rows = await t.query('mark', where: 'target_key = ? AND mark = ?', whereArgs: [key, mark]);
    if (rows.isEmpty) {
      if (!on) return;
      await t.insert('mark', {
        'id': uuidV7(),
        'target_key': key,
        'mark': mark,
        'note': note,
        'created_at': now,
        'updated_at': now,
        'device_id': deviceId,
      });
    } else {
      await t.update(
        'mark',
        {'deleted': on ? 0 : 1, if (note.isNotEmpty) 'note': note, 'updated_at': now},
        where: 'id = ?',
        whereArgs: [rows.first['id']],
      );
    }
  }

  Future<List<String>> marked(String mark) async => [
    for (final r in await db.query(
      'mark',
      where: 'mark = ? AND deleted = 0',
      whereArgs: [mark],
      orderBy: 'created_at, rowid',
    ))
      r['target_key'] as String,
  ];

  // ---- backup

  /// Copies the whole store to [dir] (for example the phone's Downloads
  /// folder) as study-YYYY-MM-DD.sqlite, and returns the file's path. An
  /// existing file is never replaced (on Android the app may not own it, as
  /// after a reinstall): the next free name is used, study-YYYY-MM-DD-2.sqlite.
  Future<String> exportTo(String dir, DateTime today) async {
    final base = p.join(dir, 'study-${dayKey(today)}');
    var out = '$base.sqlite';
    for (var n = 2; File(out).existsSync(); n++) {
      out = '$base-$n.sqlite';
    }
    await db.execute('VACUUM INTO ?', [out]);
    return out;
  }
}
