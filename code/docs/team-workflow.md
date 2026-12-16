# Several people on this project: proposal (2026-12-16)

**Status:** proposed, waiting for the user's review in the Claude Doc
https://claude.ai/artifact/VhZXRc7CCkooU8Zc5XFjdN. If the two differ, the Doc and the
user's comments win.
Nothing is set up: no settings, `CLAUDE.md`, git or phone changes were made.
"You" is Omer, the owner of the project, the PC and the phone.

## Recommendation

**Teammates work in Claude cloud sessions on a private GitHub repository. Only your account
uses the PC and the phone.**

1. A teammate opens a cloud session (claude.ai/code) with their own account. It works on its
   own copy of the code, on its own branch.
2. When the feature is ready, they open a pull request: the proposed change, with a list of
   what to look at on the phone.
3. One session of yours on the PC, the **build session**, takes pull requests in turn. It builds
   each one, installs it on the phone as a **separate test app**, and posts screenshots.
4. You say yes. The build session merges it into `main`, runs the full check and pushes.
5. Your own app on the phone gets a new build only from `main`, and only on your word.

Why this one:

- Nobody needs a login to your PC, your Windows account or your Claude account.
- The PC can be off while others write code. Only phone runs and full data builds wait for it.
- Your way of working stays: your sessions keep using `main` in this folder.

**One part is untested:** running our checks in a cloud session. Step 3 below is a trial of
it. The fallback is a Windows account per person on this PC.

## Fix first, team or not: the phone tests can erase your study data

`check.ps1 -Phone` runs the tests inside your real app. It passes `--no-uninstall`, but that only
stops the uninstall *after* the tests. If the install itself fails, Flutter 3.50.2 uninstalls the
app and tries again (`android_device.dart`, `installApp`). Your plans and settings would go with it.

- **What could trigger it:** a build signed on another computer or Windows account, or a full phone.
  I know of no case so far; your plan survived the phone check of 2026-12-15.
- **The fix:** tests and unmerged features use a separate test app, with its own name, icon label
  and data. Android allows this when the app ID differs ([Android][variants]).
- **Until then:** press "Back up to Downloads" in the app before each phone run.

## How people reach the work

| Way | What it needs | Limits | Verdict |
|---|---|---|---|
| **Cloud sessions + GitHub** | Each person: a Team seat and a GitHub account with access to the repository. You: an Owner turns on the GitHub connector, and the Claude GitHub App is installed on the repository ([docs][quickstart]) | No phone. About 4 processors, 16 GB memory, 30 GB disk. Flutter is not preinstalled ([docs][cloud]) | **Recommended** |
| **Own computer + GitHub** | Flutter, Python and the data files on that computer | Set-up per person | Good for anyone who has one |
| **SSH from their Claude Desktop** | Microsoft's OpenSSH Server on this PC, a Windows account per person, a network route to the PC. A Windows host is supported ([docs][ssh]) | Everyone shares this PC's memory. Commands run without a sandbox. Not every plan gets the automatic sign-in, and the docs don't say which | **Fallback** |
| **Remote Control** | An Owner turns it on for the Team. The PC stays on, with the session running ([docs][rc]) | Documented only for your *own* account's sessions. Nothing says a teammate can steer yours | Good for you, from your phone |
| **"Connect a computer" to a cloud session** | – | Documented for Pro, Max and Ultra. Team is not listed ([docs][web]) | Not available, as documented |
| **Windows remote desktop** | Turning it on (it is off now), a Windows account per person, a network route | Windows 11 Pro allows one person at a time (general knowledge, not checked) | No |
| **Everyone using your login** | – | They could reach your files, GitHub and Claude account, and all work would carry your name | **Never** |

Sharing a session with a teammate is described as reading only ([docs][share]).

## Separate copies, one `main`

**Each feature gets its own branch and its own checkout.** One shared folder works for you because you
know what each session is doing. With several people, a half-finished edit by one breaks
the checks for all.

I measured this on the PC with two throwaway copies, since deleted:

| Measured | Result |
|---|---|
| Full check, one copy | 50 seconds |
| Full check, two copies at once | 70 seconds |
| Release app build, from nothing | 83 seconds |
| `app_bundle.py` in a second copy | 27 seconds; all three databases identical to ours |
| Disk per copy, for app work | about 0.6 GB, then 2 GB more after an app build |
| Extra disk for data-script work | 2.9 GB (`data/raw` 1.9, `output` 1.0) |
| This folder's own `build/` | 5.7 GB |
| Free disk | 496 GB of 953 GB |

So disk and time are not the limit. **Memory is, for app builds:** each may use up to 8 GB of the
PC's 31 GB (`gradle.properties`). Build one app at a time.

**A fresh copy fails every step of the check today.** What step 2 has to fix:

- `code/app/assets/` is not in git. Without it, `flutter analyze` and the widget tests fail.
- The format step runs before Flutter has fetched its packages. It then reports 64 of 66 files as wrong.
- The Python packages are not written down anywhere. There is no requirements file.
- Three groups of Python tests need `data/raw/camel_tools` (39 MB, not in git).
  `CAMELTOOLS_DATA` can point to a shared copy.
- A test leaves an empty `output/content/content.sqlite` behind. The next run then fails.
- `check.ps1` runs only on Windows. Cloud sessions run Linux.
- `check.ps1` names `C:\flutter`, but Flutter is in `C:\src\flutter`. It works only through the PATH.

**On the PC,** the build session uses one extra git worktree (a second folder on the same repository), so
building someone's branch never disturbs your folder. Claude Code can copy chosen untracked
files into new worktrees through a `.worktreeinclude` file ([docs][worktrees]). Copy the files
rather than linking them: `app_bundle.py` writes into `assets/`, and a link would change yours.

**Full data builds stay on the PC.** A teammate can change a data script and its tests. The build
session then runs it on the full data and puts the changed counts in the pull request.

## The phone

| Question | Proposal |
|---|---|
| Who touches it | Only the build session, under your account. One owner means no clashes and one place to look |
| The queue | A label on the pull request: `phone: wanted`, then `phone: done`. Oldest first; you can reorder |
| USB or Wi-Fi | **USB.** Wi-Fi needs the same network and a pairing ([Android][adb]), and a paired computer could control your phone |
| Which app | Teammates' builds go into the test app only. Your app gets `main` only |
| Which build is installed | Settings shows branch, commit and build date. Today every build says `1.0.0+1`, so they can't be told apart |
| What the tester sees | Screenshots in the pull request. Or they install the test app on their own Android phone |
| When you are using it | The build session waits, as now |

**Your study data has four guards:**

1. The test app has its own data. Tests and unmerged features never open yours.
2. Your app is updated only with `adb install -r`, which fails rather than uninstalls. Never with
   `flutter install` or `flutter run`: both can uninstall first.
3. A backup to Downloads before each update of your app, copied to the PC.
4. Every build for the phone is made on this PC under your Windows account. The signing key is in
   your Windows profile, so a build from anywhere else can't update your app ([Android][signing]).

Guard 1 also prevents a quieter problem. If a feature changes the study database and you go back to
`main`, the older app refuses to open your plans (`StudyStoreTooNew`).

The test app takes up to about 0.5 GB on the phone. I did not check its free space.

## Who can do what

| Action | Teammate | Build session | You |
|---|---|---|---|
| Write code on a branch, open a pull request | yes | yes | yes |
| Ask for a phone run | yes | – | yes |
| Install the test app | no | yes | yes |
| Update your real app | no | on your word | yes |
| Merge into `main`, push `main` | no | on your word | yes |
| Change an original text, `data/overrides/` or `data/text/` | propose only | no | **only you** |
| Change `CLAUDE.md` or the check | propose only | on your word | yes |

**How it is enforced:**

- **GitHub:** `main` is protected and needs your approval. For a private repository this needs a paid
  GitHub plan, Pro or Team ([GitHub][plans]). On the free plan it is only a promise.
- **Claude settings in the repository** (`.claude/settings.json`) block uninstalling, clearing app
  data and forced pushes. The docs say such rules are not a security boundary ([docs][permissions]),
  so they catch accidents only.
- **The real protection** is that teammates have no path to the phone or the PC.

**Names on commits:** each person commits under their own name and GitHub email. All 148 commits so
far are yours. The docs don't say whose name a cloud commit carries, so the trial checks it. The
`Co-Authored-By` line should name the Claude model that did the work, not a fixed one.

**`CLAUDE.md` must change before anyone joins.** It says "the user" throughout: "only the user changes
them", "ask the user". A teammate's Claude would read that as the teammate. It should say
"Omer, the owner". It also needs:

- what applies to everyone, and what applies only on the PC (the phone, adb, paths);
- branches and pull requests for teammates, with `main` in this folder for you.

## Plans, the work board and shared knowledge

- **The work board stops working across branches.** A claim in `active-work.md` is invisible to
  others until it is merged. It is also our most-changed file: 27 commits.
- **Replace it with draft pull requests.** Open one when work starts, naming the files. The open list is
  the board. Keep `active-work.md` for your sessions in this folder.
- **One person per area at a time.** `content.dart` (21 commits) and `app_bundle.py` (17) are where
  people will collide. Small changes to shared files get their own quick pull request.
- **Plans stay as Claude Docs.** Share each from its Share button: teammates comment, you edit.
- **Decisions stay in `code/docs/`,** in the same pull request as the code. Claude's own memory is kept per
  computer and not shared ([docs][memory]), so anything the team needs goes in the repository.

## Costs and limits

- **Claude usage is per person.** Limits are per member and can't be shared or moved
  ([Claude help][team]). Cloud sessions count towards that person's limits, with no separate charge
  for the machine ([docs][web]).
- **The build session uses your limits,** for everyone's phone runs and merges. It should run scripts
  and report, not redo the review.
- **If someone runs out,** an Owner can turn on prepaid usage credits, with a spending cap.
- **GitHub:** a paid plan, if `main` is to be protected. I did not check the price.
- **One PC and one phone mean:** one phone run at a time, one app build at a time, and no phone runs or
  full data builds while the PC is off or asleep.

## Steps to adopt it

| # | Step | Who |
|---|---|---|
| 1 | Make the test app. Move the phone tests into it. Show the build in Settings | A session here |
| 2 | Make a fresh copy pass the check: the seven points above | A session here |
| 3 | Create the private GitHub repository and push. Then try one cloud session: install Flutter 3.50.2, fetch the data files, run the check, open a pull request | You, then a session here |
| 4 | Update `CLAUDE.md`. Add `.claude/settings.json`, `.worktreeinclude` and a pull request template | A session here, you approve |
| 5 | Protect `main`. Start the build session with its worktree | You and a session here |
| 6 | Invite **one** teammate, with one small feature, all the way to the phone. Then the rest | You |

Steps 1 and 2 are useful even if you stay alone.

**What the cloud trial must settle:**

- Can the set-up script install Flutter? Its download host and `pub.dev` are on the default allowed list,
  but a script over about five minutes is not kept between sessions ([docs][cloud]).
- Can a session fetch the app's data files? They are 455 MB, and `hadith.sqlite` (189 MB) is over
  GitHub's 100 MB limit for files in a repository. A GitHub *release* takes files up to 2 GB
  ([GitHub][releases]).
- If either fails, cloud sessions run the checks that work, and the build session runs the full check.

**What each teammate does:**

1. Accept the Team invitation and sign in with their own account.
2. Make a GitHub account, accept the repository invitation, and connect GitHub in claude.ai/code.
3. Read `CLAUDE.md`, then start a session on the repository.
4. Open a draft pull request, naming the files they will change.
5. When it is ready, add `phone: wanted` and say what to look at.

## Questions only you can answer

1. **Who is joining?** How many, what will they build, and do they write code or only direct Claude?
2. **GitHub:** which account owns the repository, and will you pay for protecting `main`?
3. **The data files:** may the built databases, which hold the full texts, go in that private repository for
   teammates' sessions? Without them, cloud sessions can't run the app's tests.
4. **Merging:** only on your word (recommended), or may someone else approve changes that touch no text?
5. **The phone:** is a second app beside yours all right, using up to 0.5 GB?
6. **Their phones:** does any teammate have an Android phone of their own to test on?
7. **Documents:** should the whole team see and comment on the plan and the other Docs?
8. **Your account:** is it an Owner of the Claude Team? GitHub and Remote Control need one to turn them on.

## What I checked

Claude facts are from the official pages linked here, read on 2026-12-16. Not documented, so treated as
unknown: whether a teammate can steer your session, whose name is on a cloud commit, and which plans get
automatic sign-in over SSH. The measurements are from this PC on the same day.

[variants]: https://developer.android.com/build/build-variants
[adb]: https://developer.android.com/tools/adb
[signing]: https://developer.android.com/studio/publish/app-signing
[quickstart]: https://code.claude.com/docs/en/web-quickstart
[cloud]: https://code.claude.com/docs/en/cloud-environments
[web]: https://code.claude.com/docs/en/claude-code-on-the-web
[ssh]: https://code.claude.com/docs/en/desktop-ssh-admin
[rc]: https://code.claude.com/docs/en/remote-control
[share]: https://code.claude.com/docs/en/share-sessions
[worktrees]: https://code.claude.com/docs/en/worktrees
[permissions]: https://code.claude.com/docs/en/permissions
[memory]: https://code.claude.com/docs/en/memory
[team]: https://support.claude.com/en/articles/9266767-what-is-the-team-plan
[plans]: https://docs.github.com/en/get-started/learning-about-github/githubs-plans
[releases]: https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases
