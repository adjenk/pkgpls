# Languages

pkgpls is to serve an agent that codes on Linux in any language, and not only in the ones that we
measured first. This page says how far each one is, and what comes next.

## The levels

| Level | What pkgpls does for the language |
|---|---|
| 1 | Names the package behind a typical error of its builds |
| 2 | Knows what a project needs from the system before the build |
| 3 | One command leaves the projects working, with proof |
| 4 | Measured with agents, with and without pkgpls, on projects frozen before it was tried with them |

**The number that we publish is how many of the 21 languages are at level 4: 4 of 21, 19%.** The other
levels say what is missing, and count for nothing in it.

## Where each one is, December 29, 2026

On Debian 13. Level 1 was seen with one or a few typical errors, which is little: before a language is
measured, more of them are tried.

| Language | Level | Known gaps |
|---|---|---|
| Python | 4 | |
| R | 4 | |
| Perl | 4 | |
| Ruby | 4 | |
| JavaScript and TypeScript | 2 | Few packages with a recipe |
| Go | 2 | |
| Rust | 2 | |
| Haskell | 2 | |
| Java | 1 | `release version 25 not supported` names nothing. `mvn` is not known on Fedora and RHEL |
| C and C++ | 1 | Its own build files are not read by `needs` |
| PHP | 1 | `composer.json` is not read |
| C# and .NET | 1 | Debian 13 has no `dotnet`, and we do not say where it comes from. The linker of native AOT is not named |
| Kotlin | 1 | |
| Scala | 1 | Debian 13 has no `sbt`, and we do not say where it comes from |
| Swift | 1 | |
| Zig | 1 | |
| Julia | 1 | |
| OCaml | 1 | |
| Elixir and Erlang | 1 | `erl_nif.h` is known only on Debian and Ubuntu |
| Lua | 1 | |
| Fortran | 1 | |

The first trial of a typical error of each found `mvn` and `erl_nif.h` unknown on Debian and Ubuntu too, and
that was corrected.

## When it starts

After the gains in time and tokens on the four languages of today reach their limit, as
[improvements.md](improvements.md) defines it. Until then this page is the plan.

## The order

Those that companies use most come first.

| Wave | Languages | Systems |
|---|---|---|
| 1 | JavaScript and TypeScript, Java, Go, Rust, PHP, C and C++ | Debian 13 |
| 2 | C# and .NET, Kotlin, Scala, and those of wave 1 again | Ubuntu 24.04, Fedora 45 |
| 3 | Swift, Zig, Julia, Haskell, OCaml, Elixir and Erlang, Lua, Fortran | The one that has the toolchain |
| 4 | One of each wave, chosen by lot | Alpine, openSUSE, Arch |

## The battery

Each language goes through three steps, from the cheap to the expensive, and one that fails a step is
corrected before the next.

1. **Errors, with no agent.** 20 real errors of its builds, taken from public issues and logs, each with
   the package that solves it checked by hand. Ten are for training and ten are frozen. To pass: 9 of
   the 10 frozen ones right, and no wrong package named.
2. **Builds, with no agent.** 6 repositories on a bare system, with pkgpls alone: 3 for training and 3
   frozen. To pass: their own tests pass in all the frozen ones, and nothing is built twice.
3. **Agents.** One frozen repository of each language of the wave for each model, with and without
   pkgpls, in two rounds. The task is what people ask: "build it and make its tests pass".

Repositories are drawn with a seed that is written down, from those that need something of the system,
had a commit in the last two years, and whose tests end in 5 minutes with 2 GB of memory. One that
cannot be built by hand is drawn again before it is frozen, and that is said.

## What is measured

| Measure | How | Goal |
|---|---|---|
| Solved | The repository's own tests, run by us after the agent ends | At least as many as without |
| Time | From the first message to the last, in seconds | 30% less, in the sum of each model |
| Tokens | Of input, with those from the cache, and of output | 50% less input |
| Cost | In dollars for Claude, by its own count | 50% less |
| Commands after ours | Those after pkgpls ends, and what each was for | At most 1 |
| Wrong packages | Installed and not needed by the build | 0 |

- Each result is given by language and by model, with the sum, and both rounds are shown and not only
  the better one.
- A gain that comes from something else, such as recommended packages that the model installed or tests
  that it chose to run alone, is told apart, and the number without it is given too.
- The runs of a model cost quota: a wave of 6 languages, 6 models and 2 rounds is 144 runs. Steps 1
  and 2 use none, and when the quota is short the wave is split by language and not by model.
- Defeats go to improvements.md, as those of each set do.

A language is at level 4 when it went through step 3 with models of at least two of the three agents,
Claude Code, Codex and Antigravity, also when the result is a defeat.
