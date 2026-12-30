# Where pkgpls can go

What was measured, what works, what does not, and what to try next. Numbers are from December 2026
and say how they were made; [architecture.md](architecture.md) says how the parts fit today.

## Why this problem is worth it

Making a machine able to run a project is where coding agents fail most. In
[Multi-Docker-Eval](https://aclanthology.org/2026.findings-acl.889.pdf) the best model gets at most
37.7% of repositories right; failures in building the image are the largest group (36% on average),
and the authors name system libraries and compiler toolchains as the reason C, C++, Java and Rust
do worst. In [DeployBench](https://arxiv.org/abs/2606.05238), where agents set up research code on
a bare Linux machine, pass rates go from 7.8% to 51.0%. pkgpls has not been run on either yet, nor
on [SetupBench](https://github.com/microsoft/SetupBench); that is the first item of the plan below.

## Coverage: one failure of everything

`tools/blind_spots.py` holds one typical failure for each language, build system, runtime and
virtualisation tool. They were written by hand in the words of each tool, so the count shows
**where** pkgpls is blind, not how often users are. On the first 109, pkgpls went from 54 right to
92 as this page was written, and none of its answers is wrong. What was missing was mostly not intelligence but data the
distributions already publish: Perl, PHP, LaTeX, GObject, GStreamer, Fortran and Erlang modules.

Still blind, with what each would need:

| Failure | What it takes |
|---|---|
| Fonts, locales, codecs by MIME type | Fedora declares `font(...)` and codecs; Debian does not |
| OpenCL, Vulkan, VA-API without a driver | reading the GPU of the machine (`/sys/bus/pci`), then the driver's package |
| Headers of one exact kernel | pkgpls names the release's usual ones; another kernel's version is part of the package name |
| A service that is installed and not running (libvirt) | asking systemd, not a package |
| Another program's data file (OVMF firmware) | asking `apt-file` or `dnf provides` on this machine |
| 32-bit and Wine | the i386 indexes, and enabling the architecture first |
| A Windows DLL under Wine | Fedora and openSUSE declare `mingw64(name.dll)`; Microsoft's own are not theirs to ship |

## Real errors: what people paste

The messages above were written by hand. These were not: code blocks of public GitHub issues that
look like a failure on Linux, sorted by Jev into missing system package, missing language package, and
neither. The rules are written from the first two sets and measured on the third, which was collected
with other searches after the rules were fixed. "Sure" is a confidence of 0.8 and up.

| Set | Blocks | Missing a system package, sure | Named a Debian 13 package before | After |
|---|---|---|---|---|
| Third, not seen by the rules | 1,166 | 261 | 134 (51%) | 150 (57%) |

Jev's label is not the truth, only a second reader: part of what is left is software no distribution
has (NCCL, Hailo, cPanel), a library a newer release dropped, or a log whose cause was cut off. So the
number is good for comparing two versions, and says little about the distance to 100%.

## System One models: what they are good for here

A System One model answers a typed question (one of these options, yes or no, a score) in one pass,
with a probability. It writes no text, so it cannot invent a package. One rule for all uses: **the
model chooses, sorts or stays silent; the answer comes from the index.**

Measured, on this project's data. Jev runs at TypeSafe; Tev1 and d1-omni ran under Ollama on an
old four-core desktop with no GPU, busy with other work, so read their times as an upper bound.

| Job | Jev 1.14 | Tev1 0.8B | d1-omni 600M |
|---|---|---|---|
| Why did this build fail? (18 labelled logs, 4 causes) | 17 | 13 | 6 |
| What kind of thing is missing? (109 messages, 6 kinds) | 100, 0.2 s | 87, 8.9 s | 72, 2.6 s |
| Did the error happen, or was it only read? (81 firings of the hook) | silences 25 of 36 false ones and 0 of 45 real ones | not measured | not measured |
| Which word of the message is missing, with no rules (109 messages, answers of 0.9 and up) | 34 of 40 | not measured | not measured |
| The same, on 42 messages written afterwards | 9 of 10 | not measured | not measured |
| Which line of a failed build's log decides? (24 builds, the line marked by hand) | 23, 0.2 s | not measured | not measured |
| Does this Python module come from the distribution or from PyPI? (499) | no use: said "distribution" to every one | not measured | not measured |

What this says:

- **As a reader of messages nobody wrote a rule for, it finds the gap but is not safe to quote.**
  About one confident answer in ten was wrong. An agent takes an answer as a fact, so the reader is
  a tool for the maintainer (`tools/blind_spots.py --mine`): it points to the log, a person writes
  the rule and the test. The first time it ran, 29 everyday messages (Tesseract, Poppler, Graphviz,
  ffmpeg, jq...) turned out to be read by no rule at all; 17 are now.
- **A threshold has to be checked on new messages.** In a first version of the reader, answers of
  0.9 and up were 31 of 31 right on the messages it was tried on, and 1 of 2 on new ones.
- **A plain signal beats a model where there is one.** Whether a Debian package has Python metadata
  told the two kinds of module apart; the model, told the package's name, did not.
- **Small local models are not there yet for logs**, and are close for short questions. They matter
  because nothing leaves the machine: a gate that works offline could be on by default.

## The plan

Ordered by what it could change for users against what it costs. Each one ends in a number.

1. **Run an agent on SetupBench and DeployBench with and without pkgpls.** Both are public and start
   from a bare system. Few of SetupBench's 93 tasks look as if they needed a system library
   (pytesseract, TA-Lib, Servo, Monero...), so that part first. The only item that measures the goal.
   The box for it is ready (`tests/agents/box.sh`): a bare system, six projects from source, and a
   grade of what loads. First four runs, 2026-12-22, one each, Claude Sonnet 5.5, six projects
   pkgpls had never been tried on. pkgpls won nothing there:

   | | Debian 13 without | with | Fedora 45 without | with |
   |---|---|---|---|---|
   | Projects that load | 6 of 6 | 6 of 6 | 6 of 6 | 6 of 6 |
   | Seconds | 762 | 495 | 262 | 379 |
   | Model replies | 11 | 21 | 6 | 19 |
   | Tokens read, mostly from cache | 579 thousand | 1.20 million | 306 thousand | 1.07 million |

   A strong model knows the names of common packages by heart. Most of the extra replies were spent
   watching a slow install, and other work ran on the machine during the last run, so the times say
   little. What they do say: an agent pays for each reply with its whole conversation, and `needs`
   added a step instead of removing some. It also left out Wand without saying so. Next: one command
   for the whole loop, rarer projects, a smaller model, several runs each.

   That was done the same night, with `pkgpls run`, Claude Haiku 5.5, openSUSE Leap 16.0, and six
   projects drawn at random from those of pkgpls's map never used in development. Version, task and
   the rule for success were fixed first. Two of the six have no library packaged there, so 4 is
   the most that can load:

   | | without | without | with | with | mean |
   |---|---|---|---|---|---|
   | Projects that load | 4 | 4 | 4 | 4 | same |
   | Seconds | 697 | 610 | 478 | 538 | -22% |
   | Commands | 17 | 17 | 14 | 12 | -24% |
   | Model replies | 18 | 19 | 16 | 14 | -19% |
   | Tokens read, mostly from cache | 1.06 million | 1.12 million | 0.91 million | 0.80 million | -22% |
   | Tokens written | 9,541 | 9,274 | 7,352 | 6,290 | -27% |

   Every run with pkgpls cost less than every run without, in each row. It is four runs of one
   model on one system, on projects that pkgpls knows, and the agents were told of the command.
   Six more tests followed, each with new projects and the same goal, fixed before its first round:
   every run with pkgpls costs less than every run without, with half of the replies and of the
   tokens read at most, and no project lost. **None has reached it yet.** The nearest, on
   2026-12-23, took 930 and 930 seconds against 1491 and 1534, 11 and 11 replies against 17 and 19,
   and 56% of the tokens. The last, on 2026-12-24, was ended in its second run: four projects were
   ready after 12 minutes and were not installed, as pkgpls waited for pip, and the agent started
   a second pkgpls beside the first. Each of them showed what to correct next.
2. **Answer before the failure.** Done as `pkgpls needs` and the MCP tool `needs_before_build`: it
   reads a project's manifests and says in one call what the system needs. Of 30 Python projects
   built from source on Debian 13, 21 built on the first try, against 7 without it. Next: the same
   proof for crates, gems and npm packages.
3. **Mine what people paste.** Started with public GitHub issues, see below. Next, the build logs of
   Debian's build daemons, Fedora's Koji, and Alpine's and Void's builders.
4. **Learn from what worked.** After the hook's advice, did the same command pass? Kept on the
   user's machine, and sent by nobody but them, that is the measure of right answers in real use.
5. **A gate that runs here.** Train or pick a small open model on the labelled firings, good enough
   to replace the remote one. Tev1's 2,000 tokens are enough for the end of an output.
6. **Images as an answer.** `where_runs` knows which releases can run a binary. The next step is the
   smallest base image and the exact install line for it, for Docker, Dev Containers and Nix.
7. **More systems, same names**: Gentoo, NixOS, Homebrew on Linux, FreeBSD's pkg, Conda. The names
   in the middle (pkg-config modules, sonames, Perl modules) are the same there.
8. **Watch the maps.** When the weekly refresh changes an answer that several releases agree on, a
   model sorts it into rename, normal change or regression, and only the last needs a person.
9. **`[external]` in `pyproject.toml`.** [PEP 725](https://peps.python.org/pep-0725/) proposes a way
   for Python projects to declare system packages, and
   [PEP 804](https://peps.python.org/pep-0804/), the mapping of names between distributions, was
   deferred. pkgpls already has such a mapping, made from the indexes.

## What we will not do

- Let a model write a package name.
- Install a system package unless the user wrote `--install`, or from anywhere but the
  distribution's own signed repositories, or tell an agent to use a repository the user did not
  choose. What `run` takes from PyPI is for a build or a virtual environment, and it says so.
- Send an output anywhere without the user having turned it on.
