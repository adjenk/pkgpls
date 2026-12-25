# How pkgpls works

What every part does, what it relies on, and why it is built that way. The
[role table](../CONTRIBUTING.md) says which file to open; this page says what must stay true when
you change it.

## In one paragraph

Two questions come in: an error message, or files. The message is read with patterns into *names*
(`openssl/ssl.h`, `-lz`, `cairo.pc`, `bin:protoc`, `perl:XML::Parser`); the files are read into
the libraries they ask the loader for. Each name is looked up in the map of a release, which was
built from that distribution's own package index and ships inside the wheel. The answer is a
package and its install line. No network is used, and no name is guessed. Nothing is installed either,
except by `pkgpls run --install`, which goes from question to answer until a command works.

```
error text ─ english ─ survey.errors_in ─┐
                                         ├─ names ─ survey.provider ─ Distro.packages ─ package
files ─ scan ─ elf / opened ─────────────┘                                                │
                                              verify: where would it come from? ──────────┘
```

## What has to stay true

1. **A wrong answer costs more than none.** A name that several unrelated packages claim is left
   out. A language model never writes a package name; it may only choose, sort or flag.
2. **Answers come from the distributions' official indexes**, or from an entry in
   `tools/*overrides.toml` with a comment that says what the index gets wrong.
3. **Names are safe to paste into a root shell.** `distro.PACKAGE` is checked when a map is built
   and again when it is read.
4. **Input is hostile.** ELF files are parsed with bounded reads and never executed or mapped;
   every pattern has bounded repetition; symlinks, FIFOs and truncated files have tests.
5. **The hook never breaks a command.** Any exception is silence. It never installs. The one that
   looks before an install can stop it once, and the same command sent again goes through.
6. **The first error of a session is answered fast.** Maps are searched as text, not parsed, and
   the large ones (`programs/`, `modules/`) and the other releases are read only when needed.
7. **No dependencies** at run time: Python 3.10 and the standard library.
8. **Only `--install` installs**, and only packages that `verify` calls official.
9. **`run` changes a build, not the project.** Flags, older tools and links under another name go to
   that build alone. An older release of a project is tried only when the command names no version.
   Whatever was done so is in the report.

## Names

| Written | Means | Map |
|---|---|---|
| `libz.so.1` | a library the loader wants | `data/<release>` |
| `GLIBC_2.38` | a symbol version; no package brings a newer one | the map's first line |
| `cairo.pc` | a pkg-config module, stored as `pc:cairo` | `data/<release>` |
| `openssl/ssl.h`, `-lz`, `cmake:zlib`, `gsl-config` | what a compiler or CMake looks for | `headers.txt.gz` → `pc:` |
| `bin:protoc` | a program | `data/programs/` |
| `perl:`, `python:`, `php:`, `typelib:`, `tex:`, `gst:`, `fortran:`, `schema:`, `erlang:`, `pgext:`, `qml:`, `qml5:`, `dbus:`, `cmakepkg:` | what a language or framework loads by name | `data/modules/` |
| `package:libssl-dev` | another release's name for a package | whatever that package has there |

**Why pkg-config sits in the middle.** Headers have no package name that holds across
distributions, but `zlib.h` belongs to the module `zlib` everywhere. Debian's file list says which
module a header goes with; every distribution's index says which package has that module.

**Python is different.** The answer to `No module named 'requests'` is pip, so only the modules in
`modules.SYSTEM_PYTHON`, which come with a part of the system, are answered.

## The modules in `src/pkgpls`

- **`survey.py`** reads messages and answers. `_ERRORS` is a list of (pattern, how to write the
  name). `errors_in` returns what a message says is missing; `names_in` also accepts plain names,
  as a last resort. `probes=True` counts what a `configure` script looked for in vain, which is
  only right when it failed. `wrong_versions` is for libraries that are there and too old.
  `provider` looks a name up: the map, then `_DEVELOPMENT` (by hand, for what no index declares),
  then headers → module → package. `_EITHER` holds alternatives a build tries one after another.
- **`distro.py`** has `Table` (one map, searched as bytes), `Port` (what differs on aarch64) and
  `find_distro`, which takes aliases, code names and point releases.
- **`elf.py`, `scan.py`, `opened.py`** read binaries: `NEEDED`, `RPATH`, symbol versions, and names
  opened with `dlopen` or `ctypes`. A library bundled next to the file is not reported.
- **`verify.py`** asks this machine's package manager, without root, which repository a package
  would come from. The worst repository that could serve it decides the verdict.
- **`needs.py`** knows what projects need before they are built, from Debian's recipes.
- **`sources.py`** reads the source of a project on PyPI, without running it: the headers it includes,
  what it links with, what it asks pkg-config and CMake for, the programs it runs.
- **`runner.py`** is `pkgpls run`, see [below](#how-run-works). **`script.py`** splits a plain shell
  script into commands for it, and leaves any other script whole to the shell.
- **`before.py`** looks at an install before it runs: a name that this machine's own index does not
  have is stopped, with what the package is called here. **`processor.py`** does it for PyTorch on a
  machine without a card, where its own build for processors is a tenth of the size or less.
- **`hook.py`** runs after each command of a coding agent. `SIGNS` is a look for fixed words before
  anything is loaded; a test holds every pattern to one of them. It stays silent for source code
  that quotes errors, and does not suggest this machine's packages for a command that ran in a
  container (`ELSEWHERE`).
- **`gate.py`** is optional and off: it asks a System One model whether the error happened or was
  only read in a log. It can silence the hook, never make it speak.
- **`mcp.py`** offers `find_package`, `needs_before_build`, `verify_packages`, `scan_files` and `where_runs`; `cli.py`
  is the command line; `english.py` undoes translated messages.

## How `run` works

An agent pays for its whole conversation at each reply, so the gain is in how few there are. `run`
puts all of the circle in one, and what decides is whether it solves *everything*: a project left
over costs the agent as many replies as it would have cost without pkgpls.

1. **Forecast.** What the recipe and the source of a project both ask for is installed first. What
   only one of them asks for waits for a failure that speaks of it: recipes can be longer than the
   build, or of another program with the same name.
2. **Build, several at once.** `_Builds` gives each its share of the processors, and
   starts another only while there is memory for it. Meanwhile pip chooses the versions of the dependencies.
3. **Read each failure** as `find` does, and install what it names. If it names nothing, try in turn
   what the forecast kept for later, the programs that the source runs, and the changes for a build
   alone (flags, older tools, fewer compilers after one was killed).
4. **Do not wait for the longest.** One that failed is tried again while others go on, and what is
   built is installed when only the last ones are left.
5. **Import each project.** One that does not load is read as a failure too.
6. **Report** in a few lines: what was installed, what was changed for a build, what failed and its
   own words, and what this release does not package.

A new phrase in `_ERRORS` needs a capture group, and a fragment in `hook.SIGNS`.

## How the maps are built

`tools/build_index.py` reads each index listed in `distros.toml` (Debian's Contents, rpm's primary
metadata, apk, xbps, Arch's files database) into (name, package) pairs. When several packages have a
name, `_rank` picks: not a development or debug package, then the one named like the library, then
the shortest, then the newest. `overrides.toml` replaces an answer; its `fallback` tables only fill
a gap. `--arch aarch64` writes only the differences.

`tools/build_modules.py` does the same for what languages load, from the lists of files. Alpine,
Wolfi and Void publish none, so there a Perl module or PHP extension counts only when a package with
the name their packaging rules prescribe exists.

`refresh.yml` rebuilds everything weekly and opens a pull request.

## How it is tested

- `tests/`: unit tests with small maps and hand-built ELF files, and the real maps for real errors.
- `tests/e2e/*-source.sh`: in a clean system, build a package from source, let pkgpls read the
  failure, install what it names, try again. This is the test that counts.
- `tools/triage.py`: sorts what still fails by cause with a System One model, so that a person reads
  only what pkgpls could fix. Its own accuracy is measured on hand-labelled logs.
- `tests/agents/`: the same tasks given to agents with and without pkgpls, graded by a script.

## Known limits

- RHEL-family and openSUSE indexes list only some files, so a header without a pkg-config module may
  have no answer there.
- Fonts, locales, GPU drivers, services and kernel headers are not in any map; see
  [frontier.md](frontier.md).
- A sandbox hidden inside a script looks like this machine to the hook.
- `run` reads sources only for pip. For cargo, npm, gem or make it has the failures and nothing else.
